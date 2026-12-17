# Radeon RX 6800 XT + RTX 3090, B550, the 3090 behind the chipset (works with limits)

**In short:** ComfyUI on the RTX 3090, the Radeon RX 6800 XT holding what does not fit, through VRAMShare's park
library. MiniMax H3 (a 34 GB model, a 27 GB text encoder): with 8-16 GB of RAM 6-12 % faster per image, with little or
nothing read from disk; with a disk as slow as a SATA SSD, 1.2-1.4x faster; with RAM to spare, level (RAM first,
0.3.0's default); a model that fits the 3090, no change. The 3090 sits in a PCIe 3.0 x4 slot behind the chipset, which
caps every copy into it, from RAM too. Every image the same as ComfyUI's own.

| | |
|---|---|
| Result | works with limits |
| CPU | Ryzen 9 3900X, one socket |
| Board | MSI MPG B550 GAMING PLUS (B550 chipset) |
| Cards | Radeon RX 6800 XT 16 GB, CPU slot, PCIe 4.0 x16; RTX 3090 24 GB (ComfyUI's card), behind the chipset, PCIe 3.0 x4, power limit 250 W |
| Switches, splitters, cables | none |
| Software | Ubuntu 26.04.1, kernel 7.0; NVIDIA 580.178.04 (closed) with VRAMShare's `nvidia-drm`; amdgpu with VRAMShare's `amdgpu_nv_peer`; ComfyUI v0.49.0, PyTorch 2.14.1; ComfyUI-GPU-Offload 0.2.0 (RAM-first rows set by hand, 0.3.0's default); 32 GB of RAM, a Samsung 980 PRO NVMe |
| Who, when | my test machine, 2026-12-17 |

**Result:** MiniMax H3, 10 steps at 1024x1024, seconds per image ([all numbers](../docs/results.md#an-rtx-3090-with-a-radeon-rx-6800-xt)):

- 16 GB of RAM: 42.2 s alone, 39.1 s with the Radeon (7 % faster), nothing read from disk instead of 9.8 GB per image.
- 12 GB: 43.7 s alone, 38.6 s with RAM first (12 % faster); 8 GB: 43.6 s alone (79 GB read per image), 39.7 s.
- A disk held to 500 MB/s, 16 GB: 55.9 s alone, 39.3 s with the Radeon first (1.42x); a new prompt each image 160.0
  against 133.6 s (1.2x).
- 24 GB: 37.6 s alone, 38.2 s with RAM first (level), 39.1 s with the Radeon first (4 % slower).
- Qwen Image on a 12 GB card: 57.7 s alone, 58.1 s RAM first, 62.4 s the Radeon first; a model that fits: 29.05 s
  either way.

**On the way:** with NVIDIA's own `nvidia-drm` the 3090 had to read the Radeon itself, at 0.55 GB/s across the
chipset; VRAMShare's `nvidia-drm` lets the Radeon write instead, five times as fast.

**Not tested:** the 3090 in the CPU slot with the Radeon behind the chipset; two Radeons; video models.
