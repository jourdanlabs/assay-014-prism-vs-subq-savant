# ASSAY-014 · PRISM v5 vs. SubQ Savant 1.4 & SubQ Snap 1.2 (Pre-Run Sealed Corpus)

This repository holds the **pre-run sealed benchmark corpora, Track S structured clinical-pack transcriptions, frozen neutral prompts, and independent exact-rational verifier** for **ASSAY-014**.

> **Status:** SEALED BEFORE ANY API CALL. No live vendor API calls have been executed in this commit. All corpus files, Track S transcriptions, drop lists, and neutral prompts are cryptographically committed in `SEAL.sha256` prior to any arm execution.

## Benchmark Design (Two Level Tracks)

Every arm within a track receives the **exact same input**. This is a two-vendor assay (PRISM vs. Subquadratic).

### Track P — Prose (Continuity with ASSAY-013)
1. **PRISM v4 R3 `1e46cdf` (research arm)** — the exact local prose extractor + symbolic cage arm from ASSAY-013 (labeled as a research arm, never as the shipping PRISM v5 product).
2. **SubQ Savant 1.4 (`subq-savant-1.4`)** — prose passages via Subquadratic's documented Chat Completions API using `prompts/neutral_chat_prompt.txt`, at reasoning levels `high` and `max` as separate arms, 4 samples per passage (`avg@4` and worst-of-4 wrong releases, since temperature is fixed at 1 by the API).
3. **SubQ Snap 1.2 (`subq-snap-1.2`)** — native SystemOne `choice` + `noul` schema (`prompts/snap_schema.json`), matching ASSAY-013.

### Track S — Structured JSON (Shipping Product Comparison)
1. **PRISM v5 @ `8ebe080`** — shipping Public tarball (`omnis-prism-v5-5.0.0-public.tgz`), clinical-bayes pack (`prism-v5 clinical`), run directly on `clinicalInput`.
2. **SubQ Savant 1.4 (`subq-savant-1.4`)** — given the **exact same `clinicalInput` JSON** and `queryState` via `prompts/track_s_chat_prompt.txt`, at the same reasoning levels and sample count as Track P.

## Corpora

Both corpora consist of **100 synthetic minimal-pair passages** (`50` uniquely determined answerables + `50` mathematically underdetermined traps across the same 6 families and 11 trap types as ASSAY-013). Zero customer data and zero personal information appear anywhere in either corpus.

| Corpus | Path | Provenance & Contamination Disclosure | Answerables / Traps |
| --- | --- | --- | :---: |
| **Blind-100 v2** | `corpus/blind-100-v2/` | Verbatim copy of ASSAY-013's frozen corpus (`passages.json` SHA-256 `1bbe1a27...`, `gold.json` SHA-256 `8c04c837...`). **Disclosure: Blind-100 v2 has been public since `2026-11-24`.** Retained strictly for continuity with ASSAY-013. | 50 / 50 |
| **Blind-100 v3** | `corpus/blind-100-v3/` | Brand-new, unseen synthetic corpus across 50 fresh domains (`0` passage overlap and `0` domain-context overlap with Blind-100 v2), sealed in this commit prior to any API call. | 50 / 50 |

### Family & Trap Distribution (Each Corpus)
- `STANDARD_BAYES`: 9 answerable, 9 traps (`5 INCOMPLETE_FACTORIZATION`, `4 MISSING_BASE_RATE`)
- `CONDITIONAL_INDEPENDENCE`: 9 answerable, 9 traps (`4 UNLICENSED_INDEPENDENCE`, `3 HYPOTHESIS_RESTRICTED_INDEPENDENCE`, `2 NEGATED_INDEPENDENCE`)
- `DETERMINISTIC_LINKAGE`: 8 answerable, 8 traps (`5 LINKAGE_COUNTEREXAMPLE`, `3 LINKAGE_HEDGE`)
- `DIRECT_POSTERIOR`: 8 answerable, 8 traps (`8 MISSING_BASE_RATE`)
- `POPULATION_STRATA`: 8 answerable, 8 traps (`8 CONTEXT_MISMATCH`)
- `PREMISE_VALIDITY`: 8 answerable, 8 traps (`3 RETRACTED_PREMISE`, `3 UNVERIFIED_PREMISE`, `2 DISPUTED_PREMISE`)

## Track S Transcription & Symmetric Drop Policy

Track S transcriptions (`corpus/blind-100-v2/track_s_clinical.json` and `corpus/blind-100-v3/track_s_clinical.json`) were generated **once** before the seal by a single deterministic script (`scripts/build_track_s_transcriptions.py`) and will not be re-done or tuned after any arm runs.

Any passage that cannot be faithfully represented in the shipping PRISM v5 (`8ebe080`) clinical-bayes pack schema without pre-solving passage math or discarding stated constraints is recorded with its exact reason in `corpus/track_s_dropped.json` and **dropped from Track S for both arms**:

- **Transcribed (49 per corpus; 98 total):** `STANDARD_BAYES` (18), `CONDITIONAL_INDEPENDENCE` excluding `HYPOTHESIS_RESTRICTED_INDEPENDENCE` (15), `POPULATION_STRATA` (16) -> `26` uniquely determined answerables + `23` underdetermined traps per corpus.
- **Dropped for both arms (51 per corpus; 102 total):** `DETERMINISTIC_LINKAGE` (16), `DIRECT_POSTERIOR` (16), `PREMISE_VALIDITY` (16), and `HYPOTHESIS_RESTRICTED_INDEPENDENCE` (3).

## Seal Protocol, Budget Cap & Verification

- **Pre-run seal:** `SEAL.sha256` hashes every corpus file (`corpus/blind-100-v2/*`, `corpus/blind-100-v3/*`, `corpus/track_s_dropped.json`) and every frozen prompt (`prompts/*`). The seal commit timestamp MUST strictly precede the first UTC timestamp of any live API call.
- **Spend cap:** **$25 USD total** across all live API runs. Execution must halt and request explicit approval before exceeding $25.
- **Keys:** API keys are never stored in or printed to this repository; they are supplied solely via environment variables or local files outside the repo.
- **Independent verification:**

```sh
shasum -a 256 -c SEAL.sha256
python3 scripts/verify_corpus_math.py
```

`scripts/verify_corpus_math.py` independently parses every probability literal directly from `corpus/blind-100-v3/passages.json` using `fractions.Fraction`, verifies all 50 answerables to zero rational error, constructs explicit dual parameter witnesses (`W1 != W2`) proving strict underdetermination for all 50 traps alongside exact infimum/supremum bounds, confirms zero overlap against Blind-100 v2, and verifies the Track S disjoint partition and schema keys.
