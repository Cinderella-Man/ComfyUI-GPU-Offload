# RTX 3090 + Radeon RX 6800 XT, X570, both in slots wired to the CPU (works)

**In short:** ComfyUI on the RTX 3090, the Radeon RX 6800 XT holding what does not fit in RAM. Both cards sit in slots
wired to the CPU (x8/x8, PCIe 4.0), and the Radeon writes into the 3090 at 13.3 GB/s, as fast as RAM (13.4). MiniMax
H3: with 8 GB of RAM 17 s per image against 59 s for ComfyUI alone (3.4x), with 12 GB 16 s against 39-112 s, with
16 GB 7 % faster (2.4x with a SATA-SSD-speed disk); with RAM to spare up to 4 % slower. Every image the same as
ComfyUI's own.

| | |
|---|---|
| Result | works |
| CPU | Ryzen 9 5900X, one socket |
| Board | Gigabyte X570 AORUS ULTRA (X570 chipset) |
| Cards | RTX 3090 24 GB (ComfyUI's card) and Radeon RX 6800 XT 16 GB, each in a CPU slot (x8/x8, PCIe 4.0); a second RTX 3090 behind the chipset, hidden from ComfyUI (`--cuda-device`); 250 W |
| Switches, splitters, cables | none |
| Software | Ubuntu 26.04, kernel 7.0; NVIDIA 620.73.04 (open) with VRAMShare's `nvidia-drm`; amdgpu with VRAMShare's `amdgpu_nv_peer`; ComfyUI v0.49.0, PyTorch 2.14.1; ComfyUI-GPU-Offload 0.3.0 and 0.3.1; the models on a Crucial P3 (PCIe 3.0 NVMe) under disk encryption |
| Who, when | my test machine, 2026-12-17 |

**Result:** MiniMax H3, 10 steps at 1024x1024, seconds per image ([all numbers](../docs/results.md#the-same-two-cards-on-another-board-both-in-slots-wired-to-the-cpu)):

- **0.3.1** (the Radeon also holds the copies for model switches): 8 GB of RAM 58.7 s alone (96 GB read from disk per
  image), **14.1 s** with the Radeon (4.2x); 12 GB **12.1 s** (3.9x); 16 GB **11.8 s** (1.46x, as fast as 24 GB
  without the Radeon); 32 GB with a new prompt each image 41.8 s alone, **17.1 s** (2.4x); 24 GB level.
- 0.3.0: 8 GB of RAM: **17.0 s** with the Radeon (3.4x).
- 12 GB: 39-112 s alone (median 47.7), **16.2 s** steady.
- 16 GB: 17.3 s alone, 16.0 s (13.0 s with `GPU_OFFLOAD_RAM_FIRST=0`); the disk held to 500 MB/s: 30.6 s alone, **13.0 s**
  with the Radeon first, which the package picks by itself for a model file on a SATA disk or a hard disk.
- 24 GB: 11.6 s alone, 12.0 s (4 % slower); 32 GB with a new prompt each image: 41.8 s either way.

ComfyUI alone read this disk at up to 1.8 GB/s (its top through the encryption: 3.2 GB/s direct): on a faster disk
ComfyUI alone reads faster and the gains get smaller.

**Not tested:** an unencrypted or faster disk; video models.
