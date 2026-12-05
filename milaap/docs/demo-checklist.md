# Milaap Live Demo & Manual Verification Checklist

1. **Real Gemini, real SMS gateway, full story** — *not run by me (manual team check)*
   - Run `python scripts/demo_reset.py --confirm-reset <db-host>` (add `--allow-main` if on `main`).
   - From a personal phone, text the gateway number: `mera beta Ali Johi se laapata hai, neeli shirt`.
   - Confirm acknowledgement SMS arrives; reply `9 saal` to the follow-up.
   - Confirm Verification Agent asks about Ali's younger sister (no camp/found wording); reply `Sana`.
   - Open `/approvals`, open Ali's Match Card, approve with a meet time.
   - Confirm personal phone receives camp, meet time, and 6-digit pickup code.
   - Sign in as `volunteer.dadu@milaap.pk`, open Ali's found-person page, complete handover with the 6-digit code, and confirm the confirmation SMS arrives.
2. **Real-model evaluations** — *not run by me (manual team check)*
   - Run `python scripts/eval_intake.py --agent intake` and `python scripts/eval_intake.py --agent verification` against the test DB branch with `LLM_PROVIDER=gemini`.
3. **Network / Wi-Fi drop resilience** — *not run by me (manual team check)*
   - With `LLM_PROVIDER=gemini`, turn Wi-Fi off mid-story, verify fallback/resilience on the Case page, then turn Wi-Fi back on and continue.
4. **Offline backup demo (`SCRIPTED_SCENARIO=demo`)** — *not run by me (manual team check)*
   - Set `LLM_PROVIDER=scripted` and `SCRIPTED_SCENARIO=demo` in `backend/.env`.
   - Confirm the **"Scripted demo model — not live AI"** badge appears on Agent Activity and `/admin` System tab.
5. **Run-log export** — *not run by me (manual team check)*
   - Run `python scripts/export_run_log.py --case MLP-0001 --out run_log.md` or click **Download run log** on the Case page and verify phone numbers are masked and no stored answers/codes appear.
