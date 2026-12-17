# Three RTX 3090s, X570, one card behind the chipset (works)

**In short:** MiniMax H3 (a 34 GB model with a 27 GB text encoder) on one RTX 3090, with the other two holding what
does not fit: up to 2.2 times as fast per image when RAM is short (16-32 GB), as fast as RAM when there is RAM to
spare. Every image the same as ComfyUI's own.

| | |
|---|---|
| Result | works |
| CPU | Ryzen 9 5900X, one socket |
| Board | Gigabyte X570 AORUS ULTRA (X570 chipset) |
| Cards | RTX 3090 24 GB (ComfyUI's card), CPU lanes, PCIe 4.0 x8; RTX 3090 24 GB, CPU lanes, PCIe 4.0 x8; RTX 3090 24 GB, behind the chipset, PCIe 4.0 x4. Power limit 250 W each |
| Switches, splitters, cables | none |
| Software | Ubuntu 26.04, kernel 7.0, NVIDIA 620.73.04 with the P2P guide's patch (CUDA P2P on every pair), ComfyUI v0.49.0, PyTorch 2.14.1 (CUDA 13.0); 121 GB of RAM, less through a memory cgroup |
| Who, when | my test machine, 2026-12-17 |

**Result:** MiniMax H3, 10 steps at 1024x1024, seconds per image once running
([all numbers](../docs/results.md)):

- 16 GB of RAM, the same prompt: 17.0 s alone, 11.4 s with one other card (1.5x).
- 32 GB of RAM, a new prompt each image: 41.3 s alone, 36.6 s with one other card, 18.6-20.7 s with two (2.2x), as
  fast as 121 GB of RAM (19.2-19.6 s).
- 16 GB of RAM, a new prompt each image: 52.1 s alone, 36.0 s with one other card, 24.8-26.1 s with two (2.1x).
- 121 GB of RAM: the same as ComfyUI alone (11.6 s; 19.2 s with a new prompt each image).
- CUDA P2P switched off through VRAMShare's CUDA layer: 19.5 s with the copies through system RAM, 11.6 s through
  the layer, 11.6 s alone.

**On the way:** the first version slowed down after the first image (the other card fell asleep), made one black
image (a copy raced ComfyUI's file reader) and put per-step weights on the chipset card; all fixed before 0.1.0
([how it went](../docs/results.md#on-the-way)).

**Not tested:** NVIDIA's own driver itself, a working card smaller than 24 GB (simulated with a process holding
12 GB), video models, other ComfyUI versions.
