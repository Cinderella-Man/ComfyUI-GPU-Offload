# Radeon RX 6800 XT + RTX 3090, B550, the 3090 behind the chipset (works with limits)

**In short:** ComfyUI on the RTX 3090, the Radeon RX 6800 XT holding what does not fit, through VRAMShare's park
library. The Radeon writes the weights into the 3090 at 2.9 GB/s. MiniMax H3: 8 % faster per image with 16 GB of RAM,
level or 3 % slower with more. The 3090 sits in a PCIe 3.0 x4 slot behind the chipset, which caps every copy into it,
from RAM too. Every image the same as ComfyUI's own.

| | |
|---|---|
| Result | works with limits |
| CPU | Ryzen 9 3900X, one socket |
| Board | MSI MPG B550 GAMING PLUS (B550 chipset) |
| Cards | Radeon RX 6800 XT 16 GB, CPU slot, PCIe 4.0 x16; RTX 3090 24 GB (ComfyUI's card), behind the chipset, PCIe 3.0 x4, power limit 250 W |
| Switches, splitters, cables | none |
| Software | Ubuntu 26.04.1, kernel 7.0; NVIDIA 580.178.04 (closed) with VRAMShare's `nvidia-drm`; amdgpu with VRAMShare's `amdgpu_nv_peer`; ComfyUI v0.49.0, PyTorch 2.14.1; ComfyUI-GPU-Offload 0.2.0; 32 GB of RAM, a Samsung 980 PRO NVMe |
| Who, when | my test machine, 2026-12-17 |

**Result:** MiniMax H3, 10 steps at 1024x1024, seconds per image ([all numbers](../docs/results.md#an-amd-radeon-beside-an-rtx-3090)):

- 16 GB of RAM: 42.6 s alone, 39.2-39.5 s with the Radeon (8 % faster), nothing read from disk instead of 9.8 GB per image.
- 16 GB of RAM, a new prompt each image: 62.8 s alone, 58.1 s with the Radeon (8 % faster).
- 24 GB of RAM: 38.1 s alone, 39.3 s with the Radeon (3 % slower); with a new prompt each image, 58.3 s either way.

**On the way:** with NVIDIA's own `nvidia-drm` the 3090 had to read the Radeon itself, at 0.55 GB/s across the
chipset; VRAMShare's `nvidia-drm` lets the Radeon write instead, five times as fast.

**Not tested:** the 3090 in the CPU slot with the Radeon behind the chipset; two Radeons; video models.
