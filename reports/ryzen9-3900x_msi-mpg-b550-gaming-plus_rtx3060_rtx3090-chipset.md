# RTX 3060 + RTX 3090, MSI MPG B550 GAMING PLUS, the 3090 behind the chipset (works, no gain)

**In short:** ComfyUI on an RTX 3060 12 GB, with an RTX 3090 24 GB beside it behind the chipset, on NVIDIA's own
driver (no CUDA P2P between GeForce cards), the copies between them through
[VRAMShare](https://github.com/Cinderella-Man/vramshare)'s CUDA layer. The 3090 copies into the 3060 at 3.3 GB/s on
an idle machine, and at about 1.5 GB/s while ComfyUI works, slower than this machine's NVMe hands ComfyUI the same
weights (3.4-3.8 GB/s). With MiniMax H3, 0.4.1 still used the 3090 and was **1.9-3.2x slower than ComfyUI alone**
(58 s per image against 22.9 s with 32 GB of RAM, 164 s against 52 s with 16 GB). 0.4.2 leaves such a card out and is
level with ComfyUI alone in every row. ComfyUI's own way to use the second card (its Select CLIP Device node: the text
encoder on the 3090) was no faster either. Every image pixel for pixel the same as ComfyUI alone's.

| | |
|---|---|
| Result | works, no gain: the 3090 behind this chipset is slower than the NVMe, so 0.4.2 leaves it out (0.4.1 was 1.9-3.2x slower) |
| CPU | AMD Ryzen 9 3900X, one socket |
| Board | MSI MPG B550 GAMING PLUS (AMD B550 chipset), BIOS 1.E0; IOMMU in passthrough (`iommu=pt`) |
| Cards | RTX 3060 12 GB, ComfyUI's card, in the CPU's x16 slot (PCIe 4.0 x16); RTX 3090 24 GB behind the chipset (PCIe 3.0 x4), power limit 250 W |
| Switches, splitters, cables | none |
| Software | Ubuntu 26.04.1, kernel 7.0.0-48; NVIDIA's closed 580.178.04 with VRAMShare's `nvidia-drm` (`peer_vidmem_dmabuf=1`) and its CUDA layer (from its main branch, 2026-12-18; `LD_LIBRARY_PATH`, `VRAMSHARE_CUDA_IPC=1`, ComfyUI's `--disable-cuda-malloc`, as [Cards without CUDA P2P](../README.md#cards-without-cuda-p2p) says); ComfyUI v0.49.0 (dynamic VRAM), PyTorch 2.14.1 (CUDA 13.0), started with `--default-device 1`; ComfyUI-GPU-Offload 0.4.1 and 0.4.2's code; 32 GB of RAM, the models on a Samsung 980 PRO NVMe |
| Who, when | my test machine, 2026-12-18 |

**The CUDA layer on this pair** (VRAMShare's `tools/cuda-layer/check.sh`): memory sharing and `cudaIpc` both ways,
10 rounds of 64 MiB each, 0 wrong; copies 3090 -> 3060, 1.5 GB checked, 0 wrong, 3.3 GB/s through the layer against
2.8 GB/s for NVIDIA's own copy through system RAM. Without the layer the package cannot use the 3090 at all ("copy
cuda:1 -> cuda:0 failed: invalid argument"; it leaves the card out, and ComfyUI runs as it does alone: 22.45 s).

**Result:** ComfyUI, MiniMax H3 text to image (an int8 fine-tune of 34 GB, the int8 Qwen3-VL 32B text encoder of
27 GB), 10 steps at 1024x1024, ComfyUI held to the RAM shown by a memory cgroup, the page cache dropped before each row,
ComfyUI started anew for each row. Seconds per image, images 2-4, and what was read from the disk per image:

| | ComfyUI alone | ComfyUI alone, the text encoder on the 3090 | 0.4.1 | 0.4.2 |
|---|---|---|---|---|
| 32 GB of RAM, the same prompt | 22.94 / 22.73 / 22.86, 9.0 GB read | 22.96 / 22.85 / 22.91 | 57.63 / 59.73 / 59.73, nothing read: 2.6x slower | **22.64 / 22.65 / 22.62**, 8.4 GB read |
| 32 GB, a new prompt each image | 42.74 / 43.89 / 44.26, 62-64 GB read | 51.24 / 49.72 / 57.11 | 80.69 / 80.51 / 80.73: 1.9x slower | **43.32 / 43.32 / 43.55**, 62 GB read |
| 16 GB of RAM, the same prompt | 52.00 / 51.92 / 52.03, 175 GB read | 63.82 / 63.59 / 63.61 | 161.97 / 165.96 / 165.59, nothing read: 3.2x slower | **52.80 / 52.81 / 52.84**, 177 GB read |

The first image after ComfyUI starts: 44.1 s alone, 73.9 s with 0.4.1, 46.6 s with 0.4.2 (32 GB, the same prompt).

**Why 0.4.1 was slower:** the 3060 holds 12 GB of a 34 GB model, and ComfyUI pins only part of the rest in RAM (18.7 GB
with 32 GB of RAM, 6.5 GB with 16 GB). The remainder it reads from the model file again at every step. 0.4.1 took those
reads for copies for model switches, kept them on the 3090 and fed every step from there: 5 GB per step with 32 GB of
RAM, 17.6 GB with 16 GB, from a card that handed them over at about 1.5 GB/s while the 3060 also took ComfyUI's own
copies. Steps took 4.4 s instead of 1.3 (15.2 instead of 4.2 with 16 GB). With a 24 GB working card the rest fits
the pinned RAM, which is why the earlier machines did not show it. With the add-on off, VRAMShare's layer loaded
costs nothing (22.64-22.70 s), nor does `--disable-cuda-malloc` alone (22.63-22.66 s).

**What 0.4.2 does:** it times its copies from each other card with CUDA events while ComfyUI works, and compares them
with ComfyUI's own reads of the model file. A card much slower than system RAM keeps copies (for model switches, and
weights read at every step) only while it hands them over faster than the file; otherwise ComfyUI reads them itself
and the card's copies are freed. Here the 3090 lost at once (3.3 GB/s against 3.8 GB/s from the file). On the X570
machine the chipset RTX 3090 (real CUDA P2P) handed its copies over at 6.5 GB/s while ComfyUI worked (152 GB timed),
against 1.8 GB/s from its encrypted NVMe, so it keeps them, and its rows are unchanged with 0.4.2: 14.52 s per image with 16 GB of RAM (0.4.1 14.52-14.53, ComfyUI alone 17.2), 18.86-18.87
s with three cards and a new prompt each image (0.4.1 18.87, alone 41.6), 11.55-11.63 s with three cards and 16 GB.

**On the way:** 0.4.1's log said "its copies go through system RAM" for the 3090 here, while VRAMShare's layer carried
them; 0.4.2 says "VRAMShare's CUDA layer carries its copies" when the layer is loaded.

**Not tested:** the 3090 in a CPU slot beside the 3060 (this board has one); the model file on a SATA SSD or a hard
disk, where the 3090 would be faster than the disk; this pair with CUDA P2P (the P2P guide's patched driver); smaller
models.
