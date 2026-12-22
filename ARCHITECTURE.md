# Architecture

Tunnel-Taught pairs a deterministic lattice Boltzmann flow solver with an interactive WebGPU wind tunnel, an open evaluation desk, and a single-turn reinforcement learning environment. Every subsystem enforces identical geometric legality rules and separates fast search feedback from multi-position curved-wall verification.

## System Topology

```mermaid
flowchart TD
    subgraph Browser["Browser Wind Tunnel (web/)"]
        UI["Main App and HUD (web/src/main.ts, web/src/app/)"]
        Panel["Inline Design Panel (web/src/panel/)"]
        Drafter["Zoomed Outline Editor (web/src/drafter/)"]
        Guesser["CNN Drag Guesser (web/src/school.ts)"]
        WebSolver["WebGPU WGSL and CPU D2Q9 Solvers (web/src/tunnel/)"]
        UI --> Panel
        UI --> Drafter
        Panel --> Guesser
        Drafter --> Guesser
        UI --> WebSolver
    end

    subgraph Core["Python Referee and Physics Core (src/tunnel_taught/)"]
        Tasks["Task Specification and JSON Parser (tasks.py)"]
        Geom["Polygon and Cargo Legality Gate (geometry.py)"]
        D2Q9["2D D2Q9 NVIDIA Warp Solver (tunnel.py)"]
        D3Q19["3D D3Q19 NVIDIA Warp Channel Solver (cylinder3d.py, cylinder3d_kernel.py)"]
        Judge["Practice and Official Judges (judge.py)"]
        Exam["Eight-Run Exam Harness (exam.py)"]
        Tasks --> Geom
        Geom --> D2Q9
        D2Q9 --> Judge
        Judge --> Exam
    end

    subgraph Interfaces["Agent, API, and RL Surfaces"]
        MCP["MCP stdio Server (mcp_server.py)"]
        API["Signed-Receipt FastAPI Desk (api.py, space/, api-space/)"]
        Pitcrew["Defended Design Agent (pitcrew/)"]
        RLEnv["TRL and Verifiers RL Environment (environment.py, environments/tunnel_taught_exam/)"]
        MCP --> Judge
        API --> Judge
        Pitcrew --> Judge
        RLEnv --> Judge
    end

    UI -. "Official score request" .-> API
```

## Core Subsystems

### 1. Geometry and Two-Judge Referee (`src/tunnel_taught/`)

- `tasks.py` and `geometry.py` define the build box, cargo circles, polygon simplicity checks, minimum thickness rules, and ray-segment intersection distances (`q` fractions for Bouzidi curved boundaries).
- `tunnel.py` implements the 2D D2Q9 two-relaxation-time (TRT, magic parameter `3/16`) lattice Boltzmann solver on NVIDIA Warp, with Zou-He velocity/pressure boundaries, an outlet viscosity sponge layer, and 40-bit fixed-point integer momentum-exchange accumulation so batch order and thread scheduling never alter a drag reading.
- `judge.py` separates the **practice judge** (`12` cells per cargo diameter, staircase walls, single grid position) from the **official judge** (`24` cells per cargo diameter, Bouzidi curved walls, mean and spread across four sub-cell grid offsets `POSITIONS`, rejecting shapes whose four offsets disagree by more than `5 %`).
- `cylinder3d_kernel.py` and `cylinder3d.py` implement the 3D D3Q19 TRT channel solver with Bouzidi cylinder interpolation and Schaefer-Turek `3D-1Z` / `3D-2Z` interval classification.

### 2. Differentiable Adjoint Drag-Floor Pipeline (`scripts/drag_floor*.py`)

- `scripts/drag_floor_adjoint.py` provides a floating-point differentiable D2Q9 Warp kernel, segment-checkpointed reverse-mode `wp.Tape` adjoint propagation, analytical ray-crossing vertex derivatives, and a 64-vertex cosine-spaced fairing parameterisation.
- `scripts/drag_floor.py` and `scripts/drag_floor_reporting.py` check adjoint gradients against central finite differences, run projected momentum descent, and compare endpoints against 48-cell reference runs and CMA-ES baselines.

### 3. Browser Wind Tunnel and Precision Editors (`web/`)

- `web/src/tunnel/` mirrors the D2Q9 TRT physics in four WebGPU WGSL shaders (`step.wgsl`, `reduce.wgsl`, `average.wgsl`, `view.wgsl`) and a deterministic TypeScript CPU fallback (`cpu.ts`).
- `web/src/panel/` drives the inline vertex handle editor, live settling plot, NACA starting shapes, and Web Worker sensitivity arrows (`hint.worker.ts`) backed by the exported CNN drag guesser (`web/public/school/guesser.bin`).
- `web/src/drafter/` provides a zoomed modal geometry sheet with pan/zoom camera projection, symmetric edge insertion/deletion, Laplacian outline smoothing, and JSON/CSV import and export.
- `web/src/app/` and `web/src/main.ts` coordinate language initialisation, local record persistence, progressive leaderboard unlocking, 1200x630 PNG score-card rendering, and `#shape=...` URL permalinks.

### 4. Agent, API, MCP, and RL Training Surfaces

- `mcp_server.py` exposes the task description, practice judge, official judge, leaderboard, and engineering notes over the Model Context Protocol while enforcing the exam's eight-run practice quota and single official evaluation in Python state.
- `api.py` wraps the referee in a FastAPI service with signed bearer keys, per-IP and per-key quotas, request-size middleware, and Ed25519 signed score receipts (`docs/threat-model.md`).
- `pitcrew/` implements an OpenTelemetry-traced tool-using design agent and its prompt-injection red-team harness.
- `environment.py` and `environments/tunnel_taught_exam/` package single-turn fairing design as a reward function for TRL `GRPOTrainer` and Prime Intellect's `verifiers` suite.

## Extension Guide

1. **Adding a new task constraint or cargo geometry:** Extend `Task` and `describe()` in `src/tunnel_taught/tasks.py`, enforce the geometric invariant in `src/tunnel_taught/geometry.py` and `web/src/tunnel/lattice.ts`, and add property-based fuzz cases in `tests/test_fuzz.py` and `web/tests/lattice.test.ts`.
2. **Modifying solver boundary conditions or collision rates:** Update `src/tunnel_taught/tunnel.py` and mirror the exact equations in `web/src/tunnel/step.wgsl` and `web/src/tunnel/cpu.ts`. Re-run `uv run python scripts/validate_referee.py` and `npm --prefix web run test:slow` to verify cross-device and cross-language parity.
3. **Adding an open leaderboard entry:** Run `scripts/run_exam.py`, and open a pull request that adds the one file it wrote, `results/exam/<name>.jsonl`. `.github/workflows/board.yml` re-verifies every practice reply and official score with the code of `main` (`scripts/check_entry.py`), and `.github/workflows/site.yml` writes the board and the page's data from the entry files after the merge.
