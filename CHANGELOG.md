# Changelog

## 0.4.3 (2026-12-20)

- **With ComfyUI on a Radeon, an NVIDIA card behind the chipset holds again.** 0.4.2 left out every NVIDIA card that
  copies into the Radeon below 0.8 times system RAM's speed, a rule measured the other way round (a slow Radeon's copy
  holds ComfyUI's thread). An NVIDIA card's copies run beside ComfyUI, and with a model bigger than RAM what it holds
  would otherwise be read from the disk: it now counts as slow only below a fifth of RAM's speed. MiniMax H3 at 16 GB
  of RAM on an RX 6800 XT with an RTX 3090 behind the chipset (6.6 GB/s): 55.6-58.6 s per image, against 106-190 s left
  out and 104 with ComfyUI alone ([results](docs/results.md#a-card-behind-the-chipset-holding)).

- **A card left out is let go.** On ROCm the package sets up every NVIDIA card when ComfyUI starts and leaves out one
  much slower than system RAM (an RTX 3090 at PCIe 1.0 speed beside an RX 6800 XT: 1.7 GB/s against 13.7). The card
  still held its CUDA context and 192 MiB of the Radeon's memory: MiniMax H3 at 16 GB of RAM took 106.1-107.3 s per
  image against 103.4-104.8 with ComfyUI alone, and read 166-167 GB from the disk per image against 162. When neither
  the model being loaded nor any file in ComfyUI's model folders is on a hard disk, the package now lets such a card go
  (VRAMShare's park library from its release v2026.12.20; an older one keeps it): 104.8-105.8 s, 164-165 GB
  ([results](docs/results.md#how-little-power-the-holding-card-needs)).
- **The timing buffers go back** once the cards are timed: PyTorch kept the RAM test's 64 MiB of pinned RAM (and the
  freed video memory) cached for the life of the process (no change measurable in the run above).

## 0.4.2 (2026-12-18)

- **A card slower than the disk is left out.** With an RTX 3060 12 GB working and an RTX 3090 behind the chipset
  (NVIDIA's own driver, through VRAMShare's CUDA layer), 0.4.1 was 1.8-3.2x slower than ComfyUI alone with MiniMax
  H3: ComfyUI reads the part of the model that fits neither the card nor its pinned RAM from the file at every step,
  and 0.4.1 took those reads for copies for model switches and fed every step from the 3090, which handed them over
  at about 1.5 GB/s while this NVMe gives 3.4-3.8. 0.4.2 times its copies from each card with CUDA events while
  ComfyUI works, and a card much slower than system RAM keeps copies only while it beats ComfyUI's own reads of the
  model file; otherwise ComfyUI reads those weights itself. That pair is now level with ComfyUI alone; the X570 rows,
  where the chipset RTX 3090 hands copies over at 6.5 GB/s against 1.8 from the disk, are unchanged. The stats give
  `copy_gbps_timed` and `file_read_gbps`.
- Two GeForce cards on NVIDIA's own driver, through VRAMShare's CUDA layer: the log said the other card's copies go
  through system RAM, while the layer carried them card to card. It now says which.

## 0.4.1 (2026-12-18)

- **ComfyUI on a Radeon runs a model much bigger than the card**, and an NVIDIA card holding the rest makes it 1.9x
  faster: MiniMax H3 int8 on an RX 6800 XT with an RTX 3090, 16 GB of RAM, 55 s per image against 104 s for ComfyUI
  alone (which reads 162 GB from the disk for each image), as fast as with 121 GB of RAM. Two things outside this
  package stopped ComfyUI on ROCm with such a model, and when ComfyUI runs on ROCm the package now works around both:
  ROCm keeps an open file per memory allocation, and past the usual limit of 1,024 every allocation failed as "out of
  memory" (the limit is raised to the system's maximum); ComfyUI's int8 matmuls need hipBLASLt, which ROCm 7.14 has
  without RX 6000 kernels (the card is asked once, and where it fails ComfyUI dequantizes int8 weights instead).
  `GPU_OFFLOAD_ROCM_FIXES=0` leaves both.
- **ComfyUI on a Radeon parks on every NVIDIA card**, not only the first (VRAMShare's park library from 2026-12-18
  evening on: one copy of it per NVIDIA card). `VRAMSHARE_PARK_NVIDIA=1` or `=0,1` picks cards.
- The cards held through VRAMShare are a list inside the package (one for a Radeon or an Arc card beside an NVIDIA
  card, one per NVIDIA card under ROCm); stats: `park_live_gb` per card.
- **The log said a slow NVIDIA card was not used, and it was.** An NVIDIA card that copies into the working card
  slower than system RAM (one behind the chipset) takes none of the weights copied in at every step, but it still holds
  the copies for model switches. The log line said "ComfyUI keeps what does not fit, as without this package". Both
  lines now say what such a card holds. With a chipset RTX 3090 beside the working one, 16 GB of RAM: 14.5 s per image
  against 17.2 s for ComfyUI alone, nothing read from the disk.
- With ComfyUI's legacy loader (ROCm before 7.14, or `--disable-dynamic-vram`) and no second card of ComfyUI's own,
  the package said "on" and did nothing: the card held through VRAMShare cannot hold the legacy loader's weights. It
  now says so and steps aside.
- Measured and written down: video (MiniMax H3, 3 s clips: 1.07-1.12x with the Radeon holding, every frame identical),
  an RTX 3090 behind the chipset as the working card (1.17-1.9x with the Radeon holding), two RTX 3090s with one behind
  the chipset (1.19-1.4x), and ComfyUI-MultiGPU's DisTorch2 on the same two cards (it splits a model only with
  ComfyUI's legacy loader; 54-55 s per image there against 11.6 s for ComfyUI alone). New reports in `reports/`.

## 0.4.0 (2026-12-18)

- **ComfyUI on an AMD Radeon, an NVIDIA card holding what does not fit** (ROCm 7.14 or later; VRAMShare's park library
  from 2026-12-18 on). Radeon RX 6800 XT with an RTX 3090, Qwen Image 2.1: level with RAM to spare, 1.07x with a new
  prompt for each image, with nothing read from the disk instead of 11 GB per image; the Radeon's own computing (6 s a
  step) sets the pace there ([results](docs/results.md#comfyui-on-the-radeon-an-rtx-3090-holding)).
- **0.3.1's numbers at 8 GB of RAM and with a new prompt for each image were wrong** (14.1, 24.4 and 17.1 s). The
  Radeon's memory filled, and amdgpu put the further copies in system RAM without an error, outside the test's RAM
  limit. The package now never puts more on an AMD card than its video memory had free at the start. Measured again:
  18.5 s (3.2x), 43.4 s (1.2x), 33.4 s (1.25x). The 12, 16 and 24 GB rows stand: 11.9 s (4.0x), 11.6 s (1.5x), level
  ([results](docs/results.md#the-same-two-cards-on-another-board-both-in-slots-wired-to-the-cpu)).
- **The first image no longer takes longer** (0.3.1: 68-163 s against ComfyUI alone's 60): the AMD card's memory is
  made ahead, in the background, and the first image takes 59-62 s (91 s with 12 GB of RAM).
- **Copies from an AMD card**: ComfyUI's thread waits for each one, or queues it, picked every 5 s from how busy that
  thread is: waiting is 4-6 % faster while it has time to spare, queueing 15 % faster when it also reads the model
  file (8 GB of RAM). `GPU_OFFLOAD_AMD_WAIT=1` or `=0` fixes it.
- **Three cards** (an RTX 3090 working, a Radeon and a chipset RTX 3090 beside it), 12 GB of RAM: 12.9 s, slower than
  the Radeon alone (11.7), is now 11.9 s, level with it; a new prompt for each image at 32 GB: 18.9 s against
  ComfyUI alone's 41.8 (2.2x). System RAM comes first when the only cards that take per-step weights are AMD cards (a
  card much slower than RAM takes none); copies for model switches go to the fastest card with room and move to a
  faster card when used again; a card being written into is kept awake (an idle chipset 3090 took them at PCIe Gen1
  speed, and the first image 146 s instead of 62).
- Copies for model switches used more often push out the least used when an AMD card is full; a failed pin
  allocation is retried.
- Stats: time per copy path, `park_fetches_waited` / `park_fetches_queued`, `refills_moved_faster`.

## 0.3.2 (2026-12-18)

- An Intel Arc card beside an NVIDIA card works like a Radeon, through VRAMShare's park library (VRAMShare from
  2026-12-18 on). Its free memory comes from the park library (`Park.vram_free()`), because an Intel card has none of
  amdgpu's counters; before, the package took it for full after the first gigabyte. Tesla P100 + Arc B580, Chroma1-HD:
  the Arc card held 11 GB, every image the same, about level in speed
  ([results](docs/results.md#a-tesla-p100-with-an-intel-arc-b580)).
- "If something does not match": ComfyUI killed for lack of memory while loading a model from a hard disk, and
  `--fast-disk`.

## 0.3.1 (2026-12-18)

- An AMD Radeon now also holds the copies for model switches (the weights that fit the working card, which ComfyUI
  pushes off for the text encoder and the VAE and reads back from the model file for every image), when VRAMShare's park
  library gives single buffers back (`Park.free`, VRAMShare after 2026-12-18) and the Radeon is not much slower than RAM.
  RTX 3090 + Radeon RX 6800 XT both on CPU lanes: 16 GB of RAM 16.0 -> 11.8 s per image, 12 GB 16.2 -> 12.1 s, 8 GB
  17.0 -> 14.1 s, a new prompt for each image at 16 GB 49.7 -> 24.4 s, with nothing or almost nothing read from the disk
  ([results](docs/results.md#the-same-two-cards-on-another-board-both-in-slots-wired-to-the-cpu)). The first image
  takes longer while the Radeon fills.
- An older park library (no single free) keeps 0.3.0's behaviour.

## 0.3.0 (2026-12-17)

- With an AMD Radeon as the only other card, system RAM comes first and the Radeon holds what does not fit there
  (`GPU_OFFLOAD_RAM_FIRST`, by default on): the Radeon's copies cost ComfyUI 5-10 % per step against RAM's, so with
  RAM to spare it was 4-8 % slower than ComfyUI alone, now level. A model file on a SATA disk or a hard disk keeps the
  Radeon first, which was 1.4x faster than RAM first on a disk held to 500 MB/s
  ([results](docs/results.md#an-rtx-3090-with-a-radeon-rx-6800-xt)). NVIDIA cards come first as before.
- A card that copies into the working card much slower than system RAM (below 0.8x: a card behind the chipset next to
  a working card on x16) holds nothing copied at every step, unless the model file is on a hard disk. With an RX 6800
  XT behind a B550 chipset and an RTX 3090 on x16, 0.2.0 made ComfyUI 16-34 % slower; 0.3.0 is level with it.
- A card ComfyUI puts a model on (its Select CLIP Device node) can copy to and from the other cards: the permission to
  read another card's memory is now asked per pair of cards, not only for the card ComfyUI runs on.

## 0.2.0 (2026-12-17)

- An AMD Radeon card can hold what does not fit an NVIDIA card, through VRAMShare's park library (`GPU_OFFLOAD_AMD`); the
  Radeon writes each weight into the NVIDIA card. Tested with a Radeon RX 6800 XT and an RTX 3090
  ([results](docs/results.md#an-amd-radeon-beside-an-rtx-3090)).
- With an AMD card one CUDA card is enough to start.
- Where the Radeon cannot write into the NVIDIA card (NVIDIA's own `nvidia-drm`), the NVIDIA card reads it instead.

## 0.1.0 (2026-12-17)

First release. Tested with ComfyUI v0.49.0 on three RTX 3090s with CUDA P2P, and with CUDA P2P switched off through
VRAMShare's CUDA layer ([results](docs/results.md)).

- What does not fit the card ComfyUI runs on is kept on the other cards instead of in pinned system RAM, with
  ComfyUI's DynamicVRAM (its default on NVIDIA) and with its legacy loader (`--disable-dynamic-vram`).
- The fastest card first; copies kept for model switches go to the slowest card first.
- Steps aside, with a log line, on a ComfyUI version whose two replaced functions differ from v0.49.0's.
