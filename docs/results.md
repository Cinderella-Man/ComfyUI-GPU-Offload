# Results

Every measurement behind the README, on my two test machines, 2026-12-17. Each row compares ComfyUI v0.49.0 alone with
ComfyUI and this package, on the same machine, with the same settings and seeds. **Every image made with the package
was pixel for pixel the same as ComfyUI's own** (compared with a script, 3-4 images per row).

## The machine

| | |
|---|---|
| CPU, board, RAM | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA, 121 GB of RAM (less for the tests below where said) |
| Cards | three RTX 3090 24 GB, power limit 250 W each: the one ComfyUI runs on and one other on the CPU's lanes (PCIe 4.0 x8 each), the third behind the X570 chipset (PCIe 4.0 x4) |
| Driver | NVIDIA 620.73.04 with the patch of [the P2P guide](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus): CUDA P2P between all three cards |
| Software | Ubuntu 26.04, kernel 7.0; ComfyUI v0.49.0 with comfy-aimdo 0.6.2, PyTorch 2.14.1 (CUDA 13.0); the models on a PCIe 3.0 NVMe (Crucial P3) |

## How it was measured

- **Less RAM**: ComfyUI ran in a memory cgroup (`systemd-run --scope -p MemoryMax=16G -p MemorySwapMax=0`), which
  ComfyUI recognizes ("RAM limited by cgroup to 16384 MB"). The page cache counts towards it, as on a machine with
  that much RAM.
- **A smaller card**: a second process held 12 GiB of the working card.
- **Before every row**: the page cache was dropped (`echo 3 > /proc/sys/vm/drop_caches`) and ComfyUI started anew.
  The first image of each row is the cold start; the tables show the images after it.
- **A new prompt for each image**: the same prompt with ", shot 2 of a series", ", shot 3 ..." appended, so the text
  encoder runs every time.
- **Disk reads**: the ComfyUI process's own `read_bytes` (`/proc/<pid>/io`) per image.
- **Workloads**: MiniMax H3 text to image, ComfyUI's template `image_minimax_h3_t2i` with its LoRA switch off, an
  int8 fine-tune of 34 GB, the int8 Qwen3-VL 32B text encoder of 27 GB, 10 steps at 1024x1024. Qwen Image 2.1 text to
  image, ComfyUI's template `image_qwen_image_2_1_t2i` with the bf16 model of 14.2 GB, the int8 Qwen3-VL 8B text
  encoder, 1024x1024, cfg 1.
- **The other cards**: the x8 card unless "two cards" (then the x8 card and the chipset card).
- **Versions**: 0.1.0 on the three RTX 3090s, 0.2.0 with the Radeon; 0.2.0 rerun on the RTX 3090s gave the same
  numbers and the same images.

## How fast the copies are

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

| Workload | ComfyUI alone | With the package (one card) |
|---|---|---|
| H3, 32 GB | 12.55 / 11.60 s per image | 15.54 / 11.54 s |
| H3, 16 GB | **17.05 / 16.88 s, 1.25-1.28 it/s, 9.8 GB read from disk per image** | **12.73 / 11.36 s, 1.54 it/s, 4.4 / 0 GB read** |
| Qwen Image on a ~12 GB card, 16 GB | 29.75 / 29.86 s | 29.77 / 30.04 s |

At 32 GB ComfyUI keeps the 15 GB of H3 that do not fit in pinned RAM, and the package gains nothing. At 16 GB it
cannot: part of those weights comes off the disk at every step, and the package is 1.5 times as fast. The 4.7 GB of
Qwen Image that do not fit its card fit 16 GB of RAM.

## With less RAM, a new prompt for each image

The text encoder (27 GB) and the model (34 GB) take turns on the card, and each pushes the other off.

| | ComfyUI alone | One other card | Two other cards |
|---|---|---|---|
| 32 GB | 41.24 / 41.37 s, 49.6 GB read per image | 36.59 / 36.59 s, 41.0 GB | **20.71 / 19.78 / 18.55 s, 5.0 / 0 / 0 GB** |
| 16 GB | 51.87 / 52.16 / 52.16 s, 62.9 GB, 1.02-1.03 it/s | 36.08 / 35.94 / 36.08 s, 41.0 GB | **25.34 / 26.08 / 24.78 s, 17.1 GB** |
| 121 GB (for comparison) | 19.59 / 19.22 / 19.61 s, nothing read | | |

With two other cards, 32 GB of RAM ran as fast as 121 GB. One card has room for the 15 GB needed at every step and
about 9 GB of the weights that come back at each switch; the second card holds another 24 GB of those.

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

## A card behind the chipset

H3 with 121 GB of RAM, the package on the chipset card alone (PCIe 4.0 x4): 18.32 s per image, 1.32 s/it, against
11.6 s and 0.65 s/it with the x8 card or RAM. With two cards the package now puts what is needed at every step on the
faster one; before that change it ran at 1.01 it/s.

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

## An AMD Radeon beside an RTX 3090

A second machine: Ryzen 9 3900X, MSI MPG B550 GAMING PLUS, 32 GB of RAM, Samsung 980 PRO NVMe; the Radeon RX 6800 XT
16 GB in the CPU's x16 slot (PCIe 4.0 x16), the RTX 3090 behind the chipset (PCIe 3.0 x4, power limit 250 W); NVIDIA's
closed 580.178.04 with VRAMShare's `nvidia-drm` and VRAMShare's park library; version 0.2.0 of this package. In this
slot everything that goes into the 3090, from RAM, disk or the Radeon, is capped at about 3 GB/s.

| Into the RTX 3090 | GB/s |
|---|---|
| the Radeon writing (VRAMShare's `nvidia-drm`) | 2.9 |
| the 3090 reading the Radeon (NVIDIA's own `nvidia-drm`) | 0.6 |
| pinned system RAM | 2.7 |

MiniMax H3 as above; seconds per image after the first; images identical:

| | ComfyUI alone | The Radeon holding the rest |
|---|---|---|
| 24 GB of RAM | 38.08 / 38.17 | 39.35 / 39.16 (3 % slower) |
| 16 GB of RAM | 42.61 / 42.63, 9.8 GB read from disk per image | **39.45 / 39.16**, nothing read (8 % faster) |
| 24 GB, a new prompt each image | 58.22 / 58.44 | 58.37 / 58.22 (level) |
| 16 GB, a new prompt each image | 62.87 / 62.73, 63 GB read per image | **57.91 / 58.19**, 49 GB read (8 % faster) |

The Radeon holds the 15.2 GB copied in at every step; the 16 GB card has no room for copies for model switches.

## Not tested

- Two AMD Radeon cards (ROCm); a Radeon beside an NVIDIA card in the CPU slot (the common layout).
- NVIDIA's own driver itself; CUDA P2P was switched off through VRAMShare's layer instead.
- Cards other than the RTX 3090, a working card smaller than 24 GB (only simulated), and video models.
- ComfyUI versions other than v0.49.0.
- Long runs: the longest here was 4 images per row, about 45 rows in all.
- The cold start: the first image of a row took 0-10 s longer than without the package, twice 22-23 s longer (32 GB
  of RAM) and once 67 s longer (32 GB, two cards; not explained, not seen again).
