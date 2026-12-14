# Ontario Parks Bot - TODO

- [ ] **Self-Healing / Automated RCA on Self-Test Failure**
  - **Option A — On-box Gemini API RCA (`bot.py` & `discord_bot.py`)**:
    - Add `GEMINI_API_KEY` to `.env` on `lanner-box.local`.
    - On self-test failure, send failure output, `LAST_ERROR`, and latest `debug_step_*.png` screenshot to Gemini (`gemini-2.5-flash`) and post the RCA + suggested fix to Telegram/Discord.
  - **Option B — Antigravity `/automation` on Workstation**:
    - Schedule a post-selftest check (Mondays/Thursdays) via SSH to `lanner-box.local` to inspect `last_selftest.json`, `last_selftest_discord.json`, logs, and `debug_step_*.png`, perform RCA, and prepare/apply a fix in `reserve.py`.
