# Changelog

All notable changes to Tunnel-Taught are recorded in this file. Architectural choices and measured trade-offs are documented in [DECISIONS.md](DECISIONS.md).

## [Unreleased]

### Fixed

- The paper's count of the first school's training tasks that hold the exam's cargo: 30 of 64 (26 of the 54 the model learned from), not 7. Nine of them ran at Reynolds 100 with a limit on length or area; seven were the exam's own task at a lower Reynolds number. `paper/make_numbers.py` now counts them from the draw. No measurement and no place on the board changes.

### Added

- The paper is on arXiv: [arXiv:2612.35076](https://arxiv.org/abs/2612.35076). `CITATION.cff` now names it as the preferred citation.
- A Code of Conduct (`CODE_OF_CONDUCT.md`), the Contributor Covenant 2.0, linked from the README.
- `scripts/repeatability.py` measures what the integer sum of the force is worth: the same score in every run, where a float32 sum never gave the same score twice, at no measurable cost in speed (DECISIONS.md, entry 59).

### Changed

- An entry of the open board is one file, `results/exam/<name>.jsonl`. The board and the page's data are written from the entry files when the page is published, and the board is published next to it as `exam_board.json` (DECISIONS.md, entry 58).
- Split large Python and TypeScript modules (`src/tunnel_taught/cylinder3d.py`, `scripts/drag_floor.py`, `web/src/drafter.ts`, `web/src/panel.ts`, and `web/src/main.ts`) into focused submodules while keeping all public imports, CLI commands, and browser entrypoints backwards-compatible.
- Added 2-line `Apache-2.0` SPDX headers across all tracked source files and automated enforcement via `scripts/check_spdx.py` in CI.
- Added `examples/quickstart.py` demonstrating coarse-versus-fine wind-tunnel drag verification on CPU/Warp in CI.
- Added `ARCHITECTURE.md`, `SECURITY.md`, `CHANGELOG.md`, `.github/pull_request_template.md`, and `.typos.toml`.
- Hardened GitHub Actions workflows with `persist-credentials: false`, `zizmor` workflow auditing, `typos` spellchecking, private-repository guard on dependency review, and SLSA build provenance attestation plus `SHA256SUMS.txt` generation in `publish-pypi.yml`.

## [1.0.0] - 2026-12-20

### Added

- Validated 2D D2Q9 NVIDIA Warp lattice Boltzmann wind tunnel (`src/tunnel_taught/tunnel.py`), dual-resolution practice and Bouzidi curved-wall official judges (`judge.py`), and 3D D3Q19 channel benchmark solver (`cylinder3d.py`) passing Schaefer-Turek `3D-1Z` at 10 cells across the cylinder diameter.
- Interactive WebGPU and CPU-fallback browser wind tunnel (`web/`) with offline PWA service worker, bilingual English/German UI, zoomed outline editor, inline handle panel, CNN drag guesser, and 1200x630 PNG score cards.
- Eight-run aerodynamic design exam (`exam.py`) with 42 evaluated designer rows across hosted language models, file-desk agents, supervised + GRPO tunnel-trained `LFM3-1.7B` and `Qwen3.5-4B` adapters, and CMA-ES / Warp-autodiff drag-floor studies.
- Model Context Protocol server (`mcp_server.py`), Ed25519-receipt FastAPI service (`api.py`), OpenTelemetry-traced design agent with prompt-injection defences (`pitcrew/`), and `tunnel-taught-exam` reinforcement learning package.
