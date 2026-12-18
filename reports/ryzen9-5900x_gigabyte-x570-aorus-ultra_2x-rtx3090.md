# Two RTX 3090s, Gigabyte X570 AORUS ULTRA: ComfyUI keeps what does not fit one card on the other (works)

**In short:** [ComfyUI-GPU-Offload](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload) makes ComfyUI keep the part of a
model that does not fit its card on another card instead of in system RAM. ComfyUI still runs on one card, with no
change to the workflow. MiniMax H3 (a 34 GB model with a 27 GB text encoder) on one RTX 3090 and the second one
holding the rest: with 16 GB of RAM, 11.5 s per image against 17-36 s for ComfyUI at its best (one card; its own
option to put the text encoder on the second card took 29.5 s), and nothing read from disk; with RAM to spare, the same
speed as RAM. Without CUDA P2P the second card makes ComfyUI 1.7 times slower, unless VRAMShare's CUDA layer
carries the copies: then it is level with RAM again. Every image pixel for pixel the same as ComfyUI's own.

| | |
|---|---|
| Result | works |
| CPU | AMD Ryzen 9 5900X, one socket |
| Board | Gigabyte X570 AORUS ULTRA (AMD X570 chipset) |
| Cards | RTX 3090 24 GB running ComfyUI (CPU lanes, PCIe 4.0 x8); RTX 3090 24 GB holding the rest (CPU lanes, x8); power limit 250 W each |
| Software | the P2P guide's patched 620.73.04 (CUDA P2P), Ubuntu 26.04, kernel 7.0.0-48; ComfyUI v0.49.0 (DynamicVRAM, comfy-aimdo 0.6.2), PyTorch 2.14.1 (CUDA 13.0); ComfyUI-GPU-Offload 0.1.0; VRAMShare's CUDA layer from `222943e` for the rows without CUDA P2P |
| Workload | MiniMax H3 text to image (ComfyUI's template, LoRA off): an int8 fine-tune of 34 GB, the int8 Qwen3-VL 32B text encoder of 27 GB, 10 steps at 1024x1024; the models on the NVMe; less RAM through a memory cgroup, which ComfyUI recognizes; the page cache dropped before each row |
| Switches, splitters, cables | none |
| Who, when | 2026-12-17 |

**Result** (seconds per image after the first one; every image compared with ComfyUI's own, all identical):

| Machine | ComfyUI alone | With the second card |
|---|---|---|
| 121 GB of RAM | 11.60 / 11.57 (1.55 it/s) | 11.54 / 11.55 (1.54 it/s) |
| 32 GB of RAM | 12.55 / 11.60 | 15.54 / 11.54 |
| 16 GB of RAM | **17.05 / 16.88, 9.8 GB read from disk per image** | **12.73 / 11.36, 0 GB once warm** |
| 32 GB, a new prompt each image | 41.24 / 41.37, 49.6 GB read per image | 36.59 / 36.59, 41.0 GB |
| 16 GB, a new prompt each image | 51.87 / 52.16 / 52.16, 62.9 GB read per image | 36.08 / 35.94 / 36.08, 41.0 GB |

**Every side at its best, 6 images per row (again 2026-12-17, ComfyUI-GPU-Offload 0.2.0; the median of the images after
the first):** ComfyUI's own way to use the second card is its Select CLIP Device node (the text encoder on it).

| Machine | ComfyUI, one card | ComfyUI, the text encoder on the second card | With the second card holding the rest |
|---|---|---|---|
| 16 GB of RAM | 26.78 (17.24-36.37: the sampler steady, stalls outside it), 9.8 GB read per image | 29.58 once warm, 44 GB read | **11.54** (11.53-13.17), 0 GB |
| 32 GB, a new prompt each image | **43.16**, 49.6 GB read | 65.34, 97.8 GB read | 37.08, 40.9 GB |
| 16 GB, a new prompt each image | **52.68**, 62.9 GB read | 128.22, 71.4 GB read | 37.09, 40.9 GB |

With the text encoder on the second card both models stay loaded, and their copies compete for the same RAM: slower
than one card whenever RAM is short. `--disable-fast-disk` made ComfyUI slower in every row too.

The copies feed the working card at 13.1-13.4 GB/s from the second card and 13.4 GB/s from pinned system RAM: both
cross the same x8 slot. The gain is where RAM cannot hold what is copied in at every step.

**Without CUDA P2P** (switched off with VRAMShare's CUDA layer, `VRAMSHARE_CUDA=2 VRAMSHARE_CUDA_IPC=1`; for the first
row also `VRAMSHARE_CUDA_PEERCOPY=0`, which sends copies through system RAM as NVIDIA's stock driver does), 121 GB:

| Route | Seconds per image |
|---|---|
| ComfyUI alone | 11.60 / 11.57 |
| the second card, copies through system RAM (6.0 GB/s) | **19.55 / 19.54** |
| the second card through VRAMShare's CUDA layer (12.9 GB/s) | 11.85 / 11.85 |
| the same, PyTorch's native allocator (`--disable-cuda-malloc`, 13.4 GB/s) | 11.60 / 11.61 |

With the third RTX 3090 (behind the chipset) as well, 32 GB of RAM ran as fast as 121 GB:
[the three-card report](ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090_rtx3090-chipset.md).

**On the way:** PyTorch's copy between cards runs on the source card, which cannot write into ComfyUI's buffers on the
working card: the working card reads instead. The second card fell to PCIe Gen1 about 18 s after its own last work,
since serving reads is not work for it: 3.5 s per step instead of 1.1, until a one-element kernel kept it awake. The
first image came out black once: a copy raced ComfyUI's file reader.

**Not tested:** NVIDIA's stock driver itself (CUDA P2P was switched off through the layer instead), a working card
smaller than 24 GB, video models, other ComfyUI versions; ComfyUI-MultiGPU's DisTorch2, which keeps part of a model on a second NVIDIA card for models
loaded through its own nodes.

VRAMShare's report of this machine, with what else ran on it: [ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090.md](https://github.com/Cinderella-Man/vramshare/blob/main/reports/ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090.md).
