# Demo Day plan — Every Child Reads (TISC 2026 · Challenge 06)

Hand-off checklist so this work can continue on the Mac mini (or in a fresh Claude session).
How-to details live in `README.md`; this file is **what to do, in what order, and why**.

- **Demo Day:** 1 Dec 2026, T-Hub, Hyderabad. Rehearsal: 30 Nov.
- **Deck (Ch 06 only, rebuilt):** https://claude.ai/artifact/AFya88Cdpdgn8FR65FRvhe. It is private;
  share it from its Share menu and download it as PPTX or PDF. Contact details are still `[placeholders]`.

## Decisions already made
| Topic | Decision |
|---|---|
| Scope | Challenge 06 only. Challenge 13 (billing) is out of this repo and out of the deck. |
| Inference host | Mac mini (Apple M6, 32 GB), **stays at home**. Speech profile `default`. |
| Public URL | Cloudflare **quick tunnel** → random `https://….trycloudflare.com` (no domain, no account). The URL changes only when `cloudflared` restarts. `scripts/tunnel.py` starts it and prints the URL as a QR code to scan with the demo phone. |
| Ops | Existing remote access to the mini; `scripts/demo.py` runs uvicorn (under `caffeinate`) and `cloudflared` from one terminal. |
| WhatsApp / Telugu voice note / comprehension | Deferred to the pilot; the deck says so. |
| Code | Frozen: bug fixes and setup only, no new features. **Exception (Demo Day):** passage difficulty filter (Low / Medium / High within each level, 9 new seed passages) and the tunnel QR script. Needs `seed_demo.py --reset` on the mini. |
| Backup video | None. **Accepted risk:** if home power or internet fails, the demo becomes slides only. |

## Why the Intel MacBook can't run the demo
`uv.lock` pins torch, torchaudio and onnxruntime versions that only ship **arm64** macOS wheels, so
`uv sync --extra speech` fails on Intel Macs. Use the Intel laptop only for `uv sync --group dev`
(fake speech profile, tests, UI work).

## Already done
- [x] Mac mini set up: tools, `uv sync --extra speech`, models for `default` **and** `light` downloaded,
      seeded, frontend built. Both profiles warm up offline on MPS/CoreML with no errors.
- [x] Setup fixes: int8 and fp32 ONNX models get separate folders (the `light` fallback was broken),
      `download_models.py` skips duplicate `.bin` weights and reports per-provider failures, warm-up
      reports per-model errors instead of a 500, `ECR_HF_OFFLINE=true` works. Backend 31/31 pass.

Earlier (commit `78f4271`):
- [x] `backend/.env.example`, README run-book for home mini + Cloudflare tunnel, frontend README.
- [x] Scoring fix: a substitution near where the child stops is now marked substituted, not read
      (`backend/app/scoring/prefix.py`).
- [x] Fix: datetime comparison crash on audio expiry with SQLite (`serializers.py`, `api/assessments.py`).
- [x] Test fixes. Backend 26/27 pass; the frontend typecheck, lint, tests and build all pass.
- [x] Deck v2 rebuilt (link above).

## To do — tonight (29 Nov)

### A. Mac mini setup (README §1 and §3)
Run every `uv` command from `backend/`.

- [x] `brew install uv node cloudflared ffmpeg`, clone, `uv sync --extra speech --group dev`
- [ ] `backend/.env` (from `.env.example`) has:
  - `ECR_SECRET_KEY` (`python3 -c "import secrets;print(secrets.token_urlsafe(32))"`)
  - a new `ECR_DEMO_PIN` (2026 is published in the README)
  - `ECR_COOKIE_SECURE=true`
  - `ECR_WARMUP_ON_STARTUP=true`
  - `ECR_HF_OFFLINE=true`
- [x] Models: `download_models.py --profile default` and `--profile light` (~5.5 GB in the HF cache
      plus `backend/models/onnx`)
- [x] Seed, frontend build, `uv run pytest` (31/31)
- [ ] Start the app and the tunnel with one command: `cd backend && uv run python ../scripts/demo.py`.
      Scan the QR it prints (or copy the printed `https://….trycloudflare.com` URL). Ctrl-C stops both. Use that URL everywhere, including on the Mac: with
      Secure cookies, plain `http://localhost` login does not stick.
- [ ] System Settings → Energy: prevent sleep; start up automatically after a power failure.
- [ ] Log in as Admin, go to Me → **Warm up models**, and note the timings.

### B. Telugu content review (with the reviewer)
- [ ] Review `content/passages/te.yaml`, starting with the Class-3 story `te-story-kaki-1` and the other
      passages used in the demo.
- [x] `te-word-vattulu-1` failed the validator (conjunct share 0.50 > 0.45 in
      `content/passage_validation.yaml`). Fixed: `నాన్న` → `తాత` (share now 0.45, all 27 tests pass).
      The reviewer should confirm the swap is acceptable.
- [ ] Review the new Telugu passages added for the difficulty filter (marked `NEW (Dec 2026)` in
      `te.yaml`): `te-word-dheergam-1`, `te-sentence-akka-1`, `te-paragraph-potee-1`,
      `te-story-cheema-1`, `te-story-mopu-1`, and the difficulty labels సులభం / మధ్యస్థం / కఠినం in
      `content/levels.yaml`.
- [ ] Skim the Telugu copy in `content/tarl_rules.yaml` and `content/patterns_te.yaml`.
- [ ] Re-seed: `uv run python ../scripts/seed_demo.py --reset`. Commit and push the content changes.

### C. Fallback recordings (after B; the text must match the final passages)
- [ ] Record 3–4 adult readings per language of the demo passages. Make some clean and some with
      deliberate errors (skipped word, substituted word, stopping early).
- [ ] Convert each file:
      `ffmpeg -i in.m4a -ac 1 -ar 16000 backend/tests/fixtures/<lang>-<passage-slug>-<n>.wav`
      Include `en-paragraph-kite-1.wav`, which Playwright uses by default.
- [ ] Commit and push the WAVs, and copy them to the demo phone.

### D. Measure on the mini
- [ ] `uv run python scripts/bench_latency.py --lang te --passage te-story-kaki-1 tests/fixtures/te-*.wav`
- [ ] `uv run python scripts/bench_latency.py --lang en --passage en-paragraph-kite-1 tests/fixtures/en-*.wav`
- [ ] Target ≤ 10 s per clip. If it's slower, restart with `ECR_SPEECH_PROFILE=light` and measure again.
- [ ] Check the marks on the deliberate-error clips:
  - substitutions show "substituted"
  - unread words show "not reached"
  - clean reads aren't flagged
  - If thresholds are off, tune `content/levels.yaml` → `scoring`.
- [ ] Optional end-to-end UI test: run uvicorn with `ECR_SPEECH_PROFILE=fake`, then
      `cd frontend && npx playwright install chromium && npm run e2e`.

## To do — 30 Nov (rehearsal)
- [ ] From a phone **on mobile data**, in Chrome or Safari (not an in-app browser), open the
      `trycloudflare.com` URL (send it to yourself, then paste it into the browser) and go through: PIN → Teacher → class → child → Telugu story → record
      → result → replay → practice-sheet PDF. Then English. Then the DEO drill-down
      district → mandal → school → class.
- [ ] Try "Upload a recording instead" with a fallback WAV.
- [ ] Deck: fill in the team and contact details, share it, and download it as PDF and PPTX.

## Demo Day — 1 Dec
1. 30 min before, via remote access:
   - uvicorn is running; start `cloudflared tunnel --url http://localhost:8000` once and **leave that
     window alone** (a restart gives a new URL); send the URL to the demo phone
   - Me → Warm up models
   - one test reading end-to-end on the phone
2. Script: volunteer reads the Telugu story → result and sheet → English paragraph → DEO drill-down.
3. Fallbacks:
   - Mic fails: use Upload with a fallback WAV.
   - Model is slow: restart with `ECR_SPEECH_PROFILE=light`.
   - Tunnel drops (quick tunnels have no uptime guarantee): restart `cloudflared`, send the new URL.
   - Mini or home is unreachable: slides only.

## Known limitations to state honestly if asked
- All schools, children and results are synthetic demo data (a banner in the app says so).
- Thresholds aren't yet calibrated on child speech; the pilot does that with human raters.
- The MMS aligner weights are CC-BY-NC (demo only) and will be replaced before procurement.
- Login is a demo PIN plus persona switcher; real teacher sign-in comes in the pilot.
