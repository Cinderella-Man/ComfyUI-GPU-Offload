# Results

Every measurement behind the README, on my two test machines, 2026-12-17 and 2026-12-18. **Each row gives ComfyUI the
same cards as the package, each side at its best**: ComfyUI's own ways to use another card (the text encoder or the VAE
on it) and its own options (`--disable-fast-disk`) were tried, and the table shows the best of them. Where ComfyUI
cannot use a card at all (a Radeon beside an NVIDIA card), its best is without it. **Every image made with the package
on an NVIDIA card was pixel for pixel the same as ComfyUI's own** (compared with a script, every image of every row). On
a Radeon under ROCm, two runs of ComfyUI alone already differ slightly, and the package's images differ by no more
([below](#comfyui-on-the-radeon-an-rtx-3090-holding)).

## How it was measured

- **Less RAM**: ComfyUI ran in a memory cgroup (`systemd-run --scope -p MemoryMax=16G -p MemorySwapMax=0`), which
  ComfyUI recognizes ("RAM limited by cgroup to 16384 MB"). The page cache counts towards it, as on a machine with
  that much RAM.
- **A slow disk**: the same cgroup with a read limit on the model disk (`-p IOReadBandwidthMax="/dev/nvme0n1 500M"`),
  as fast as a SATA SSD.
- **A smaller card**: a second process held 12 GiB of the working card.
- **Before every row**: the page cache was dropped (`echo 3 > /proc/sys/vm/drop_caches`) and ComfyUI started anew.
  Each row made 6 images (4 for the longest); the first is the cold start, and the tables show the median of the
  others, with their range where it matters.
- **A new prompt for each image**: the same prompt with ", shot 2 of a series", ", shot 3 ..." appended, so the text
  encoder runs every time.
- **Disk reads**: the ComfyUI process's own `read_bytes` (`/proc/<pid>/io`) per image.
- **Workloads**: MiniMax H3 text to image, ComfyUI's template `image_minimax_h3_t2i` with its LoRA switch off, an
  int8 fine-tune of 34 GB, the int8 Qwen3-VL 32B text encoder of 27 GB, 10 steps at 1024x1024. Qwen Image 2.1 text to
  image, ComfyUI's template `image_qwen_image_2_1_t2i` with the bf16 model of 14.2 GB, the int8 Qwen3-VL 8B text
  encoder, 25 steps at 1024x1024, cfg 1.
- **Power**: every RTX 3090 limited to 250 W (lower in [the power test](#how-little-power-the-holding-card-needs)).

<a id="an-amd-radeon-beside-an-rtx-3090"></a>
## An RTX 3090 with a Radeon RX 6800 XT

| | |
|---|---|
| CPU, board, RAM | Ryzen 9 3900X, MSI MPG B550 GAMING PLUS, 32 GB of RAM (less where said), Samsung 980 PRO NVMe |
| Cards | Radeon RX 6800 XT 16 GB in the CPU's slot (PCIe 4.0 x16); RTX 3090 24 GB, ComfyUI's card, behind the B550 chipset (PCIe 3.0 x4) |
| Driver | NVIDIA's closed 580.178.04 with VRAMShare's `nvidia-drm` option; amdgpu with VRAMShare's `amdgpu_nv_peer` |
| Software | Ubuntu 26.04.1, kernel 7.0; ComfyUI v0.49.0 with comfy-aimdo 0.6.2, PyTorch 2.14.1 (CUDA 13.0); VRAMShare's park library; this package 0.2.0 (the Radeon first; RAM-first rows with `GPU_OFFLOAD_RAM_FIRST=1`, 0.3.0's default on an NVMe) |

ComfyUI runs on the RTX 3090 and cannot use the Radeon, so ComfyUI alone is its best on this machine. Its option
`--disable-fast-disk` made it slower (16 GB of RAM: 58.3 s per image against 42.2 s, a new prompt each image 67.2 s
against 62.9 s), so the rows use its defaults.

**How fast the copies are.** In this slot everything that goes into the 3090, from RAM, disk or the Radeon, is
capped at about 3 GB/s:

| Into the RTX 3090 | GB/s |
|---|---|
| the Radeon writing (VRAMShare's `nvidia-drm`) | 2.9 |
| the 3090 reading the Radeon (NVIDIA's own `nvidia-drm`) | 0.6 |
| pinned system RAM | 2.7 |

**MiniMax H3**, seconds per image (range), the sampler's seconds per step:

| | ComfyUI alone | The Radeon holding the rest | |
|---|---|---|---|
| 24 GB of RAM | 37.60 (37.38-38.23), 2.97 s/step | 39.14 (39.13-39.40), 3.12 s/step | 4 % slower |
| 16 GB of RAM | 42.15 (41.90-42.34), 3.46 s/step, 9.8 GB read from disk per image | **39.14** (39.09-39.41), 3.11 s/step, nothing read | 7 % faster |
| 12 GB of RAM | 43.67 (43.62-43.71), 3.58 s/step, 60.8 GB read | **39.75** (39.68-39.77), 3.12 s/step, 9.9 GB read | 9 % faster |
| 24 GB, a new prompt each image | 58.65 (58.64-58.67), 60.1 GB read | 58.19 (58.13-58.23), 47.7 GB read | level |
| 16 GB, a new prompt each image | 62.93 (62.68-63.00), 63.0 GB read | **58.03** (57.98-58.21), 49.0 GB read | 8 % faster |
| 16 GB, 30 steps | 111.31 (111.30-111.64), 3.46 s/step | **101.62** (101.45-101.65), 3.12 s/step | 9 % faster |
| 16 GB, 30 steps, a new prompt each image | 132.12 (131.75-132.36) | **120.50** (120.46-120.65) | 9 % faster |
| 16 GB, 1536x1536 | 49.12 (48.77-49.13), 3.65 s/step | **44.74** (44.73-45.15), 3.20 s/step | 9 % faster |
| 24 GB, **RAM-first** (`GPU_OFFLOAD_RAM_FIRST=1`: RAM first, the Radeon for the rest) | 37.60 | 38.18 (38.08-38.20), 3.03 s/step | level |
| 16 GB, RAM-first | 42.15, 9.8 GB read | 39.07 (38.80-39.10), 3.08 s/step, 9.6 GB read | 7 % faster |
| 16 GB, RAM-first, a new prompt each image | 62.93, 63.0 GB read | 59.31 (59.29-59.41), 3.07 s/step, 60.6 GB read | 6 % faster (Radeon-first: 8 %) |
| 8 GB of RAM | 43.64 (43.63-43.77), 3.56 s/step, **79 GB read per image** | **39.74** (39.72-39.76), 3.12 s/step, 9.9 GB read | 9 % faster |
| **16 GB, a slow disk** (500 MB/s, like a SATA SSD) | 55.87 (55.68-56.20), 3.46 s/step, 9.8 GB read | **39.26** (39.21-44.15), 3.13 s/step, nothing read | **1.42x faster** |
| 16 GB, a slow disk, a new prompt each image (4 images) | 160.00 (159.98-160.18), 3.91 s/step, 63.0 GB read | **133.57** (133.49-133.57), 3.13 s/step, 49.5 GB read | 1.20x faster |
| 24 GB, RAM-first, a new prompt each image | 58.65 | 58.16 (57.85-58.31), 3.01 s/step | level |
| 12 GB, RAM-first | 43.67, 60.8 GB read | **38.63** (38.58-38.68), 3.02 s/step, 9.8 GB read | 12 % faster |
| 16 GB, a slow disk, RAM-first | 55.87 | 52.17 (52.16-52.22), 3.08 s/step, 9.6 GB read | 7 % faster (the Radeon first: 1.42x) |
| 16 GB, **without VRAMShare's `nvidia-drm`** (the 3090 reads the Radeon) | 42.15 | 67.80 (67.11-68.06), 6.08 s/step | 1.6x slower |

The Radeon holds the 15.2 GB copied in at every step; the 16 GB card has no room left for copies for model switches,
so with a new prompt each image the text encoder and the model still come off the disk in turns.

**Qwen Image** (fits the 3090), 16 GB of RAM: 29.05 s per image either way, 1.09 s/step: the package changes nothing.
On a 12 GB card (12 GiB of the 3090 held by another process) the 5 GB that does not fit stays in RAM even at 10 GB,
and the Radeon is slower: 16 GB of RAM 57.73 s alone against 62.36 s (2.14 against 2.42 s/step), 10 GB 57.65 against
62.27 s. The Radeon's copy into the 3090 holds ComfyUI's thread until it is done, while a copy from RAM lets it go
ahead and queue the next layers: that costs 5-10 % per step wherever RAM could hold the rest. RAM-first avoids it: 58.11 s (58.09-58.19), 2.16 s/step, level with ComfyUI alone.

**RAM first or the Radeon first.** RAM-first was never slower than ComfyUI alone (at worst 0.7 %, within the spread) and as good or better with the NVMe, but on the disk held to 500 MB/s it kept only 7 % of the 42 %: ComfyUI's own copies in RAM leave less of it to the page cache, and the weights that fit the 3090 come back from the disk for every image (9.6 GB). So 0.3.0 keeps RAM first by default and puts the Radeon first for a model file on a SATA disk or a hard disk (it looks the disk up under `/sys/dev/block`; NVMe, and anything it does not recognise, count as fast). The slow-disk rows ran on the NVMe with a read limit and the Radeon first set by hand; a real SATA disk or hard disk is not yet measured.

## The same two cards on another board, both in slots wired to the CPU

| | |
|---|---|
| CPU, board, RAM | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA, 121 GB of RAM (less through the cgroup, as above) |
| Cards | RTX 3090 24 GB (ComfyUI's card) and Radeon RX 6800 XT 16 GB, each in a slot wired to the CPU (x8/x8, PCIe 4.0); a third card (an RTX 3090 behind the chipset) hidden from ComfyUI with its own `--cuda-device`, so both sides see one NVIDIA card |
| Driver | NVIDIA 620.73.04 (open) with VRAMShare's `nvidia-drm` option; amdgpu with VRAMShare's `amdgpu_nv_peer` |
| Disk | the models on a Crucial P3 2 TB (PCIe 3.0 NVMe) under LUKS disk encryption and LVM |
| Software | Ubuntu 26.04, kernel 7.0; ComfyUI v0.49.0, PyTorch 2.14.1 (CUDA 13.0); this package 0.3.0 |

The package's own timing: the Radeon into the 3090 at 13.3 GB/s, pinned RAM at 13.4 GB/s. MiniMax H3, seconds per
image (range), 6 images per row (4 where marked):

| | ComfyUI alone | RAM first, the Radeon for the rest (0.3.0's default) | The Radeon first (`GPU_OFFLOAD_RAM_FIRST=0`) |
|---|---|---|---|
| 24 GB | **11.59** (11.58-13.53), 0.65 s/step | 12.04 (12.03-13.77), 0.68 s/step: 4 % slower | |
| 16 GB | 17.25 (17.23-17.38), 0.79 s/step, 9.8 GB read per image | 16.04 (16.03-16.11), 0.68 s/step, 9.8 GB read: 7 % faster | **13.03** (12.89-14.87), 0.76 s/step, nothing read: 1.32x |
| 12 GB | 47.71 (38.96-111.88), 2.96 s/step, 60.8 GB read | **16.21** (16.16-16.38), 0.70 s/step, 9.7 GB read: 2.9x on the median | 26.56 (17.04-36.07), 9.9 GB read |
| **8 GB** (4 images) | 58.66 (58.65-58.90), 4.93 s/step, **96 GB read per image** | **17.04** (17.03-17.59), 0.76 s/step, 9.9 GB read: **3.4x** | 17.05 (17.04-17.08) |
| 16 GB, a new prompt each image (4 images) | 52.19 (51.95-126.32), 62.9 GB read | 49.70 (49.63-49.87), 60.6 GB read: 5 % faster | **42.94** (42.91-43.11), 49.3 GB read: 1.22x |
| 32 GB, a new prompt each image (4 images) | **41.81** (41.81-41.88), 49.6 GB read | 41.81 (41.81-41.83): level | 42.90 (42.85-43.11): 3 % slower |
| 16 GB, the disk held to 500 MB/s (4 images) | 30.61 (30.59-30.61), 9.8 GB read | 29.56 (29.56-29.72), 9.8 GB read: 3 % faster | **13.04** (13.03-20.37: the first still filling), nothing read: **2.35x** |

**The disk during ComfyUI alone at 12 GB** (its read rate and busy time once a second): the model load and the first
image 1.6-1.8 GB/s with the NVMe 55-60 % busy; the slowest image (112 s) 0.35-0.40 GB/s with the NVMe 87-89 % busy:
the page cache, short of RAM, evicting and re-reading in small pieces. So ComfyUI alone never reached the disk's top
speed, and its uneven times come from that read pattern. **The disk's top speed** through the same layers (16 GiB of
the model file, GNU dd): direct reads 2.6 GB/s with one reader, 3.24 GB/s with four; buffered through the page cache
0.60 GB/s. ComfyUI alone read at up to 1.8 GB/s. On a faster, unencrypted disk ComfyUI alone would read faster and the
gains would be smaller.

**0.3.1: the Radeon also holds the copies for model switches** (the weights that fit the 3090, which ComfyUI pushes
off for the text encoder and the VAE and reads back from the model file for every image; this needs VRAMShare's park
library with single frees). The same rows, the package only, against the ComfyUI-alone rows above:

| | ComfyUI alone | 0.3.0 (RAM first) | 0.3.1 | Disk read per image (0.3.1) |
|---|---|---|---|---|
| 24 GB | 11.59 | 12.04 | **11.68** (11.66-11.71): level | 0 |
| 16 GB | 17.25 | 16.04 | **11.79** (11.75-11.81): 1.46x | 0 |
| 12 GB | 47.71 (38.96-111.88) | 16.21 | **12.10** (12.09-12.15): 3.9x on the median | 0 |
| 8 GB (4 images) | 58.66 | 17.04 | 14.06 (13.14-14.15): wrong (below) | 0.3 GB |
| 16 GB, a new prompt each image (4 images) | 52.19 | 49.70 | 24.35 (23.87-24.91): wrong (below) | 11.4 GB |
| 32 GB, a new prompt each image (4 images) | 41.81 | 41.81 | 17.14 (16.53-17.14): wrong (below) | 0 |

576 copies kept on the Radeon; at 8 GB one gave way to the weights needed at every step. The first image takes longer
while the Radeon fills: 68-89 s, 163 s at 12 GB (ComfyUI alone about 60 s). Every image identical (30 compared).

**The 8 GB row and the two rows with a new prompt each image above are wrong.** The Radeon's 16 GB filled up, and
amdgpu then put the package's further copies in system RAM (GTT) without an error, outside the cgroup's limit: those
rows ran with more RAM than their label (with a new prompt each image, about 40 GB of copies sat there). The 12, 16
and 24 GB rows held under 16 GB on the Radeon and stand. Since 0.4.0 the package puts no more on the Radeon than its
video memory had free when ComfyUI started.

**0.4.0, measured again** (the cap above; the Radeon's memory made ahead in the background, so the first image no
longer waits for it; each copy from the Radeon waits or is queued, picked every 5 s from how busy ComfyUI's thread is).
Seconds per image, the median of images 2-6 (2-4 where marked) with their range:

| | ComfyUI alone | 0.4.0 | Disk read per image | First image |
|---|---|---|---|---|
| 24 GB | 11.59 | 11.55 (11.52-14.34): level | 0 (5.1 GB at image 2) | 59.0 s |
| 16 GB | 17.25 | **11.57** (11.52-20.64): 1.49x | 0 (9.8 GB at image 2) | 62.4 s |
| 12 GB | 47.71 (38.96-111.88) | **11.86** (11.84-17.03): 4.0x on the median | 0-0.15 GB (9.8 at image 2) | 91.1 s |
| 8 GB (4 images) | 58.66 | **18.54** (18.04-18.54): 3.2x | 10.0-10.7 GB | 61.9 s |
| 16 GB, a new prompt each image (4 images) | 52.19 | **43.36** (43.13-49.87): 1.20x | 48.4 GB | 60.8 s |
| 32 GB, a new prompt each image (4 images) | 41.81 | **33.37** (33.36-33.42): 1.25x | 33.4 GB | 58.4 s |

Every image identical to ComfyUI alone's (30 compared). At 12 GB ComfyUI's thread waited for 2,251 copies from the
Radeon and queued 2,695, switching 12 times. How the two ways compared before the package picked (0.4.0's park library
with one way fixed, images 2-6): 16 GB waiting 11.53 s, queued 12.26 s; 12 GB waiting 11.70-11.79 s, queued
12.13-12.17 s; 8 GB waiting 21.04-21.15 s, queued 17.61-18.19 s. Waiting holds ComfyUI's thread; a queued copy holds
back the other copies sharing its hardware queue on the card. At 8 GB the thread also reads about 10 GB of the model
file per image, and holding it costs more.

**RAM first or the Radeon first, with a Radeon as fast as RAM (0.3.0):** RAM first was level or best at 24 GB, 32 GB with a new
prompt each image, 12 GB and 8 GB; the Radeon first was better at 16 GB (13.03 against 16.04 s; 42.94 against 49.70 s
with a new prompt) and on the slow disk (2.35x; the package puts it first by itself for a model file on a SATA disk or
a hard disk). RAM first stays the default. Every image identical (62 compared), no driver errors.

At 24 GB RAM first leaves 2 of 194 per-step weights on the Radeon, and the Radeon's copy, which holds ComfyUI's thread
until it is done, costs 4 % per step.

<a id="comfyui-on-the-radeon-an-rtx-3090-holding"></a>
## ComfyUI on the Radeon, an RTX 3090 holding

The same board and cards, the other way round: ComfyUI runs on the Radeon RX 6800 XT, and the RTX 3090 holds what
does not fit, through VRAMShare's park library (`NvPark`: the 3090 writes each weight into landing slots in the
Radeon's memory; the package 0.4.0, VRAMShare's park library from 2026-12-18). ComfyUI v0.49.0 on PyTorch 2.14.1 for
ROCm 7.14, whose comfy-aimdo 0.6.2 enables ComfyUI's dynamic VRAM on the Radeon. The 3090 reaches the Radeon at 13.0
GB/s, pinned RAM at 14.0. Qwen Image 2.1 (bf16, 14.2 GB) with the int8 Qwen3-VL 8B text encoder, 10 steps at
1024x1024 (the Radeon takes 6.1 s per step), seconds per image:

| | ComfyUI alone on the Radeon | With the 3090 holding | Disk read per image (alone / with the 3090) |
|---|---|---|---|
| 16 GB | 64.18, 64.17 (two runs of 2 images: 64.2) | 64.25, 64.30: level | 0 / 0 |
| 8 GB | 66.10, 64.29 | 64.74, 64.31: level | 0.8, 0 / 0.87, 0 |
| 16 GB, a new prompt each image (4 images) | 69.19, 66.39, 66.31 | 73.80, **65.09, 62.23**: 1.07x once filled | 10.7 / 10.1 (filling), then 0 |

First images 80.9-91.7 s on both sides (the Radeon's ROCm libraries load then). The 3090 held at most 0.9 GB at 16 GB
(RAM first) and 2.2 GB at 8 GB: this model fits the Radeon's 16 GB with 8 GB of RAM nearly whole, and the Radeon's
own computing sets the pace. With a new prompt each image the 3090 holds the copies for model switches and the disk
reads stop. A model that fits neither the Radeon nor RAM: [below](#minimax-h3-on-the-radeon).

**Images.** ROCm on this card does not make the same image twice to the bit: two runs of ComfyUI alone differed by
0.04-0.06 of 255 on average (at most 11-22), in 10-15 % of the pixels. The images with the 3090 holding differ from
ComfyUI alone's by the same amount.

**The machine went down once**, in ComfyUI alone's first run on the Radeon (the package off), 25 s into the VAE
decode, with no log left. Seven runs afterwards, that one included, were clean. Another program that restarted every
30 s and looked for the cards was running at that moment and not in the clean runs; not proven to be the cause.

### MiniMax H3 on the Radeon

2026-12-18 evening, the same machine, 16 GB of RAM: MiniMax H3 int8 (34 GB, and the 27 GB int8 Qwen3-VL 32B text
encoder), 10 steps at 1024x1024, fits neither the Radeon's 16 GB nor RAM. ComfyUI on ROCm could not run it at first,
with or without the package:

- At the default limit of 1,024 open files it failed as "out of memory" in the text encoder after 10 s, with 5.4 GB of
  the card free (comfy-aimdo's own log: 10.6 GB used, 8.4 GB of it its pages); ComfyUI's server logged "Too many open
  files" 129 times just before. ROCm keeps an open file (a dma-buf) per memory allocation: the process held 1,241
  (1,222 dma-bufs) alone and 1,332 with the 3090s. With the limit raised it got past the text encoder; at 1,024 again
  it failed again.
- Then the first step failed: `HIPBLAS_STATUS_INVALID_VALUE when calling hipblasLtMatmulAlgoGetHeuristic`. ComfyUI
  computes with int8 weights through `torch._int_mm` on every AMD card, which ROCm has only in hipBLASLt; the ROCm
  7.14 wheel's hipBLASLt has kernels for RDNA3, RDNA4 and Instinct cards, none for the RX 6800 XT (gfx1030).
  `TORCH_BLAS_PREFER_HIPBLASLT=0` does not reach it.

0.4.1 works around both on ROCm (the open-file limit raised to the system's maximum; the int8 matmul tried once, and
where it fails ComfyUI dequantizes int8 weights instead). Seconds per image:

| | First image | Then | Disk read per image | Seconds per step |
|---|---|---|---|---|
| ComfyUI alone, 16 GB | 134.42 | 104.51, 103.25 | 200.6, then 162 GB | 8.9-9.0 |
| The 3090s holding, 16 GB | 104.46 | 57.75, **55.18**: 1.9x | 71.7, 9.5, 3.1 GB | 4.4 |
| The same, only the package's fixes (no `ulimit`, nothing else changed) | 104.50 | 57.71, 55.21 | 71.6, 9.4, 3.2 GB | 4.4 |
| ComfyUI alone, all 121 GB | 93.36 | 54.20 | 65.5, then 0 | |

(The first two rows ran with the open-file limit raised in the shell and the int8 check as a separate file, the same
code.) Both RTX 3090s were shown to the package: the CPU-slot one (13.0 GB/s into the Radeon) held 23.5 GB, as much as
it had room for (18.1 GB copied in at every step, 5.4 GB of copies for model switches); the one behind the chipset (6.6
GB/s, below RAM's 13.6) held nothing. With the 3090 holding, 16 GB of RAM was as fast as all 121 GB. The images
differ from ComfyUI alone's by 0.18 of 255 on average (at most 10); two runs of ComfyUI alone, with 16 GB and all of
the RAM, differ by 0.33 (at most 46).

### How little power the holding card needs

2026-12-18 night, 0.4.2, the same run (MiniMax H3 on the Radeon, 16 GB of RAM), with only the CPU-slot RTX 3090 shown
to the package. That card is rated for 420 W (450 W at most). I lowered its power limit step by step, then locked its
clocks as well (`nvidia-smi -pl`, `-lgc`, `-lmc`), and read its draw once a second. Seconds per image (images 2-4) and
the 3090's draw while it held:

| The holding 3090 | Images 2-4 | Its draw | Its clocks and PCIe link |
|---|---|---|---|
| Limited to 250 W | 57.37, 55.10, 56.62 | 129-137 W on average (118-166) | core 1800 MHz, memory 9501 MHz, PCIe 4.0 x8 |
| 150 W | 57.60, 55.14, 55.12 | about 135 W | the same |
| **100 W, the lowest limit it accepts** | **57.59, 55.20, 55.16** | **106-107 W** | the core down to 210 MHz (the limit does it) |
| 100 W, the core locked at 210 MHz | 74.83, 55.17, 55.13 | 105-106 W | the same |
| 100 W, core 210 MHz, memory 5001 MHz | 64.29, 61.10, 55.09 | 77-79 W | PCIe 4.0 x8 |
| 100 W, core 210 MHz, memory 810 MHz | 192.51, 106.26, 106.41 | 39 W | PCIe 2.0, 3.3 GB/s: left out |
| 100 W, core 210 MHz, memory 405 MHz | 191.94, 106.35, 106.46 | 36 W | PCIe 1.0, 1.7 GB/s: left out |
| ComfyUI alone (the 3090 not used) | 104.37, 103.24, 103.26 | | |

At its 100 W minimum the 3090 held as fast as at 250 W: holding is moving data over PCIe, so the limit lowers its core
clock and nothing else. With its memory clock locked at 5001 MHz as well it drew about 78 W; every step took as long
as before (4.45 s), but two images of three took 6-9 s longer (one row only). At 810 or 405 MHz the card drops its PCIe
link to 2.0 or 1.0 and hands data over slower than RAM (3.3 and 1.7 GB/s, against 13.7), and the package leaves it
out. Left out, it still cost a little: 106.3-106.5 s per image against 103.2-103.3 with ComfyUI alone (3 % slower,
167.6 GB read from the disk per image against 161.8), and in both rows the second image took 192 s; in the 405 MHz
row its first steps took 26-41 s each, against 9 s, nearly all of it in ComfyUI's reads from the model file (a stack
sampler, ten times a second). The card draws 21 W idle, and 36-39 W at those clocks with the package holding nothing
on it. ComfyUI alone ran as in the table above (the open-file limit raised in the shell, the int8 check as a separate
file): 104.37 s against 104.51 there.

The cause (2026-12-20): set up when ComfyUI starts, a card left out kept its CUDA context in ComfyUI's process (329 MiB
of RAM, which at 16 GB the page cache then lacks) and its 192 MiB landing buffer in the Radeon. The package now lets
such a card go when neither the model being loaded nor any file in ComfyUI's model folders is on a hard disk
(VRAMShare's park library after 2026-12-19). The same settings again (memory at 405 MHz), 4 images a row, the rows
taken in turn (left out, let go, alone, left out, let go):

| | Images 2-4 | Read from the disk per image |
|---|---|---|
| 0.4.2, the card left out (two rows) | 107.28, 106.38, 190.71; 107.32, 106.98, 106.06 | 165.9-167.0 GB |
| **The card let go** (two rows) | **105.83, 104.92, 105.06; 190.02, 105.43, 104.77** | **164.0-165.1 GB** |
| ComfyUI alone | 104.77, 188.11, 103.43 | 162.1-162.5 GB |

Let go, the card costs well under half as much: 104.8-105.8 s per image against 106.1-107.3 (ComfyUI alone
103.4-104.8), and about 2.5 GB less read from the disk. The rest is the CUDA driver, which stays in the process once
started (124 MiB of RAM after the card is let go). The image of about 190 s came in every kind of row, ComfyUI alone
too: it is not the package's. Rows taken hours apart drifted by about 1.5 s and 1.5 GB that night, so only rows taken in
turn are compared here.

### A card behind the chipset holding

2026-12-20 morning, the same run: the second RTX 3090, behind the X570 chipset (PCIe 4.0 x4, 6.6 GB/s into the Radeon
against RAM's 13.7), as the only NVIDIA card, at its normal clocks (250 W limit). 0.4.2 left it out: below 0.8 times
RAM's speed, a rule measured the other way round (a Radeon behind a chipset parking for an NVIDIA working card, whose
copy holds ComfyUI's thread). An NVIDIA card's copies into the Radeon run beside ComfyUI, and with a 34 GB model in 16 GB
of RAM what it would hold comes from the disk, not from RAM. Now such a card is slow only below a fifth of RAM's speed:

| | Images 2-4 | Read from the disk per image |
|---|---|---|
| Left out (0.4.2's rule; let go) | 106.09, 190.26, 188.93 | 164.2-165.0 GB |
| Held, with `GPU_OFFLOAD_RAM_FIRST=0` (the card first) | 62.14, 61.27, 61.29 | 51.2-51.4 GB |
| **Held, the new rule's defaults** (RAM first, the card for the rest) | **58.62, 55.59, 55.59** | **2.3-7.8 GB** |
| The 3090 in the CPU slot (13.0 GB/s), for comparison (two rows of 3 images) | 57.15, 55.08; 57.17, 59.89 | 2.6-7.8 GB |
| ComfyUI alone | 104.77, 103.77, 103.79 | 162.1-162.5 GB |

1.9x ComfyUI alone, as fast as the 3090 in the CPU slot. Where the fifth comes from, the CPU-slot 3090 slowed by its
memory clock and held with `GPU_OFFLOAD_RAM_FIRST=0`: at 3.3 GB/s (PCIe 2.0) 67.47-68.16 s per image, steady; at 1.7
GB/s (PCIe 1.0) 92.7 to 166.3 s, steps flipping between 7.8, 9.2 and 14.9 s, worse than ComfyUI alone more often than
not. A card at 1.7 GB/s is still let go.

## Three cards: the Radeon and a chipset RTX 3090 beside the working 3090

The same board with every card shown to ComfyUI: the working RTX 3090 and the Radeon on the CPU's lanes, a second RTX
3090 behind the X570 chipset (PCIe 4.0 x4; it reaches the working card at 6.6 GB/s, half of RAM's 13.4). By the
slow-card rule the chipset 3090 takes no per-step weights, only copies for model switches. MiniMax H3, seconds per
image (images 2-6):

| | ComfyUI alone | The Radeon alone beside (0.4.0) | Three cards, before the fixes | Three cards, 0.4.0 |
|---|---|---|---|---|
| 12 GB | 47.71 (38.96-111.88) | 11.86 | 12.85-12.88; 12.11 with the first two fixes | **11.84-11.88** (12.52 while copies move), first image 62.6 s |
| 16 GB | 17.25 | 11.57 | 11.79-11.81 with the first two fixes, first image 146.2 s | **11.56-11.60**, first image 61.5 s |
| 32 GB, a new prompt each image (4 images) | 41.81 | 33.37 | 21.7, 20.3; **18.85-18.87** with the first two fixes (2.2x) | not measured again |

The fixes, in order: (1) system RAM first also when a chipset card sits beside the Radeon (it takes no pins, but it
had switched RAM first off: the pins went to the Radeon first); (2) copies for model switches on the fastest card with
room, not the slowest; (3) the chipset 3090 kept awake while the copies are written into it (idle, it fell to its
PCIe Gen1 link and took the first image's 23 GB at 0.26 GB/s); (4) a copy used again moves to a faster card that has
room or holds copies used fewer times (the text encoder's copies came first and took the Radeon; the image model's,
used at every image, stayed on the chipset card: 30 moved at 12 GB). With a new prompt each image, 16 + 24 GB of other
cards hold the whole cycle of model and text encoder, and nothing is read from the disk. Every image identical to
ComfyUI alone's (28 compared).

## The same two cards swapped: the 3090 on x16, the Radeon behind the chipset

The layout most boards with one fast slot give you: the RTX 3090 in the CPU's x16 slot (PCIe 4.0 x16), the Radeon RX
6800 XT behind the B550 chipset (PCIe 3.0 x4). The package's own timing: the Radeon into the 3090 at 3.2 GB/s, pinned
RAM at 24.9-25.0 GB/s. Everything else as above. MiniMax H3, seconds per image (range):

| | ComfyUI alone | 0.3.0 before the slow-card rule (RAM first, the rest on the Radeon) | The Radeon first (`GPU_OFFLOAD_RAM_FIRST=0`) |
|---|---|---|---|
| 24 GB | 9.04 (9.03-9.53), 0.39 s/step | 9.13 (9.04-9.53), level | |
| 16 GB | **13.73** (13.71-13.81), 0.75 s/step, 9.8 GB read | 18.37 (18.33-18.38), 1.20 s/step: 34 % slower | 33.74 (33.64-34.11), 2.79 s/step: 2.5x slower |
| 12 GB | **20.21** (20.17-20.23), 1.40 s/step, 60.8 GB read | 23.55, 1.72 s/step, 9.8 GB read: 17 % slower | 34.73 (34.60-34.77) |
| 8 GB (4 images) | **24.60** (24.60-24.74), 1.82 s/step, 79.2 GB read | 30.22 (30.21-30.56), 2.39 s/step, 9.8 GB read: 23 % slower | |
| 16 GB, a new prompt each image (4 images) | **29.78** (29.66-29.85), 63.0 GB read | 34.86 (34.69-34.92): 17 % slower | |
| 16 GB, the disk held to 500 MB/s | **29.71** (29.43-29.72), 9.8 GB read | 34.57: 16 % slower | 33.88 (33.71-39.71), nothing read: 14 % slower |
| **16 GB, the disk held to 200 MB/s** (a hard disk's speed; 4 images) | **59.19** (59.19-59.19), 0.70 s/step, 9.8 GB read | | **33.87** (33.67-51.79: the first image after the cold one still filling the Radeon), 2.80 s/step, nothing read: **1.75x faster** |

The NVMe on the CPU's lanes feeds ComfyUI faster than the Radeon through the chipset, even at 79 GB per image. Each
step from the Radeon costs about 21 s per image against RAM; the reads it saves take 20 s at 500 MB/s but 49 s at
200 MB/s, a hard disk's speed, where the Radeon first is 1.75x faster. **With the
slow-card rule** (0.3.0: a card below 0.8x RAM's speed holds no per-step weights unless the model file is on a hard
disk), 16 GB: **13.69 s** (13.64-13.70; the final 0.3.0, which no longer asks ComfyUI twice for a RAM pin: 13.57 s),
the 500 MB/s disk: **30.12 s** (30.10-30.14): level with ComfyUI alone, nothing on the Radeon. Every image identical (62 compared).

## Video

2026-12-18, the X570 board, the working RTX 3090 with the Radeon holding (the chipset 3090 hidden), 0.4.1's code:
MiniMax H3 text to video, 832x480, 73 frames (about 3 s), 10 steps; seconds per video:

| | ComfyUI alone | The Radeon holding | Disk read per video (alone / with the Radeon) |
|---|---|---|---|
| 16 GB | 91.22, 51.00, 50.95 | 94.21, 50.75, **47.57**: 1.07x | 9.6-9.9 / 9.7, then 0.15 GB |
| 32 GB, a new prompt each video | 102.42, 128.78, 74.53 | 91.88, **66.78, 66.77**: 1.12x | 48.7 / 32.7 GB |
| All 121 GB | 90.33, 47.78 | | 0 |

A video step takes 3.5 s, so the copies of each step hide behind the computing; the gain is the disk reads the Radeon
saves. Every frame identical to ComfyUI alone's (438 compared).

## The chipset RTX 3090 working

2026-12-18, the X570 board, ComfyUI on the RTX 3090 behind the chipset (PCIe 4.0 x4), H3 as above. Everything into this
card crosses the x4 link: pinned RAM at 6.4 GB/s, the Radeon at 6.5, the other 3090 at 3.6.

| | ComfyUI alone | The Radeon holding | The other 3090 holding | Both |
|---|---|---|---|---|
| 16 GB | 25.72, 25.64, 25.68 (9.8 GB read per image) | 24.57, **19.72, 19.77**: 1.30x | 25.15, **24.39, 24.31**: 1.05x | |
| 12 GB | 38.92, 38.90, 38.83 (60.9 GB read) | 25.16, **20.57, 20.58**: 1.89x | | 24.63, 21.55, 20.60 |
| 32 GB, a new prompt each image | 49.31, 49.31 (49.6 GB read) | **42.15, 42.17** (33.5 GB read): 1.17x | | |

The first image took 150 s here against 60 s on the CPU-slot card (its copies share the chipset's link with the
NVMe). ComfyUI on the Radeon with only this 3090 holding (Qwen Image 2.1): level, 64.2 s; it writes into the Radeon at
6.6 GB/s, below RAM's 14.0, so it holds nothing unless told to (4.2 GB then, the same speed). Every image identical
(15 compared). [Report](../reports/ryzen9-5900x_gigabyte-x570-aorus-ultra_rx6800xt_rtx3090-chipset.md).

## Two RTX 3090s, one behind the chipset

2026-12-18, the X570 board, ComfyUI on the CPU-slot RTX 3090, the chipset one holding (the Radeon left out). The chipset
card copies into the working one at 6.6 GB/s, half of RAM's 13.4: it takes none of the copies made at every step, only
those for model switches.

| | ComfyUI alone | The chipset 3090 holding |
|---|---|---|
| 16 GB | 17.35, 17.14, 17.29 (9.8-10.0 GB read per image) | 16.26, **14.53, 14.52**, nothing read: 1.19x |
| 32 GB, a new prompt each image | 41.62, 41.67, 41.63 (49.6 GB read) | 31.11, 30.12, **29.26** (25.9 GB read): 1.4x |
| All 121 GB | 11.59, 11.57 | 12.84, 11.85: 2 % slower |

With RAM to spare the chipset card still held 9.9 GB of copies for model switches, which RAM would have given faster.
Every image identical. [Report](../reports/ryzen9-5900x_gigabyte-x570-aorus-ultra_rtx3090_rtx3090-chipset.md).

## ComfyUI-MultiGPU's DisTorch2

The same two RTX 3090s, DisTorch2 (ComfyUI-MultiGPU at its last commit, `37a73fe`, archived) on the CPU-slot card with
the chipset card as its donor, H3 as above. On ComfyUI v0.49.0 its loaders stop at once (they read
`lowvram_available`, which ComfyUI removed); a one-line file in `custom_nodes` gives that value back.

- **With ComfyUI's dynamic VRAM, the default:** DisTorch2 leaves the working card to ComfyUI, as its README says, and
  its split is not applied: the donor held nothing (287 MiB used) with 8, 16 or 24 GB of the model assigned to it. 16 GB
  of RAM: 20.2, 20.1 s per image (10.9 GB read); 32 GB with a new prompt each image: 55.0-55.3 s (65 GB read).
- **With ComfyUI's legacy loader** (`--disable-dynamic-vram`), where its split works: that loader counts H3's text
  encoder at 48 GB and the image model at 62 GB. With 16 GB of RAM it ran out of memory in the text encoder; with all
  121 GB and 16 or 22 GB of the image model on the donor, in the image model (it asks for at least 40.5 GB elsewhere).
  With its byte mode and RAM as a third place (`cuda:0,18gb;cuda:1,22gb;cpu,*`, the text encoder `cuda:0,18gb;cpu,*`):
  247.53, then **55.25, 53.90 s** per image, images identical.

With the same 121 GB of RAM: ComfyUI alone 11.59 / 11.57 s, ComfyUI's legacy loader alone 22.56 / 22.31 s, the
package 11.85 s. A donor on the CPU's lanes was not tested.

## Three RTX 3090s

| | |
|---|---|
| CPU, board, RAM | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA, 121 GB of RAM (less for the tests below where said) |
| Cards | three RTX 3090 24 GB, power limit 250 W each: the one ComfyUI runs on and one other on the CPU's lanes (PCIe 4.0 x8 each), the third behind the X570 chipset (PCIe 4.0 x4) |
| Driver | NVIDIA 620.73.04 with the patch of [the P2P guide](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus): CUDA P2P between all three cards |
| Software | Ubuntu 26.04, kernel 7.0; ComfyUI v0.49.0 with comfy-aimdo 0.6.2, PyTorch 2.14.1 (CUDA 13.0); the models on a PCIe 3.0 NVMe (Crucial P3) |

**How fast the copies are.**

64 MiB copies into the working card, on one of its streams, in a process set up as ComfyUI sets it up:

| From | GB/s |
|---|---|
| another RTX 3090, CPU lanes (x8) | 13.1-13.4 |
| the RTX 3090 behind the chipset (x4) | 6.6 |
| pinned system RAM | 13.4-13.5 |
| ordinary system RAM | 10.3 |
| another RTX 3090 without CUDA P2P (NVIDIA copies through system RAM) | 6.0 |
| the same, through VRAMShare's CUDA layer | 12.9 (13.4 with PyTorch's native allocator) |

Pinned system RAM and another card feed the working card at the same speed: both cross the same x8 slot. That is why
the package gains only where RAM runs short.

## With RAM to spare (121 GB)

| Workload | ComfyUI alone | With the package |
|---|---|---|
| H3, the same prompt | 11.60 / 11.57 s per image, 1.55 it/s | 11.54 / 11.55 s, 1.54 it/s |
| H3, a new prompt for each image | 19.59 / 19.22 / 19.61 s | 19.16 / 19.19 / 19.16 s |
| Qwen Image on a ~12 GB card, 25 steps | 29.87 / 30.04 s, 1.12-1.13 s/it | 29.80 / 29.87 s |
| H3, ComfyUI's legacy loader (`--disable-dynamic-vram`) | 22.58 / 22.55 s, 1.08 it/s | 21.22 / 21.09 s, 1.15 it/s (6 % faster) |
| Qwen Image on a ~12 GB card, legacy loader | 31.41 / 31.29 s | 32.17 / 32.22 s (3 % slower) |

## With less RAM, the same prompt

H3, 16 GB of RAM, 6 images per row, seconds per image after the first:

| | Seconds per image | Disk read per image |
|---|---|---|
| ComfyUI, one card | 26.8, 36.3, 36.4, 18.6, 17.2 (the sampler steady at 1.26 it/s; the rest are stalls outside it) | 9.8 GB |
| ComfyUI, the text encoder on the x8 card | 29.4-29.6 once warm | 44 GB |
| ComfyUI, `--disable-fast-disk` | 59-111 | 65-85 GB |
| the package, one other card | **11.54** (11.53-13.17), 1.54 it/s | 0 |

With 32 GB ComfyUI keeps the 15 GB of H3 that do not fit in pinned RAM (11.6-12.6 s per image), and the package gains
nothing. At 16 GB it cannot: part of those weights comes off the disk at every step. Qwen Image on a ~12 GB card was
level at 16 GB (29.75 / 29.86 s alone, 29.77 / 30.04 s with the package): the 4.7 GB that does not fit its card fits
16 GB of RAM.

## With less RAM, a new prompt for each image: every side at its best

The text encoder (27 GB) and the model (34 GB) take turns on the card, and each pushes the other off. ComfyUI's own
ways to use the other cards are its Select CLIP Device and Select VAE Device nodes: the text encoder on another card
(then it stays loaded there and never pushes the model off), and the VAE on a third. 6 images per row (4 for
ComfyUI's multi-card rows), seconds per image (range):

| 32 GB of RAM | Seconds per image | Disk read per image |
|---|---|---|
| ComfyUI, one card | **43.16** (43.10-43.18) | 49.6 GB |
| ComfyUI, `--disable-fast-disk` | 50.17 (47.12-103.99) | 39.3 GB |
| ComfyUI, the text encoder on the x8 card | 65.34 (63.67-65.68) | 97.8 GB |
| the same, `--disable-fast-disk` | 63.68 (63.51-147.62) | 97.9 GB |
| ComfyUI, the text encoder on the x8 card, the VAE on the chipset card | 56.71 (56.67-56.72) | 88.0 GB |
| the package, one other card (x8) | 37.08 (37.08-37.10) | 40.9 GB |
| the package, the text encoder on the chipset card (ComfyUI's node), the rest on the x8 card | 19.26 (19.21-19.32) | 7.0 GB |
| the package, two other cards | **18.55** (18.40-21.06) | 0 |

| 16 GB of RAM | Seconds per image | Disk read per image |
|---|---|---|
| ComfyUI, one card | **52.68** (52.48-141.83) | 62.9 GB |
| ComfyUI, `--disable-fast-disk` | 63.76 (63.37-64.15) | 60.5 GB |
| ComfyUI, the text encoder on the x8 card | 128.22 (115.43-163.25) | 71.4 GB |
| the same, `--disable-fast-disk` | 122.30 (108.33-143.95) | 36.9 GB |
| ComfyUI, the text encoder on the x8 card, the VAE on the chipset card | 110.42 (108.69-122.16) | 63.0 GB |
| the package, one other card (x8) | 37.09 (37.08-121.34) | 40.9 GB |
| the package, the text encoder on the chipset card, the rest on the x8 card | 105.92 (101.46-109.50) | 27.6 GB |
| the package, two other cards | **26.55** (25.15-26.56) | 17.1 GB |
| 121 GB of RAM (for comparison), ComfyUI, one card | 19.2-19.6 | nothing |

ComfyUI's best on these three cards is one card: with the text encoder on another card both models stay loaded, and
their copies compete for the same RAM. With two other cards the package at 32 GB of RAM ran as fast as ComfyUI with
121 GB. One card has room for the 15 GB needed at every step and about 9 GB of the weights that come back at each
switch; the second card holds another 24 GB of those. A few rows had one image of 100-160 s (ComfyUI alone and the
package alike), a stall I have not explained; the medians leave it out.

## Without CUDA P2P

CUDA P2P switched off on my machine with VRAMShare's CUDA layer (`VRAMSHARE_CUDA=2 VRAMSHARE_CUDA_IPC=1`, plus
`VRAMSHARE_CUDA_PEERCOPY=0` for "through system RAM"), H3 with 121 GB of RAM, the same prompt:

| Route | Seconds per image | Steps |
|---|---|---|
| ComfyUI alone | 11.60 / 11.57 | 1.55 it/s |
| the package, copies through system RAM (as on NVIDIA's own driver) | **19.55 / 19.54** | 1.43 s/it |
| the package through VRAMShare's CUDA layer | 11.85 / 11.85 | 1.46 it/s |
| the same, PyTorch's native allocator (`--disable-cuda-malloc`) | 11.60 / 11.61 | 1.52 it/s |

Without a direct path the package makes ComfyUI 1.7 times slower here; through the layer it is level again.

## NVIDIA's own driver: an RTX 3060 working, an RTX 3090 behind the chipset

2026-12-18, the B550 board, NVIDIA's closed 580.178.04 (no CUDA P2P between GeForce cards), the copies through
VRAMShare's CUDA layer as the README says; ComfyUI on the RTX 3060 12 GB (`--default-device 1`), the RTX 3090 behind
the chipset (PCIe 3.0 x4). H3 as above, seconds per image (images 2-4):

| | ComfyUI alone | alone, the text encoder on the 3090 | 0.4.1 | 0.4.2 |
|---|---|---|---|---|
| 32 GB of RAM | 22.73-22.94 | 22.85-22.96 | 57.63-59.73: 2.6x slower | **22.62-22.65** |
| 32 GB, a new prompt each image | 42.74-44.26 | 49.72-57.11 | 80.51-80.73: 1.8x slower | **43.32-43.55** |
| 16 GB of RAM | 51.92-52.03 | 63.59-63.82 | 161.97-165.96: 3.2x slower | **52.80-52.84** |

The 3090 copies into the 3060 at 3.3 GB/s on an idle machine, about 1.5 GB/s while ComfyUI works, and this NVMe gives
ComfyUI the same weights at 3.4-3.8 GB/s. A 12 GB card with a 34 GB model has more left over than ComfyUI pins in RAM,
and ComfyUI reads that remainder from the file at every step; 0.4.1 kept it on the 3090 as if it were copies for
model switches and fed each step from there. 0.4.2 times each card's copies while ComfyUI works and leaves a card out
when it is slower than the model file: level here, and the X570 rows where the chipset 3090 holds copies are
unchanged (two 3090s, 16 GB: 14.52 s with 0.4.2, 14.52-14.53 with 0.4.1; three cards, a new prompt each image:
18.86-18.87 against 18.87). With the add-on off, the layer loaded costs nothing (22.64-22.70 s). Every image the same
as ComfyUI alone's. [Report](../reports/ryzen9-3900x_msi-mpg-b550-gaming-plus_rtx3060_rtx3090-chipset.md).

## A card behind the chipset

H3 with 121 GB of RAM, the package on the chipset card alone (PCIe 4.0 x4): 18.32 s per image, 1.32 s/it, against
11.6 s and 0.65 s/it with the x8 card or RAM. With two cards the package now puts what is needed at every step on the
faster one; before that change it ran at 1.01 it/s.

## A Tesla P100 with an Intel Arc B580

A reader's machine, lent to me ([VRAMShare issue 6](https://github.com/Cinderella-Man/vramshare/issues/6)), 2026-12-18:

| | |
|---|---|
| CPU, RAM | AMD Ryzen 5 5500, 18 GB of RAM visible (the machine's own, no cgroup), 8 GB of swap |
| Cards | Tesla P100 16 GB (ComfyUI's card) and Arc B580 12 GB, each in a PCIe 3.0 x8 slot wired to the CPU |
| Disk | the models on a hard disk |
| Software | NVIDIA 580.196.07 with VRAMShare's `nvidia-drm`, Intel's `xe` with VRAMShare's `xe_nv_peer`; ComfyUI v0.49.0, PyTorch 2.14.1+cu126 (the last with the Tesla P100), ComfyUI-GPU-Offload 0.3.2 |
| Workflow | Chroma1-HD (bf16, 17.8 GB), T5-XXL fp8, the Flux VAE; 768x768, 12 steps, cfg 4 with a negative prompt, euler. ComfyUI computes in fp32 on the Tesla P100, which has no bf16 |

Measured as above (page cache dropped, ComfyUI started anew for each row), with 2 or 3 images a row: each image
takes about 2.5 minutes on this card.

| | ComfyUI alone | With the Arc B580 |
|---|---|---|
| ComfyUI's defaults | killed for lack of memory while loading the first image | the same |
| With `--fast-disk`, the same prompt: the first image | 430.0 s, 24.4 GB read from disk | 532.8 s and 444.4 s (two rows), 24.4-25.2 GB |
| The same prompt: the next image | 159.8 s, 0.86 GB | **153.9 s**, 0.26 GB |
| A new prompt each image: the first | 437.4 s, 25.1 GB | 442.0 s, 25.1 GB |
| The second | 239.4 s, 7.7 GB | **205.9 s**, 4.5 GB |
| The third | 152.2 s, nothing read | 154.8 s, 0.13 GB |
| Seconds per step while sampling | 12.4-12.7 | 12.2-12.5 |

- **The Arc card held 11.3 GB**: Intel's driver counted 11,285 MiB of its memory held by ComfyUI; the package's stats
  showed 1.8 GB of weights needed at every step and 9.6 GB of copies for model switches. It wrote into the Tesla P100
  at 5.4 GB/s; RAM reached it at 6.7.
- **Every image was pixel for pixel the same** as ComfyUI's alone (6 compared).
- **Why so little:** the Tesla P100's own computing takes 12.4 s a step, which hides the copies, and once the model is
  loaded, 18 GB of RAM keeps the rest in the disk cache. The Arc card saves the disk reads after a prompt change.
- **ComfyUI's defaults:** with the model file on a hard disk ComfyUI keeps the whole model in RAM (17 GB, plus the
  text encoder's 4.5 GB), swapped onto the same hard disk, and the kernel killed it while it loaded. With the package
  it did the same, because ComfyUI's copy in RAM comes on top of what the package puts on the Arc card.
  `--fast-disk` made both sides run.

## On the way

- **The copy has to run on the working card.** PyTorch runs a copy between two cards on the source card, which
  cannot write into ComfyUI's buffers (memory only the working card maps). The package lets the working card read
  the other card's memory and copies on ComfyUI's own stream.
- **An idle card is slow to read.** The other card only serves reads, and about 18 s after its own last work it drops
  to a low power state with a PCIe Gen1 link: 3.5 s per step instead of 1.1. A one-element kernel on it at most once
  a second, while copies flow, keeps it awake.
- **A black first image.** ComfyUI's file reader uploads on another stream than the one the package waited for; the
  first copy raced it. The package now fills the working card first and copies from there.
- **Quantized models.** The copies for model switches first left out H3's int8 weights (their scales are made at
  load, not read from the file); counted by their codes, the cached share went from 4.8 to 32 GB.
- **An Intel Arc card looked full.** The package read the other card's free memory from amdgpu's counters, which an
  Intel card does not have, so it took the Arc B580 for full after the first gigabyte. 0.3.2 asks VRAMShare's park
  library instead.
- **A full Radeon spilled into system RAM.** When its video memory is full, amdgpu hands out system RAM for new
  memory without an error, and 0.3.1 kept adding copies there (about 40 GB with a new prompt each image), outside the
  test's RAM limit. 0.4.0 caps what it puts on an AMD card at the video memory free at the start.
- **A small working card fed every step from a slow card.** With an RTX 3060 and H3, ComfyUI reads part of the
  model from the file at every step; 0.4.1 took those reads for copies for model switches and served them from a 3090
  slower than the disk: 1.8-3.2x slower than ComfyUI alone. 0.4.2 times each card's copies while ComfyUI works and
  keeps copies on a slow card only while it beats the model file.
- **ComfyUI on the Radeon left the 3090 unused**, twice: the park library's landing slots were made when the first
  weight did not fit, by then in a Radeon full of the model (amdgpu put them in system RAM); and ComfyUI runs in
  PyTorch's inference mode, where a slice of a placeholder tensor forgets the placeholder, so the park library found no
  address. The slots are now made when ComfyUI starts, and placeholders go to the library by address.

## Not tested

- Two AMD Radeon cards (ROCm).
- An Intel Arc card beside an NVIDIA card faster than the Tesla P100, an Arc A-series card, and the Arc card with a
  model file on an NVMe disk.
- NVIDIA's own driver with a card in a CPU slot beside the working card (the RTX 3060 + 3090 test had the 3090
  behind the chipset, slower than the NVMe).
- Cards other than the RTX 3090, RTX 3060, Tesla P100, Arc B580 and Radeon RX 6800 XT; videos longer or larger than
  3 s at 832x480.
- ComfyUI versions other than v0.49.0.
- Runs longer than an hour. The longest: 60 images in 50 minutes (RTX 3090 + Radeon, 12 GB of RAM, a new prompt for
  each image): median 44.1 s, the same in every ten images, no driver errors, ComfyUI's memory steady; six images took
  55-124 s while ComfyUI's own reads from the disk slowed down (the same 49 GB read, the sampler's 7 s unchanged).
- The cold start: the first image of a row took 0-10 s longer than without the package, twice 22-23 s longer (32 GB
  of RAM) and once 67 s longer (32 GB, two cards; not explained, not seen again).
