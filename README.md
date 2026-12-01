# Every Child Reads — TISC 2026 · Challenge 06

Telugu + English **voice reading assessment** and **TaRL teacher companion** for the Department of
School Education, Telangana. A child reads a graded passage on the teacher's phone; seconds later the
teacher sees the NIPUN/ASER reading level, WCPM, every word marked (read / substituted / mispronounced /
skipped / not reached / uncertain), recurring akshara patterns, the TaRL group with a 10-minute activity,
and a printable practice sheet. HM / MEO / DEO dashboards roll the results up from class to district.

> **Demo Day checklist and hand-off: see [`DEMO_DAY_PLAN.md`](DEMO_DAY_PLAN.md).**
>
> **Run it (after setup, §1):** `cd backend && uv run python ../scripts/demo.py` starts the app and a Cloudflare
> tunnel and prints a QR code to scan with the phone. `--no-tunnel` runs the app only. Ctrl-C stops both.
> On a Mac you can instead **double-click `Start Demo.command`** in Finder: it opens Terminal and runs the same
> script; Ctrl-C or closing the window stops everything (first time from a downloaded ZIP: right-click → Open).
> Pitch deck: [`docs/pitch/`](docs/pitch/) (PowerPoint + PDF).

**Everything runs on one machine. No hosted API is called — audio and child data never leave the device.**

```
every-child-reads/
├── backend/            FastAPI · SQLite · speech providers · scoring · PDF   (Python 3.11–3.12, uv)
│   ├── app/            API routers, scoring pipeline, speech providers, models
│   ├── scripts/        bench_latency.py
│   ├── tests/          pytest (fake speech profile) · fixtures/ for audio clips
│   ├── fonts/          Telugu fonts for the PDF practice sheet
│   ├── data/           created at runtime: ecr.db (SQLite) + audio/   (not committed)
│   └── models/         created by download_models.py: ONNX ASR models (not committed)
├── frontend/           React 19 PWA · Tailwind 4 · shadcn/ui · Vite 8      (Node ^20.19 or ≥ 22.12)
│   └── e2e/            Playwright end-to-end tests
├── content/            YAML: ladder, protocol, TaRL rules, patterns, variants, validation, speech, seed passages
├── docs/pitch/         Demo Day pitch deck (.pptx + .pdf)
└── scripts/            demo.py · tunnel.py · seed_demo.py · download_models.py   (run from backend/)
```

---

## 0. Prerequisites

| Need | Why | Install |
|---|---|---|
| **Apple-silicon Mac or Linux** (x86_64/arm64) | real speech models (`--extra speech`) | — |
| any OS, incl. Intel Mac / Windows | UI and backend work with the `fake` speech profile | — |
| [`uv`](https://docs.astral.sh/uv/) | Python env + deps; **installs Python 3.11/3.12 itself** if missing (3.13 is not supported) | `brew install uv` |
| Node.js **^20.19 or ≥ 22.12** (Vite 8 requirement) | frontend build / dev server | `brew install node` |
| Disk: ~4 GB free | speech deps (torch, transformers, onnxruntime) + models (~3 GB) | — |
| Internet (first run only) | `uv sync`, `npm ci`, model download | — |
| *optional* `cloudflared` / `mkcert` | HTTPS so phones can use the microphone (§3) | `brew install cloudflared mkcert` |
| *optional* `ffmpeg` | converting test recordings to 16 kHz WAV (§9) | `brew install ffmpeg` |

> **Intel Macs cannot install `--extra speech`**: `uv.lock` pins torch / torchaudio / onnxruntime
> versions that ship macOS wheels for arm64 only. On an Intel Mac use the no-models setup (§2).

Windows (authoring only): `python -m pip install --user uv`, then `python -m uv …` instead of `uv …`.

---

## 1. Full setup with real speech models (Apple-silicon Mac / Linux)

All backend commands run from `backend/`; the scripts in `../scripts/` import the backend app and
must be started from there.

```bash
# 1. code
git clone https://github.com/vellankis-space/every-child-reads.git
cd every-child-reads/backend

# 2. backend deps (app + speech models + dev tools); first run downloads torch, transformers, onnxruntime …
uv sync --extra speech --group dev

# 3. settings
cp .env.example .env
#    edit .env — at least:
#      ECR_SECRET_KEY   python3 -c "import secrets;print(secrets.token_urlsafe(32))"
#      ECR_DEMO_PIN     change it if the app is reachable from the internet (2026 is public)
#    see §8 for every variable

# 4. models (one-off, needs internet, ~3 GB) — ONNX ASR under backend/models, the rest in ~/.cache/huggingface
uv run python ../scripts/download_models.py --profile default      # or --all for every provider

# 5. demo data: synthetic district → mandals → schools → classes → 350 children, 2 cycles, 31 seed passages
#    (every level has a Low, Medium and High difficulty passage in Telugu and English)
uv run python ../scripts/seed_demo.py --reset
#    any "! <slug>: [...]" line means a seed passage fails the level validator — fix it in content/passages/

# 6. frontend build (FastAPI serves frontend/dist from the same origin)
cd ../frontend && npm ci && npm run build && cd ../backend

# 7. check
uv run pytest            # expect all tests to pass (75)

# 8. run — app + Cloudflare quick tunnel + QR code in one terminal (Ctrl-C stops both)
uv run python ../scripts/demo.py
#    app only (no tunnel):            uv run python ../scripts/demo.py --no-tunnel
#    or plain uvicorn:                uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
#    QR for an already running app:   uv run python ../scripts/tunnel.py
#    macOS: double-click `Start Demo.command` in the repo root (same as the first line)
```

Open <http://localhost:8000>, enter the PIN (`ECR_DEMO_PIN`, default `2026`), pick a persona (§4), then
**Me → Warm up models** (first load takes a while; or set `ECR_WARMUP_ON_STARTUP=true`).
Health check: `curl http://localhost:8000/api/health`; model status: `/api/speech/status` (after login).
API docs: <http://localhost:8000/docs>.

**`--host`**: use `127.0.0.1` when the app is reached through a tunnel or only on this machine; use
`0.0.0.0` only when other devices on the LAN must connect directly (mkcert setup in §3).

To run without network after step 4, set `ECR_HF_OFFLINE=true` in `backend/.env`
(or start the server with `HF_HUB_OFFLINE=1 uv run uvicorn …`; both work).

---

## 2. Setup without speech models (Intel Mac, Windows, UI / backend work)

```bash
cd every-child-reads/backend
uv sync --group dev
cp .env.example .env
#    in .env set:  ECR_SPEECH_PROFILE=fake
uv run python ../scripts/seed_demo.py --reset
uv run pytest
```

Then either

* **built frontend**: `cd ../frontend && npm ci && npm run build`, then
  `cd ../backend && uv run uvicorn app.main:app --reload` → <http://localhost:8000>, or
* **frontend dev server (hot reload)**: keep `uv run uvicorn app.main:app --reload` running and in a
  second terminal `cd frontend && npm ci && npm run dev` → <http://localhost:5173> (proxies `/api` to
  `:8000`).

The `fake` profile returns a scripted transcript, so recordings "score" without any model — good for
UI flows, meaningless for accuracy. If you open `:8000` and get JSON saying *frontend not built*, run
`npm run build`.

---

## 3. Phones need HTTPS for the microphone — ways to serve

| Path | When | How |
|---|---|---|
| **Cloudflare named tunnel** | you own a domain on Cloudflare and want a fixed URL | On the mini, once: `cloudflared tunnel login` → `cloudflared tunnel create ecr` → `cloudflared tunnel route dns ecr ecr.<domain>` → write `~/.cloudflared/config.yml` (below) → `cloudflared service install` (no `sudo`: the root service doesn't read `~/.cloudflared`). Set `ECR_COOKIE_SECURE=true`. Bind uvicorn to `127.0.0.1:8000`. |
| **Cloudflare quick tunnel** (Demo Day setup) | no domain needed; mini at home | From `backend/`: `uv run python ../scripts/tunnel.py` (wraps `cloudflared tunnel --url http://localhost:8000`) → scan the QR code it prints with the phone camera, or open the printed `https://…trycloudflare.com` URL. `--show <url>` prints a QR for any other URL (named tunnel, mkcert). Free, no account. The URL changes whenever `cloudflared` restarts, so leave it running. Set `ECR_COOKIE_SECURE=true`. |
| **Offline hotspot + mkcert** | no internet at the venue | macOS: System Settings → Sharing → Internet Sharing (share Ethernet/Wi-Fi to Wi-Fi). In `backend/`: `mkcert -install && mkcert <mac-lan-ip>` then `uv run uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile <ip>-key.pem --ssl-certfile <ip>.pem`. Set `ECR_COOKIE_SECURE=true`. Install the mkcert root CA on the demo phone once (find it with `mkcert -CAROOT`). |
| **Laptop only** | last resort | open `http://localhost:8000` on the Mac itself; `localhost` is treated as secure, the Mac's mic works. Keep `ECR_COOKIE_SECURE=false`. The results screen projects fine. |

`ECR_COOKIE_SECURE` should match the scheme: `true` behind HTTPS, `false` on plain `http://` (a Secure
cookie on plain HTTP is dropped by Safari and on any non-`localhost` address, and you bounce back to
the PIN screen).

Open the URL in **Chrome (Android) or Safari (iOS)** — chat-app in-app browsers block the microphone.
Optional QR for other people's phones (from `backend/`): `uv run python -c "import qrcode;qrcode.make('https://<url>').save('qr.png')"`.
Keep the Mac awake during the demo: `caffeinate -dis`.

`~/.cloudflared/config.yml` for the named tunnel:

```yaml
tunnel: ecr
credentials-file: /Users/<you>/.cloudflared/<tunnel-id>.json
ingress:
  - hostname: ecr.<domain>
    service: http://localhost:8000
  - service: http_status:404
```

---

## 4. Personas (after the PIN)

| Persona | Role | Sees |
|---|---|---|
| Lakshmi | Teacher | Class 3-A, ZPHS Shamirpet — Home = class at a glance, Assess, Passages |
| Ramesh | Headmaster | ZPHS Shamirpet — school dashboard |
| Sunitha | MEO | Shamirpet mandal |
| Venkateswarlu | DEO | Medchal-Malkajgiri district |
| Admin (SCERT) | Admin | everything; passage library curation |

All schools, children and results are **synthetic demo data** (banner shown in the app).

---

## 5. The assessment flow (teacher phone)

Class → child → language → passage (level suggested by protocol: last result or class; filter the
level's passages by difficulty **Low / Medium / High**) → consent tick →
**reading screen** (large Telugu type, timer ring, live level meter, 60 s auto-stop; file-upload fallback) →
progress (listening → matching → scoring) → **result** (level badge, WCPM / accuracy, word-by-word with
"expected vs heard" + snippet replay, possible patterns, "Tomorrow, in class" activity, try one level
up/down, teacher override) → **practice sheet** (in-app + PDF).

Letter-level passages use **teacher marks** (✓ / ✗ / – skipped; untouched = not reached). Optionally the
teacher records the child reading the numbered grid: the app suggests a mark per letter (with a ▶ clip)
and the teacher confirms or overrides. Word lists and connected text use the speech pipeline.

### How a recording is scored

1. Pre-checks: duration, RMS (silence → "please record again").
2. **ASR** (optional, per language) → what the child said. A looping transcript ("do do do …") is
   dropped and the reading is scored with the aligner alone.
3. **One acoustic pass** with a CTC model (IndicConformer for Telugu, in Telugu script) → frame
   log-probabilities reused by every later step (`app/speech/ctc.py`, `ctc_aligner.py`).
4. **Tracking** (`scoring/prefix.py`): the transcript, re-timed against the audio, is aligned to the
   passage. A skipped line clusters into one skip; Telugu vowel sandhi and English contractions can
   match two words to one; self-corrections (the final attempt counts), repetitions and insertions
   become events, not errors; talk after the child stops is ignored. Words after the stop point are
   *not reached*, never *skipped*.
5. **Verification** (`scoring/verify.py`): each word's clip is the audio of what was actually said; each
   expected word gets a goodness-of-pronunciation score against that audio (does the expected word
   explain it as well as anything else?). Words the ASR missed are looked for only where there is
   speech between their neighbours.
6. Merge (decision table in `scoring/merge.py`) → marks → WCPM + accuracy → pass/fail against
   `content/levels.yaml` → level + suggestion; akshara/grapheme pattern buckets; TaRL group + sheet.

If the ASR model fails or is disabled (`ECR_ASR_ENABLED=false` / profile `aligner_only`), the pipeline
still runs aligner-only and marks only read / uncertain / not reached. If the acoustic pass fails, words
the ASR did not hear are *uncertain*, never *skipped*.

---

## 6. Speech models (all local, swappable in `content/speech.yaml`)

Each profile names an **ASR** (what the child said) and an **aligner** (a CTC model that times words and
scores each one against the expected text) per language.

| Role | Default | Alternatives in the file |
|---|---|---|
| Telugu ASR | `OpenVoiceOS/ai4bharat-indicconformer-te-onnx` (AI4Bharat IndicConformer, MIT) via **onnx-asr** | `indicconformer_600m_te` (IndicConformer-600M multilingual, MIT, gated), `indicconformer_te_int8` |
| Telugu aligner | the same IndicConformer's **CTC output, in Telugu script** (ట/త, డ/ద, ళ/ల and aspiration are scored) | int8 build |
| English ASR | `nemo-parakeet-tdt-0.6b-v2` (NVIDIA Parakeet, CC-BY-4.0) via onnx-asr | `whisper_turbo`, `parakeet_ctc_en`, `whisper_medium` |
| English aligner | `MahmoudAshraf/mms-300m-1130-forced-aligner` (Meta MMS, **CC-BY-NC 4.0 — demo use only**) | `parakeet_ctc_en_aligner` (CC-BY-4.0) |

| Profile (`ECR_SPEECH_PROFILE`) | Te ASR / aligner | En ASR / aligner |
|---|---|---|
| `default` | indicconformer_te / indicconformer_te_ctc | parakeet_tdt_en / mms |
| `indic600` | indicconformer_600m_te / indicconformer_te_ctc | parakeet_tdt_en / mms |
| `en_whisper_mms` | as default | whisper_turbo / mms |
| `en_parakeet_tdt_ctc` | as default | parakeet_tdt_en / parakeet_ctc_en_aligner |
| `en_parakeet_ctc` | as default | parakeet_ctc_en / parakeet_ctc_en_aligner |
| `light` | int8 IndicConformer / int8 aligner | whisper_medium / mms |
| `aligner_only` | — / indicconformer_te_ctc | — / mms |
| `fake` | fake | fake (no models; tests / UI work) |

Why these: zero-shot Parakeet-TDT-0.6B scores ~15% WER on the MyST child-speech test set against ~38% for
Whisper-large-v3, and Whisper's language model tends to "correct" a child's misreading into the right word.
IndicConformer-600M is the strongest open-weight model on IndicVoices. Child speech is still
out-of-distribution for every open model; **choose defaults with the benchmark below, on real recordings.**

The 600M model is gated: accept its terms on Hugging Face, `huggingface-cli login`, then
`uv run python ../scripts/download_models.py --profile indic600` and pin `revision` in `speech.yaml`.

Switching to another real profile needs its models: `uv run python ../scripts/download_models.py --profile <name>`.
The script keeps going past a failed provider, lists failures at the end and exits non-zero. ONNX models get
one folder per quantization under `backend/models/onnx/`. Hardware is detected automatically
(CUDA → Apple MPS/CoreML → CPU); override with `ECR_TORCH_DEVICE=cpu` or `ECR_ONNX_PROVIDERS=CPUExecutionProvider`.

### Accuracy benchmark (choose models and thresholds on evidence)

`backend/tests/fixtures/eval/scenarios.yaml` scripts 34 clips (both languages, every error type, line
skips, sandhi, chatter, letters). The truth comes from the script, so recording a clip = following it:

```bash
cd backend
uv run python scripts/bench_accuracy.py --print-script --lang te      # what to say, clip by clip
# record each clip to tests/fixtures/eval/<lang>/<clip id>.wav (ffmpeg -i in.m4a -ac 1 -ar 16000 out.wav)
uv run python scripts/bench_accuracy.py --lang en \
    --profiles default en_whisper_mms en_parakeet_tdt_ctc en_parakeet_ctc --out ../docs/eval_en.md
uv run python scripts/bench_accuracy.py --lang te --profiles default light indic600 --out ../docs/eval_te.md
```

It reports word agreement and Cohen's kappa with the script, error precision / recall / F1 (what the
teacher acts on), false errors on correctly read words, abstentions (*uncertain*), event recall and
latency. Tune `content/levels.yaml → scoring` against it. Latency only:
`uv run python scripts/bench_latency.py --lang te --passage te-story-kaki-1 tests/fixtures/te-*.wav`.

---

## 7. Content is data

| File | What |
|---|---|
| `content/levels.yaml` | 6-level ladder, modes, colours, pass criteria, grade expectations, scoring thresholds |
| `content/protocol.yaml` | start level by class, try up/down, recording limits |
| `content/tarl_rules.yaml` | TaRL groups, 10-minute activities (te/en), sheet templates, drill banks |
| `content/patterns_te.yaml`, `patterns_en.yaml` | error-pattern buckets + tips |
| `content/variants_te.yaml` | orthographic equivalences (anusvara ~ homorganic nasal, …) |
| `content/passage_validation.yaml` | level-fit rules used by the validator |
| `content/speech.yaml` | speech providers and profiles (§6) |
| `content/passages/te.yaml`, `en.yaml` | **seed passages — DRAFT, native review pending**; each has a `difficulty` (low / medium / high) within its level, and every level has one of each |

Edit, then re-seed (`cd backend && uv run python ../scripts/seed_demo.py --reset`) or add passages in the
app (Passages → Add); every passage is validated and its tokenisation frozen on save. Thresholds carry a
`rules_version` that is stamped on every result. `uv run pytest tests/test_content.py` runs the validator
over all seed passages. Content is cached per process: restart uvicorn after editing YAML.

---

## 8. Configuration (`backend/.env`, prefix `ECR_`)

Values come from `backend/.env` (template: `backend/.env.example`); real environment variables override
the file. Full list in `backend/app/config.py`.

| Variable | Default | Meaning |
|---|---|---|
| `ECR_DEMO_PIN` | `2026` | PIN gate in front of the persona screen |
| `ECR_SECRET_KEY` | dev value | cookie signing key — set your own |
| `ECR_COOKIE_SECURE` | `false` | `true` when served over HTTPS (tunnel / mkcert) — see §3 |
| `ECR_SPEECH_PROFILE` | `default` | see §6; `fake` for machines without models |
| `ECR_ASR_ENABLED` | `true` | turn ASR off → aligner-only |
| `ECR_WARMUP_ON_STARTUP` | `false` | load models when the server starts (recommended on the demo machine) |
| `ECR_TORCH_DEVICE` | auto | e.g. `cpu`, `mps`, `cuda` |
| `ECR_ONNX_PROVIDERS` | auto | e.g. `CPUExecutionProvider` |
| `ECR_JOB_CONCURRENCY` | `1` | scoring worker count (models are serialised by one lock anyway) |
| `ECR_AUDIO_RETENTION_DAYS` | `7` | recordings auto-deleted after this (research-consent recordings kept) |
| `ECR_MAX_AUDIO_SECONDS` | `75` | longer recordings are trimmed to this before scoring |
| `ECR_DATABASE_URL` | `sqlite:///…/backend/data/ecr.db` | database location (SQLite; tables created on start, no migrations) |
| `ECR_DATA_DIR` / `ECR_AUDIO_DIR` | `backend/data`, `backend/data/audio` | runtime data |
| `ECR_MODELS_DIR` | `backend/models` | ONNX model cache |
| `ECR_DEMO_MODE` | `true` | shows the "DEMO DATA" banner |

`ECR_HF_OFFLINE=true` sets `HF_HUB_OFFLINE=1` for the server (no Hugging Face network calls after download).

---

## 9. Development and tests

```bash
# backend (from backend/)
uv sync --group dev                       # add --extra speech on the inference machine
uv run ruff check . && uv run ruff format .
uv run pytest                             # "fake" speech profile + temp DB; no models, doesn't touch data/ecr.db
uv run pytest tests/test_scoring.py::test_prefix_detection_partial_read   # one test

# frontend (from frontend/)
npm ci
npm run dev                               # :5173, proxies /api to :8000 (backend must be running)
npm run typecheck && npm run lint && npm test
npm run build                             # → dist/, served by FastAPI
```

### Audio fixtures

`backend/tests/fixtures/` ships **without** recordings. Add 16 kHz mono WAVs (≤ 60 s) of adult readings of
the seed passages, named `<lang>-<passage-slug>-<n>.wav`:

```bash
ffmpeg -i in.m4a -ac 1 -ar 16000 backend/tests/fixtures/en-paragraph-kite-1.wav
```

They drive `scripts/bench_latency.py` and the Playwright fake microphone. Consented child recordings
never go here.

### End-to-end (Playwright)

Needs: a built frontend, a seeded DB, the backend on `:8000` with the `fake` profile, and a WAV for the
fake microphone (default `backend/tests/fixtures/en-paragraph-kite-1.wav`).

```bash
# terminal 1 (backend/)
uv run python ../scripts/seed_demo.py --reset
ECR_SPEECH_PROFILE=fake uv run uvicorn app.main:app --port 8000

# terminal 2 (frontend/)
npm run build                             # if not built yet; restart uvicorn after the first build
npx playwright install chromium           # once
npm run e2e
```

Overrides: `E2E_PIN` (if you changed `ECR_DEMO_PIN`), `E2E_FAKE_MIC=<path to wav>`, `E2E_BASE_URL`.

---

## 10. Troubleshooting

| Symptom | Fix |
|---|---|
| `uv sync --extra speech` fails resolving torch / onnxruntime | Intel Mac — use §2 (fake profile) and run models on Apple silicon / Linux |
| `:8000` returns `{"note": "frontend not built …"}` | `cd frontend && npm run build`, then restart uvicorn (dist is detected at startup) |
| PIN accepted but you land back on the PIN screen | `ECR_COOKIE_SECURE=true` while serving plain `http://` — set it to `false` (see §3) |
| Microphone button does nothing on the phone | not HTTPS, or opened in an in-app browser — use Chrome / Safari over a tunnel or mkcert |
| `Database already seeded. Use --reset to start over.` | run `seed_demo.py --reset` (wipes all data) |
| First assessment is very slow | models load lazily — Me → **Warm up models**, or `ECR_WARMUP_ON_STARTUP=true` |
| Scoring slower than ~10 s per clip | `ECR_SPEECH_PROFILE=light` (download its models first) |
| `npm ci` / `vite` complains about Node | upgrade to Node ^20.19 or ≥ 22.12 |
| Server tries to reach Hugging Face offline | start with `HF_HUB_OFFLINE=1` |
| Want a clean slate | stop uvicorn, delete `backend/data/`, re-seed |

---

## 11. Demo Day run-book (T-Hub) — Mac mini at home, Cloudflare quick tunnel

Full checklist with status: [`DEMO_DAY_PLAN.md`](DEMO_DAY_PLAN.md).

1. Night before (on the mini, via remote access): `git pull`, `uv sync --extra speech --group dev`,
   `download_models.py --profile default` and `--profile light`, `seed_demo.py --reset`, `npm ci && npm run build`, run `bench_latency.py`
   on the fixture clips (target ≤ 10 s). Energy settings: prevent sleep, restart after power failure.
   Charge the phone, copy fallback WAVs to the phone.
2. 30 min before (remote): from `backend/` start
   `uv run python ../scripts/demo.py` (with `ECR_HF_OFFLINE=true` in `.env`) and leave it running. One
   command starts uvicorn (kept awake with `caffeinate`, log in `backend/data/uvicorn.log`) and the
   Cloudflare quick tunnel, restarts either if it drops, and stops both on Ctrl-C.
   Scan the QR code it prints with the phone camera (or send the printed URL), Me → **Warm up models**, open the URL on the phone over
   mobile data, record one test reading end-to-end.
3. Script: volunteer reads the Class-3 Telugu story → results (word marks, replay) → practice sheet
   PDF; then the English paragraph; then DEO drill-down District → Mandal → School → Class.
4. If the mic fails: **Upload a recording instead** with a fallback WAV. If a model is slow: restart with
   `ECR_SPEECH_PROFILE=light`. If the tunnel drops, `demo.py` restarts it by itself: scan the new QR. If the mini / home internet is unreachable: slides only (no local
   fallback — the Intel laptop cannot run the models).

---

## 12. Honest notes

* Child speech is out-of-distribution for every open model; thresholds in `levels.yaml` must be
  calibrated on consented child recordings before any claim.
* Seed passages are AI-drafted; a native Telugu teacher must review `content/passages/te.yaml`.
* MMS aligner weights are CC-BY-NC and are now used for English only; Telugu runs on MIT IndicConformer.
  Switch English to `parakeet_ctc_en_aligner` (CC-BY-4.0) if the benchmark shows it is as good.
* Scoring will never be 100% on children's speech; the realistic target is ≥ 90% word agreement with a
  trained rater (κ ≥ 0.8). *Uncertain* marks and the teacher's ▶ / override cover the rest.
* Deferred to the pilot: WhatsApp delivery, Telugu TTS voice note, comprehension questions. The
  teacher app is an installable PWA (no Flutter app).