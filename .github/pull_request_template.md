## Summary

Describe the mechanism changed, the failure mode addressed, or the open-board entry added.

## Verification

An entry for the open board adds one file, `results/exam/<name>.jsonl`, and needs none of these: the checks run it again.

- [ ] `uv run ruff check` and `uv run --with vulture vulture` pass
- [ ] `uv run python scripts/check_spdx.py` passes
- [ ] `uv run pytest -q` and `uv run python examples/quickstart.py` pass
- [ ] `cd web && npm run typecheck && npm test && npm run build` pass (when touching `web/`)
- [ ] Solver or judge changes include updated `results/` measurements and an entry in `DECISIONS.md`
