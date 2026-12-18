# Reports

Every machine this package ran on, one file each, successes and failures alike. The file name says the hardware:
`<cpu>_<board>_<card>_<card>.md`, with where a card sits as a suffix when it is not on the CPU's lanes (`-chipset`).

| Cards | Machine | Result | Source |
|---|---|---|---|
| RTX 3090 + Radeon RX 6800 XT, both in CPU slots | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA | works: 4.0x per image with 12 GB of RAM (11.9 s against 39-112 s), 3.2x with 8 GB, as fast as 24 GB with 16 GB, 1.25x with a new prompt each image (0.4.0); level with RAM to spare; the other way round (ComfyUI on the Radeon, the 3090 holding) works too | [my test machine](ryzen9-5900x_gigabyte-x570-aorus-ultra_rtx3090_rx6800xt.md), 2026-12-17/18 |
| 2x RTX 3090, both in CPU slots | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA | works: 1.5x per image with 16 GB of RAM against ComfyUI at its best (11.5 s against 17-36 s), nothing read from disk; level with RAM to spare; without CUDA P2P level again through VRAMShare's CUDA layer | [my test machine](ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090.md), 2026-12-17 |
| 3x RTX 3090 (one behind the chipset) | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA | works: 2.3x per image with 32 GB of RAM and a new prompt each image (18.6 s against 43 s), as fast as 121 GB; 2.0x with 16 GB; ComfyUI's own multi-card options were slower | [my test machine](ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090_rtx3090-chipset.md), 2026-12-17 |
| Radeon RX 6800 XT + RTX 3090 (behind the chipset) | Ryzen 9 3900X, MSI MPG B550 GAMING PLUS | works with limits: 6-12 % faster per image with 8-16 GB of RAM, 1.2-1.4x with a disk as slow as a SATA SSD, level with RAM to spare; the 3090's x4 slot caps everything | [my test machine](ryzen9-3900x_msi-mpg-b550-gaming-plus_rx6800xt_rtx3090-chipset.md), 2026-12-17 |
| RTX 3090 + Radeon RX 6800 XT (behind the chipset) | Ryzen 9 3900X, MSI MPG B550 GAMING PLUS | works, no gain: the Radeon behind the chipset is slower than RAM and the NVMe (14-34 % slower with it; 1.75x faster only at a hard disk's speed); since 0.3.0 the package leaves it out unless the model is on a hard disk, level | [my test machine](ryzen9-3900x_msi-mpg-b550-gaming-plus_rtx3090_rx6800xt-chipset.md), 2026-12-17 |
| Tesla P100 + Arc B580, both in CPU slots | Ryzen 5 5500, MSI X470 GAMING PLUS | works: the B580 holds 11 GB of an image model too big for the P100, every image the same; up to 14 % faster after a prompt change, level otherwise (the P100's compute sets the pace) | [report](ryzen5-5500_msi-x470-gaming-plus_arc-b580_tesla-p100.md), a reader's machine lent to me ([VRAMShare issue 6](https://github.com/Cinderella-Man/vramshare/issues/6)), 2026-12-18 |

Yours goes here too: open an [issue](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload/issues) with your cards, board,
RAM, ComfyUI version and the package's two log lines.
