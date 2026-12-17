# Reports

Every machine this package ran on, one file each, successes and failures alike. The file name says the hardware:
`<cpu>_<board>_<card>_<card>.md`, with where a card sits as a suffix when it is not on the CPU's lanes (`-chipset`).

| Cards | Machine | Result | Source |
|---|---|---|---|
| 3x RTX 3090 (one behind the chipset) | Ryzen 9 5900X, Gigabyte X570 AORUS ULTRA | works: up to 2.2x per image with 16-32 GB of RAM, level with RAM to spare | [my test machine](ryzen9-5900x_gigabyte-x570-aorus-ultra_2x-rtx3090_rtx3090-chipset.md), 2026-12-17 |
| Radeon RX 6800 XT + RTX 3090 (behind the chipset) | Ryzen 9 3900X, MSI MPG B550 GAMING PLUS | works with limits: 8 % faster per image with 16 GB of RAM, level or 3 % slower with more; the 3090's x4 slot caps everything | [my test machine](ryzen9-3900x_msi-mpg-b550-gaming-plus_rx6800xt_rtx3090-chipset.md), 2026-12-17 |

Yours goes here too: open an [issue](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload/issues) with your cards, board,
RAM, ComfyUI version and the package's two log lines.
