# Changelog

## 0.4.0 (2026-12-18)

- **ComfyUI on an AMD Radeon, an NVIDIA card holding what does not fit** (ROCm 7.14 or later; VRAMShare's park library
  from 2026-12-18 on). Radeon RX 6800 XT with an RTX 3090, Qwen Image 2.1: level with RAM to spare, 1.07x with a new
  prompt for each image, with nothing read from the disk instead of 11 GB per image; the Radeon's own computing (6 s a
  step) sets the pace there ([results](docs/results.md#comfyui-on-the-radeon-an-rtx-3090-holding)).
- **0.3.1's numbers at 8 GB of RAM and with a new prompt for each image were wrong** (14.1, 24.4 and 17.1 s). The
  Radeon's memory filled, and amdgpu put the further copies in system RAM without an error, outside the test's RAM
  limit. The package now never puts more on an AMD card than its video memory had free at the start. Measured again:
  18.5 s (3.2x), 43.4 s (1.2x), 33.4 s (1.25x). The 12, 16 and 24 GB rows stand: 11.9 s (4.0x), 11.6 s (1.5x), level
  ([results](docs/results.md#the-same-two-cards-on-another-board-both-in-slots-wired-to-the-cpu)).
- **The first image no longer takes longer** (0.3.1: 68-163 s against ComfyUI alone's 60): the AMD card's memory is
  made ahead, in the background, and the first image takes 59-62 s (91 s with 12 GB of RAM).
- **Copies from an AMD card**: ComfyUI's thread waits for each one, or queues it, picked every 5 s from how busy that
  thread is: waiting is 4-6 % faster while it has time to spare, queueing 15 % faster when it also reads the model
  file (8 GB of RAM). `GPU_OFFLOAD_AMD_WAIT=1` or `=0` fixes it.
- **Three cards** (an RTX 3090 working, a Radeon and a chipset RTX 3090 beside it), 12 GB of RAM: 12.9 s, slower than
  the Radeon alone (11.7), is now 11.9 s, level with it; a new prompt for each image at 32 GB: 18.9 s against
  ComfyUI alone's 41.8 (2.2x). System RAM comes first when the only cards that take per-step weights are AMD cards (a
  card much slower than RAM takes none); copies for model switches go to the fastest card with room and move to a
  faster card when used again; a card being written into is kept awake (an idle chipset 3090 took them at PCIe Gen1
  speed, and the first image 146 s instead of 62).
- Copies for model switches used more often push out the least used when an AMD card is full; a failed pin
  allocation is retried.
- Stats: time per copy path, `park_fetches_waited` / `park_fetches_queued`, `refills_moved_faster`.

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
