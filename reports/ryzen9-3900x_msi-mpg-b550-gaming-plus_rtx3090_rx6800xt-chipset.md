# RTX 3090 + Radeon RX 6800 XT, B550, the Radeon behind the chipset (works, no gain)

**In short:** the same two cards as [the other B550 report](ryzen9-3900x_msi-mpg-b550-gaming-plus_rx6800xt_rtx3090-chipset.md),
swapped: the RTX 3090 in the CPU's x16 slot, the Radeon RX 6800 XT behind the chipset. The Radeon writes into the 3090
at 3.2 GB/s, system RAM reaches it at 25 GB/s, and the NVMe keeps up with ComfyUI's reads: with the Radeon holding part
of MiniMax H3, ComfyUI got 14-34 % slower. 0.3.0 leaves a card this slow out (unless the model file is on a hard disk):
level with ComfyUI alone. Every image the same as ComfyUI's own.

| | |
|---|---|
| Result | works, no gain |
| CPU | Ryzen 9 3900X, one socket |
| Board | MSI MPG B550 GAMING PLUS (B550 chipset) |
| Cards | RTX 3090 24 GB (ComfyUI's card), CPU slot, PCIe 4.0 x16, power limit 250 W; Radeon RX 6800 XT 16 GB, behind the chipset, PCIe 3.0 x4 |
| Switches, splitters, cables | none |
| Software | Ubuntu 26.04.1, kernel 7.0; NVIDIA 580.178.04 (closed) with VRAMShare's `nvidia-drm`; amdgpu with VRAMShare's `amdgpu_nv_peer`; ComfyUI v0.49.0, PyTorch 2.14.1; ComfyUI-GPU-Offload 0.3.0; 32 GB of RAM, a Samsung 980 PRO NVMe |
| Who, when | my test machine, 2026-12-17 |

**Result:** MiniMax H3, 10 steps at 1024x1024, seconds per image ([all numbers](../docs/results.md#the-same-two-cards-swapped-the-3090-on-x16-the-radeon-behind-the-chipset)):

- 16 GB of RAM: 13.7 s alone; with the Radeon holding what RAM cannot, 18.4 s (34 % slower); the Radeon first 33.7 s;
  **0.3.0, which leaves the Radeon out: 13.7 s**.
- 12 GB: 20.2 s alone (61 GB read per image), 23.6 s with the Radeon; 8 GB: 24.6 s alone (79 GB read), 30.2 s.
- The disk held to 500 MB/s, 16 GB: 29.7 s alone, 33.9 s with the Radeon first, **30.1 s with 0.3.0**.
- The disk held to 200 MB/s (a hard disk's speed), 16 GB: 59.2 s alone, **33.9 s with the Radeon first (1.75x)**:
  the one case where the Radeon pays in this layout, and 0.3.0 uses it for a model file on a hard disk.
- 24 GB: 9.0 s either way.

**Not tested:** a real hard disk; both cards on the CPU's lanes; video models.
