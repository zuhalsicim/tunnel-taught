# Security Policy

## Supported Versions

Security fixes apply to the latest code on `main` and the most recent `1.x` release of `tunnel-taught` and `tunnel-taught-exam`.

| Version | Supported |
| --- | --- |
| `1.0.x` / `main` | Yes |
| `< 1.0` | No |

## Threat Surface and Built-In Controls

- **Untrusted polygon and LLM inputs:** All text replies and uploaded JSON/CSV outlines pass through bounded non-backtracking parsing (`ANSWER_CHARACTERS = 20_000` in `src/tunnel_taught/tasks.py`), strict finite-float and vertex-count checks (`src/tunnel_taught/geometry.py`, `web/src/io.ts`), and Hypothesis / `fast-check` fuzz suites (`tests/test_fuzz.py`, `web/tests/lattice.test.ts`).
- **Browser DOM safety:** The web application writes untrusted or translated strings exclusively via `textContent` and DOM node constructors (`web/tests/page.test.ts` rejects `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write`).
- **Public FastAPI desk:** `src/tunnel_taught/api.py` enforces body-byte limits in Starlette middleware before JSON parsing, validates HMAC bearer tokens, caps concurrent and daily runs per key and client address, and signs responses with Ed25519 receipts. Full threat assumptions and residual risks are documented in [docs/threat-model.md](docs/threat-model.md).
- **Open leaderboard pull requests:** `.github/workflows/board.yml` runs from `main` without checking out untrusted pull request code, inspects changed paths via the GitHub REST API, and re-simulates every claimed outline as pure data.

## Reporting a Vulnerability

- **Private vulnerabilities** (remote code execution, denial of service bypassing API quotas, credential leakage, or XSS in the web application): please report privately through [GitHub Private Vulnerability Reporting](https://github.com/zuhalsicim/tunnel-taught/security/advisories/new) rather than a public issue. You will receive an acknowledgement within 72 hours.
- **Public challenge break-ins** (grid-exploitation shapes, prompt-injection against the pitcrew test harness, or documented challenge targets under [docs/break-in.md](docs/break-in.md)): use the public `break-in` issue templates as described on the challenge page.
