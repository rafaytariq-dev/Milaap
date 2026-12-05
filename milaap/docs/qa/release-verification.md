# Release Verification (Iteration 8 QA)

| Claim | How checked | Evidence | Status |
| --- | --- | --- | --- |
| `v1.0.0` tag & Iteration 7 deployment exist | `git tag -l`, `Get-ChildItem docs` | Only `v0.5.0` and `v0.6.0` exist; `docs/iterations/iteration-7.md`, `docs/TECHNICAL.md`, `Dockerfile`, and `smoke_prod.py` are not present yet | **Fail (Deployment not verified — Iteration 7 not yet run)** |
| `.env.example` completeness | Inspected `backend/.env.example` | Contains DB, LLM, SMS, kernel, worker, and demo-profile settings | **Pass** |
| Backend static checks (`mypy`, `ruff`) | `mypy app`, `ruff check` | 0 errors across 101 files | **Pass** |
| Frontend static checks & production build | `tsc --noEmit`, `eslint .`, `prettier --check .`, `vite build` | 0 errors; main bundle 551.45 kB with lazy chunks | **Pass** |
| Live deployed site & real-Gemini E2E | Not run (no deployed URL; manual team check) | See [team-final-steps.md](team-final-steps.md) | **Not run by me** |
