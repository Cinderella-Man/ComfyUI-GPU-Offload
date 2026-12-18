# Tesla P100 + Arc B580, MSI X470 GAMING PLUS, both in slots wired to the CPU (works)

**In short:** ComfyUI on the Tesla P100 (16 GB), with the Intel Arc B580 holding the part of an image model that does
not fit the P100, through VRAMShare's park library and its module for Intel's driver (`xe_nv_peer`). The B580 holds 11
GB of Chroma1-HD, every image the same as ComfyUI's own; up to 14 % faster after a prompt change and level otherwise,
because the P100's own compute sets the pace.

| | |
|---|---|
| Result | works: the B580 keeps part of a model ComfyUI runs on the P100, every image the same |
| CPU | AMD Ryzen 5 5500 (Zen 3, "Cezanne"; 6 cores / 12 threads, up to 4.27 GHz, 16 MiB L3, AVX2, no AVX-512; PCIe 3.0 only), one socket; microcode `0xa500014` |
| Board | MSI X470 GAMING PLUS (MS-7B79, board revision 2.0), AMD X470 chipset ("400 Series"); BIOS A.M7, 2025-08-28 |
| Memory | 20 GB DDR4-2400 in four mixed sticks (three Crucial `CT4G4DFS8266` 4 GB, one Samsung `M378A1K43BB2-CRC` 8 GB); 19.4 GB visible |
| Cards | **Tesla P100 PCIe 16 GB** (GP100, `10de:15f8`, subsystem `10de:118f`, vBIOS 86.00.4D.00.01), passively cooled, a case fan (`SYS_FAN4`) blows on it; CPU root port `00:01.1`, PCIe 3.0 x8 (the card does x16); memory window (BAR1) 16 GB, the whole card. **Arc B580 12 GB** (BMG-G21, `8086:e20b`, Intel's own card, subsystem `8086:1100`, stepping B0); CPU root port `00:01.2`, PCIe 3.0 x8 to the card's own switch (upstream port `8086:e2ff`, its links inside the card show 2.5 GT/s x1, as Arc cards do); Resizable BAR on: BAR2 16 GB, all 12 GB of memory CPU-visible |
| Switches, splitters, cables | none outside the cards (the B580's own switch: upstream `12:00.0`, GPU behind `13:01.0`, audio behind `13:02.0`); the CPU's 16 lanes split x8 / x8 between the two slots |
| IOMMU | AMD-Vi on; `iommu=pt` set for the tests; each card in its own group (P100 group 10; B580 group 14) |
| Storage | one 750 GB SATA laptop hard disk (Hitachi `HTS54757`); models read from a USB 3.0 stick |
| Software | Ubuntu 26.04.1, kernel 7.0.0-48; NVIDIA 580.196.07 (DKMS) with VRAMShare's `nvidia-drm` (`peer_vidmem_dmabuf=1`); B580 on `xe` (DMC 2.6, GuC 70.58.0, HuC 8.2.10), Mesa 26.2.4 (ANV), Level Zero `libze-intel-gpu1` 26.05, oneAPI DPC++ 2026.2; CUDA 12.4 (Ubuntu's) with g++-13; PyTorch 2.14.1+cu126 (P100) and 2.16.0+xpu (B580); llama.cpp `e0c489147` with Cinderella-Man/patches; `xe_nv_peer` loaded for the tests that need it; Secure Boot off |
| Who, when | a reader's machine ([VRAMShare issue 6](https://github.com/Cinderella-Man/vramshare/issues/6)), lent to me; I ran everything over SSH, 2026-12-17/18. The same machine later with the Arc B580 behind the chipset: [its report](https://github.com/Cinderella-Man/vramshare/blob/main/reports/ryzen5-5500_msi-x470-gaming-plus_tesla-p100_arc-b580-chipset.md) |

**Result:**

Chroma1-HD (a Flux-based image model; its file is 17.8 GB of bf16 weights, more than the P100's 16 GB) in ComfyUI
v0.49.0 on the P100: 768x768, 12 steps, cfg 4 with a negative prompt, euler. With
[ComfyUI-GPU-Offload](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload) and VRAMShare's park library, the B580
holds what ComfyUI would otherwise keep in system RAM: **11.3 GB of the model** (the B580's own count of the ComfyUI
process's video memory), with `xe_nv_peer` loaded. **Every image was pixel for pixel the same** as ComfyUI's alone
(6 compared).

| Seconds per image | ComfyUI alone | With the B580 |
|---|---|---|
| The first image after ComfyUI starts (nothing in the page cache) | 430-437 | 442-533 |
| The same prompt again | 159.8 | **153.9** (4 % faster) |
| A new prompt: the next image | 239.4 (7.7 GB read from the disk) | **205.9** (4.5 GB; 14 % faster) |
| A new prompt: the image after | 152.2 (nothing read) | 154.8 (0.1 GB; level) |

- **ComfyUI's defaults do not run this model on this machine, with or without the B580**: the kernel killed ComfyUI
  for lack of memory while it loaded. With the model file on a hard disk, ComfyUI keeps the whole model in RAM
  (17 GB, plus the text encoder's 4.5 GB, against 18 GB). ComfyUI's own `--fast-disk` (read the model from its file,
  no copy in RAM) makes it run; every row above uses it, on both sides.
- **Why the B580 adds so little here:** the P100 computes a step in 12.4 s either way (it has no bf16, so ComfyUI
  computes in fp32), which hides the copies, and once the model is loaded the 18 GB of RAM keeps what the P100 cannot
  hold in the page cache. The B580 saves reads from the hard disk after a prompt change, when the text encoder pushes
  part of the model off the P100.
- **Two fixes were needed:** the park library took only AMD cards, and the package read the other card's free memory
  from amdgpu's counters, so an Intel card looked full after its first gigabyte.

**Not tested:** the same cards with the B580 behind the chipset, other image models, a faster disk.

VRAMShare's report of this machine, with what else ran on it: [ryzen5-5500_msi-x470-gaming-plus_arc-b580_tesla-p100.md](https://github.com/Cinderella-Man/vramshare/blob/main/reports/ryzen5-5500_msi-x470-gaming-plus_arc-b580_tesla-p100.md).
