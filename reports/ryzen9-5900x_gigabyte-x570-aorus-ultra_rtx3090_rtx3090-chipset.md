# RTX 3090 + RTX 3090, Gigabyte X570 AORUS ULTRA, the second behind the chipset (works)

**In short:** two RTX 3090s with CUDA P2P (the P2P guide's patched driver), one in a CPU slot and one behind the chipset
(PCIe 4.0 x4). The chipset card copies into the CPU-slot card at 6.6 GB/s, half of what system RAM gives it (13.4), so
it takes none of the copies made at every step, only the copies for model switches; that alone saves the disk reads.
MiniMax H3 with ComfyUI on the CPU-slot card: with 16 GB of RAM 14.5 s per image against 17.2 s for ComfyUI alone
(1.19x), with 32 GB and a new prompt each image 29.3 s against 41.6 s (1.4x). ComfyUI on the chipset card, the other
card holding: 5 % faster (24.3 s against 25.7 s with 16 GB), because the CPU-slot card writes into it at only 3.6 GB/s.
ComfyUI-MultiGPU's DisTorch2, the other way to keep part of a model on a second card, splits a model only with ComfyUI's
legacy loader; there, with all 121 GB of RAM, it took 54-55 s per image against 11.6 s for ComfyUI alone. Every image
identical to ComfyUI alone's.

| | |
|---|---|
| Result | works: faster when RAM is short |
| CPU | AMD Ryzen 9 5900X, one socket |
| Board | Gigabyte X570 AORUS ULTRA (AMD X570 chipset); IOMMU in passthrough (`iommu=pt`) |
| Cards | RTX 3090 24 GB in the first CPU slot (PCIe 4.0 x8); RTX 3090 24 GB behind the chipset (PCIe 4.0 x4); power limit 250 W each. A Radeon RX 6800 XT in the second CPU slot, left out of these rows (`GPU_OFFLOAD_AMD` empty) |
| Switches, splitters, cables | none |
| Software | Ubuntu 26.04, kernel 7.0.0-48; NVIDIA 620.73.04 (open) with the P2P guide's patch: CUDA P2P between the 3090s; ComfyUI v0.49.0 (dynamic VRAM, comfy-aimdo 0.6.2), PyTorch 2.14.1 (CUDA 13.0); ComfyUI-GPU-Offload 0.4.0 and 0.4.1's code; ComfyUI-MultiGPU at its last commit (`37a73fe`, archived) for the DisTorch2 rows; the models on a Crucial P3 (PCIe 3.0 NVMe) under LUKS and LVM |
| Who, when | my test machine, 2026-12-18 |

**Result:** ComfyUI, MiniMax H3 text to image (an int8 fine-tune of 34 GB, the int8 Qwen3-VL 32B text encoder of
27 GB), 10 steps at 1024x1024, ComfyUI held to the RAM shown by a memory cgroup, the page cache dropped before each row.
Seconds per image after the first:

| ComfyUI on the CPU-slot 3090 | ComfyUI alone | The chipset 3090 holding |
|---|---|---|
| 16 GB of RAM | 17.35 / 17.14 / 17.29, 9.8-10.0 GB read from disk per image | 16.26, then **14.53 / 14.52**, nothing read: 1.19x |
| 32 GB, a new prompt each image | 41.62 / 41.67 / 41.63, 49.6 GB read | 31.11, 30.12, **29.26**, 25.9 GB read: 1.4x |
| All 121 GB of RAM | 11.59 / 11.57, nothing read | 12.84, then 11.85: 2 % slower (the chipset card still holds 9.9 GB of copies for model switches, which RAM, holding the whole model file, would give faster) |

| ComfyUI on the chipset 3090 | ComfyUI alone | The CPU-slot 3090 holding |
|---|---|---|
| 16 GB of RAM | 25.72 / 25.64 / 25.68, 9.8 GB read per image | 25.15, then **24.39 / 24.31**, nothing read: 1.05x |

The chipset card holds 13.3 GB of copies for model switches with 16 GB of RAM, 23.9 GB with a new prompt each image.
ComfyUI on the chipset card is slower in every row: its first image took 150 s against 60 s on the CPU-slot card,
because its copies share the chipset's link with the NVMe.

**ComfyUI-MultiGPU's DisTorch2**, the other way to keep part of a model on a second NVIDIA card (its own loader nodes;
archived since September 2026). Its loaders read one value that ComfyUI v0.49.0 removed (`lowvram_available`); one
small file in `custom_nodes` gives it back, DisTorch2's own code untouched. DisTorch2 on the CPU-slot card, the
chipset card as its donor:

- With ComfyUI's dynamic VRAM, the default: DisTorch2 leaves the working card to it (its README says so), and its
  split is not applied. The donor held nothing (287 MiB used) with 8, 16 or 24 GB of the model assigned to it; 20.1 s
  per image with 16 GB of RAM (ComfyUI alone 17.2), 55.1 s with 32 GB and a new prompt each image (41.6).
- With ComfyUI's legacy loader (`--disable-dynamic-vram`), where its split works: that loader counts H3's text
  encoder at 48 GB and the image model at 62 GB. With 16 GB of RAM DisTorch2 ran out of memory in the text encoder;
  with all 121 GB of RAM and 16 or 22 GB of the image model on the donor, in the image model (it asks for at least
  40.5 GB elsewhere). With its byte mode, RAM as a third place (`cuda:0,18gb;cuda:1,22gb;cpu,*`, the way its README
  gives for a model bigger than the cards), it runs: **55.25 / 53.90 s per image**, every image identical to
  ComfyUI's. With the same 121 GB of RAM ComfyUI alone takes 11.59 / 11.57 s, ComfyUI's legacy loader alone 22.56 /
  22.31 s, and ComfyUI with this package 11.85 s.

**On the way:** ComfyUI-GPU-Offload's log said "ComfyUI keeps what does not fit, as without this package" for a slow
NVIDIA card that held the copies for model switches; 0.4.1 says what such a card holds.

**Not tested:** DisTorch2 with its donor on CPU lanes; the second 3090 on CPU lanes in this layout (the Radeon has that
slot; [two 3090s on CPU lanes, before it](ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090.md)); video; a model file on
a hard disk.