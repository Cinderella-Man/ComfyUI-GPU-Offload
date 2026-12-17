# ComfyUI-GPU-Offload

ComfyUI keeps the part of a model that does not fit your card in your other cards' memory instead of system RAM.
ComfyUI still runs on one card, and every model and every node uses it, with no change to your workflows.

- **What you get:** when your RAM is too small for the model, images come out up to twice as fast. MiniMax H3 (a
  34 GB model with a 27 GB text encoder) on one RTX 3090, 32 GB of RAM, a new prompt for each image: 41 s per image,
  19 s with two other cards holding the rest, as fast as the same machine with 121 GB of RAM. With RAM to spare it is
  as fast as RAM, not faster.
- **Who it is for:** ComfyUI on Linux with two or more cards, models that do not fit the card ComfyUI runs on, and
  16-32 GB of RAM. NVIDIA cards that can reach each other's memory directly (CUDA P2P) work as they are; GeForce cards
  on NVIDIA's own driver need [VRAMShare](https://github.com/Cinderella-Man/vramshare)'s CUDA layer. An AMD Radeon
  beside an NVIDIA card works through VRAMShare; two Radeons: written for, not tested yet.
- **What you need first:** ComfyUI v0.49.0 (the version I tested), two or more cards, and `git`.

This is experimental. I tested it on two machines: three RTX 3090s, and an RTX 3090 with a Radeon RX 6800 XT
([results](docs/results.md)). Every image it produced was pixel for pixel the same as ComfyUI's own.

## What it does for you

My tests, MiniMax H3 int8 on one RTX 3090 (250 W limit), 10 steps at 1024x1024, seconds per image once running:

| Your machine | ComfyUI alone | With this package |
|---|---|---|
| 16 GB of RAM, the same prompt again | 17 s, 10 GB read from disk per image | **11 s** (one other card), nothing read |
| 32 GB of RAM, a new prompt for each image | 41 s, 50 GB read from disk per image | 37 s (one other card); **19 s (two other cards)**, nothing read |
| 16 GB of RAM, a new prompt for each image | 52 s, 63 GB read from disk per image | 36 s (one other card); **25 s (two other cards)** |
| 121 GB of RAM | 11.6 s (the same prompt), 19 s (a new prompt each time) | the same |
| A Radeon RX 6800 XT holding the rest, 16 GB of RAM (the RTX 3090 in a slow PCIe 3.0 x4 slot) | 43 s | 39 s |

What does not get faster:

- **A machine with RAM to spare.** ComfyUI already keeps the rest in RAM then, and RAM and another card feed the card
  at the same speed: both copies cross the same slot.
- **The first image after ComfyUI starts.** The other cards are filled while it runs; it takes about as long as
  without this package.
- **A card in a slow slot.** A card behind the board's chipset (often PCIe x4) feeds half as fast. The package uses
  the fastest card first and puts on the slow one only what is needed once per model switch.
- **Cards without a direct path.** Without CUDA P2P, NVIDIA copies between cards through system RAM, at half the
  speed. Then this package makes ComfyUI slower when RAM is enough. See below.

## Will it work with your cards

| Your cards | This package |
|---|---|
| NVIDIA cards with CUDA P2P: two Tesla V100s, or GeForce cards on [the P2P guide](https://github.com/Cinderella-Man/how-to-enable-p2p-on-nvidia-gpus)'s patched driver | **works** as it is: three RTX 3090s (patched driver 620.73.04) |
| GeForce cards on NVIDIA's own driver, cards of different generations, any two cards on an Intel Core CPU | **works through VRAMShare's CUDA layer** ([below](#cards-without-cuda-p2p)). Tested by switching CUDA P2P off on my machine, not yet on NVIDIA's own driver |
| Two or more AMD Radeon cards (ROCm) | written for, **not tested**. ROCm lets Radeons reach each other directly when Resizable BAR is on |
| An NVIDIA card and an AMD Radeon card | **works through VRAMShare** ([below](#an-amd-radeon-beside-an-nvidia-card)): RTX 3090 with Radeon RX 6800 XT |
| One card | does nothing |

To see whether two of your cards reach each other directly, run this with the Python ComfyUI uses:

```bash
python -c "import torch; print(torch.cuda.can_device_access_peer(0, 1))"
```

`True`: this package works as it is. `False`: see [cards without CUDA P2P](#cards-without-cuda-p2p).

## Install

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/Cinderella-Man/ComfyUI-GPU-Offload
```

Then restart ComfyUI. Expected in ComfyUI's log:

```
ComfyUI-GPU-Offload 0.2.0: on; what does not fit the card goes to the other cards, 1024 MB kept free on each
```

The first time a model does not fit the card, one line per other card follows, with its speed and system RAM's:

```
ComfyUI-GPU-Offload: cuda:2 NVIDIA GeForce RTX 3090 -> cuda:0 at 13.3 GB/s, system RAM 13.4 GB/s
```

A card much slower than system RAM has no direct path to the working card, or sits in a slow slot.

ComfyUI runs on its first card. To pick another, start it with `--default-device 1` (not `--cuda-device 1`, which
hides the other cards from ComfyUI and from this package). Every other card is used for storage, and keeps working
for anything else you run on it; the package leaves 1 GB free on each.

## Settings

Environment variables, read when ComfyUI starts:

| Setting | What it does |
|---|---|
| `GPU_OFFLOAD=0` | off |
| `GPU_OFFLOAD_DEVICES=1,2` | the cards to use, as ComfyUI numbers them; default every card except the one ComfyUI runs on |
| `GPU_OFFLOAD_RESERVE_MB=1024` | memory left free on each of those cards |
| `GPU_OFFLOAD_REFILLS=0` | do not keep copies for model switches ([below](#model-switches)) |
| `GPU_OFFLOAD_AMD=<folder>` | also use an AMD Radeon card, through VRAMShare's park library ([below](#an-amd-radeon-beside-an-nvidia-card)) |

`http://127.0.0.1:8188/gpu-offload/stats` (ComfyUI's own address) shows what is kept on which card.

## Model switches

A workflow often uses two big models one after the other: a text encoder, then the image model. Each one pushes the
other off the card. ComfyUI then reads the weights back from the model file on disk at every switch, when RAM is too
small to keep them. This package keeps a copy of those weights on the other cards too, as long as there is room, and
refills the card from there. That is where the two-card numbers above come from. It gives way to the weights needed
at every step when room runs out.

## Cards without CUDA P2P

On NVIDIA's own driver, GeForce cards do not reach each other directly, and NVIDIA copies between them through system
RAM at about half the speed. [VRAMShare](https://github.com/Cinderella-Man/vramshare)'s CUDA layer carries those copies
card to card instead. Set VRAMShare up first (its guide, up to its copy test), build its CUDA layer
([its page](https://github.com/Cinderella-Man/vramshare/blob/main/docs/cuda-layer.md)), then start ComfyUI through it:

```bash
LD_LIBRARY_PATH=~/vramshare/tools/cuda-layer/lib VRAMSHARE_CUDA_IPC=1 python main.py --disable-cuda-malloc
```

`--disable-cuda-malloc` is the faster choice through the layer (level with RAM, against 2 % slower without it).
On my machine, with CUDA P2P switched off, H3 took 19.5 s per image with the copies through system RAM, 11.6 s
through the layer, and 11.6 s with ComfyUI alone.

## An AMD Radeon beside an NVIDIA card

ComfyUI runs on the NVIDIA card, and the Radeon holds what does not fit, through
[VRAMShare](https://github.com/Cinderella-Man/vramshare)'s park library: the Radeon's memory appears to CUDA as memory
of the NVIDIA card, and the Radeon writes each weight into it. Set VRAMShare up first: its AMD guide
([docs/amd.md](https://github.com/Cinderella-Man/vramshare/blob/main/docs/amd.md), steps 1 to 4, then "Park a model's
weights on the AMD card", steps 1 and 2) and its `nvidia-drm` option for the Radeon to write
([docs/guide.md](https://github.com/Cinderella-Man/vramshare/blob/main/docs/guide.md), steps 6 and 7). Then start
ComfyUI with the park library's folder:

```bash
GPU_OFFLOAD_AMD=~/vramshare/tools/amd/park python main.py
```

Expected in the log, the first time a model does not fit:

```
ComfyUI-GPU-Offload: amd AMD Radeon RX 6800 XT (RADV NAVI21) (it writes into the working card) -> cuda:0 at 2.9 GB/s, system RAM 2.7 GB/s
```

Without VRAMShare's `nvidia-drm` the NVIDIA card reads the Radeon instead, and the log says so. That is much slower
when either card is behind the chipset: 0.6-1.3 GB/s on my machine against 2.9, and twice the time per step. The Radeon holds only the weights needed at every step, not copies for model
switches, and gives its memory back only when ComfyUI frees everything (`/gpu-offload/free`). With ComfyUI's legacy
loader the Radeon is not used.

## If something does not match

- **`is not what this version expects; doing nothing`**: your ComfyUI changed one of the two functions this package
  replaces. ComfyUI runs as usual without it. Open an issue with your ComfyUI version.
- **A speed line far below system RAM's**: those two cards have no direct path, or one sits behind the chipset. Leave
  that card out with `GPU_OFFLOAD_DEVICES`, or see [cards without CUDA P2P](#cards-without-cuda-p2p).
- **Another program runs out of memory on one of the other cards**: raise `GPU_OFFLOAD_RESERVE_MB`.
- **Anything else**: start ComfyUI with `GPU_OFFLOAD=0`. If the problem stays, it is not this package.

## Undo

Delete the folder `ComfyUI/custom_nodes/ComfyUI-GPU-Offload` and restart ComfyUI. Nothing else is changed.

## More

- [docs/results.md](docs/results.md): every measurement, with the machine, the method and what was not tested.
- [docs/how-it-works.md](docs/how-it-works.md): how it works.
- [reports/](reports/README.md): every machine it ran on. Tell me how it went on yours in an
  [issue](https://github.com/Cinderella-Man/ComfyUI-GPU-Offload/issues): your cards, board, RAM, ComfyUI version, and
  the two log lines above.

## License

MIT, see [LICENSE](LICENSE).
