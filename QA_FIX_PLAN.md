# QA pass and fix plan, 30 Nov 2026 (rehearsal day)

These findings come from driving the live tunnel build with Playwright at phone size (390×844) and
desktop size (1280×800). Every persona was tested: Teacher, Headmaster, MEO, DEO and Admin. Recordings
were uploaded through the UI, using macOS TTS in English and Telugu. Your failed recordings from
29 Nov (assessments 990–992) were re-run offline to find the root cause.

**Status: approved 30 Nov. Scope is P0 + P1. Branch `qa-fixes-2026-11-30`.**
Decisions: #9 marks substitutions as *substituted* (unless the aligner is ≥ 0.85); #10 adds an 80% coverage
rule (or the 60 s timer ran out); test assessments 998–1001 are left for the plan-B re-seed.

## What works (verified)
- PIN gate (a wrong PIN shows an error), persona picker, switching persona, Telugu and English UI toggle.
- Scope enforcement: HM and MEO get 403 for other schools, mandals, students, assessments, audio and sheets.
- Upload → score in 1–2 s. The progress stages render.
- Result page, tap-a-word dialog with snippet playback, teacher override (the sheet follows the override).
- Practice sheet page, PDF download (Telugu shaping is correct), CSV export, cycle and language filters.
- DEO drill-down district → mandal → school → class → child. Model warm-up works (shows per-model timings).
- Too-short clip gives a clear toast. Mic denied gives "Microphone not available, upload instead".

## P0: fix before Demo Day (demo-critical, small and contained)

| # | Bug | Evidence | Fix | Files |
|---|---|---|---|---|
| 1 | **Whisper hallucination loop → "Could not score this recording".** Your 18 s English reading (assessment 991) transcribed as `"Do Do Do …"` ×444, so nothing matched and the result was needs_rerecord. | Offline re-run of `data/audio/assessment_991.wav` | Add anti-hallucination generate kwargs (`temperature` fallback tuple, `compression_ratio_threshold=1.35`, `logprob_threshold=-1.0`, `no_speech_threshold`, `condition_on_prev_tokens=False`). Detect degenerate transcripts (one token makes up >50% of ≥10 words) and drop ASR, so scoring **degrades to aligner-only** instead of asking for a re-record. Unit test with a fake transcript. | `app/speech/whisper_provider.py`, `app/scoring/pipeline.py`, `tests/` |
| 2 | **Telugu spelling variant ళ్ళ/ళ్ల counted as a mistake.** నీళ్ళు heard as నీళ్లు was marked *mispronounced* (sim 0.63). The demo story `te-story-kaki-1` has నీళ్ళ/నీళ్ళు six times and రాళ్ళు twice. | Assessment 1000, `word_similarity()` | Add a variant rule `ళ్ల → ళ్ళ` (`ళ్ల` → `ళ్ళ`). Bump the variants version. Add a test pair. | `content/variants_te.yaml`, `tests/test_similarity*` |
| 3 | **Words after the child stops get marked *skipped* or *read*.** The reader stopped at అలసిపోయింది; the next word చివరికి became *skipped* (counted as an error) and ఒక became *read*. This breaks the "past the stop point → not_reached, never skipped" rule. | Assessment 1000 (`prefix_tail_tolerance: 2`) | In `merge_marks`, a word after `prefix.last_matched` with **no ASR match** becomes `not_reached`, or `uncertain` if the aligner is strong. It is never skipped or read. Regression test. | `app/scoring/merge.py`, `tests/test_scoring.py` |
| 4 | **Record button hidden on phones.** On the reading step the sticky "Score this reading" bar covers the mic. With the Telugu demo story the mic is completely below the fold, and so are the "Upload instead" fallback and the mic-error message. | Screenshots `a-4-viewport.png`, `te-step4.png` | Move the record ring, timer and Upload link into the sticky bottom bar (next to or replacing Score), or cap the passage card height with its own scroll. | `features/assess/ReadingStep.tsx`, `pages/AssessNewPage.tsx` |
| 5 | **Letter tap-marking shows "Continue" instead of the result** until a manual reload. The page reads the cached *draft*; the items POST bypasses the query cache. "Continue" would create a duplicate assessment. | Assessment 1001 | After `POST …/items`, call `qc.setQueryData(keys.assessment(id), done)` (or use `useSubmitItems`) and invalidate the student query. | `pages/AssessNewPage.tsx` |
| 6 | **Recorder fragile on iOS Safari and Firefox.** `new AudioContext({sampleRate:16000})` with a 44.1/48 kHz mic. Firefox throws on `createMediaStreamSource`, which the try/catch doesn't cover. Safari has known silent or garbled capture at non-native rates, and the context is created after an `await`, outside the user gesture. Assessment 990 was near-silent (RMS 0.007, 3.7% voiced). | Code review, `recorder.ts:43-47` | Create and resume the AudioContext synchronously in the tap handler at the **native rate**, then downsample in JS (the `downsample()` helper already exists). Test on the real demo phone. | `src/audio/recorder.ts` |
| 7 | **The privacy copy is false for this deployment.** The app says "Audio and child data never leave this device", "processed on this device", and the PDF says "generated on-device". Audio is uploaded through Cloudflare to the Mac mini. A government panel may ask about this. The Me page also prints the claim twice. | Me page, consent step, progress screen, PDF footer | Reword to "Processed on our own server, no cloud AI services; recordings deleted after 7 days". Set `on_device: false`. Show the statement once. | `i18n/te.json`, `i18n/en.json`, `api/speech.py`, `pdf.py`, `MePage.tsx` |
| 8 | **Phone pages scroll sideways.** Me is 656 px wide, Passages 697 px and Dashboard 448 px on a 390 px screen. Causes: unbroken `rules_version` string, provider badge, chart cards. The DEO drill-down "Open" links sit off-screen inside the table. | Screenshots `t-me.png`, `t-passages.png`, `deo-1.png` | `break-all` on the rules string and badges, `min-w-0` on chart cards. Make the **row name itself the drill-down link**. | `MePage.tsx`, `PassagesPage.tsx`, `DashboardPage.tsx` |

## P1: correctness and protocol (need your decision, see the questions)

| # | Issue | Proposal |
|---|---|---|
| 9 | **Substitutions show as *uncertain*.** "field" read as "farm" → uncertain, so accuracy stays 100%. Cause: `merge.py` marks uncertain whenever the aligner score is ≥ 0.5, and MMS forced alignment usually scores the wrong word that high. The demo plan expects "substituted". | When ASR similarity is below `sim_mispronounced_min`, mark **substituted** unless the aligner is very strong (≥ 0.85, a new `align_override_min` threshold). Tune it on the fallback WAVs. |
| 10 | **A child who stops early still passes.** 19 of 43 words read, then stop → "Paragraph, passed, moved up from Letter!". `pass_criteria` has no coverage requirement. | Add `min_coverage` (for example 0.8 of the passage reached, unless the 60 s timer ran out) to `levels.yaml`, enforced in `metrics.compute_outcome`. |
| 11 | Failing Story puts the child at Paragraph untested, and the result shows "moved up from Word!" and "not yet at this level" together. | Label it as provisional ("start at Paragraph next time"). Show "moved up" only when the level was passed. |
| 12 | "Save anyway" sends `force=true`, which also bypasses the 409 that protects a passage **already used in assessments**. Editing its text breaks earlier results. | Split it into `force_validation`. Never allow a text change on a used passage. Show the 409 message in translated text. |
| 13 | Archive has **no confirmation and no undo**. Any teacher can archive the demo story for everyone. The toast just says "Archive". | Add a confirm dialog and an "Archived" toast. Limit editing and archiving to admin (and possibly HM) for the demo. |
| 14 | Teacher Home calls `/dashboard/summary` before the classroom loads → **422** on every load. It also hard-codes `lang: "te"`, and "Not assessed" means *this cycle*, while the class list shows earlier results. | Add an `enabled: !!classroom` guard, a te/en toggle, and the label "Not assessed this cycle". |
| 15 | Breadcrumb levels above the user's scope (HM → district, MEO → district) are links that lead to "Outside your scope. Try again" (and retry fails again). | Render ancestors above the user's scope as plain text. |
| 16 | needs_rerecord results save no transcript or quality data, so failures can't be diagnosed. Near-silent audio says "No words recognised. Check the passage". | Persist the `quality` dict (hypothesis excerpt, matched count, voiced ratio). Add a voiced-ratio precheck → the "too quiet" message. |

## P2: polish (quick, low risk)
- Upload shows `audio/wav` instead of the file name and duration.
- "Words to read again" keeps punctuation (`hands.`).
- A letter marked ✗ renders as *mispronounced*. Letter passages say "10 words". "Tap a word to see what was heard" appears for teacher-marked items.
- Raw developer text in the passage dialog: `word_count=11 outside [40, 80]`, `Paragraph · oral_reading`. Toasts say "Save"/"Archive" instead of "Saved"/"Archived".
- Movement chart legend shows a black "Children" swatch. The "Not assessed" axis label is clipped and that bar dwarfs the real distribution.
- Level-badge text sits high in the pill. Class-list rows wrap the English badge under the Telugu one.
- "Class 3-A" is not localized in the Telugu UI. Persona cards truncate on phones and repeat the role three times.
- Officials see a "Home" tab that only redirects to Dashboard. Warm-up has no "done" toast and is shown to teachers.
- Logout triggers three 401s (queries refetch before navigation). A deep link is lost after PIN and login.
- Whisper drops the first word after a long lead-in silence (993: "Every" missing). Watch for this on the fallback WAVs.

## Demo data and ops
- Grade 3 expects "story", but no seeded Class 3 child is at story, so every Grade 3 class shows **0% at grade level**. Consider adjusting the seed distribution.
- My QA runs created assessments **998–1001** (998 has a test override "QA test override"). The planned
  `seed_demo.py --reset` (plan B) removes them, or I can delete just those rows.
- `.playwright-mcp/` (screenshots, TTS WAVs) is not in `.gitignore`.
- Fallback WAV fixtures (plan C) still don't exist. `backend/tests/fixtures/` has only a README.

## How each fix will be verified
1. Backend: new unit tests for #1, #2, #3 (plus #9 and #10 if approved); `uv run pytest`, `ruff check`.
2. Frontend: `npm run typecheck && npm run lint && npm test && npm run build`.
3. Restart uvicorn (you, since it runs in your terminal), then re-run this Playwright pass on the tunnel:
   the same TTS clips, the Telugu story (expect నీళ్ళ read and the tail not_reached), assessment 991's audio
   (expect a score, not a re-record), letter flow (result without reload), phone-width screenshots with no
   sideways scroll and the mic visible.
4. On the real demo phone: one Telugu and one English recording (for #6).
