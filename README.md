# ComfyUI-GPU-Offload

When a model is bigger than your NVIDIA card, ComfyUI keeps the rest in system RAM, and when RAM is too small for it,
reads that part from the disk again at every step. This package keeps it in another card's memory instead, **an AMD
Radeon's or an Intel Arc's too**, which ComfyUI cannot use at all next to an NVIDIA card. It works the other way round
too: ComfyUI on a Radeon, an NVIDIA card holding the rest. ComfyUI still runs on one card, and nothing in your
workflows changes.

- **What you get:** fewer disk reads, and faster images, when your RAM is too small for the model. How much depends on
  which card sits in which slot, and on your disk. On my RTX 3090 + Radeon RX 6800 XT with the 3090 in a slow PCIe 3.0
  x4 slot: 7-12 % with a fast NVMe, 1.2-1.4x with a disk as slow as a SATA SSD. With both cards in slots wired to the
  CPU (another board): 4.0x with 12 GB of RAM, 3.2x with 8 GB, 1.5x with 16 GB, 1.2x with a new prompt for each image.
  ComfyUI on the Radeon with the 3090 holding: level with a model that nearly fits (the Radeon computes slowly, so the
  copies cost it little), 1.9x with one that fits neither the Radeon nor RAM (MiniMax H3). With the 3090 in the fast
  slot and the Radeon behind the chipset (the usual layout), the Radeon is too slow to help, and the package leaves
  ComfyUI as it is. On three RTX 3090s in faster slots: 1.4-2.3x. With enough RAM it is no faster than RAM.
- **Who it is for:** ComfyUI on Linux, models that do not fit your card, not enough RAM to hold the rest, and a second
  card with free memory: an AMD Radeon or an Intel Arc card beside your NVIDIA card (through
  [VRAMShare](https://github.com/Cinderella-Man/vramshare)), or more NVIDIA cards.
- **What you need first:** ComfyUI v0.49.0 (the version I tested), two or more cards, and `git`.

This is experimental. I tested it on two machines of mine and on a reader's ([results](docs/results.md)). On NVIDIA
cards every image it produced was pixel for pixel the same as ComfyUI's own. On a Radeon under ROCm, ComfyUI's own
images differ slightly from run to run, and the package's differ from them by no more than that.

## What it does for you

**An RTX 3090 with a Radeon RX 6800 XT** in one PC (the 3090 behind the chipset in a PCIe 3.0 x4 slot, 250 W limit).
MiniMax H3 int8 (a 34 GB model and a 27 GB text encoder), 10 steps at 1024x1024, seconds per image once running.
ComfyUI cannot use the Radeon, so ComfyUI alone is the best it can do on this PC. The package keeps what does not fit
in RAM first and puts the rest on the Radeon; when the model file is on a SATA disk or a hard disk it puts the Radeon
first ([why](#an-amd-radeon-beside-an-nvidia-card)):

| Your machine | ComfyUI alone | RAM first, then the Radeon (the default) | The Radeon first (the default on a slow disk) |
|---|---|---|---|
| 24 GB of RAM | 37.6 s | 38.2 s (level) | 39.1 s (4 % slower) |
| 24 GB of RAM, a new prompt for each image | 58.7 s | 58.2 s (level) | 58.2 s (level) |
| 16 GB of RAM | 42.2 s, 10 GB read from disk per image | **39.1 s** (7 % faster) | **39.1 s**, nothing read (7 % faster) |
| 12 GB of RAM | 43.7 s, 61 GB read from disk per image | **38.6 s** (12 % faster) | 39.8 s (9 % faster) |
| 8 GB of RAM | 43.6 s, 79 GB read from disk per image | not measured | **39.7 s**, 10 GB read (9 % faster) |
| 16 GB of RAM, a new prompt for each image | 62.9 s | 59.3 s (6 % faster) | **58.0 s** (8 % faster) |
| 16 GB of RAM, 30 steps | 111.3 s | not measured | **101.6 s** (9 % faster) |
| **16 GB of RAM, a slow disk** (500 MB/s, like a SATA SSD) | 55.9 s | 52.2 s (7 % faster) | **39.3 s** (1.4x faster) |
| 16 GB of RAM, a slow disk, a new prompt for each image | 160.0 s | not measured | **133.6 s** (1.2x faster) |
| Qwen Image on a 12 GB card (12 GiB taken by another program), 16 GB of RAM | 57.7 s | 58.1 s (level) | 62.4 s (8 % slower) |
| A model that fits the 3090 (Qwen Image, 14 GB) | 29.05 s | the same | 29.05 s |

With a fast disk the gains are small here, because everything that goes into the 3090 in this slot, from RAM, disk or
the Radeon, is limited to about 3 GB/s. A slower disk (a SATA SSD, a hard disk) makes every read ComfyUI repeats cost
more, and the Radeon first saves those. The slow disk above was my NVMe held to 500 MB/s, with the Radeon first set by
hand; on a real SATA disk or hard disk the package picks it by itself (not yet run on one).

**The same two cards, both in slots wired to the CPU** (another board: Ryzen 9 5900X, X570, x8/x8 PCIe 4.0; the
models on a PCIe 3.0 NVMe under disk encryption). The Radeon reaches the 3090 at 13.3 GB/s, as fast as RAM (13.4):

| Your machine | ComfyUI alone | With the Radeon (0.4.0) | 0.3.1 as published |
|---|---|---|---|
| 24 GB of RAM | 11.6 s | 11.6 s (level) | 11.7 s |
| 16 GB of RAM | 17.3 s, 10 GB read from disk per image | **11.6 s** (1.5x faster), nothing read | 11.8 s |
| **12 GB of RAM** | 39-112 s (median 47.7), 61 GB read from disk per image | **11.9 s** (4.0x faster on the median), nothing read | 12.1 s |
| 8 GB of RAM | 58.7 s, 96 GB read from disk per image | **18.5 s** (3.2x faster), 10 GB read | 14.1 s: wrong (below) |
| 16 GB of RAM, a new prompt for each image | 52.2 s, 63 GB read from disk per image | **43.4 s** (1.2x faster), 48 GB read | 24.4 s: wrong |
| 32 GB of RAM, a new prompt for each image | 41.8 s, 50 GB read from disk per image | **33.4 s** (1.25x faster), 33 GB read | 17.1 s: wrong |
| 16 GB of RAM, a slow disk (500 MB/s) | 30.6 s | not measured | 13.0 s with 0.3.0 and the Radeon first (2.35x) |

With 16 GB of RAM and the Radeon, this machine makes images as fast as with 24 GB and no Radeon. The Radeon holds both
what RAM cannot and a copy of the weights ComfyUI pushes off the 3090 for the text encoder and the VAE at every image
(it would read them back from the disk). The first image after ComfyUI starts takes about as long as ComfyUI alone's
(61-63 s; 91 s with 12 GB of RAM).

**0.3.1's numbers at 8 GB and with a new prompt for each image were wrong.** The Radeon's memory filled up, and the
Radeon's driver then put the package's further copies in system RAM without an error: outside the RAM limit of the
test, so those rows ran with more RAM than they said (about 40 GB more with a new prompt for each image). Since 0.4.0
the package never puts more on the Radeon than its memory had free when ComfyUI started, and the rows above are
measured again that way. The 12, 16 and 24 GB rows were not affected.

ComfyUI alone gets uneven when RAM is this short: the disk then serves many small scattered reads (0.4 GB/s with the
disk 88 % busy, against 1.7 GB/s for its large reads; the drive's top through its encryption is 3.2 GB/s). On a faster,
unencrypted disk ComfyUI alone reads faster, and the gains get smaller. 0.3.0 (without the model-switch copies on the
Radeon) gave 12.0, 16.0, 16.2, 17.0, 49.7 and 41.8 s in the rows above: [results](docs/results.md).

**ComfyUI on the Radeon, the 3090 holding** (the same board; ComfyUI on ROCm 7.14; 10 steps at 1024x1024). ComfyUI on
a Radeon cannot use the 3090 either, so ComfyUI alone is its best:

| Your machine | ComfyUI alone on the Radeon | With the 3090 holding |
|---|---|---|
| Qwen Image 2.1 (bf16, 24 GB with its text encoder), 16 GB of RAM | 64.2 s | 64.3 s (level) |
| Qwen Image 2.1, 8 GB of RAM | 64.3-66.1 s | 64.3-64.7 s (level) |
| Qwen Image 2.1, 16 GB of RAM, a new prompt for each image | 66.3 s, 11 GB read from disk per image | **62-65 s** (1.07x faster), nothing read |
| **MiniMax H3 int8 (34 GB + 27 GB), 16 GB of RAM** | 104 s, 162 GB read from disk per image | **55.2 s** (1.9x faster), 3 GB read |
| MiniMax H3 int8, all 121 GB of RAM | 54.2 s | not measured |

Qwen Image nearly fits: the Radeon takes 6 s for each of its steps, so the copies are a small part of its time, and
with 8 GB of RAM its own 16 GB nearly hold the rest. MiniMax H3 fits neither the Radeon nor 16 GB of RAM: ComfyUI alone
reads it from the disk again at every step, and with the 3090 holding 23.5 GB of it, 16 GB of RAM is as fast as all of
the machine's 121 GB. H3 runs on a Radeon from 0.4.1 on: before, ComfyUI on ROCm failed with it, with or without this
package, and the package now works around both causes ([below](#comfyui-on-the-radeon-with-a-big-model)).
The 3090 holds just as fast at its lowest power limit, 100 W (it drew 106 W; it is rated for 420 W):
[the power test](docs/results.md#how-little-power-the-holding-card-needs).

**Three cards** (the same board, a second RTX 3090 behind the chipset shown to ComfyUI too): 11.9 s with 12 GB of RAM
and 11.6 s with 16 GB, level with the Radeon alone; with a new prompt for each image and 32 GB of RAM, 18.9 s against
ComfyUI alone's 41.8 (2.2x faster), nothing read from the disk
([results](docs/results.md#three-cards-the-radeon-and-a-chipset-rtx-3090-beside-the-working-3090)).

**The same two cards swapped** (the 3090 in the CPU's x16 slot, the Radeon behind the chipset, PCIe 3.0 x4; the
layout most boards with one fast slot give you). RAM now feeds the 3090 at 25 GB/s and the Radeon only at 3.2:

| Your machine | ComfyUI alone | The package (0.3.0) | The Radeon used anyway (`GPU_OFFLOAD_RAM_FIRST=0`) |
|---|---|---|---|
| 24 GB of RAM | 9.0 s | 9.1 s (level) | not measured |
| 16 GB of RAM | 13.7 s | **13.7 s** (level: the Radeon left out) | 33.7 s (2.5x slower) |
| 12 GB of RAM | 20.2 s, 61 GB read from disk per image | not measured (the Radeon left out, as at 16 GB) | 34.7 s |
| 16 GB of RAM, a slow disk (500 MB/s) | 29.7 s | **30.1 s** (level) | 33.9 s (14 % slower) |
| **16 GB of RAM, a disk as slow as a hard disk** (200 MB/s) | 59.2 s | not measured (0.3.0 uses the Radeon here only for a real hard disk; this was my NVMe held to 200 MB/s) | **33.9 s** (1.75x faster) |

The NVMe on the CPU's lanes, even held to 500 MB/s, feeds ComfyUI faster than the Radeon can through the chipset. So
0.3.0 leaves a card that copies much slower than RAM out of what is copied at every step, unless the model file is on
a hard disk. Before that change the package made ComfyUI 16-34 % slower in this layout.

**Three RTX 3090s** with CUDA P2P (two on the CPU's lanes, PCIe 4.0 x8; one behind the chipset). ComfyUI's own ways to
use the other cards, the text encoder on another card (Select CLIP Device) and the VAE on a third (Select VAE Device),
were slower here than one card when RAM was short, so ComfyUI's best is one card:

| Your machine | ComfyUI at its best | With one other card | With two other cards |
|---|---|---|---|
| 32 GB of RAM, a new prompt for each image | 43.2 s, 50 GB read from disk per image | 37.1 s | **18.6 s**, nothing read |
| 16 GB of RAM, a new prompt for each image | 52.7 s, 63 GB read per image | 37.1 s | **26.6 s** |
| 16 GB of RAM, the same prompt | 17-36 s (half the images over 26 s), 10 GB read per image | **11.5 s**, nothing read | |
| 121 GB of RAM | 11.6 s (the same prompt), 19 s (a new prompt each time) | the same | |

What does not get faster:

- **A machine with RAM to spare.** ComfyUI already keeps the rest in RAM then, and RAM and another card feed the card
  at the same speed: both copies cross the same slot.
- **A model that fits your card.** The package does nothing then.
- **The first image after ComfyUI starts.** The other cards are filled while it runs; it takes about as long as
  without this package.
- **A card in a slow slot.** A card behind the board's chipset (often PCIe x4) feeds the working card at a fraction of
  the speed. The package uses the fastest card first, leaves out of the per-step copies a card that copies much slower
  than RAM (unless the model file is on a hard disk), and puts on it only what is needed once per model switch.
- **Cards without a direct path.** Without CUDA P2P, NVIDIA copies between cards through system RAM, at half the
  speed, and the package makes ComfyUI slower. See [cards without CUDA P2P](#cards-without-cuda-p2p). The same for a
  Radeon without VRAMShare's `nvidia-drm` option: 1.6x slower on my machine.

## Can't other plugins do this already?

- **Two or more NVIDIA cards: partly.** ComfyUI-MultiGPU's DisTorch2 keeps part of a model on a second NVIDIA card and
  copies it in layer by layer, the same idea, for models loaded through its own loader nodes (the project is archived
  since September 2026). On my two RTX 3090s it splits a model only with ComfyUI's legacy loader: with ComfyUI's dynamic
  VRAM, the default, it leaves the working card to ComfyUI and puts nothing on the other. There, MiniMax H3 with all 121
  GB of RAM took 54-55 s per image, against 11.6 s for ComfyUI alone and 11.9 s with this package (its donor was the
  card behind the chipset; a donor on the CPU's lanes not tested;
  [report](reports/ryzen9-5900x_gigabyte-x570-aorus-ultra_rtx3090_rtx3090-chipset.md)). ComfyUI itself can move a whole
  text encoder or VAE to another card (above), or run a copy of the model on each card for speed.
- **An NVIDIA card with an AMD Radeon: no plugin I could find.** A ComfyUI that runs on NVIDIA's CUDA sees only NVIDIA
  cards, and every multi-GPU plugin uses the cards ComfyUI sees. A second ComfyUI on the Radeon (ROCm) can make whole
  images on its own, but it cannot hold anything for the NVIDIA card.

## Will it work with your cards

| Your cards | This package |
|---|---|
| NVIDIA cards with CUDA P2P: two Tesla V100s, or GeForce cards on [the P2P guide](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus)'s patched driver | **works** as it is: two and three RTX 3090s, also with one behind the board's chipset (patched driver 620.73.04) |
| GeForce cards on NVIDIA's own driver, cards of different generations, any two cards on an Intel Core CPU | **works through VRAMShare's CUDA layer** ([below](#cards-without-cuda-p2p)): two RTX 3090s with CUDA P2P switched off, level with ComfyUI alone; an RTX 3060 on NVIDIA's own driver with an RTX 3090 behind the chipset, level (that card is slower than the NVMe there, so the package leaves it out) |
| Two or more AMD Radeon cards (ROCm) | written for, **not tested**. ROCm lets Radeons reach each other directly when Resizable BAR is on |
| An NVIDIA card and an AMD Radeon card | **works through VRAMShare** ([below](#an-amd-radeon-beside-an-nvidia-card)), ComfyUI on either card: RTX 3090 with Radeon RX 6800 XT, also two RTX 3090s holding for the Radeon; images and video |
| An NVIDIA card and an Intel Arc B-series card (Arc B580, B570, Arc Pro B50 / B60) | **works through VRAMShare** ([below](#an-intel-arc-card-beside-an-nvidia-card)): Tesla P100 with Arc B580, about level in speed there |
| One card | does nothing |

To see whether two of your cards reach each other directly, run this with the Python ComfyUI uses:

```bash
python -c "import torch; print(torch.cuda.can_device_access_peer(0, 1))"
```

`True`: this package works as it is. `False`: see [cards without CUDA P2P](#cards-without-cuda-p2p).

## Install

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/Cinderella-Man/ComfyUI-GPU-Offload
```

Then restart ComfyUI. Expected in ComfyUI's log:

```
ComfyUI-GPU-Offload 0.4.3: on; what does not fit the card goes to the other cards, 1024 MB kept free on each
```

The first time a model does not fit the card, one line per other card follows, with its speed and system RAM's:

```
ComfyUI-GPU-Offload: cuda:2 NVIDIA GeForce RTX 3090 -> cuda:0 at 13.3 GB/s, system RAM 13.4 GB/s
```

A card much slower than system RAM has no direct path to the working card, or sits in a slow slot. Below 0.8 times
system RAM's speed the line says so (with ComfyUI on a Radeon, an NVIDIA card only below a fifth of it: its copies run
beside ComfyUI, and what it holds would otherwise come from the disk). Such a card holds the copies of weights ComfyUI would otherwise read from the
model file again (the copies for model switches, and with a working card much smaller than the model, part of what it
reads at every step), but only while it hands them over faster than ComfyUI reads the file: the package times its
copies while ComfyUI works. When the card is slower than the disk, a line says so and ComfyUI reads those weights
itself. RAM's share of what is copied in at every step goes to such a card only for a model file on a hard disk.

ComfyUI runs on its first card. To pick another, start it with `--default-device 1` (not `--cuda-device 1`, which
hides the other cards from ComfyUI and from this package). Every other card is used for storage, and keeps working
for anything else you run on it; the package leaves 1 GB free on each.

## Settings

Environment variables, read when ComfyUI starts:

| Setting | What it does |
|---|---|
| `GPU_OFFLOAD=0` | off |
| `GPU_OFFLOAD_DEVICES=1,2` | the cards to use, as ComfyUI numbers them; default every card except the one ComfyUI runs on |
| `GPU_OFFLOAD_RESERVE_MB=1024` | memory left free on each of those cards |
| `GPU_OFFLOAD_REFILLS=0` | do not keep copies for model switches ([below](#model-switches)) |
| `GPU_OFFLOAD_AMD=<folder>` | also use an AMD Radeon card or an Intel Arc card, through VRAMShare's park library ([below](#an-amd-radeon-beside-an-nvidia-card)) |
| `GPU_OFFLOAD_RAM_FIRST=1` or `=0` | with an AMD Radeon: system RAM first and the Radeon for the rest (`1`), or the Radeon first (`0`); by default RAM first, the Radeon first for a model file on a SATA disk or a hard disk ([below](#an-amd-radeon-beside-an-nvidia-card)) |
| `GPU_OFFLOAD_AMD_WAIT=1` or `=0` | with an AMD Radeon: ComfyUI waits for each copy from it (`1`), or queues it (`0`); by default the package picks one every 5 s ([below](#an-amd-radeon-beside-an-nvidia-card)) |
| `VRAMSHARE_PARK_NVIDIA=1` or `=0,1` | ComfyUI on a Radeon: which NVIDIA cards hold the rest, as `nvidia-smi` numbers them; default every NVIDIA card |
| `GPU_OFFLOAD_ROCM_FIXES=0` | ComfyUI on a Radeon: leave the open-file limit and int8 matmuls as they are ([why](#comfyui-on-the-radeon-with-a-big-model)) |

`http://127.0.0.1:8188/gpu-offload/stats` (ComfyUI's own address) shows what is kept on which card.

## Model switches

A workflow often uses two big models one after the other: a text encoder, then the image model. Each one pushes the
other off the card. ComfyUI then reads the weights back from the model file on disk at every switch, when RAM is too
small to keep them. This package keeps a copy of those weights on the other cards too, as long as there is room, and
refills the card from there. That is where the two-card numbers above come from. It gives way to the weights needed
at every step when room runs out.

## Cards without CUDA P2P

On NVIDIA's own driver, GeForce cards do not reach each other directly, and NVIDIA copies between them through system
RAM at about half the speed. [VRAMShare](https://github.com/Cinderella-Man/vramshare)'s CUDA layer carries those copies
card to card instead. Set VRAMShare up first (its guide, up to its copy test), build its CUDA layer
([its page](https://github.com/Cinderella-Man/vramshare/blob/main/docs/cuda-layer.md)), then start ComfyUI through it:

```bash
LD_LIBRARY_PATH=~/vramshare/tools/cuda-layer/lib VRAMSHARE_CUDA_IPC=1 python main.py --disable-cuda-malloc
```

`--disable-cuda-malloc` is the faster choice through the layer (level with RAM, against 2 % slower without it).
On my machine, with CUDA P2P switched off, H3 took 19.5 s per image with the copies through system RAM, 11.6 s
through the layer, and 11.6 s with ComfyUI alone. On NVIDIA's own driver, an RTX 3060 working with an RTX 3090 behind
the B550 chipset: the layer carries the copies (3.3 GB/s, NVIDIA's own 2.8), but that card is slower than the NVMe, so
the package leaves it out and ComfyUI runs as fast as alone (0.4.1 was 1.8-3.2x slower there:
[report](reports/ryzen9-3900x_msi-mpg-b550-gaming-plus_rtx3060_rtx3090-chipset.md)). Without the layer the package
cannot use the other card at all, says so, and leaves it out.

## An AMD Radeon beside an NVIDIA card

ComfyUI runs on the NVIDIA card, and the Radeon holds what does not fit, through
[VRAMShare](https://github.com/Cinderella-Man/vramshare)'s park library: the Radeon's memory appears to CUDA as memory
of the NVIDIA card, and the Radeon writes each weight into it. Set VRAMShare up first: its AMD guide
([docs/amd.md](https://github.com/Cinderella-Man/vramshare/blob/main/docs/amd.md), steps 1 to 4, then "Park a model's
weights on the AMD card", steps 1 and 2) and its `nvidia-drm` option for the Radeon to write
([docs/guide.md](https://github.com/Cinderella-Man/vramshare/blob/main/docs/guide.md), steps 6 and 7). Then start
ComfyUI with the park library's folder:

```bash
GPU_OFFLOAD_AMD=~/vramshare/tools/amd/park python main.py
```

Expected in the log, the first time a model does not fit:

```
ComfyUI-GPU-Offload: amd AMD Radeon RX 6800 XT (RADV NAVI21) (it writes into the working card) -> cuda:0 at 2.9 GB/s, system RAM 2.7 GB/s
```

**RAM first or the Radeon first.** The Radeon's copy into the NVIDIA card holds ComfyUI up until it is done, while
a copy from RAM lets ComfyUI queue the next layers: 5-10 % per step on my machine. (Queued instead, it holds back the
other copies on the card behind it. Waiting is 4-6 % faster while ComfyUI has time to spare, queueing 15 % faster
when ComfyUI is also busy reading the model file, as with 8 GB of RAM; the package measures that every 5 s and picks.) So by default ComfyUI keeps in RAM
what fits there, as it does without this package, and the Radeon holds the rest. When the model file is on a SATA disk
or a hard disk, the package puts the Radeon first instead: ComfyUI's copies in RAM leave less room for the disk cache,
and a slow disk then reads the model again for every image (1.4x slower than the Radeon first, above). The log says
which one it chose:

```
ComfyUI-GPU-Offload: system RAM first, the AMD card for what does not fit there (model.safetensors is not on a SATA disk or a hard disk; GPU_OFFLOAD_RAM_FIRST=0: the AMD card first)
```

**A Radeon behind the chipset.** When the Radeon copies into the NVIDIA card at well under RAM's speed (below 0.8x;
the usual case with the NVIDIA card in the fast slot), the package leaves it out, unless the model file is on a hard
disk, and says so:

```
ComfyUI-GPU-Offload: amd AMD Radeon RX 6800 XT (RADV NAVI21) (it writes into the working card) -> cuda:0 at 3.2 GB/s, system RAM 25.0 GB/s (slower than system RAM: used only for a model file on a hard disk, or with GPU_OFFLOAD_RAM_FIRST=0)
```

Without VRAMShare's `nvidia-drm` the NVIDIA card reads the Radeon instead, and the log says so. That is much slower
when either card is behind the chipset: 0.6 GB/s on my machine against 2.9, and ComfyUI 1.6x slower than without the
Radeon (67.8 s per image against 42.2 s, 16 GB of RAM). With both cards on the CPU's lanes it may not matter:
VRAMShare's copy test on a reader's AM5 board measured the NVIDIA card reading the Radeon's memory at 13 GB/s, as fast
as RAM (not tried with ComfyUI). With a park library that gives single buffers back (VRAMShare after 2026-12-18) the Radeon also holds copies for
model switches; an older one keeps only the weights needed at every step. Its memory goes back when ComfyUI frees
everything (`/gpu-offload/free`). With ComfyUI's legacy
loader the Radeon is not used.

**ComfyUI on the Radeon** (ROCm 7.14 or later, where ComfyUI's dynamic VRAM works on AMD cards; with ComfyUI's legacy
loader, on older ROCm or with `--disable-dynamic-vram`, the package does nothing and says so): the NVIDIA card holds
what does not fit, and it writes each weight into the Radeon. The same VRAMShare setup as above, the same start:

```bash
GPU_OFFLOAD_AMD=~/vramshare/tools/amd/park python main.py
```

Expected in the log, the first time a model does not fit:

```
ComfyUI-GPU-Offload: through VRAMShare: NVIDIA GeForce RTX 3090 (it writes into the working card) -> cuda:0 at 13.0 GB/s, system RAM 14.0 GB/s
```

With two NVIDIA cards both hold what does not fit, each timed on its own (one log line each). A card behind the
chipset holds too: an RTX 3090 there (6.6 GB/s into the Radeon, RAM 13.7) took MiniMax H3 at 16 GB of RAM to 55.6-58.6 s
per image, against 106 s when 0.4.2 left it out
([results](docs/results.md#a-card-behind-the-chipset-holding)). Only a card below a fifth of system RAM's speed holds
nothing unless the model file is on a hard disk. `VRAMSHARE_PARK_NVIDIA=1` uses only the second one. Each NVIDIA card takes 192 MiB of the
Radeon's memory for its landing buffer. A slow card is let go when neither the model being loaded nor any file in
ComfyUI's model folders is on a hard disk: its landing buffer and its CUDA context go back (with a park library from
VRAMShare after 2026-12-19; an older one keeps them), and the log says `so it is left out and let go`. A model loaded
later from a hard disk outside those folders then finds the card gone; `GPU_OFFLOAD_RAM_FIRST=0` keeps it.

### ComfyUI on the Radeon with a big model

Two things outside this package stopped ComfyUI on ROCm with a model much bigger than the Radeon (MiniMax H3 int8 on an
RX 6800 XT with ROCm 7.14), with or without it. From 0.4.1 on, when ComfyUI runs on ROCm, the package works around both
and says so in the log:

- **"Out of memory" with gigabytes of the card free, or "Too many open files".** ROCm keeps an open file for each
  memory allocation, and with ComfyUI's dynamic VRAM H3 needed 1,240 of them; past the usual limit of 1,024 every
  further allocation failed. The package raises ComfyUI's own limit to the system's maximum (as `ulimit -n` would
  before starting ComfyUI):

  ```
  ComfyUI-GPU-Offload: open-file limit raised from 1024 to 524288 (ROCm keeps one per memory allocation; a big model passes 1,024; GPU_OFFLOAD_ROCM_FIXES=0 leaves it)
  ```

- **`HIPBLAS_STATUS_INVALID_VALUE` at the first step of an int8 model.** ComfyUI computes with int8 weights on every
  AMD card, through a matmul that ROCm has only in hipBLASLt, and ROCm 7.14's hipBLASLt has no kernels for RX 6000
  cards (RDNA2). The package tries that matmul once on the card; where it fails, ComfyUI dequantizes the int8 weights
  instead, as it already does for int8 text encoders. The images are as ComfyUI's own (within ROCm's run-to-run
  differences); the step is slower than an int8 matmul would be, on a card that cannot do one.

  ```
  ComfyUI-GPU-Offload: int8 matmuls fail on AMD Radeon RX 6800 XT (...): ComfyUI dequantizes int8 weights there instead (GPU_OFFLOAD_ROCM_FIXES=0 leaves it)
  ```

`GPU_OFFLOAD_ROCM_FIXES=0` leaves both as they are. They run only where the package is on (another card beside the
Radeon). On a single Radeon, `ulimit -n 65536` before `python main.py` avoids the first; the second is ComfyUI's
[issue 17659](https://github.com/Comfy-Org/ComfyUI/issues/17659), with fixes proposed and not merged yet.

## An Intel Arc card beside an NVIDIA card

The same as with a Radeon: ComfyUI runs on the NVIDIA card, and the Arc card holds what does not fit, through
VRAMShare's park library. Set VRAMShare up first: its Intel page
([docs/arc.md](https://github.com/Cinderella-Man/vramshare/blob/main/docs/arc.md), "Try it" steps 3 and 4, then "A
model too big for the NVIDIA card", steps 1 and 2). Then start ComfyUI with the park library's folder:

```bash
GPU_OFFLOAD_AMD=~/vramshare/tools/amd/park python main.py
```

Expected in the log, the first time a model does not fit (the package calls the Arc card "the AMD card"):

```
ComfyUI-GPU-Offload: amd Intel(R) Arc(tm) B580 Graphics (BMG G21) (it writes into the working card) -> cuda:0 at 5.4 GB/s, system RAM 6.7 GB/s
```

On a reader's Tesla P100 16 GB with an Arc B580 12 GB and 18 GB of RAM, Chroma1-HD (17.8 GB) at 768x768: the Arc
card held 11 GB of the model, every image was pixel for pixel the same as ComfyUI's own, and the speed was about
level: 154 against 160 s an image, 206 against 239 s right after a prompt change, 155 against 152 s the image after
([results](docs/results.md#a-tesla-p100-with-an-intel-arc-b580)). The Tesla P100's own computing (12.4 s a step) sets
the pace there. A faster NVIDIA card beside an Arc card was not tested; with an RTX 3090 and a Radeon the gains were
larger (above). The model file was on a hard disk, so ComfyUI needed `--fast-disk` (see
[If something does not match](#if-something-does-not-match)).

## If something does not match

- **`is not what this version expects; doing nothing`**: your ComfyUI changed one of the two functions this package
  replaces. ComfyUI runs as usual without it. Open an issue with your ComfyUI version.
- **A speed line far below system RAM's**: those two cards have no direct path, or one sits behind the chipset. Leave
  that card out with `GPU_OFFLOAD_DEVICES`, or see [cards without CUDA P2P](#cards-without-cuda-p2p).
- **Another program runs out of memory on one of the other cards**: raise `GPU_OFFLOAD_RESERVE_MB`.
- **ComfyUI is killed while it loads a model** (the terminal says `Killed`, `sudo dmesg` says `Out of memory`), with
  the model file on a hard disk: for a slow disk ComfyUI keeps the whole model in RAM, beside what this package puts
  on the other card. Start ComfyUI with `--fast-disk`: it then reads the model from its file. On a machine with 18 GB
  of RAM this was the only way Chroma1-HD (17.8 GB) loaded, with or without the package.
- **An Intel Arc card is used for 1 GB and then called full**: the package is older than 0.3.2, which reads the Arc
  card's free memory through VRAMShare's park library (and needs a park library from 2026-12-18 or later).
- **Anything else**: start ComfyUI with `GPU_OFFLOAD=0`. If the problem stays, it is not this package.

## Undo

Delete the folder `ComfyUI/custom_nodes/ComfyUI-GPU-Offload` and restart ComfyUI. Nothing else is changed.

## More

- [docs/results.md](docs/results.md): every measurement, with the machine, the method and what was not tested.
- [docs/how-it-works.md](docs/how-it-works.md): how it works.
- [reports/](reports/README.md): every machine it ran on. Tell me how it went on yours in an
  [issue](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload/issues): your cards, board, RAM, ComfyUI version, and
  the two log lines above.

## License

MIT, see [LICENSE](LICENSE).
