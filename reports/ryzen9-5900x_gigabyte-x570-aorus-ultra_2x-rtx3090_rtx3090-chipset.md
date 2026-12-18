# Three RTX 3090s, Gigabyte X570 AORUS ULTRA: ComfyUI keeps what does not fit one card on the other two (works)

**In short:** [ComfyUI-GPU-Offload](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload) with both other cards holding
what does not fit the one ComfyUI runs on. MiniMax H3 (a 34 GB model, a 27 GB text encoder), a new prompt for each
image, so the text encoder and the model push each other off the card every time: with 32 GB of RAM, 43 s per image
for ComfyUI at its best (one card: its own options to put the text encoder and the VAE on the other cards took 57-65
s), 18.6 s with the two other cards, as fast as the same machine with 121 GB of RAM; with 16 GB, 53 s against 27 s.
Every image pixel for pixel the same as ComfyUI's own. The one-card runs and the setup:
[the two-card report](ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090.md).

| | |
|---|---|
| Result | works |
| CPU | AMD Ryzen 9 5900X, one socket |
| Board | Gigabyte X570 AORUS ULTRA (AMD X570 chipset) |
| Cards | RTX 3090 running ComfyUI (CPU lanes, PCIe 4.0 x8); RTX 3090 (CPU lanes, x8) and RTX 3090 (behind the chipset, PCIe 4.0 x4) holding the rest; power limit 250 W each |
| Software | the P2P guide's patched 620.73.04 (CUDA P2P), ComfyUI v0.49.0, ComfyUI-GPU-Offload 0.1.0 and 0.2.0 |
| Switches, splitters, cables | none |
| Who, when | 2026-12-17 |

**Result** (MiniMax H3, 10 steps at 1024x1024, a new prompt each image, seconds per image after the first):

| RAM | ComfyUI alone | Two other cards | Disk read per image |
|---|---|---|---|
| 32 GB | 41.24 / 41.37 | **20.71 / 19.78 / 18.55** (again with 0.1.0: 21.09 / 19.78 / 18.42) | 49.6 GB alone, 0 with the cards |
| 16 GB | 51.87 / 52.16 / 52.16 | **25.34 / 26.08 / 24.78** | 62.9 GB alone, 17.1 GB with the cards |
| 121 GB, for comparison | 19.59 / 19.22 / 19.61 | | 0 |

**Every side at its best, 6 images per row (again 2026-12-17, 0.2.0; the median of the images after the first):**

| RAM | ComfyUI, one card | ComfyUI, text encoder on the x8 card, VAE on the chipset card | The package, two other cards |
|---|---|---|---|
| 32 GB | **43.16**, 49.6 GB read | 56.71, 88.0 GB read | **18.55** (18.40-21.06), 0 GB |
| 16 GB | **52.68**, 62.9 GB read | 110.42, 63.0 GB read | **26.55** (25.15-26.56), 17.1 GB |

ComfyUI's text encoder alone on the x8 card was slower still (65.34 s at 32 GB). The package with the text encoder on
the chipset card through ComfyUI's own node and the rest on the x8 card: 19.26 s at 32 GB, 105.92 s at 16 GB.

The x8 card holds the 15 GB copied in at every step; the chipset card and the rest of the x8 card hold 32 GB of the
weights that come back after each switch, which ComfyUI would otherwise read from the model file again.

**On the way:** at first the per-step weights landed half on the chipset card, which feeds at 6.6 GB/s against 13.3
from the x8 card: sampling fell from 1.54 to 1.01 steps per second until the package put them on the faster card first.

**Not tested:** NVIDIA's stock driver itself, video models, other ComfyUI versions; ComfyUI-MultiGPU's DisTorch2, which keeps part of a model on a second NVIDIA card for models
loaded through its own nodes.

VRAMShare's report of this machine, with what else ran on it: [ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090_rtx3090-chipset.md](https://github.com/Cinderella-Man/vramshare/blob/main/reports/ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090_rtx3090-chipset.md).
