# How it works

For readers who want to know; nothing here is needed to use the package.

## What ComfyUI does on its own

ComfyUI's DynamicVRAM (its default on NVIDIA cards, and on AMD cards with ROCm 7.14 or later) gives each model an
address range on the card and fills it layer by layer as the model runs. A weight that finds room stays on the card.
One that does not is copied in for its layer and dropped after it, at every step. ComfyUI keeps a copy of each such
weight in pinned system RAM (its "pins"), so that copy is fast. When RAM is too small for them, it reads the weights
from the model file instead.

When two models take turns (a text encoder, then the image model), each pushes the other's weights off the card.
On a machine whose disk ComfyUI considers fast (an NVMe), it does not pin the weights that fitted; it reads them
from the model file again when that model comes back.

## What this package changes

It replaces two functions of ComfyUI and nothing else:

1. **`comfy.pinned_memory.pin_memory`** makes the pin on another card instead of in system RAM, while that card has
   room (1 GB is kept free). Once the other cards are full, the rest goes to system RAM as before. Weights ComfyUI
   writes to (caches) are left to ComfyUI.
2. **`comfy.model_management.cast_to_gathered`** copies such a pin into the working card. The copy runs on ComfyUI's
   own offload stream of the working card (its copy engine reads the other card), so it overlaps the computing
   exactly as ComfyUI's copies from RAM do.

`cast_to_gathered` also keeps the copies for model switches: when a weight that fits the card is filled from its
model file, the package copies it to another card too, and the next fill comes from there. Only weights mapped from
a read-only model file are kept this way. They give way to pins when room runs out.

**Placement**: the cards are timed the first time a model does not fit. Pins (copied at every step) go to the
fastest card, making room there by dropping kept model-switch copies. Model-switch copies go to the slowest card
first.

**Before the first copy** the package lets the working card read the other card's memory (`cudaMemPoolSetAccess`
for PyTorch's `cudaMallocAsync` allocator, ComfyUI's default; peer access for the native one).

**Keeping the other card awake**: the other card only serves reads by the working card, which do not count as work
for it. About 18 s after its own last work it drops to a low power state with a PCIe Gen1 link. While copies flow,
the package runs a one-element kernel on it at most once a second.

**ComfyUI's allocation recording**: ComfyUI records each step's allocations on the working card and replays them.
The package's own allocations are made with that recording paused.

## ComfyUI's legacy loader

Without DynamicVRAM (`--disable-dynamic-vram`, or AMD cards with ROCm before 7.14), ComfyUI keeps a weight that does
not fit as a parameter in system RAM and copies it to the card at every forward pass. The package moves that
parameter to another card instead (`ModelPatcher.pin_weight_to_device`). PyTorch then copies card to card, on the
other card's stream, which also keeps that card awake.

## When ComfyUI changes

The package checks the parameters of the two functions it replaces against those of ComfyUI v0.49.0 at start. If
they differ, it logs a line and does nothing, and ComfyUI runs as usual.
