# Changelog

## 0.3.2 (2026-12-18)

- An Intel Arc card beside an NVIDIA card works like a Radeon, through VRAMShare's park library (VRAMShare from
  2026-12-18 on). Its free memory comes from the park library (`Park.vram_free()`), because an Intel card has none of
  amdgpu's counters; before, the package took it for full after the first gigabyte. Tesla P100 + Arc B580, Chroma1-HD:
  the Arc card held 11 GB, every image the same, about level in speed
  ([results](docs/results.md#a-tesla-p100-with-an-intel-arc-b580)).
- "If something does not match": ComfyUI killed for lack of memory while loading a model from a hard disk, and
  `--fast-disk`.

## 0.3.1 (2026-12-18)

- An AMD Radeon now also holds the copies for model switches (the weights that fit the working card, which ComfyUI
  pushes off for the text encoder and the VAE and reads back from the model file for every image), when VRAMShare's park
  library gives single buffers back (`Park.free`, VRAMShare after 2026-12-18) and the Radeon is not much slower than RAM.
  RTX 3090 + Radeon RX 6800 XT both on CPU lanes: 16 GB of RAM 16.0 -> 11.8 s per image, 12 GB 16.2 -> 12.1 s, 8 GB
  17.0 -> 14.1 s, a new prompt for each image at 16 GB 49.7 -> 24.4 s, with nothing or almost nothing read from the disk
  ([results](docs/results.md#the-same-two-cards-on-another-board-both-in-slots-wired-to-the-cpu)). The first image
  takes longer while the Radeon fills.
- An older park library (no single free) keeps 0.3.0's behaviour.

## 0.3.0 (2026-12-17)

- With an AMD Radeon as the only other card, system RAM comes first and the Radeon holds what does not fit there
  (`GPU_OFFLOAD_RAM_FIRST`, by default on): the Radeon's copies cost ComfyUI 5-10 % per step against RAM's, so with
  RAM to spare it was 4-8 % slower than ComfyUI alone, now level. A model file on a SATA disk or a hard disk keeps the
  Radeon first, which was 1.4x faster than RAM first on a disk held to 500 MB/s
  ([results](docs/results.md#an-rtx-3090-with-a-radeon-rx-6800-xt)). NVIDIA cards come first as before.
- A card that copies into the working card much slower than system RAM (below 0.8x: a card behind the chipset next to
  a working card on x16) holds nothing copied at every step, unless the model file is on a hard disk. With an RX 6800
  XT behind a B550 chipset and an RTX 3090 on x16, 0.2.0 made ComfyUI 16-34 % slower; 0.3.0 is level with it.
- A card ComfyUI puts a model on (its Select CLIP Device node) can copy to and from the other cards: the permission to
  read another card's memory is now asked per pair of cards, not only for the card ComfyUI runs on.

## 0.2.0 (2026-12-17)

- An AMD Radeon card can hold what does not fit an NVIDIA card, through VRAMShare's park library (`GPU_OFFLOAD_AMD`); the
  Radeon writes each weight into the NVIDIA card. Tested with a Radeon RX 6800 XT and an RTX 3090
  ([results](docs/results.md#an-amd-radeon-beside-an-rtx-3090)).
- With an AMD card one CUDA card is enough to start.
- Where the Radeon cannot write into the NVIDIA card (NVIDIA's own `nvidia-drm`), the NVIDIA card reads it instead.

## 0.1.0 (2026-12-17)

First release. Tested with ComfyUI v0.49.0 on three RTX 3090s with CUDA P2P, and with CUDA P2P switched off through
VRAMShare's CUDA layer ([results](docs/results.md)).

- What does not fit the card ComfyUI runs on is kept on the other cards instead of in pinned system RAM, with
  ComfyUI's DynamicVRAM (its default on NVIDIA) and with its legacy loader (`--disable-dynamic-vram`).
- The fastest card first; copies kept for model switches go to the slowest card first.
- Steps aside, with a log line, on a ComfyUI version whose two replaced functions differ from v0.49.0's.
