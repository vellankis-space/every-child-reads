# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Every Child Reads: a Telugu + English voice reading assessment and TaRL teacher companion (TISC 2026,
Challenge 06). `README.md` is the full run-book; `DEMO_DAY_PLAN.md` is the current hand-off
checklist and the decisions already made. Read it before changing scope.

## Commands

Backend (`backend/`, Python 3.11–3.12, uv; settings come from `backend/.env`, prefix `ECR_`):
```bash
uv sync --group dev                 # app + tests, no speech models (works on any machine)
uv sync --extra speech --group dev  # + torch/onnxruntime models: Apple silicon / Linux only (lock has arm64-only macOS wheels)
uv run ruff check . && uv run ruff format .
uv run pytest                                   # uses the "fake" speech profile, no models needed
uv run pytest tests/test_scoring.py::test_prefix_detection_partial_read   # single test
uv run uvicorn app.main:app --reload            # API on :8000; also serves frontend/dist if built
uv run python ../scripts/seed_demo.py --reset   # synthetic demo hierarchy, personas, passages
uv run python ../scripts/download_models.py --profile default
uv run python ../scripts/demo.py                # Demo Day: uvicorn + cloudflared quick tunnel + QR, one terminal (macOS: double-click `Start Demo.command`)
uv run python ../scripts/tunnel.py              # tunnel + QR only, for an already running server (--show URL: QR only)
uv run python scripts/bench_latency.py --lang te --passage te-story-kaki-1 tests/fixtures/te-*.wav
```

Frontend (`frontend/`, Node 20+):
```bash
npm ci
npm run dev        # :5173, proxies /api to :8000
npm run build      # tsc -b && vite build → dist/, served same-origin by FastAPI
npm run typecheck && npm run lint && npm test   # tsc, oxlint, vitest
npx vitest run src/audio/wav.test.ts            # single test
npm run e2e        # Playwright; needs backend on :8000 with ECR_SPEECH_PROFILE=fake and backend/tests/fixtures/*.wav
```

## Architecture

Single origin: FastAPI (`backend/app/main.py`) mounts `/api` routers (`app/api/`) and serves the
built SPA with a catch-all route. Phones need HTTPS for the microphone (tunnel or mkcert; see README §2).

**Auth is a demo construct.** A shared PIN cookie (`/api/auth/pin`) gates a persona picker; picking a
persona sets a signed session cookie (`app/security.py`, `app/deps.py`). Personas have roles (teacher,
HM, MEO, DEO, admin) with a scope in the district → mandal → school → classroom hierarchy.
`app/scope.py` resolves what each persona may see. Every query for students, assessments and
dashboards must go through it.

**Assessment flow.** `POST /api/assessments` stores the WAV and enqueues the id on an in-process asyncio
job queue (`app/jobs.py`, one worker by default) that runs `services.run_assessment_job` in a thread.
The client polls `GET /api/assessments/{id}` while `status/progress` moves through
transcribing → aligning → scoring → done | needs_rerecord | failed.
Letter-level passages skip audio: teachers tap-mark items (`POST …/items` → `score_item_check`).

**Scoring pipeline** (`app/scoring/pipeline.py`) is provider-agnostic:
1. Quality prechecks (duration, RMS).
2. Optional ASR gives what the child said; a looping transcript is dropped (aligner-only).
3. One CTC acoustic pass (`Aligner.analyse` → `Emissions`; numpy algorithms in `app/speech/ctc.py`).
4. The transcript is re-timed against the audio, then `prefix.py` tracks it against the reference
   (affine gaps for skipped lines, 2:1/1:2 merges for sandhi/contractions, self-correction /
   repetition / insertion events, chatter after the stop trimmed). Words past the stop point are
   `not_reached`, never `skipped`.
5. `verify.py` gathers per-word evidence: timing from what was actually said, goodness of
   pronunciation (GOP) of the expected word in that span, gap checks for words the ASR missed.
6. `merge.py` applies the decision table (read / substituted / mispronounced / skipped /
   not_reached / uncertain); `metrics.py` computes WCPM, accuracy and the level.

Spoken letters (`scoring/letters.py`): closed-set continuous decoding over the grid + confusables
(`content/letters.yaml`) suggests marks; the teacher confirms via `POST …/items`.
Accuracy is measured with `backend/scripts/bench_accuracy.py` on `tests/fixtures/eval/scenarios.yaml`.

After the pipeline, `diagnosis/patterns.py` finds akshara pattern buckets, `recommend/tarl.py`
assigns the TaRL group and activity, and `recommend/sheet.py` and `pdf.py` build the practice sheet
(fpdf2 + uharfbuzz with the Telugu fonts in `backend/fonts/`). Without ASR (disabled, failed, or the
`aligner_only` profile) the pipeline degrades and must never claim `skipped`.

**Speech providers are pluggable via config.**
- `content/speech.yaml` defines providers (`onnx_asr`, `indic_multi`, `whisper`, `onnx_ctc_aligner`,
  `mms_aligner`, `fake`) and profiles (`default`, `indic600`, `en_*` candidates, `light`,
  `aligner_only`, `fake`). Profiles pick an aligner per language; Telugu uses IndicConformer only.
- `app/speech/registry.py` builds them lazily.
- One global `inference_lock` serialises all model calls.
- Scoring only sees `WordSpan` / `Transcript` from `app/speech/base.py`.
- Tests and CI use the `fake` profile; `FakeSpeech.script` scripts the transcript and per-word
  alignment scores.

**Content is data, not code.** `content/*.yaml` holds the level ladder, scoring thresholds, protocol,
TaRL rules, error patterns, Telugu orthographic variants, the passage validator rules and the seed
passages (each tagged `difficulty` low/medium/high within its level; the assess picker filters by it,
scoring ignores it). It is loaded and typed by `app/content/loader.py` (pydantic, cached). Passages are validated
and their tokenisation frozen on save (`app/content/passages.py`, `app/text/`). Every result is stamped
with `rules_version`. Change thresholds and copy in YAML, then re-seed; `tests/test_content.py` runs
the validator over all seed passages.

**Data.** SQLAlchemy 2 models in `app/models.py`. The database is SQLite (WAL), created with
`create_all`; there are no migrations (`db._add_missing_columns` patches the one column added later,
`passages.difficulty`, until the next `--reset`). SQLite drops tzinfo on read, so compare stored datetimes via
`models.as_utc()`. Audio is kept under `backend/data/audio` and deleted by an hourly retention sweep
(`services.sweep_expired_audio`).

**Frontend** (`frontend/src`):
- Stack: React 19 + react-router, TanStack Query hooks in `api/hooks.ts` over the `lib/api.ts` fetch
  wrapper (same-origin cookies), shadcn/ui in `components/ui`.
- i18n uses i18next with `i18n/te.json` and `en.json`; Telugu is the default UI language.
- Recording uses an AudioWorklet (`public/worklets/recorder-processor.js`) and is encoded to a
  16 kHz WAV in `audio/`.
- It's a PWA via vite-plugin-pwa; API calls are never cached.

## Gotchas
- Intel Macs can't install the `speech` extra; run real models on Apple silicon or Linux.
- `ECR_HF_OFFLINE=true` sets `HF_HUB_OFFLINE=1` in `get_settings()`; it only works because model imports are lazy.
- onnx-asr treats an existing local folder as offline, so `onnx_local_dir()` gives each quantization its own folder.
- The MMS aligner weights are CC-BY-NC (demo only); now English-only.
- `variants_*.yaml` rules are for *matching* only; never feed them to the aligner (`spoken_form`).
- The Telugu seed passages are AI-drafted and awaiting native review.
- All seeded schools, children and results are synthetic.
- The repo uses graphify (`graphify-out/`, if present). After code changes, run `graphify update .`
  (see `~/AGENTS.md`).
