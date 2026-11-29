# Every Child Reads — TISC 2026 · Challenge 06

Telugu + English **voice reading assessment** and **TaRL teacher companion** for the Department of
School Education, Telangana. A child reads a graded passage on the teacher's phone; seconds later the
teacher sees the NIPUN/ASER reading level, WCPM, every word marked (read / substituted / mispronounced /
skipped / not reached / uncertain), recurring akshara patterns, the TaRL group with a 10-minute activity,
and a printable practice sheet. HM / MEO / DEO dashboards roll the results up from class to district.

> **Demo Day checklist and hand-off: see [`DEMO_DAY_PLAN.md`](DEMO_DAY_PLAN.md).**

**Everything runs on one machine. No hosted API is called — audio and child data never leave the device.**

```
every-child-reads/
├── backend/     FastAPI · SQLite · speech providers · scoring · PDF   (Python 3.11, uv)
├── frontend/    React 19 PWA · Tailwind 4 · shadcn/ui                  (Node 20+, Vite)
├── content/     YAML: ladder, protocol, TaRL rules, patterns, variants, validation, seed passages
└── scripts/     seed_demo.py · download_models.py
```

---

## 1. Quick start (Apple-silicon Mac mini / any Linux box)

> **Intel Macs cannot install `--extra speech`**: `uv.lock` pins torch / torchaudio / onnxruntime
> versions that ship macOS wheels for arm64 only. On an Intel Mac use `uv sync --group dev`
> (fake speech profile: tests, UI work) and run the real models on the Apple-silicon mini.

```bash
# tools
brew install uv node cloudflared mkcert          # macOS; on Linux use your package manager

# backend (app + local speech models)
cd backend
uv sync --extra speech --group dev               # first time: downloads torch, transformers, onnxruntime …
cp .env.example .env                              # edit DEMO_PIN / SECRET_KEY if you like

# models (one-off, needs internet; ~3 GB) — cached under backend/models and ~/.cache/huggingface
uv run python ../scripts/download_models.py --profile default

# demo data (synthetic district -> mandals -> schools -> classes -> children, 2 cycles, seed passages)
uv run python ../scripts/seed_demo.py --reset

# frontend build (served by FastAPI from the same origin)
cd ../frontend && npm ci && npm run build && cd ../backend

# run
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
# open http://localhost:8000  (PIN: 2026) — warm up the models from Me -> "Warm up models"
```

Windows (authoring only): `python -m pip install --user uv`, then `python -m uv …` instead of `uv …`.

---

## 2. Phones need HTTPS for the microphone — ways to serve

| Path | When | How |
|---|---|---|
| **Home Mac mini + Cloudflare named tunnel** (Demo Day setup) | mini stays at home; stable URL for a printed QR | On the mini, once: `cloudflared tunnel login` → `cloudflared tunnel create ecr` → `cloudflared tunnel route dns ecr ecr.<domain>` → write `~/.cloudflared/config.yml` (below) → `sudo cloudflared service install`. Set `ECR_COOKIE_SECURE=true`. Bind uvicorn to `127.0.0.1:8000`. |
| **Cloudflare quick tunnel** | venue Wi-Fi has internet | `cloudflared tunnel --url http://localhost:8000` → open the printed `https://…trycloudflare.com` URL on the phone |
| **Offline hotspot + mkcert** | no internet at the venue | macOS: System Settings → Sharing → Internet Sharing (share Ethernet/Wi-Fi to Wi-Fi). `mkcert -install && mkcert <mac-lan-ip>` then `uv run uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile <ip>-key.pem --ssl-certfile <ip>.pem`. Install the mkcert root CA on the demo phone once (`mkcert -CAROOT`). |
| **Laptop only** | last resort | open `http://localhost:8000` on the Mac itself; `localhost` is treated as secure, the Mac's mic works. The results screen projects fine. |

Open the URL in **Chrome (Android) or Safari (iOS)** — chat-app in-app browsers block the microphone.
Print the URL as a QR code: `uv run python -c "import qrcode;qrcode.make('https://<url>').save('qr.png')"`.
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

## 3. Personas (after the PIN)

| Persona | Role | Sees |
|---|---|---|
| Lakshmi | Teacher | Class 3-A, ZPHS Shamirpet — Home = class at a glance, Assess, Passages |
| Ramesh | Headmaster | ZPHS Shamirpet — school dashboard |
| Sunitha | MEO | Shamirpet mandal |
| Venkateswarlu | DEO | Medchal-Malkajgiri district |
| Admin (SCERT) | Admin | everything; passage library curation |

All schools, children and results are **synthetic demo data** (banner shown in the app).

---

## 4. The assessment flow (teacher phone)

Class → child → language → passage (suggested by protocol: last result or class) → consent tick →
**reading screen** (large Telugu type, timer ring, live level meter, 60 s auto-stop; file-upload fallback) →
progress (listening → matching → scoring) → **result** (level badge, WCPM / accuracy, word-by-word with
"expected vs heard" + snippet replay, possible patterns, "Tomorrow, in class" activity, try one level
up/down, teacher override) → **practice sheet** (in-app + PDF).

Letter-level passages use **teacher tap-marks** (✓ / ✗ / skip); word lists and connected text use the
speech pipeline.

### How a recording is scored

1. Pre-checks: duration, RMS (silence → "please record again").
2. **ASR** (optional, per language) → hypothesis with word timings.
3. **Prefix detection**: hypothesis ↔ reference alignment finds how far the child got (words after that
   are *not reached*, never *skipped*).
4. **Forced alignment** of the reached prefix with MMS (`<star>` tokens absorb repetitions and
   self-corrections) → per-word confidence.
5. Merge → marks → WCPM (actual read duration) + accuracy → pass/fail against `content/levels.yaml` →
   level + suggestion; akshara/grapheme pattern buckets; TaRL group + activity + sheet.

If the ASR model fails or is disabled (`ECR_ASR_ENABLED=false` / profile `aligner_only`), the pipeline
still runs aligner-only and marks only read / uncertain / not reached.

---

## 5. Speech models (all local, swappable in `content/speech.yaml`)

| Role | Default | Alternatives in the file |
|---|---|---|
| Telugu ASR | `OpenVoiceOS/ai4bharat-indicconformer-te-onnx` (AI4Bharat IndicConformer, MIT) via **onnx-asr** | `sravaani_te` (IISc SraVaani-1.0), `indicconformer_te_int8` |
| English ASR | `openai/whisper-large-v3-turbo` (transformers) | `whisper_medium` |
| Aligner | `MahmoudAshraf/mms-300m-1130-forced-aligner` (Meta MMS, **CC-BY-NC 4.0 — demo use only**) | native-script IndicConformer CTC aligner (post-demo) |

Pick a profile with `ECR_SPEECH_PROFILE=default|sravaani|light|aligner_only|fake`.
Hardware is detected automatically (CUDA → Apple MPS/CoreML → CPU); override with
`ECR_TORCH_DEVICE=cpu` or `ECR_ONNX_PROVIDERS=CPUExecutionProvider`.

Benchmark on real clips before the demo:

```bash
cd backend
uv run python scripts/bench_latency.py --lang te --passage te-story-kaki-1 tests/fixtures/te-*.wav
uv run python scripts/bench_latency.py --lang en --passage en-paragraph-kite-1 --profile light clip.wav
```

---

## 6. Content is data

| File | What |
|---|---|
| `content/levels.yaml` | 6-level ladder, modes, colours, pass criteria, grade expectations, scoring thresholds |
| `content/protocol.yaml` | start level by class, try up/down, recording limits |
| `content/tarl_rules.yaml` | TaRL groups, 10-minute activities (te/en), sheet templates, drill banks |
| `content/patterns_te.yaml`, `patterns_en.yaml` | error-pattern buckets + tips |
| `content/variants_te.yaml` | orthographic equivalences (anusvara ~ homorganic nasal, …) |
| `content/passage_validation.yaml` | level-fit rules used by the validator |
| `content/passages/te.yaml`, `en.yaml` | **seed passages — DRAFT, native review pending** |

Edit, then re-seed (`scripts/seed_demo.py --reset`) or add passages in the app (Passages → Add); every
passage is validated and its tokenisation frozen on save. Thresholds carry a `rules_version` that is
stamped on every result.

---

## 7. Configuration (`backend/.env`, prefix `ECR_`)

| Variable | Default | Meaning |
|---|---|---|
| `ECR_DEMO_PIN` | `2026` | PIN gate in front of the persona screen |
| `ECR_SECRET_KEY` | dev value | cookie signing key |
| `ECR_SPEECH_PROFILE` | `default` | see §5 |
| `ECR_ASR_ENABLED` | `true` | turn ASR off → aligner-only |
| `ECR_AUDIO_RETENTION_DAYS` | `7` | recordings auto-deleted after this (research-consent recordings kept) |
| `ECR_WARMUP_ON_STARTUP` | `false` | load models when the server starts |
| `ECR_COOKIE_SECURE` | `false` | set `true` when served over HTTPS (tunnel / mkcert) |
| `ECR_DATABASE_URL` | `sqlite:///…/data/ecr.db` | swap for Postgres later |

---

## 8. Development

```bash
# backend
cd backend && uv sync --group dev
uv run ruff check . && uv run ruff format .
uv run pytest                      # uses the "fake" speech profile; no models needed

# frontend
cd frontend && npm ci
npm run dev                        # proxies /api to :8000
npm run typecheck && npm run lint && npm test
npm run e2e                        # Playwright with a fake microphone (needs a running backend)
```

---

## 9. Demo Day run-book (T-Hub, 1 Dec) — Mac mini at home, Cloudflare named tunnel

1. Night before (on the mini, via remote access): `git pull`, `uv sync --extra speech --group dev`,
   `download_models.py`, `seed_demo.py --reset`, `npm ci && npm run build`, run `bench_latency.py`
   on the fixture clips (target ≤ 10 s). Energy settings: prevent sleep, restart after power failure.
   Print the QR for `https://ecr.<domain>`, charge the phone, copy fallback WAVs to the phone.
2. 30 min before (remote): start
   `HF_HUB_OFFLINE=1 caffeinate -dis uv run uvicorn app.main:app --host 127.0.0.1 --port 8000`,
   confirm the `cloudflared` service is up, Me → **Warm up models**, open the URL on the phone over
   mobile data, record one test reading end-to-end.
3. Script: volunteer reads the Class-3 Telugu story → results (word marks, replay) → practice sheet
   PDF; then the English paragraph; then DEO drill-down District → Mandal → School → Class.
4. If the mic fails: **Upload a recording instead** with a fallback WAV. If a model is slow: restart with
   `ECR_SPEECH_PROFILE=light`. If the mini / home internet is unreachable: slides only (no local
   fallback — the Intel laptop cannot run the models).

## 10. Honest notes

* Child speech is out-of-distribution for every open model; thresholds in `levels.yaml` must be
  calibrated on consented child recordings before any claim.
* Seed passages are AI-drafted; a native Telugu teacher must review `content/passages/te.yaml`.
* MMS aligner weights are CC-BY-NC; replace with the MIT native-script aligner before procurement.
* Deferred to the pilot: WhatsApp delivery, Telugu TTS voice note, comprehension questions. The
  teacher app is an installable PWA (no Flutter app).
* `ECR_HF_OFFLINE` is defined in `config.py` but not wired up; use `HF_HUB_OFFLINE=1` instead.
