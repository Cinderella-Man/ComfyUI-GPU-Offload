# Changelog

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
