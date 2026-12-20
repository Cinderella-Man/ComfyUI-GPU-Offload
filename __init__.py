"""ComfyUI-GPU-Offload: the part of a model that does not fit the card ComfyUI runs on, kept on your other cards'
memory instead of system RAM.

When a model does not fit its card, ComfyUI keeps the weights it could not place there in pinned system RAM and
copies each one into the card when its layer runs. This package makes those copies come from another card instead:
it replaces comfy.pinned_memory.pin_memory (where the copies are kept) and comfy.model_management.cast_to_gathered
(how they are copied), and, with ComfyUI's legacy loader, ModelPatcher.pin_weight_to_device. ComfyUI still sees and
runs on one card; every model and node that loads through ComfyUI's model manager uses it. It adds no nodes.

Settings (environment variables, read once when ComfyUI starts):
  GPU_OFFLOAD=0                off
  GPU_OFFLOAD_DEVICES=1,2      the cards to use, as ComfyUI numbers them; default every card except the one ComfyUI
                               runs on, fastest first (each is timed the first time a model does not fit)
  GPU_OFFLOAD_RESERVE_MB=1024  memory left free on each of those cards
  GPU_OFFLOAD_REFILLS=0        do not keep copies of the weights that do fit (see README, "Model switches")
  GPU_OFFLOAD_RAM_FIRST=1      pinned system RAM first, as ComfyUI does it; the other cards only for what does not
                               fit there. =0: the other cards first. Default: RAM first when the AMD card is the only
                               other card, unless the model file is on a SATA disk or a hard disk; NVIDIA cards first.
                               By default a card that copies much slower than system RAM (behind a chipset, next to a
                               working card on x16) holds nothing copied at every step, unless the model file is on a
                               hard disk; =0 uses it anyway
  GPU_OFFLOAD_AMD=<folder>     also use an AMD Radeon or an Intel Arc card beside an NVIDIA one, through VRAMShare's
                               park library (the folder of vramshare_park.py and libvramshare_park.so; VRAMShare's AMD
                               or Arc page first). With ComfyUI on an AMD card (ROCm): the NVIDIA cards beside it, all
                               of them (VRAMSHARE_PARK_NVIDIA=1 or =0,1: those, as nvidia-smi numbers them)
  GPU_OFFLOAD_AMD_PUSH=0       the NVIDIA card reads the Radeon instead of the Radeon writing (slower across a chipset)
  GPU_OFFLOAD_AMD_WAIT=1/0     ComfyUI's thread waits for each of the other vendor's card's copies (1), or queues them
                               and goes on (0). Default: it waits while it has time to spare, and stops waiting while
                               it is mostly busy with these copies and with reading the model file
  GPU_OFFLOAD_SUBSETS=...      advanced: which of ComfyUI's pin kinds go to the other cards (default
                               weights,weights-fast)
GET /gpu-offload/stats on ComfyUI's server shows what is where; POST /gpu-offload/free drops it all.
"""
import ctypes
import glob
import inspect
import logging
import os
import sys
import threading
import time
import weakref

import torch

__version__ = "0.4.2"

log = logging.getLogger("ComfyUI-GPU-Offload")

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}

DEFAULT_SUBSETS = ("weights", "weights-fast")
TAG = "_gpu_offload"            # attribute on a buffer kept on another card: the card it is on (torch.device, ParkCard)
FILL_TAG = "_gpu_offload_fill"  # attribute on a model weight: its cached copy on another card
LOAD_TAG = "_gpu_offload_load"  # attribute on a model weight: the model load (GPUOffload.loads) of its last refill
STREAM_TAG = "_gpu_offload_step"  # attribute on a model weight: ComfyUI copies it in at every step (see _refill)
HARD_DISK = ", a hard disk"      # the end of _slow_disk()'s answer for a rotating disk


class ParkCard:
    """A card held through VRAMShare's park library, in the list of cards beside torch.devices: an AMD (or Intel Arc)
    card beside an NVIDIA working card, or, with ComfyUI on an AMD card (ROCm), an NVIDIA card (one each)."""

    def __init__(self, park, label):
        self.park = park
        self.label = label          # its name in the stats: "amd", or "nvidia<n>" under ROCm
        self.sysfs = None           # an AMD card's /sys/class/drm/cardN/device
        self.cap = None             # bytes of its video memory free when it was set up: the most this package takes
        self.gbps = None            # its speed into the working card, measured at setup

    def __str__(self):
        return self.label

    __repr__ = __str__


def _is_park(d):
    return isinstance(d, ParkCard)


def _cuda_layer():
    """True when VRAMShare's CUDA layer is in this process: it is a libcuda.so.1 of its own that passes calls on to
    NVIDIA's, so two different libcuda files are mapped. CUDA then still says two GeForce cards cannot reach each other
    (the layer tells only NCCL otherwise), but the layer carries the copies between them."""
    try:
        with open("/proc/self/maps") as f:
            return len({line.split()[-1] for line in f if "/libcuda.so" in line}) > 1
    except OSError:
        return False


def _nvidia_indices():
    """The NVIDIA cards a program on an AMD card can park on, numbered as nvidia-smi does (PCI order): those of
    VRAMSHARE_PARK_NVIDIA (one, or a list), else every NVIDIA graphics card on the PCI bus."""
    want = os.environ.get("VRAMSHARE_PARK_NVIDIA", "").strip()
    if want:
        return [int(x) for x in want.replace(" ", "").split(",") if x != ""]
    n = 0
    for dev in sorted(glob.glob("/sys/bus/pci/devices/*")):
        try:
            if open(dev + "/vendor").read().strip() == "0x10de" and \
                    open(dev + "/class").read().strip()[:6] in ("0x0300", "0x0302"):
                n += 1
        except OSError:
            pass
    vis = os.environ.get("CUDA_VISIBLE_DEVICES")
    if vis is not None:
        n = min(n, len([x for x in vis.split(",") if x.strip() != ""]))
    return list(range(n))


def _env_list(name):
    value = os.environ.get(name, "").strip()
    return [x.strip() for x in value.split(",") if x.strip()] if value else None


_maps = []          # [(start, end, path)] of the files this process maps, from /proc/self/maps
_disks = {}         # st_dev -> the slow disk's name, or None


def _weight_file(module):
    """The model file a module's weight (or a weight itself) is mapped from, or None (not mapped from a file, or not
    found)."""
    w = module if torch.is_tensor(module) else getattr(module, "weight", None)
    x = getattr(w, "_qdata", w) if w is not None and "QuantizedTensor" in type(w).__name__ else w
    if not torch.is_tensor(x) or x.device.type != "cpu":
        return None
    ptr = x.data_ptr()
    for reread in (False, True):
        if reread:
            try:
                with open("/proc/self/maps") as f:
                    _maps[:] = [(int(a, 16), int(b, 16), parts[5]) for parts in (l.split(None, 5) for l in f)
                                if len(parts) == 6 and parts[5].startswith("/")
                                for a, b in [parts[0].split("-")]]
            except OSError:
                return None
        for a, b, path in _maps:
            if a <= ptr < b:
                return path.strip()
    return None


def _model_file_on_hard_disk():
    """True when a file in one of ComfyUI's model folders is on a hard disk, or when that cannot be told: a card that
    copies much slower than system RAM is used only for those."""
    try:
        import folder_paths
        folders = [v for k, v in folder_paths.folder_names_and_paths.items() if k not in ("custom_nodes", "configs")]
        exts = tuple(getattr(folder_paths, "supported_pt_extensions", None) or ()) + (".gguf",)
    except Exception:
        return True
    seen = set()
    for entry in folders:
        bases = entry[0] if isinstance(entry, (tuple, list)) and entry else None
        if not isinstance(bases, (tuple, list)) or not all(isinstance(b, str) for b in bases):
            return True                       # a shape this does not know: the card stays
        for base in bases:
            for root, dirs, files in os.walk(base, followlinks=True):
                real = os.path.realpath(root)
                if real in seen:              # a folder reached twice (shared paths, links): once is enough
                    dirs[:] = []
                    continue
                seen.add(real)
                for f in files:
                    if f.lower().endswith(exts) and (_slow_disk(os.path.join(root, f)) or "").endswith(HARD_DISK):
                        return True
    return False


def _slow_disk(path):
    """The name of the disk a file is on when it is a SATA, SAS or USB disk or a hard disk (at most about 0.5 GB/s),
    else None: NVMe, and anything not recognised (device mapper and RAID are followed to their disks)."""
    try:
        dev = os.stat(path).st_dev
    except OSError:
        return None
    if dev not in _disks:
        _disks[dev] = _slow_block("/sys/dev/block/%d:%d" % (os.major(dev), os.minor(dev)))
    return _disks[dev]


def _slow_block(sys_path, depth=0):
    p = os.path.realpath(sys_path)
    if not os.path.isdir(p):
        return None                                   # not a block device: a network or memory file system
    if os.path.exists(os.path.join(p, "partition")):
        p = os.path.dirname(p)
    slaves = os.path.join(p, "slaves")
    if depth < 4 and os.path.isdir(slaves) and os.listdir(slaves):
        for s in sorted(os.listdir(slaves)):          # LUKS, LVM, RAID: slow if any disk under it is
            slow = _slow_block(os.path.join(slaves, s), depth + 1)
            if slow:
                return slow
        return None
    name = os.path.basename(p)
    if name.startswith("nvme"):
        return None
    try:
        rotational = open(os.path.join(p, "queue", "rotational")).read().strip() == "1"
    except OSError:
        rotational = False
    if rotational:
        return name + HARD_DISK
    if name.startswith(("sd", "hd", "mmcblk")):
        return name
    return None


class _MemLocation(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("id", ctypes.c_int)]


class _MemAccessDesc(ctypes.Structure):
    _fields_ = [("location", _MemLocation), ("flags", ctypes.c_int)]


class Runtime:
    """The few CUDA (or HIP) runtime calls PyTorch does not expose: a copy between two cards on a given stream, and
    letting one card read another card's memory. The library is the one PyTorch already loaded."""

    def __init__(self):
        hip = getattr(torch.version, "hip", None) is not None
        torch.cuda.init()
        key = "amdhip64" if hip else "cudart"
        path = None
        with open("/proc/self/maps") as f:
            for line in f:
                if key in line and ".so" in line:
                    path = line.split()[-1]
                    break
        self.lib = ctypes.CDLL(path or ("libamdhip64.so" if hip else "libcudart.so"))
        p = "hip" if hip else "cuda"
        f = lambda name: getattr(self.lib, p + name)
        self.memcpy_async = f("MemcpyAsync")
        self.memcpy_async.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_void_p]
        self.get_mem_pool = f("DeviceGetMemPool")
        self.get_mem_pool.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_int]
        self.pool_set_access = f("MemPoolSetAccess")
        self.pool_set_access.argtypes = [ctypes.c_void_p, ctypes.POINTER(_MemAccessDesc), ctypes.c_size_t]
        self.enable_peer = f("DeviceEnablePeerAccess")
        self.enable_peer.argtypes = [ctypes.c_int, ctypes.c_uint]
        self.get_last_error = f("GetLastError")
        self.error_string = f("GetErrorString")
        self.error_string.restype = ctypes.c_char_p
        self.granted = {}            # (owner, reader) -> '' or why not

    def err(self, code):
        return self.error_string(code).decode()

    def grant(self, owner, reader):
        """Let card `reader` read memory PyTorch allocates on card `owner`. Returns '' or the reason it could not."""
        if not torch.cuda.can_device_access_peer(reader, owner):
            return "no direct path between these cards"
        if torch.cuda.get_allocator_backend() == "cudaMallocAsync":
            pool = ctypes.c_void_p()
            e = self.get_mem_pool(ctypes.byref(pool), owner)
            if e == 0:
                desc = _MemAccessDesc(_MemLocation(1, reader), 3)   # a device location, read-write
                e = self.pool_set_access(pool, ctypes.byref(desc), 1)
        else:
            with torch.cuda.device(reader):
                e = self.enable_peer(owner, 0)
            if e == 704:                                             # already enabled
                e = 0
        if e:
            self.get_last_error()
            return self.err(e)
        return ""

    def copy(self, dst, src, nbytes, stream):
        """dst <- src, raw bytes, on `stream` (a stream of the working card): its copy engine pulls from or pushes to
        the other card, in order with ComfyUI's own work on that stream."""
        dev = stream.device if stream is not None else dst.device
        # The card doing the copy must be allowed into the other card's memory. Granted once per pair: the working
        # card at the start, another card (a text encoder ComfyUI put there) on its first copy.
        for other in (src.device, dst.device):
            if other.type == "cuda" and other.index != dev.index and (other.index, dev.index) not in self.granted:
                self.granted[(other.index, dev.index)] = self.grant(other.index, dev.index)
        with torch.cuda.device(dev):
            handle = stream.cuda_stream if stream is not None else torch.cuda.current_stream(dev).cuda_stream
            e = self.memcpy_async(dst.data_ptr(), src.data_ptr(), nbytes, 4, handle)   # 4: direction from pointers
        if e:
            self.get_last_error()
            raise RuntimeError("ComfyUI-GPU-Offload: copy %s -> %s failed: %s" % (src.device, dst.device, self.err(e)))


class GPUOffload:
    def __init__(self):
        import comfy.model_management as mm
        import comfy.memory_management as mem
        import comfy.pinned_memory as pm
        self.mm, self.mem, self.pm = mm, mem, pm
        self.orig_pin_memory = pm.pin_memory
        self.orig_cast_to_gathered = mm.cast_to_gathered
        self.rt = Runtime()
        self.work = None
        self.reserve = int(float(os.environ.get("GPU_OFFLOAD_RESERVE_MB", "1024")) * 2**20)
        self.subsets = set(_env_list("GPU_OFFLOAD_SUBSETS") or DEFAULT_SUBSETS)
        self.refills_on = os.environ.get("GPU_OFFLOAD_REFILLS", "1") != "0"
        rf = os.environ.get("GPU_OFFLOAD_RAM_FIRST", "auto").strip().lower()
        self.ram_first = True if rf == "1" else False if rf == "0" else None   # None: decided per model file
        self.ram_first_said = set()  # the auto choices already logged
        self.requested = _env_list("GPU_OFFLOAD_DEVICES")
        self.lock = threading.RLock()
        self.devices = None          # decided the first time a model does not fit: [(torch.device, GB/s)], fastest first
        self.deciding = None         # the module whose pin decides them (its model file counts for _setup_parks)
        self.ram_gbps = None
        self.entries = []            # [weakref(module), subset, nbytes, device]: buffers on other cards, oldest first
        self.kept = {}               # str(device) -> bytes of those buffers
        self.fills = []              # [weakref(weight), nbytes, device, park address or 0]: cached refills, oldest first
        self.filled = {}             # str(device) -> bytes of cached refills
        self.uses = {}               # id(weight) -> [weakref(weight), how many times it was refilled]
        self.loads = 0               # ComfyUI's model loads so far (load_models_gpu): a sampler, a text encoder, a VAE
        self.slow_said = set()       # the cards already logged as slower than the model file (on_model_load)
        self.timing = []             # (card, bytes, CUDA event before, after): copies being timed (_time_copy)
        self.in_use = {}             # card -> [bytes, seconds] of the copies timed so far
        self.timed = 0               # copies timed so far
        self.fills_cards_seen = set()  # the cards holding copies at the last model load
        self.paths = {}              # copy path -> [calls, bytes]: where the copies into the card came from
        self.pokes = {}              # device index -> [tensor, last poke time]
        self.amd_dir = os.environ.get("GPU_OFFLOAD_AMD", "").strip()
        self.amd_push_wanted = os.environ.get("GPU_OFFLOAD_AMD_PUSH", "1") != "0"
        self.parks = []              # ParkCards: cards held through VRAMShare's park library
        self.reverse = False         # ComfyUI on an AMD card, the other cards NVIDIA cards
        w = os.environ.get("GPU_OFFLOAD_AMD_WAIT", "").strip()
        self.amd_wait_set = None if w == "" else w != "0"
        self.amd_wait = False        # the current choice (the first image reads the model file: not waiting)
        self.win = [time.perf_counter(), 0.0, 0.0]  # since: seconds of copies from park cards, of reading the model file
        self.counts = {"kept": 0, "to_ram": 0, "dropped": 0, "skipped_writable": 0, "pokes": 0,
                       "refills_cached": 0, "refill_hits": 0, "refills_dropped": 0, "ram_first_pinned": 0,
                       "slow_card_skipped": 0, "refills_evicted_for_hotter": 0, "pin_alloc_retries": 0,
                       "park_fetches_waited": 0, "park_fetches_queued": 0, "park_wait_switches": 0,
                       "refills_moved_faster": 0, "per_step_weights": 0, "left_to_comfyui": 0,
                       "copies_freed_slower_than_file": 0}
        self.early_parks = []        # ROCm: the NVIDIA cards' park libraries, set up when ComfyUI starts (below)
        if self.amd_dir and getattr(torch.version, "hip", None):
            # Their landing buffers live in the AMD card's video memory, which ComfyUI fills with the model before the
            # first weight that does not fit comes here: made now, while the card is still empty.
            try:
                if os.path.isdir(self.amd_dir) and self.amd_dir not in sys.path:
                    sys.path.insert(0, self.amd_dir)
                from vramshare_park import NvPark
            except Exception as e:
                log.warning("ComfyUI-GPU-Offload: the NVIDIA cards are not used (%s)", e)
                NvPark = None
            for i in (_nvidia_indices() if NvPark is not None else []):
                try:
                    self.early_parks.append(NvPark(mm.get_torch_device(), nvidia_index=i))
                except TypeError:            # a park library from before 2026-12-18: one NVIDIA card
                    self.early_parks.append(NvPark(mm.get_torch_device()))
                    break
                except Exception as e:
                    log.warning("ComfyUI-GPU-Offload: NVIDIA card %d is not used (%s)", i, e)

    # ---- which cards, how fast ------------------------------------------------------------------------------
    def _copy_gbps(self, src, dst_dev, n=6):
        """GB/s of the copy ComfyUI will make into the working card, on one of its streams: a buffer on another
        card with Runtime.copy, pinned RAM with PyTorch's copy (as ComfyUI does). Also checks the bytes."""
        dst = torch.empty_like(src, device=dst_dev)
        s = torch.cuda.Stream(device=dst_dev)

        def once():
            if src.is_cuda:
                self.rt.copy(dst, src, src.numel(), s)
            else:
                with torch.cuda.stream(s):
                    dst.copy_(src, non_blocking=True)
        for _ in range(3):
            once()
        s.synchronize()
        t0 = time.perf_counter()
        for _ in range(n):
            once()
        s.synchronize()
        ok = bool(torch.equal(dst[:4096].cpu(), src[:4096].cpu()))
        return n * src.numel() / (time.perf_counter() - t0) / 1e9, ok

    def _decide_devices(self):
        work = self.mm.get_torch_device()
        self.work = work
        if work.type != "cuda":
            log.warning("ComfyUI-GPU-Offload: ComfyUI runs on %s; nothing to do", work)
            return []
        count = torch.cuda.device_count()
        if self.requested is not None:
            cands = [torch.device("cuda", int(i)) for i in self.requested]
        else:
            cands = [torch.device("cuda", i) for i in range(count)]
        cands = [d for d in cands if d.index != work.index and d.index < count]
        size = 64 * 2**20
        try:
            host = torch.empty(size, dtype=torch.uint8, pin_memory=True)
            self.ram_gbps, _ = self._copy_gbps(host, work)
            del host
        except Exception as e:
            log.warning("ComfyUI-GPU-Offload: pinned RAM copy test failed: %s", e)
        out = []
        for d in cands:
            why = self.rt.grant(d.index, work.index)
            self.rt.granted[(d.index, work.index)] = why
            if why:
                log.info("ComfyUI-GPU-Offload: %s: %s; %s", d, why, "VRAMShare's CUDA layer carries its copies"
                         if _cuda_layer() else "its copies go through system RAM")
            try:
                src = torch.randint(0, 255, (size,), dtype=torch.uint8, device=d)
                gbps, ok = self._copy_gbps(src, work)
                del src
            except Exception as e:
                log.warning("ComfyUI-GPU-Offload: %s left out (%s)", d, e)
                continue
            if not ok:
                log.warning("ComfyUI-GPU-Offload: %s left out: its test copy came out wrong", d)
                continue
            self.pokes[d.index] = [torch.zeros(1, device=d), 0.0]
            out.append((d, gbps))
        if self.amd_dir:
            out += self._setup_parks(work)
        out.sort(key=lambda x: -x[1])
        for d, gbps in out:
            note = ""
            if self._slow_card(d, gbps):
                # A slow NVIDIA card still holds the copies for model switches (they would be disk reads); a slow
                # park card only for a model file on a hard disk (_park_fills).
                note = (" (slower than system RAM: used only for a model file on a hard disk, or with "
                        "GPU_OFFLOAD_RAM_FIRST=0)" if _is_park(d) else
                        " (slower than system RAM: holds the copies for model switches; what is copied in at every "
                        "step only for a model file on a hard disk, or with GPU_OFFLOAD_RAM_FIRST=0)")
            log.info("ComfyUI-GPU-Offload: %s %s -> %s at %.1f GB/s, system RAM %.1f GB/s%s",
                     ("through VRAMShare:" if _is_park(d) else d), self._name(d), work, gbps, self.ram_gbps or 0, note)
        if not out:
            log.warning("ComfyUI-GPU-Offload: no other card to use; ComfyUI keeps using system RAM")
        # The timing buffers go back. PyTorch keeps freed pinned RAM (the 64 MiB of the RAM test) and freed video memory
        # cached for the life of the process; with a model much bigger than RAM the page cache lacks every MiB it holds.
        try:
            torch._C._host_emptyCache()
        except Exception:
            pass
        torch.cuda.empty_cache()
        return out

    def _name(self, d):
        if _is_park(d):
            return d.park.card + (" (it writes into the working card)" if d.park.push else "")
        return torch.cuda.get_device_name(d)

    def _setup_parks(self, work):
        """Cards of the other vendor through VRAMShare's park library, [(ParkCard, GB/s)]. ComfyUI on an NVIDIA card:
        an AMD (or Intel Arc) card, whose memory appears as memory of the working card. ComfyUI on an AMD card (ROCm):
        the NVIDIA cards, whose buffers are placeholders the library copies from (each NVIDIA card writes into the
        AMD card)."""
        self.reverse = getattr(torch.version, "hip", None) is not None
        if self.reverse:
            cards = [ParkCard(pk, "nvidia%d" % getattr(pk, "index", i)) for i, pk in enumerate(self.early_parks)]
        else:
            try:
                if os.path.isdir(self.amd_dir) and self.amd_dir not in sys.path:
                    sys.path.insert(0, self.amd_dir)
                from vramshare_park import Park
                cards = [ParkCard(Park(work), "amd")]
            except Exception as e:
                log.warning("ComfyUI-GPU-Offload: the AMD card is not used (%s)", e)
                return []
        out = []
        hard_disk = None             # a model file on a hard disk: the one being loaded, or one in ComfyUI's model folders
        for c in cards:
            gbps = self._setup_park(c, work)
            if gbps is None:
                self._let_go(c, None)
                continue
            # A card much slower than system RAM holds weights only for a model file on a hard disk (or with
            # GPU_OFFLOAD_RAM_FIRST=0). With no such file it would hold nothing, yet its park library keeps a CUDA
            # context in ComfyUI's process and, on ROCm, landing buffers in the working card's memory: an RTX 3090 left
            # out this way beside an RX 6800 XT cost 3-4 % per image and 6 GB more read from the disk (16 GB of RAM).
            # A model loaded later from a hard disk outside those folders finds the card gone (GPU_OFFLOAD_RAM_FIRST=0
            # keeps it).
            if self._slow_card(c, gbps) and self.ram_first is not False:
                if hard_disk is None:
                    m = self.deciding
                    hard_disk = (m is not None and (self._disk_for(m)[1] or "").endswith(HARD_DISK)) or \
                        _model_file_on_hard_disk()
                if not hard_disk and self._let_go(c, gbps):
                    continue
            c.gbps = gbps
            self.parks.append(c)
            out.append((c, gbps))
        return out

    def _let_go(self, c, gbps):
        """Closes a park card this package will not use (gbps: its speed when it is slower than system RAM, None
        when it is not used at all). True when it was let go; a park library without close() keeps it."""
        close = getattr(c.park, "close", None)
        if close is None:
            return False
        try:
            if not close():
                return False
        except Exception as e:
            log.info("ComfyUI-GPU-Offload: %s could not be let go (%s)", c.park.card, e)
            return False
        if self.reverse:
            self.early_parks = [p for p in self.early_parks if p is not c.park]
        if gbps is not None:
            log.info("ComfyUI-GPU-Offload: through VRAMShare: %s -> %s at %.1f GB/s, system RAM %.1f GB/s: slower "
                     "than system RAM and no model file on a hard disk, so it is left out and let go (its CUDA "
                     "context%s; GPU_OFFLOAD_RAM_FIRST=0 keeps it)", c.park.card, self.work, gbps, self.ram_gbps or 0,
                     " and its landing buffers in the working card" if self.reverse else "")
        return True

    def _setup_park(self, c, work):
        """Sets one park card up and times it into the working card; its GB/s, or None when it is not used."""
        park = c.park
        if self.amd_push_wanted and not self.reverse:
            try:
                park.enable_push()
            except Exception as e:
                log.info("ComfyUI-GPU-Offload: the working card reads the AMD card (no push: %s)", e)
        for dev in ([] if self.reverse else glob.glob("/sys/class/drm/card*/device")):
            try:
                if open(dev + "/vendor").read().strip() == "0x1002" and os.path.exists(dev + "/mem_info_vram_total"):
                    c.sysfs = dev
                    break
            except OSError:
                pass
        # Its video memory only. When it is full, amdgpu puts new memory in system RAM without an error (an RX 6800 XT
        # held 15 of its 16 GiB, then 0.3.1 put about 40 GB of model-switch copies in system RAM this way): never more
        # than what was free at the start, whatever the park library allows.
        c.cap = self._park_vram_free(c)
        try:
            size = 64 * 2**20
            src = park.empty_like(torch.empty(size, dtype=torch.uint8, device="meta"))
            setattr(src, TAG, c)
            pattern = torch.randint(0, 255, (size,), dtype=torch.uint8, device=work)
            if self.reverse:
                park.store(src, pattern)
            else:
                src.copy_(pattern)
            torch.cuda.synchronize(work)
            dst = torch.empty(size, dtype=torch.uint8, device=work)
            s = torch.cuda.Stream(device=work)
            if park.push:
                # enable_push() succeeds even where the AMD card cannot write into the NVIDIA card (NVIDIA's own
                # nvidia-drm): only the first copy shows it. Then the working card reads the AMD card instead.
                try:
                    self._amd_copy(dst, src, size, s)
                    s.synchronize()
                except Exception as e:
                    park.push = False
                    log.info("ComfyUI-GPU-Offload: the working card reads the %s card (it cannot write: %s)",
                             self._other_vendor(), e)
            for _ in range(3):
                self._amd_copy(dst, src, size, s)
            s.synchronize()
            t0 = time.perf_counter()
            for _ in range(6):
                self._amd_copy(dst, src, size, s)
            s.synchronize()
            gbps = 6 * size / (time.perf_counter() - t0) / 1e9
            if not torch.equal(dst, pattern):
                log.warning("ComfyUI-GPU-Offload: the %s card %s is not used: its test copy came out wrong",
                            self._other_vendor(), park.card)
                return None
            park.free(src) if getattr(park, "can_free", False) else None
        except Exception as e:
            log.warning("ComfyUI-GPU-Offload: the %s card %s is not used (%s)", self._other_vendor(),
                        getattr(park, "card", ""), e)
            return None
        # Its memory is made ahead, in the background (~90 ms per GiB): with copies for model switches the package
        # fills the card anyway, and the first image then does not wait for each piece.
        if self.refills_on and c.cap and hasattr(park, "reserve"):
            try:
                park.reserve(max(0, c.cap - self.reserve))
            except Exception as e:
                log.info("ComfyUI-GPU-Offload: the %s card's memory is made when needed (%s)", self._other_vendor(), e)
        return gbps

    @staticmethod
    def _park_vram_free(c):
        """Free video memory on a park card (every process counted): amdgpu's counters, else the park library's
        (Vulkan's budget: an Intel Arc card; the NVIDIA card's own count under ROCm); None if unknown."""
        try:
            if c.sysfs:
                return int(open(c.sysfs + "/mem_info_vram_total").read()) - \
                    int(open(c.sysfs + "/mem_info_vram_used").read())
            return c.park.vram_free() if hasattr(c.park, "vram_free") else None
        except Exception:
            return None

    def _to_other(self, dst, src, nbytes, stream):
        """dst (a buffer on another card) <- src (the working card's), after the work queued on `stream`."""
        d = getattr(dst, TAG, None)
        if self.reverse and _is_park(d):
            d.park.store(d.park.ptr(dst), src.reshape(-1).view(torch.uint8)[:nbytes], stream)
        else:
            # Copies into an idle NVIDIA card run at its PCIe Gen1 speed too: a chipset 3090 took the first image's
            # 23 GB of model-switch copies at 0.26 GB/s (146 s for the first image against 62).
            if d is not None and not _is_park(d):
                self.poke(d)
            self.rt.copy(dst, src, nbytes, stream)

    def _other_vendor(self):
        """The card held through the park library, by vendor: AMD (or Intel), or NVIDIA when ComfyUI runs on ROCm."""
        return "NVIDIA" if self.reverse else "AMD"

    def _park_ptr(self, t):
        return getattr(t, TAG).park.ptr(t) if self.reverse else t.data_ptr()

    # Paths in which ComfyUI's thread reads the model file.
    FILE_PATHS = ("refill from file", "file -> RAM pin -> card", "first fill of a pin on another card (file)",
                  "file -> card (no pin)")

    def _park_wait(self, nbytes, c):
        """Whether ComfyUI's thread waits for this copy from the park card. Waiting holds the thread; not waiting
        queues the copy behind a wait on the card, which holds back other work sharing that stream's hardware
        channel. Measured, RTX 3090 + RX 6800 XT, MiniMax H3: waiting 4-6 % faster with 12-16 GB of RAM (the thread
        had time to spare), 15 % slower with 8 GB (the thread also read about 10 GB of the model file per image).
        So: every 5 s, the share of the time the thread would wait for these copies (bytes over the card's speed)
        plus the time it read the model file; below a half, wait."""
        if self.amd_wait_set is not None or not getattr(c.park, "can_fetch_async", False):
            return self.amd_wait_set if self.amd_wait_set is not None else True
        w = self.win
        w[1] += nbytes / ((c.gbps or 10.0) * 1e9)
        now = time.perf_counter()
        if now - w[0] >= 5.0:
            busy = (w[1] + w[2]) / (now - w[0])
            wait = busy < 0.5
            if wait != self.amd_wait:
                self.counts["park_wait_switches"] += 1
                self.amd_wait = wait
            self.win = [now, 0.0, 0.0]
        return self.amd_wait

    def _amd_copy(self, dst, src, nbytes, stream):
        c = getattr(src, TAG)
        park = c.park
        if park.push:
            wait = self._park_wait(nbytes, c)
            self.counts["park_fetches_waited" if wait else "park_fetches_queued"] += 1
            # the AMD card writes (or, under ROCm, the NVIDIA card), then a copy on `stream`
            # Under ROCm src is a placeholder: passed as its address (ComfyUI runs in inference mode, where a slice
            # forgets the placeholder it came from).
            part = park.ptr(src) if self.reverse else src[:nbytes]
            if hasattr(park, "can_fetch_async"):
                park.fetch([dst[:nbytes]], [part], stream, wait=wait)
            else:                                 # a park library from before 2026-12-18: it always waits
                park.fetch([dst[:nbytes]], [src[:nbytes]], stream)
        else:
            self.rt.copy(dst, src, nbytes, stream)                     # the working card reads the AMD card

    @staticmethod
    def pause():
        """ComfyUI records each step's allocations on the working card and replays them; an allocation made by this
        package inside that recording breaks it, so the package allocates with the recording paused."""
        try:
            import comfy.model_prefetch
            return comfy.model_prefetch.pause_malloc_graph()
        except Exception:
            import contextlib
            return contextlib.nullcontext()

    # ---- room on the other cards ----------------------------------------------------------------------------
    def _room(self, d):
        """Bytes this package may still put on card d, its reserve (GPU_OFFLOAD_RESERVE_MB) already left free."""
        if _is_park(d):
            try:
                # Room in pieces the park library already made (made ahead, or got back from single frees) is video
                # memory this package holds: no reserve on it. New pieces leave the reserve free, and never go
                # beyond the video memory that was free at setup (amdgpu would hand system RAM out instead).
                reserved = d.park.reserved()
                live = d.park.live() if getattr(d.park, "can_free", False) else reserved
                free = self._park_vram_free(d)       # amdgpu's counters, or Vulkan's budget (an Intel Arc card)
                if free is None:
                    return 0
                if d.cap is not None:
                    free = min(free, d.cap - reserved)
                return (reserved - live) + max(0, free - self.reserve)
            except Exception:
                return 0
        free, _ = torch.cuda.mem_get_info(d)
        return free + torch.cuda.memory_reserved(d) - torch.cuda.memory_allocated(d) - self.reserve

    def _busy_devices(self):
        busy = set()
        for lm in getattr(self.mm, "current_loaded_models", []):
            dev = getattr(lm, "device", None)
            if isinstance(dev, torch.device) and dev.type == "cuda":
                busy.add(dev.index)
        return busy

    def _pick(self, size, slowest_first=False, park_ok=None, ok=None):
        """The first card (fastest first) with room for size bytes; a park card only when park_ok(card) says so, any
        card only when ok(card) does (when given)."""
        busy = self._busy_devices()
        for d, _ in (reversed(self.devices) if slowest_first else self.devices):
            if _is_park(d) and (park_ok is None or not park_ok(d)):
                continue
            if ok is not None and not ok(d):
                continue
            if not _is_park(d) and d.index in busy:
                continue
            if self._room(d) >= size:
                return d
        return None

    def _pick_for_pin(self, size, slow_ok=True):
        """A pin is copied in at every step: the fastest card, making room there by dropping cached refills (used
        once per model switch) before going to a slower card; a card much slower than RAM only when slow_ok."""
        busy = self._busy_devices()
        for d, gbps in self.devices:
            if not _is_park(d) and d.index in busy:
                continue
            if not slow_ok and self._slow_card(d, gbps):
                continue
            short = size - self._room(d)
            if short <= 0:
                return d
            if (not _is_park(d) or self._park_fills(d)) and self._drop_fills(short, device=d) > 0 \
                    and self._room(d) >= size:
                return d
        return None

    def _drop_inactive(self, size, requester_state):
        """Free buffers of models the running prompt does not use (ComfyUI's prompt_refs), oldest first; never the
        requesting model's own."""
        freed, keep = 0, []
        for e in self.entries:
            module = e[0]()
            if module is None:
                self.kept[str(e[3])] -= e[2]
                continue
            st = getattr(module, "_pin_state", None) or {}
            if freed < size and not _is_park(e[3]) and st is not requester_state and st.get("prompt_refs", 0) == 0:
                self._drop(module, e)
                freed += e[2]
                continue
            keep.append(e)
        self.entries = keep
        if freed:
            self.mm.sync_all_offload_streams()
            log.info("ComfyUI-GPU-Offload: freed %.2f GB of models not in use", freed / 1e9)
        return freed

    def _drop_fills(self, size, device=None, below=None, which=None):
        """Cached refills give way to pins: a pin is used at every step, a refill only when a model comes back. The
        least used go first (then the oldest); with `below`, only those used fewer times than that. On a park card
        each one is given back with the park library's single free, once the copies using it are done. With
        `which`, only the copies for which which(weight, card) is true."""
        freed, amd_ptrs, drop = 0, [], set()         # amd_ptrs: (park card, address)
        alive = []
        for i, f in enumerate(self.fills):
            w = f[0]()
            if w is None:
                self.filled[str(f[2])] -= f[1]
                if f[3]:
                    amd_ptrs.append((f[2], f[3]))
                drop.add(i)
                continue
            if (device is None or f[2] == device) and (which is None or which(w, f[2])):
                alive.append((self._uses(w, bump=False), i))
        for u, i in sorted(alive):
            if freed >= size or (below is not None and u >= below):
                break
            f = self.fills[i]
            w = f[0]()
            if getattr(w, FILL_TAG, None) is not None:
                delattr(w, FILL_TAG)
            self.filled[str(f[2])] -= f[1]
            freed += f[1]
            self.counts["refills_dropped"] += 1
            if f[3]:
                amd_ptrs.append((f[2], f[3]))
            drop.add(i)
        self.fills = [f for i, f in enumerate(self.fills) if i not in drop]
        if freed or amd_ptrs:
            self.mm.sync_all_offload_streams()
        if amd_ptrs:
            torch.cuda.synchronize(self.work)
            for c, ptr in amd_ptrs:
                c.park.free(ptr)
        return freed

    def _uses(self, w, bump=True):
        """How many times weight w was refilled (copied back onto the card), counting this one when bump."""
        e = self.uses.get(id(w))
        if e is None or e[0]() is not w:
            if not bump:
                return 0
            if len(self.uses) > 4 * max(1000, len(self.fills)):      # forget weights that are gone
                self.uses = {k: v for k, v in self.uses.items() if v[0]() is not None}
            e = self.uses[id(w)] = [weakref.ref(w), 0]
        if bump:
            e[1] += 1
        return e[1]

    def _park_fills(self, c, key=None):
        """A park card holds copies for model switches only when the park library gives single buffers back (they
        must make way for pins), and not when it copies much slower than RAM (a Radeon behind a chipset) unless the
        model file is on a hard disk: there the disk or the page cache refills the card faster."""
        if not getattr(c.park, "can_free", False) or not self.refills_on:
            return False
        gbps = c.gbps
        if gbps is None:
            return False
        if self._slow_card(c, gbps):
            path = _weight_file(key) if key is not None else None
            return bool(path) and (_slow_disk(path) or "").endswith(HARD_DISK)
        return True

    def _gbps_of(self, d):
        """The copy speed measured at the start for card d into the working card (GB/s), or None."""
        if _is_park(d):
            return d.gbps
        return next((g for c, g in (self.devices or []) if c == d), None)

    FILE_READS = ("refill from file", "file -> card (no pin)")

    def _file_rate(self):
        """Bytes per second of ComfyUI's own reads of the model file into the working card so far (as timed on its
        thread: the page cache or the disk), or None before 0.5 s of them."""
        n = t = 0
        for k in self.FILE_READS:
            c = self.paths.get(k)
            if c:
                n, t = n + c[1], t + c[2]
        return n / t if t >= 0.5 else None

    def _time_copy(self, d, n, stream, copy):
        """Runs copy() (a copy of n bytes from card d into the working card, queued on `stream`) between two CUDA
        events, so its real speed while ComfyUI works is known (_speed_in_use). A copy of 16 MB or more, at most 256
        waiting to be read."""
        if len(self.timing) >= 256:
            self._collect_timing()
        if n < 2**24 or len(self.timing) >= 256:
            return copy()
        s = stream or torch.cuda.current_stream(self.work)
        e0, e1 = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        e0.record(s)
        copy()
        e1.record(s)
        self.timing.append((str(d), n, e0, e1))
        self.timed += 1
        if self.timed % 32 == 0:
            self._collect_timing()

    def _collect_timing(self):
        """Adds the timed copies that are done to in_use (at each model load, and every 32 timed copies)."""
        done = []
        for i, (k, n, e0, e1) in enumerate(self.timing):
            if e1.query():
                m = self.in_use.setdefault(k, [0, 0.0])
                m[0] += n
                m[1] += e0.elapsed_time(e1) / 1000
                done.append(i)
        if done:
            done = set(done)
            self.timing = [x for i, x in enumerate(self.timing) if i not in done]

    def _speed_in_use(self, d):
        """GB/s of the copies from card d into the working card timed so far (_time_copy), or None before 1 GB."""
        m = self.in_use.get(str(d))
        return m[0] / m[1] / 1e9 if m and m[0] >= 1e9 and m[1] > 0 else None

    def _refill_ok(self, d, key=None):
        """Whether card d keeps copies of weights that ComfyUI otherwise reads from the model file: the copies for
        model switches, and with a working card much smaller than the model the weights read at every step (they
        fit neither the card nor the RAM ComfyUI pins). A card not much slower than system RAM does. A slower one
        only while its copies, timed as ComfyUI works (or measured at the start, before 1 GB of them), are faster
        than ComfyUI's own reads of the file so far; always for a file on a hard disk, or with
        GPU_OFFLOAD_RAM_FIRST=0. An RTX 3090 behind a B550 chipset, through VRAMShare's CUDA layer, measured 3.3
        GB/s at the start but handed its copies over at 1.4-1.6 GB/s while ComfyUI read the file at about 3: with
        an RTX 3060 working, 0.4.1 was 1.8-3.2x slower than ComfyUI alone there."""
        gbps = self._gbps_of(d)
        if gbps is None or not self._slow_card(d, gbps) or self.ram_first is False:
            return True
        rate = self._file_rate()
        used = self._speed_in_use(d)
        if rate is None or (used if used is not None else gbps) * 1e9 > rate:
            return True
        path = _weight_file(key) if key is not None else None
        return bool(path) and (_slow_disk(path) or "").endswith(HARD_DISK)

    def on_model_load(self):
        """ComfyUI loads models (a sampler starts, a text encoder or a VAE runs): copies held by a card that should
        not keep them (_refill_ok) are freed now, when no step is running; ComfyUI reads those weights itself."""
        self.loads += 1
        self._collect_timing()
        if not self.fills:
            return
        with self.lock, self.pause():
            n = len(self.fills)
            self.fills_cards_seen = {f[2] for f in self.fills}
            gone = {str(c) for c in self.fills_cards_seen if not self._refill_ok(c)}
            if not gone:
                return
            self._drop_fills(float("inf"), which=lambda w, c: str(c) in gone and not self._refill_ok(c, w))
            if n > len(self.fills):
                self.counts["copies_freed_slower_than_file"] += n - len(self.fills)
                for c in {f for f in self.fills_cards_seen if str(f) in gone and str(f) not in self.slow_said}:
                    self.slow_said.add(str(c))
                    used = self._speed_in_use(c)
                    log.info("ComfyUI-GPU-Offload: %s copies into the working card at %.1f GB/s (%s), slower than "
                             "ComfyUI reads the model file (%.1f GB/s): ComfyUI reads those weights itself",
                             c, used if used is not None else (self._gbps_of(c) or 0),
                             "timed while ComfyUI works" if used is not None else "measured at the start",
                             (self._file_rate() or 0) / 1e9)

    def _drop(self, module, e):
        mp = module.__dict__.get("_pins", {}).get(e[1])
        if mp is not None and mp.get("gpu_offload"):
            mp.pop("pin", None)
            mp.pop("gpu_offload", None)
            mp["registered"] = False
        self.kept[str(e[3])] -= e[2]
        self.counts["dropped"] += 1

    # ---- replaces comfy.pinned_memory.pin_memory ------------------------------------------------------------
    def _ram_first_for(self, module):
        """RAM first, or the other cards first, for this module's pin. Set by GPU_OFFLOAD_RAM_FIRST=1/0; by default
        RAM first when the AMD card is the only other card (its copy holds ComfyUI's thread until it is done, which
        costs 5-10 % per step against RAM: measured with an RX 6800 XT and an RTX 3090), except for a model file on
        a SATA disk or a hard disk, which reads slower than the AMD card copies. NVIDIA cards copy without holding
        ComfyUI up, and come first as before."""
        if self.ram_first is not None:
            return self.ram_first
        with self.lock, self.pause():
            if self.devices is None:
                self.deciding = module
                self.devices = self._decide_devices()
        # The cards that would take pins: a card much slower than RAM takes none (it may hold refills), so a Radeon
        # with a chipset NVIDIA card beside it is still "the AMD card alone" here.
        fast = [d for d, g in (self.devices or []) if not self._slow_card(d, g)] or [d for d, _ in (self.devices or [])]
        if not fast or any(not _is_park(d) for d in fast):
            return False
        path, disk = self._disk_for(module)
        first = disk is None
        key = path or ""
        if key not in self.ram_first_said:
            self.ram_first_said.add(key)
            if first:
                log.info("ComfyUI-GPU-Offload: system RAM first, the %s card for what does not fit there (%s; "
                         "GPU_OFFLOAD_RAM_FIRST=0: the %s card first)", self._other_vendor(),
                         "%s is not on a SATA disk or a hard disk" % os.path.basename(path) if path
                         else "the model file was not found", self._other_vendor())
            else:
                log.info("ComfyUI-GPU-Offload: the %s card first: %s is on a slow disk (%s), which reads slower "
                         "than the %s card copies (GPU_OFFLOAD_RAM_FIRST=1: system RAM first)", self._other_vendor(),
                         os.path.basename(path), disk, self._other_vendor())
        return first

    @staticmethod
    def _disk_for(module):
        """(the model file a module's weight is mapped from, the slow disk it is on or None)."""
        path = _weight_file(module)
        return path, (_slow_disk(path) if path else None)

    def _slow_card(self, d, gbps):
        """A card that copies into the working card well below system RAM's speed (a card behind the chipset next
        to a working card on the CPU's x16 lanes): ComfyUI's own reads of the model file (page cache, NVMe) are
        (even a disk held to 500 MB/s) faster than it for the weights RAM cannot hold: 17-34 % slower per image with an RX 6800 XT behind a B550
        chipset (3.2 GB/s) and an RTX 3090 on x16 (RAM 24.9 GB/s). That card's copy holds ComfyUI's thread. On ROCm an
        NVIDIA card's copies into the working card run beside ComfyUI, and with a model bigger than RAM what it holds
        would otherwise be read from the disk, so there it is slow only below a fifth of system RAM's speed: MiniMax
        H3 int8 at 16 GB of RAM on an RX 6800 XT (RAM 13.5 GB/s), an RTX 3090 behind the chipset (6.6 GB/s) took 61-62
        s per image holding against 104-106 left out, at 3.3 GB/s 67-68 s, at 1.7 GB/s 93-166 s."""
        if not self.ram_gbps:
            return False
        if self.reverse and _is_park(d):
            return gbps < 0.2 * self.ram_gbps
        return gbps < 0.8 * self.ram_gbps

    def pin_memory(self, module, subset="weights", size=None):
        if subset not in self.subsets:
            return self.orig_pin_memory(module, subset=subset, size=size)
        pin_state = getattr(module, "_pin_state", None)
        if pin_state is None or pin_state.get("writable") or "WritableWeight" in type(module).__name__:
            self.counts["skipped_writable"] += 1
            return self.orig_pin_memory(module, subset=subset, size=size)
        if self.pm.get_pin(module, subset) is not None:
            return None
        ram_first = self._ram_first_for(module)
        if ram_first:
            # System RAM first, as ComfyUI does it; the other cards only for what ComfyUI cannot pin there.
            r = self.orig_pin_memory(module, subset=subset, size=size)
            if self.pm.get_pin(module, subset) is not None:
                self.counts["ram_first_pinned"] += 1
                return r
        if size is None:
            size = self.mem.vram_aligned_size([module.weight, module.bias])
        if size == 0:
            return None
        with self.lock, self.pause():
            if self.devices is None:
                self.deciding = module
                self.devices = self._decide_devices()
            if not self.devices:
                return self.orig_pin_memory(module, subset=subset, size=size)
            # A card slower than RAM only for a model file on a hard disk, or when GPU_OFFLOAD_RAM_FIRST=0 asks for the
            # other cards first. A SATA SSD is not slow enough: with the disk held to 500 MB/s the Radeon behind the
            # chipset was still 14 % slower than ComfyUI alone (each step from it costs more than the reads it saves).
            slow_ok = self.ram_first is False or (any(self._slow_card(c, g) for c, g in self.devices)
                                                  and (self._disk_for(module)[1] or "").endswith(HARD_DISK))
            d = self._pick_for_pin(size, slow_ok)
            if d is None and self._drop_inactive(size, pin_state) > 0:
                d = self._pick_for_pin(size, slow_ok)
            if d is None and not slow_ok and all(self._slow_card(c, g) for c, g in self.devices):
                self.counts["slow_card_skipped"] += 1
                if self.counts["slow_card_skipped"] == 1:
                    # (Said "ComfyUI keeps what does not fit, as without this package" until 0.4.1, also when an
                    # NVIDIA card held the copies for model switches: a chipset 3090 beside the working one took
                    # 16 GB of RAM from 17.2 s per image to 14.5, nothing read from disk, under that line.)
                    log.info("ComfyUI-GPU-Offload: the other cards copy slower than system RAM and the model file "
                             "is not on a hard disk: what ComfyUI copies in at every step stays in system RAM%s "
                             "(GPU_OFFLOAD_RAM_FIRST=0: the other cards first)",
                             "; the copies for model switches still go to the other NVIDIA cards"
                             if any(not _is_park(c) for c, _ in self.devices) else ", as without this package")
                # ComfyUI already had its try above when RAM came first; not a second one.
                return r if ram_first else self.orig_pin_memory(module, subset=subset, size=size)
            if d is None:
                self.counts["to_ram"] += 1
                if self.counts["to_ram"] == 1:
                    log.info("ComfyUI-GPU-Offload: the other cards are full; the rest goes to system RAM as usual")
                return self.orig_pin_memory(module, subset=subset, size=size)
            pin = None
            for _ in range(4):
                try:
                    if _is_park(d):
                        pin = d.park.empty_like(torch.empty(size, dtype=torch.uint8, device="meta"))
                    else:
                        pin = torch.empty(size, dtype=torch.uint8, device=d)
                    break
                except torch.OutOfMemoryError:
                    # The room was counted but is not in one piece (single frees leave holes), or another program
                    # took it: more cached refills make way, then again.
                    self.counts["pin_alloc_retries"] += 1
                    if (_is_park(d) and not self._park_fills(d)) or self._drop_fills(size, device=d) == 0:
                        break
            if pin is None:
                self.counts["to_ram"] += 1
                return self.orig_pin_memory(module, subset=subset, size=size)
            setattr(pin, TAG, d)
            mp = module.__dict__.setdefault("_pins", {}).setdefault(subset, {})
            mp["pin"] = pin
            mp["registered"] = True      # comfy.pinned_memory.get_pin hands it out as it is
            mp["gpu_offload"] = True
            self.entries.append([weakref.ref(module), subset, size, d])
            self.kept[str(d)] = self.kept.get(str(d), 0) + size
            self.counts["kept"] += 1
            return True

    def poke(self, d):
        """The other card only serves the working card's copy engine (reads, and writes into it), which does not
        count as work: about 18 s after its last own work its CUDA context lets it drop to a low power state with a
        PCIe Gen1 link, and the copies run at an eighth of their speed. A one-element kernel on it at most once a second while copies
        flow keeps it awake; nothing runs while ComfyUI is idle."""
        p = self.pokes.get(d.index) if not _is_park(d) else None
        if p is None:
            return
        now = time.monotonic()
        if now - p[1] < 1.0:
            return
        p[1] = now
        with torch.cuda.device(d):
            p[0].add_(1)
        self.counts["pokes"] += 1

    # ---- replaces comfy.model_management.cast_to_gathered ---------------------------------------------------
    @staticmethod
    def _nbytes(t):
        return t.numel() * t.element_size()

    def _count(self, path, nbytes, t0=None):
        c = self.paths.setdefault(path, [0, 0, 0.0])
        c[0] += 1
        c[1] += int(nbytes)
        if t0 is not None:
            dt = time.perf_counter() - t0
            c[2] += dt                            # time ComfyUI's thread spent here (queueing, or waiting)
            if path in self.FILE_PATHS:
                self.win[2] += dt

    def _tensors_bytes(self, tensors):
        try:
            return self.mem.vram_aligned_size([t for t in tensors if t is None or torch.is_tensor(t)])
        except Exception:
            return 0

    def cast_to_gathered(self, tensors, r, non_blocking=False, stream=None, r2=None):
        t0 = time.perf_counter()
        # Every step: a buffer on another card into the working card, pulled on ComfyUI's offload stream.
        if r is not None and r2 is None and len(tensors) == 1 and getattr(tensors[0], TAG, None) is not None:
            src = tensors[0]
            n = self._nbytes(src)
            if self._nbytes(r) < n:
                raise ValueError("ComfyUI-GPU-Offload: destination %d bytes, weight %d" % (self._nbytes(r), n))
            d = getattr(src, TAG)
            if _is_park(d):
                self._amd_copy(r, src, n, stream)
                self._count("pin on the %s card" % self._other_vendor(), n, t0)
                return
            self.poke(d)
            self.rt.copy(r, src, n, stream)
            self._count("pin on another card", n, t0)
            return
        # First use: ComfyUI fills the working card's buffer r2 its own way (as for a weight without a pin), then
        # the working card copies r2 into the buffer r on the other card, both on the same stream, in order.
        # (Filling r first does not work: comfy-aimdo's file reader puts its upload on the null stream of the
        # thread's current card, which no wait on the other card covers.)
        if r is not None and getattr(r, TAG, None) is not None:
            c = getattr(r, TAG, None)
            if r2 is None and self.reverse and _is_park(c):
                tmp = torch.empty(self._nbytes(r), dtype=torch.uint8, device=self.work)
                with self.pause():
                    self.orig_cast_to_gathered(tensors, tmp, non_blocking=False, stream=None, r2=None)
                    torch.cuda.synchronize(self.work)
                c.park.store(c.park.ptr(r), tmp)
                return
            if r2 is None:
                with self.pause():
                    self.orig_cast_to_gathered(tensors, r, non_blocking=False, stream=None, r2=None)
                    for i in range(torch.cuda.device_count()):
                        torch.cuda.synchronize(i)
                return
            self.orig_cast_to_gathered(tensors, r2, non_blocking=non_blocking, stream=stream, r2=None)
            n = min(self._nbytes(r), self._nbytes(r2))
            self._to_other(r, r2, n, stream)
            self._count("first fill of a pin on another card (file)", n, t0)
            return
        # A weight that fits the card, (re)filled from its model file: in ComfyUI's fast-disk mode these are never
        # pinned, so each time a model comes back onto the card (another model had it, e.g. a text encoder) they
        # are read from disk again. Keep a copy on another card and refill from there.
        if r is None and r2 is not None and self.refills_on and self.devices and tensors and tensors[0] is not None:
            if self._refill(tensors, r2, non_blocking, stream, t0):
                return
        if r is None:
            path = "file -> card (no pin)"
        elif r.device.type == "cpu":
            path = "RAM pin -> card" if r2 is None else "file -> RAM pin -> card"
        else:
            path = "other (%s, r2 %s)" % (r.device.type, None if r2 is None else r2.device.type)
        try:
            return self.orig_cast_to_gathered(tensors, r, non_blocking=non_blocking, stream=stream, r2=r2)
        finally:
            self._count(path, self._tensors_bytes(tensors), t0)

    @staticmethod
    def _model_file_backed(tensors):
        """True when every tensor maps a read-only model file (not one of ComfyUI's writable buffers)."""
        for t in tensors:
            if t is None:
                continue
            if not torch.is_tensor(t):
                return False
            # A quantized weight: only its codes come from the file; its scales are made at load and copied from
            # memory into the same buffer, which is what gets cached.
            x = t._qdata if "QuantizedTensor" in type(t).__name__ else t
            if not torch.is_tensor(x) or getattr(x.untyped_storage(), "_comfy_tensor_mmap_refs", None) is None:
                return False
        return True

    def _refill(self, tensors, r2, non_blocking, stream, t0=None):
        key = tensors[0]
        fill = getattr(key, FILL_TAG, None)
        uses = self._uses(key)
        # Copied in a second time while the same model stays loaded: ComfyUI reads this weight at every step (it fits
        # neither the card nor the pinned RAM; a 12 GB card with a 34 GB model). Counted; kept, like any copy, only on a
        # card that hands it over faster than ComfyUI reads the model file (_refill_ok).
        if getattr(key, LOAD_TAG, None) == self.loads and not getattr(key, STREAM_TAG, False):
            setattr(key, STREAM_TAG, True)
            self.counts["per_step_weights"] += 1
        setattr(key, LOAD_TAG, self.loads)
        d = getattr(fill, TAG) if fill is not None else None
        if (d is not None and not self._refill_ok(d, key)) or \
                (d is None and not any(self._refill_ok(c, key) for c, _ in (self.devices or []))):
            self.counts["left_to_comfyui"] += 1
            return False                          # ComfyUI reads it from the file, as without this package
        if fill is not None:
            n = fill.numel()
            if self._nbytes(r2) < n:
                return False
            d = getattr(fill, TAG)
            if _is_park(d):
                self._amd_copy(r2, fill, n, stream)
                self._count("cached refill on the %s card" % self._other_vendor(), n, t0)
            else:
                self.poke(d)
                self._time_copy(d, n, stream, lambda: self.rt.copy(r2, fill, n, stream))
                self._count("cached refill", n, t0)
            self.counts["refill_hits"] += 1
            t1 = time.perf_counter()
            self._promote(key, fill, d, r2, n, stream, uses)
            self._count("cached refill: checks for a faster card", 0, t1)
            return True
        if not self._model_file_backed(tensors):
            return False
        n = min(self._nbytes(r2), self.mem.vram_aligned_size(list(tensors)))
        self.orig_cast_to_gathered(tensors, None, non_blocking=non_blocking, stream=stream, r2=r2)
        self._count("refill from file", n, t0)
        t1 = time.perf_counter()
        try:
            return self._keep_refill(key, r2, n, stream, uses)
        finally:
            self._count("refill kept on another card", 0, t1)

    def _promote(self, key, fill, d, r2, n, stream, uses):
        """A copy for model switches used again from a card slower than another one with room, or than one holding
        copies used less often, moves there (from r2, the working card's copy of it just queued). The first image
        puts copies wherever there is room at that moment: with a Radeon and a chipset 3090 beside the working 3090
        the image model's copies, used at every image, stayed on the chipset card at 6.5 GB/s while the Radeon
        (13.4 GB/s) held room or copies used once (12 GB of RAM: 12.1 s against 11.8 with the Radeon alone)."""
        if uses < 2 or not self.devices:
            return
        order = [c[0] for c in self.devices]              # fastest first
        if d not in order or order.index(d) == 0:
            return
        with self.lock, self.pause():
            busy = self._busy_devices()
            target = None
            for t in order[:order.index(d)]:
                if (_is_park(t) and not self._park_fills(t, key)) or (not _is_park(t) and t.index in busy):
                    continue
                if self._room(t) < n:
                    # copies used at least two times fewer give way (equal counts stay: no back and forth)
                    least = min((self._uses(f[0](), bump=False) for f in self.fills
                                 if f[2] == t and f[0]() is not None), default=None)
                    if least is None or least >= uses - 1:
                        continue
                    self._drop_fills(n - self._room(t), device=t, below=uses - 1)
                if self._room(t) >= n:
                    target = t
                    break
            if target is None:
                return
            try:
                if _is_park(target):
                    new = target.park.empty_like(torch.empty(n, dtype=torch.uint8, device="meta"))
                else:
                    new = torch.empty(n, dtype=torch.uint8, device=target)
            except torch.OutOfMemoryError:
                return
            setattr(new, TAG, target)
            self._to_other(new, r2, n, stream)            # after the copy into r2, on the same stream
            entry = next((f for f in self.fills if f[0]() is key and f[2] == d), None)
            if entry is None:                             # dropped meanwhile: keep it where it is
                return
            setattr(key, FILL_TAG, new)
            old_ptr = entry[3]
            self.filled[str(d)] -= entry[1]
            entry[2], entry[3] = target, (self._park_ptr(new) if _is_park(target) else 0)
            self.filled[str(target)] = self.filled.get(str(target), 0) + entry[1]
            self.counts["refills_moved_faster"] += 1
            (stream or torch.cuda.current_stream(self.work)).synchronize()   # the old copy is read until here
            del fill
            if old_ptr:
                d.park.free(old_ptr)

    def _keep_refill(self, key, r2, n, stream, uses):
        with self.lock, self.pause():
            def park_ok(c):                       # a park card only if it frees singly (and is not slow)
                return self._park_fills(c, key)
            def ok(c):                            # not on a card slower than the model file
                return self._refill_ok(c, key)
            # The fastest card with room: a refill is on the way to the first step after each model switch. Pins
            # still come first: they push refills out of a card they need (_pick_for_pin). (Slowest first before:
            # with a Radeon and a chipset 3090 beside the working 3090, 12 GB of RAM, 12.9 s against 11.7 with the
            # Radeon alone, the refills copied at 6.5 GB/s instead of 13.4.)
            d = self._pick(n, park_ok=park_ok, ok=ok)
            if d is None and uses > 1:
                # No room: a weight refilled more often than some kept ones takes the room of the least used of
                # them, all of that use count at once (one wait for the copies): with the same prompt again, the
                # text encoder's copies (made once) give way to those of the image model (refilled at every image);
                # with a new prompt at every image every copy has the same count, and what is kept stays.
                for c in (self.devices or []):
                    dev = c[0]
                    if (_is_park(dev) and not park_ok(dev)) or (ok is not None and not ok(dev)) or \
                            (not _is_park(dev) and dev.index in self._busy_devices()):
                        continue
                    least = min((self._uses(f[0](), bump=False) for f in self.fills
                                 if f[2] == dev and f[0]() is not None), default=None)
                    if least is not None and least < uses and \
                            self._drop_fills(float("inf"), device=dev, below=least + 1) > 0:
                        self.counts["refills_evicted_for_hotter"] += 1
                        break
                d = self._pick(n, park_ok=park_ok, ok=ok)
            if d is None:
                return True                       # no room: this refill stays a disk read, as without this package
            try:
                if _is_park(d):
                    fill = d.park.empty_like(torch.empty(n, dtype=torch.uint8, device="meta"))
                else:
                    fill = torch.empty(n, dtype=torch.uint8, device=d)
            except torch.OutOfMemoryError:
                return True
            setattr(fill, TAG, d)
            self._to_other(fill, r2, n, stream)   # after ComfyUI's own fill of r2, on the same stream
            setattr(key, FILL_TAG, fill)
            self.fills.append([weakref.ref(key), n, d, self._park_ptr(fill) if _is_park(d) else 0])
            self.filled[str(d)] = self.filled.get(str(d), 0) + n
            self.counts["refills_cached"] += 1
        return True

    # ---- ComfyUI's legacy loader (--disable-dynamic-vram, or AMD cards with ROCm before 7.14) ---------------
    def legacy_pin_weight(self, patcher, key):
        """The legacy loader keeps a weight that does not fit as a CPU parameter, pinned in place, and copies it to
        the card at every forward pass. Moved to another card, that copy goes card to card; PyTorch runs it on the
        other card's stream, which also keeps that card awake. Returns True when moved."""
        import comfy.model_patcher
        import comfy.utils
        weight, _, _ = comfy.model_patcher.get_key_weight(patcher.model, key)
        if weight is None or weight.device.type != "cpu" or "QuantizedTensor" in type(weight).__name__:
            return False
        size = weight.numel() * weight.element_size()
        with self.lock:
            if self.devices is None:
                self.devices = self._decide_devices()
            if not self.devices:
                return False
            d = self._pick(size)
            if d is None:
                self.counts["to_ram"] += 1
                return False
            try:
                moved = torch.nn.Parameter(weight.data.to(d), requires_grad=False)
            except torch.OutOfMemoryError:
                self.counts["to_ram"] += 1
                return False
            comfy.utils.set_attr_param(patcher.model, key, moved)
            self.kept[str(d)] = self.kept.get(str(d), 0) + size
            self.counts["kept"] += 1
            return True

    def stats(self):
        with self.lock:
            return {
                "version": __version__,
                "cards": [{"device": str(d), "name": self._name(d), "gbps": round(g, 2)}
                          for d, g in (self.devices or [])],
                "system_ram_gbps": round(self.ram_gbps, 2) if self.ram_gbps else None,
                "pins_gb": {k: round(v / 1e9, 3) for k, v in self.kept.items()},
                "refills_gb": {k: round(v / 1e9, 3) for k, v in self.filled.items()},
                "amd_live_gb": round(sum(c.park.live() for c in self.parks) / 1e9, 3) if self.parks else None,
                "park_live_gb": {str(c): round(c.park.live() / 1e9, 3) for c in self.parks},
                "copies": {k: {"calls": v[0], "gb": round(v[1] / 1e9, 3), "s": round(v[2], 2)}
                           for k, v in self.paths.items()},
                "subsets": sorted(self.subsets),
                "copy_gbps_timed": {k: round(v[0] / v[1] / 1e9, 2) for k, v in self.in_use.items() if v[1] > 0},
                "copy_gb_timed": {k: round(v[0] / 1e9, 1) for k, v in self.in_use.items()},
                "file_read_gbps": round(self._file_rate() / 1e9, 2) if self._file_rate() else None,
                **self.counts,
            }

    def free_all(self):
        with self.lock:
            self.mm.sync_all_offload_streams()
            for e in self.entries:
                module = e[0]()
                if module is not None:
                    self._drop(module, e)
            self.entries = []
            self._drop_fills(float("inf"))
            for c in self.parks:
                c.park.reset()             # every buffer on the park card at once (an old library has no single free)
            torch.cuda.empty_cache()


INSTANCE = None

# The ComfyUI functions this package replaces, with the parameters it was written for (ComfyUI v0.49.0). If a
# ComfyUI version changes them, the package steps aside instead of breaking ComfyUI.
EXPECTED = {
    ("comfy.pinned_memory", "pin_memory"): ["module", "subset", "size"],
    ("comfy.model_management", "cast_to_gathered"): ["tensors", "r", "non_blocking", "stream", "r2"],
}


def _signatures_match():
    import importlib
    for (mod, name), params in EXPECTED.items():
        fn = getattr(importlib.import_module(mod), name, None)
        if fn is None or list(inspect.signature(fn).parameters) != params:
            return "%s.%s is not what this version expects" % (mod, name)
    return ""


def _rocm_fixes():
    """ComfyUI on a Radeon (ROCm) with a model bigger than the card failed in two ways that are not this package's, and
    that block what it is for (MiniMax H3, int8, on an RX 6800 XT with ROCm 7.14, measured 2026-12-18):
    - ROCm keeps an open file (a dma-buf) per memory allocation, and with dynamic VRAM ComfyUI held 1,240 of them: past
      the usual limit of 1,024 every further allocation failed as "out of memory" while 5.4 GB of the card were free.
      The process's own limit is raised to the system's maximum (`ulimit -Hn`).
    - ComfyUI computes with int8 weights through torch._int_mm wherever supports_int8_compute() says yes, and it says
      yes for every AMD card; on ROCm that matmul needs hipBLASLt, and ROCm 7.14's has no kernels for RDNA2 (RX 6000):
      "HIPBLAS_STATUS_INVALID_VALUE". The card is asked once; where it fails, ComfyUI dequantizes int8 weights instead,
      as it already does for int8 text encoders.
    GPU_OFFLOAD_ROCM_FIXES=0 leaves both as they are."""
    if getattr(torch.version, "hip", None) is None or os.environ.get("GPU_OFFLOAD_ROCM_FIXES", "1") == "0":
        return
    try:
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        if hard == resource.RLIM_INFINITY:
            hard = 1 << 20
        if soft != resource.RLIM_INFINITY and soft < hard:
            resource.setrlimit(resource.RLIMIT_NOFILE, (hard, hard))
            log.info("ComfyUI-GPU-Offload: open-file limit raised from %d to %d (ROCm keeps one per memory allocation; "
                     "a big model passes 1,024; GPU_OFFLOAD_ROCM_FIXES=0 leaves it)", soft, hard)
    except Exception as e:
        log.info("ComfyUI-GPU-Offload: open-file limit left as it is (%s)", e)
    import comfy.model_management as mm
    orig = getattr(mm, "supports_int8_compute", None)
    if orig is None or getattr(orig, "_gpu_offload", False):
        return
    works = {}

    def supports_int8_compute(device=None):
        if not orig(device):
            return False
        d = torch.device(device) if device is not None else mm.get_torch_device()
        if d.type != "cuda":
            return True
        k = d.index if d.index is not None else torch.cuda.current_device()
        if k not in works:
            try:
                a = torch.ones((32, 32), dtype=torch.int8, device=torch.device("cuda", k))
                torch._int_mm(a, a)
                torch.cuda.synchronize(k)
                works[k] = True
            except Exception as e:
                works[k] = False
                log.info("ComfyUI-GPU-Offload: int8 matmuls fail on %s (%s): ComfyUI dequantizes int8 weights there "
                         "instead (GPU_OFFLOAD_ROCM_FIXES=0 leaves it)", torch.cuda.get_device_name(k),
                         (str(e).splitlines() or [""])[0][:60])
        return works[k]
    supports_int8_compute._gpu_offload = True
    mm.supports_int8_compute = supports_int8_compute


def _install():
    global INSTANCE
    if os.environ.get("GPU_OFFLOAD", "1") == "0":
        log.info("ComfyUI-GPU-Offload: off (GPU_OFFLOAD=0)")
        return
    try:
        import comfy.memory_management
        import comfy.model_management
        import comfy.model_patcher
        import comfy.pinned_memory
        why = _signatures_match()
        if why:
            log.warning("ComfyUI-GPU-Offload %s: %s; doing nothing (please open an issue with your ComfyUI version)",
                        __version__, why)
            return
        amd = bool(os.environ.get("GPU_OFFLOAD_AMD", "").strip())
        if not torch.cuda.is_available() or torch.cuda.device_count() < (1 if amd else 2):
            log.info("ComfyUI-GPU-Offload: fewer than two cards; doing nothing")
            return
        if amd and not comfy.memory_management.aimdo_enabled and torch.cuda.device_count() < 2:
            # The legacy loader copies each weight with PyTorch's .to(), so only another torch device can hold it; a
            # card held through VRAMShare's park library is none (under ROCm the NVIDIA cards are placeholders). Until
            # 0.4.1 the package said "on" here and did nothing.
            log.info("ComfyUI-GPU-Offload %s: ComfyUI's legacy loader is on (--disable-dynamic-vram, or ROCm before "
                     "7.14), and the card held through VRAMShare cannot hold its weights; doing nothing (ComfyUI's "
                     "dynamic VRAM is needed for it)", __version__)
            return
        INSTANCE = GPUOffload()
    except Exception as e:
        log.warning("ComfyUI-GPU-Offload: not started (%s); ComfyUI runs as usual", e)
        INSTANCE = None
        return
    _rocm_fixes()
    if comfy.memory_management.aimdo_enabled:
        comfy.pinned_memory.pin_memory = INSTANCE.pin_memory
        comfy.model_management.cast_to_gathered = INSTANCE.cast_to_gathered
        orig_load = comfy.model_management.load_models_gpu

        def load_models_gpu(*args, **kwargs):             # tells per-step weights from copies for model switches
            try:
                INSTANCE.on_model_load()
            except Exception as e:
                log.warning("ComfyUI-GPU-Offload: %s", e)
            return orig_load(*args, **kwargs)
        comfy.model_management.load_models_gpu = load_models_gpu
        log.info("ComfyUI-GPU-Offload %s: on; what does not fit the card goes to the other cards, %d MB kept free on "
                 "each", __version__, INSTANCE.reserve // 2**20)
    else:
        orig = comfy.model_patcher.ModelPatcher.pin_weight_to_device

        def pin_weight_to_device(self, key):
            if INSTANCE.legacy_pin_weight(self, key):
                return
            return orig(self, key)
        comfy.model_patcher.ModelPatcher.pin_weight_to_device = pin_weight_to_device
        log.info("ComfyUI-GPU-Offload %s: on (ComfyUI's legacy loader); what does not fit the card goes to the other "
                 "cards, %d MB kept free on each", __version__, INSTANCE.reserve // 2**20)
    try:
        from aiohttp import web
        from server import PromptServer

        @PromptServer.instance.routes.get("/gpu-offload/stats")
        async def gpu_offload_stats(request):
            return web.json_response(INSTANCE.stats())

        @PromptServer.instance.routes.post("/gpu-offload/free")
        async def gpu_offload_free(request):
            INSTANCE.free_all()
            return web.json_response(INSTANCE.stats())
    except Exception as e:      # imported outside ComfyUI's server
        log.debug("ComfyUI-GPU-Offload: no server routes (%s)", e)


_install()
