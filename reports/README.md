# Reports

Every machine this package ran on, one file each, successes and failures alike. The file name says the hardware:
`<cpu>_<board>_<card>_<card>.md`, with where a card sits as a suffix when it is not on the CPU's lanes (`-chipset`).

| Cards | Machine | Result | Source |
|---|---|---|---|
| 3x RTX 3090 (one behind the chipset) | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA | works: 1.4-2.3x per image with 16-32 GB of RAM against ComfyUI at its best (its own multi-card options were slower), level with RAM to spare | [my test machine](ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090_rtx3090-chipset.md), 2026-12-17 |
| Radeon RX 6800 XT + RTX 3090 (behind the chipset) | Ryzen 9 3900X, MSI MPG B550 GAMING PLUS | works with limits: 6-12 % faster per image with 8-16 GB of RAM, 1.2-1.4x with a disk as slow as a SATA SSD, level with RAM to spare; the 3090's x4 slot caps everything | [my test machine](ryzen9-3900x_msi-mpg-b550-gaming-plus_rx6800xt_rtx3090-chipset.md), 2026-12-17 |
| RTX 3090 + Radeon RX 6800 XT (behind the chipset) | Ryzen 9 3900X, MSI MPG B550 GAMING PLUS | works, no gain: the Radeon behind the chipset is slower than RAM and the NVMe (14-34 % slower with it; 1.75x faster only at a hard disk's speed); 0.3.0 leaves it out unless the model is on a hard disk, level | [my test machine](ryzen9-3900x_msi-mpg-b550-gaming-plus_rtx3090_rx6800xt-chipset.md), 2026-12-17 |
| RTX 3090 + Radeon RX 6800 XT, both in CPU slots | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA | works: 4.2x per image with 8 GB of RAM, 3.9x with 12 GB, 1.46x with 16 GB, 2.4x with 32 GB and a new prompt each image, level with RAM to spare (0.3.1) | [my test machine](ryzen9-5900x_gigabyte-x570-aorus-ultra_rtx3090_rx6800xt.md), 2026-12-17 |

Yours goes here too: open an [issue](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload/issues) with your cards, board,
RAM, ComfyUI version and the package's two log lines.
