# Accuracy benchmark — synthetic TTS smoke test (2026-12-01)

> **Not child speech.** Clips were generated with macOS TTS (Geeta te_IN, Rishi en_IN) from
> `backend/tests/fixtures/eval/scenarios.yaml`. This checks the pipeline and rules end to end; it does
> not rank models for children. Re-run on real recordings (see README §6) before choosing defaults.
> Letter clips are not meaningful here: the TTS voice does not pronounce isolated Telugu letters.

## Telugu (IndicConformer ASR + IndicConformer CTC aligner)

| profile | words | agree | kappa | error P / R / F1 | false errors | uncertain | words-correct MAE | latency mean / max |
|---|---|---|---|---|---|---|---|---|
| default | 632 | 89.2% | 0.75 | 0.46 / 0.74 / 0.57 | 6.4% | 2.8% | 2.5 | 1.5s / 4.7s |

### default

Recall per true mark: read 89% (n=487), substituted 33% (n=12), mispronounced 46% (n=13), skipped 90% (n=10), not_reached 100% (n=110)

Events found: repetition 2/2, self_correction 2/5, hesitation 1/1, insertion 1/1

Confusion (rows = truth):

| truth \ predicted | read | substituted | mispronounced | skipped | not_reached | uncertain |
|---|---|---|---|---|---|---|
| read | 435 | 2 | 28 | 1 | 4 | 17 |
| substituted | 1 | 4 | 3 | 1 | 2 | 1 |
| mispronounced | 4 | 2 | 6 | 1 | 0 | 0 |
| skipped | 0 | 0 | 0 | 9 | 1 | 0 |
| not_reached | 0 | 0 | 0 | 0 | 110 | 0 |

| clip | agree | time | disagreements (word:truth→predicted) |
|---|---|---|---|
| te-badi-01 | 92% | 4.7s | రాము:read→uncertain |
| te-badi-02 | 92% | 0.5s | రాము:read→uncertain |
| te-badi-03 | 92% | 0.5s | రాము:read→uncertain |
| te-badi-04 | 77% | 0.8s | రాము:read→substituted బడికి:substituted→skipped వెళ్ళాడు.:read→mispronounced |
| te-uru-01 | 100% | 2.0s |  |
| te-uru-02 | 95% | 2.0s | రామాపురం.:substituted→mispronounced గట్టు:mispronounced→substituted |
| te-uru-03 | 100% | 1.6s |  |
| te-uru-04 | 100% | 1.7s |  |
| te-kaki-01 | 93% | 4.1s | వెతికింది.:read→mispronounced బావుల్లో:read→mispronounced కాకి:read→mispronounced బాధపడలేదు.:read→mispronounced రాళ్ళు:read→mispronounced రాళ్ళు:read→mispronounced |
| te-kaki-02 | 95% | 1.0s | దాహం:mispronounced→substituted నీళ్ళ:mispronounced→read వెతికింది.:read→mispronounced బావుల్లో:read→mispronounced |
| te-kaki-03 | 92% | 4.0s | వెతికింది.:read→mispronounced తీవ్రంగా:mispronounced→read బావుల్లో:read→mispronounced ముక్కు:mispronounced→read బాధపడలేదు.:read→mispronounced ఒక్కొక్క:mispronounced→read రాళ్ళు:read→mispronounced |
| te-kaki-04 | 89% | 3.0s | వెతికింది.:read→mispronounced బావుల్లో:read→mispronounced కనిపించింది.:read→mispronounced కుండ:read→substituted కాకి:read→mispronounced కాకి:read→mispronounced బాధపడలేదు.:read→mispronounced రాళ్ళు:read→mispronounced |
| te-words-01 | 90% | 0.9s | కాకి:read→skipped |
| te-words-02 | 90% | 0.8s | కాకి:mispronounced→skipped |
| te-achchulu-01 | 30% | 0.3s | అ:read→uncertain ఇ:read→mispronounced ఈ:read→uncertain ఉ:read→uncertain ఊ:read→uncertain ఏ:read→uncertain ఒ:read→mispronounced |
| te-achchulu-02 | 20% | 0.2s | అ:read→mispronounced ఆ:substituted→read ఇ:read→mispronounced ఈ:substituted→not_reached ఉ:read→not_reached ఊ:skipped→not_reached ఎ:read→not_reached ఏ:read→not_reached |
| te-hallulu-01 | 42% | 0.4s | క:read→mispronounced గ:read→uncertain ట:read→mispronounced డ:read→uncertain ప:read→uncertain మ:read→uncertain ర:read→uncertain |
| te-hallulu-02 | 58% | 0.4s | గ:substituted→uncertain ట:substituted→mispronounced డ:substituted→mispronounced ర:read→not_reached ల:substituted→not_reached |
| te-hallulu-03 | 58% | 0.3s | క:read→uncertain గ:read→uncertain ట:read→uncertain డ:read→uncertain న:read→mispronounced |

## English (four candidate profiles)

| profile | words | agree | kappa | error P / R / F1 | false errors | uncertain | words-correct MAE | latency mean / max |
|---|---|---|---|---|---|---|---|---|
| default | 350 | 94.3% | 0.80 | 0.85 / 0.88 / 0.87 | 1.3% | 3.1% | 1.0 | 1.0s / 8.5s |
| en_whisper_mms | 350 | 93.7% | 0.78 | 0.82 / 0.88 / 0.85 | 1.7% | 3.1% | 1.1 | 1.3s / 3.4s |
| en_parakeet_tdt_ctc | 350 | 94.3% | 0.79 | 0.81 / 0.85 / 0.83 | 1.7% | 2.6% | 0.9 | 1.9s / 13.0s |
| en_parakeet_ctc | 350 | 93.7% | 0.78 | 0.77 / 0.88 / 0.82 | 2.3% | 2.6% | 1.1 | 1.5s / 9.5s |

### default

Recall per true mark: read 95% (n=302), substituted 67% (n=6), mispronounced 83% (n=6), skipped 86% (n=14), not_reached 100% (n=22)

Events found: repetition 3/3, self_correction 2/4, hesitation 1/1, insertion 1/1

Confusion (rows = truth):

| truth \ predicted | read | substituted | mispronounced | skipped | not_reached | uncertain |
|---|---|---|---|---|---|---|
| read | 287 | 0 | 3 | 1 | 1 | 10 |
| substituted | 1 | 4 | 0 | 0 | 0 | 1 |
| mispronounced | 1 | 0 | 5 | 0 | 0 | 0 |
| skipped | 0 | 1 | 1 | 12 | 0 | 0 |
| not_reached | 0 | 0 | 0 | 0 | 22 | 0 |

| clip | agree | time | disagreements (word:truth→predicted) |
|---|---|---|---|
| en-cat-01 | 100% | 8.5s |  |
| en-cat-02 | 100% | 0.4s |  |
| en-cat-03 | 94% | 0.4s | my:mispronounced→read |
| en-cat-04 | 100% | 0.3s |  |
| en-cat-05 | 94% | 0.5s | see:read→mispronounced |
| en-kite-01 | 100% | 0.9s |  |
| en-kite-02 | 100% | 0.8s |  |
| en-kite-03 | 98% | 0.5s | up.:read→mispronounced |
| en-kite-04 | 100% | 1.1s |  |
| en-kite-05 | 100% | 0.9s |  |
| en-cvc-01 | 100% | 0.6s |  |
| en-cvc-02 | 80% | 0.5s | pig:skipped→substituted bus:read→skipped |
| en-letters-01 | 60% | 0.1s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→uncertain |
| en-letters-02 | 60% | 0.1s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→uncertain |
| en-letters-03 | 30% | 0.1s | a:read→uncertain b:substituted→uncertain c:read→uncertain d:substituted→read e:read→mispronounced f:skipped→mispronounced h:read→not_reached |

### en_whisper_mms

Recall per true mark: read 95% (n=302), substituted 67% (n=6), mispronounced 67% (n=6), skipped 86% (n=14), not_reached 100% (n=22)

Events found: repetition 3/3, self_correction 2/4, hesitation 1/1, insertion 1/1

Confusion (rows = truth):

| truth \ predicted | read | substituted | mispronounced | skipped | not_reached | uncertain |
|---|---|---|---|---|---|---|
| read | 286 | 0 | 4 | 1 | 1 | 10 |
| substituted | 1 | 4 | 0 | 0 | 0 | 1 |
| mispronounced | 1 | 1 | 4 | 0 | 0 | 0 |
| skipped | 0 | 1 | 1 | 12 | 0 | 0 |
| not_reached | 0 | 0 | 0 | 0 | 22 | 0 |

| clip | agree | time | disagreements (word:truth→predicted) |
|---|---|---|---|
| en-cat-01 | 100% | 3.4s |  |
| en-cat-02 | 100% | 1.1s |  |
| en-cat-03 | 94% | 1.1s | my:mispronounced→read |
| en-cat-04 | 100% | 1.1s |  |
| en-cat-05 | 88% | 1.2s | see:read→mispronounced It:read→mispronounced |
| en-kite-01 | 100% | 1.8s |  |
| en-kite-02 | 98% | 1.8s | goes:mispronounced→substituted |
| en-kite-03 | 98% | 1.3s | up.:read→mispronounced |
| en-kite-04 | 100% | 1.9s |  |
| en-kite-05 | 100% | 1.9s |  |
| en-cvc-01 | 100% | 1.1s |  |
| en-cvc-02 | 80% | 1.1s | pig:skipped→substituted bus:read→skipped |
| en-letters-01 | 60% | 0.1s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→uncertain |
| en-letters-02 | 60% | 0.1s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→uncertain |
| en-letters-03 | 30% | 0.1s | a:read→uncertain b:substituted→uncertain c:read→uncertain d:substituted→read e:read→mispronounced f:skipped→mispronounced h:read→not_reached |

### en_parakeet_tdt_ctc

Recall per true mark: read 95% (n=302), substituted 67% (n=6), mispronounced 67% (n=6), skipped 86% (n=14), not_reached 100% (n=22)

Events found: repetition 3/3, self_correction 2/4, hesitation 1/1, insertion 1/1

Confusion (rows = truth):

| truth \ predicted | read | substituted | mispronounced | skipped | not_reached | uncertain |
|---|---|---|---|---|---|---|
| read | 288 | 0 | 4 | 1 | 1 | 8 |
| substituted | 1 | 4 | 0 | 0 | 0 | 1 |
| mispronounced | 2 | 0 | 4 | 0 | 0 | 0 |
| skipped | 0 | 1 | 1 | 12 | 0 | 0 |
| not_reached | 0 | 0 | 0 | 0 | 22 | 0 |

| clip | agree | time | disagreements (word:truth→predicted) |
|---|---|---|---|
| en-cat-01 | 100% | 13.0s |  |
| en-cat-02 | 100% | 1.3s |  |
| en-cat-03 | 94% | 1.2s | my:mispronounced→read |
| en-cat-04 | 100% | 0.8s |  |
| en-cat-05 | 100% | 0.9s |  |
| en-kite-01 | 100% | 1.7s |  |
| en-kite-02 | 95% | 1.7s | goes:mispronounced→read friend:read→mispronounced |
| en-kite-03 | 100% | 1.1s |  |
| en-kite-04 | 100% | 2.4s |  |
| en-kite-05 | 100% | 1.9s |  |
| en-cvc-01 | 100% | 0.9s |  |
| en-cvc-02 | 80% | 0.8s | pig:skipped→substituted bus:read→skipped |
| en-letters-01 | 60% | 0.3s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→mispronounced |
| en-letters-02 | 60% | 0.3s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→mispronounced |
| en-letters-03 | 30% | 0.3s | a:read→uncertain b:substituted→uncertain c:read→uncertain d:substituted→read e:read→mispronounced f:skipped→mispronounced h:read→not_reached |

### en_parakeet_ctc

Recall per true mark: read 95% (n=302), substituted 67% (n=6), mispronounced 50% (n=6), skipped 93% (n=14), not_reached 100% (n=22)

Events found: repetition 2/3, self_correction 2/4, hesitation 1/1, insertion 1/1

Confusion (rows = truth):

| truth \ predicted | read | substituted | mispronounced | skipped | not_reached | uncertain |
|---|---|---|---|---|---|---|
| read | 286 | 1 | 5 | 1 | 1 | 8 |
| substituted | 1 | 4 | 0 | 0 | 0 | 1 |
| mispronounced | 1 | 2 | 3 | 0 | 0 | 0 |
| skipped | 0 | 0 | 1 | 13 | 0 | 0 |
| not_reached | 0 | 0 | 0 | 0 | 22 | 0 |

| clip | agree | time | disagreements (word:truth→predicted) |
|---|---|---|---|
| en-cat-01 | 100% | 9.5s |  |
| en-cat-02 | 100% | 0.5s |  |
| en-cat-03 | 94% | 0.6s | my:mispronounced→read |
| en-cat-04 | 100% | 0.5s |  |
| en-cat-05 | 82% | 0.8s | I:read→substituted see:read→skipped It:read→mispronounced |
| en-kite-01 | 100% | 1.4s |  |
| en-kite-02 | 95% | 1.3s | goes:mispronounced→substituted friend:read→mispronounced |
| en-kite-03 | 100% | 0.7s |  |
| en-kite-04 | 100% | 2.4s |  |
| en-kite-05 | 100% | 1.9s |  |
| en-cvc-01 | 100% | 0.9s |  |
| en-cvc-02 | 90% | 0.7s | red:mispronounced→substituted |
| en-letters-01 | 60% | 0.4s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→mispronounced |
| en-letters-02 | 60% | 0.3s | a:read→uncertain e:read→uncertain h:read→uncertain i:read→mispronounced |
| en-letters-03 | 30% | 0.3s | a:read→uncertain b:substituted→uncertain c:read→uncertain d:substituted→read e:read→mispronounced f:skipped→mispronounced h:read→not_reached |
