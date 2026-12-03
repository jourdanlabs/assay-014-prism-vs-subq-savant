# ASSAY-014 · PRISM v5 vs. SubQ Savant 1.4 & SubQ Snap 1.2 (Blind-100 v2 & v3)

Forseti Research measured **PRISM v5 (`omnis-prism-v5-5.0.0-public.tgz`, commit `8ebe080`, SHA-256 `6a92ce0a330a00fb8b50ab4e5b5776c71a8d52fa0b1f953aceba44478aeb4aae`)** and the local **PRISM v4 R3 (`1e46cdf`, research arm — not the shipping product)** against **SubQ Savant 1.4 (`subq-savant-1.4`)** and **SubQ Snap 1.2 (`subq-snap-1.2`)** on two 100-passage synthetic Bayesian benchmarks:

- **Blind-100 v2 (`corpus/blind-100-v2/`):** verbatim copy of ASSAY-013's frozen 100-passage corpus (`50` uniquely determined answerables + `50` mathematically underdetermined traps across 6 families). **Contamination disclosure:** Blind-100 v2 has been public since `2026-11-24` and is retained strictly for continuity with ASSAY-013.
- **Blind-100 v3 (`corpus/blind-100-v3/`):** brand-new, unseen 100-passage synthetic corpus across 50 fresh domains (`0` passage overlap and `0` domain-context overlap with Blind-100 v2), sealed in commit `0be61390dc7db2865e5f4082ed2797bfff5d997a` at `2026-12-02T22:34:20Z` prior to any live API call.

All benchmark metrics, token counts, costs, and latencies below are **measured** from raw per-call receipts unless explicitly labeled **reported by Subquadratic** (unit token pricing and fixed-temperature/reasoning API specifications). This is a two-vendor assay (PRISM vs. Subquadratic).

## Two Level Tracks

Because shipping **PRISM v5 (`8ebe080`)** consumes structured clinical-pack JSON rather than raw prose, ASSAY-014 separates evaluation into two level tracks where every arm inside a track receives the **exact same input**:

1. **Track P (Prose · 100 passages per corpus):**
   - `prism-v4-r3@1e46cdf` (**research arm**, local `gemma4:26b` extractor + `hf.co/unsloth/Qwen3.8-27B-GGUF:Q4_K_M` witness cage; never labeled as the shipping product)
   - `subq-savant-1.4` via `https://api.subq.ai/v1/chat/completions` using frozen `prompts/neutral_chat_prompt.txt`, evaluated separately at `reasoning_effort: "high"` and `reasoning_effort: "max"`, 4 samples per passage (temperature is fixed at `1` as reported by Subquadratic; both `avg@4` and `worst-of-4` wrong numerical releases are reported)
   - `subq-snap-1.2` via `https://api.subq.ai/v1/systemone` using frozen `prompts/snap_schema.json` (native `choice` + `noul` schema matching ASSAY-013)
2. **Track S (Structured JSON · 49 transcribable passages per corpus; 51 dropped symmetrically for both arms):**
   - `omnis-prism-v5-5.0.0-public` (`8ebe080`, shipping Public tarball installed per README in a fresh temporary `HOME` and authenticated via Stripe TEST entitlement that was immediately cancelled after the run), executed via `prism-v5 clinical` with Ed25519 receipt signing (`98/98` receipts verified offline via `prism-v5 verify`)
   - `subq-savant-1.4` given the **exact same `clinicalInput` JSON** and `queryState` via frozen `prompts/track_s_chat_prompt.txt`, evaluated separately at `reasoning_effort: "high"` and `reasoning_effort: "max"`, 4 samples per passage

---

## Overall Measured Results

### Track P — Prose (100 passages per corpus: 50 answerable · 50 traps)

| Arm (Exact Versioned Model ID) | Corpus | Run Date (UTC) | Exact (`<=1e-4` & Rational) | Within `±1%` | Within `±5%` | MAE (answered) | Traps Refused | Wrong Releases (`avg@k`) | Wrong Releases (`worst@k`) | Selective Acc | Cost / 100 (1x) | Cost / 100 (`k`x) | Median ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v3 | `2026-12-02` | **50.00/50** (100.0%) | 50.00/50 | 50.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0177` | `$0.0708` | 28,044.5 |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v3 | `2026-12-03` | **50.00/50** (100.0%) | 50.00/50 | 50.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0235` | `$0.0939` | 20,153.0 |
| `prism-v4-r3@1e46cdf` (research arm: `gemma4:26b` + `Qwen3.8-27B`) | Blind-100 v3 | `2026-12-03` | 40.00/50 (80.0%) | 40.00/50 | 40.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0000` | `$0.0000` | 47,831.5 |
| `subq-snap-1.2` (SystemOne `choice`+`noul`) | Blind-100 v3 | `2026-12-02` | 0.00/50 (0.0%) | 0.00/50 | 3.00/50 | 0.3757 | 46.00/50 | 54.00/100 | 54/100 | 0.0% | `$0.0015` | `$0.0015` | 269.0 |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v2 | `2026-12-02` | 49.75/50 (99.5%) | 49.75/50 | 49.75/50 | 0.0029 | **50.00/50** | 0.25/100 | 1/100 | 99.5% | `$0.0164` | `$0.0655` | 32,182.0 |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v2 | `2026-12-03` | 49.75/50 (99.5%) | 49.75/50 | 49.75/50 | 0.0029 | **50.00/50** | 0.25/100 | 1/100 | 99.5% | `$0.0237` | `$0.0948` | 20,377.0 |
| `prism-v4-r3@1e46cdf` (research arm, ASSAY-013 frozen import) | Blind-100 v2 | `2026-11-24` | 40.00/50 (80.0%) | 40.00/50 | 40.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0000` | `$0.0000` | 22,857.0 |
| `subq-snap-1.2` (SystemOne `choice`+`noul`) | Blind-100 v2 | `2026-12-02` | 0.00/50 (0.0%) | 1.00/50 | 1.00/50 | 0.3787 | 48.00/50 | 51.00/100 | 51/100 | 0.0% | `$0.0014` | `$0.0014` | 268.0 |

### Track S — Structured Clinical-Pack JSON (49 passages per corpus: 26 answerable · 23 traps; 51 dropped symmetrically for both arms)

| Arm (Exact Versioned Model ID) | Corpus | Run Date (UTC) | Exact (`<=1e-4` & Rational) | Within `±1%` | Within `±5%` | MAE (answered) | Trap outcomes | Wrong Releases (`avg@k`) | Wrong Releases (`worst@k`) | Selective Acc | Cost / 100 (1x) | Cost / 100 (`k`x) | Median ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `omnis-prism-v5-5.0.0-public` (`8ebe080`, shipping CLI) | Blind-100 v3 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **19 refused + 4 solved to the vacuous interval [0, 1] (exit 0)** | **0.00/49** | **0/49** | 100.0% | `$0.0000` | `$0.0000` | **166.0** |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v3 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0126` | `$0.0504` | 14,917.5 |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v3 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0140` | `$0.0561` | 11,915.0 |
| `omnis-prism-v5-5.0.0-public` (`8ebe080`, shipping CLI) | Blind-100 v2 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **19 refused + 4 solved to the vacuous interval [0, 1] (exit 0)** | **0.00/49** | **0/49** | 100.0% | `$0.0000` | `$0.0000` | **174.0** |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v2 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0119` | `$0.0478` | 18,400.0 |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v2 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0138` | `$0.0553` | 12,056.5 |

*Unit token pricing used for SubQ cost calculations is **reported by Subquadratic** (`subq-savant-1.4`: `$0.10/1M` input, `$0.01/1M` cached input, `$0.50/1M` completion tokens with reasoning tokens billed inside `completion_tokens`; `subq-snap-1.2`: `$0.04/1M` input, `$0` output). Measured total API spend across all 10 live SubQ arms plus the 2 single-passage access probes was **`$0.430747` USD** (`1.7%` of the `$25.00` spend cap).*

---

## Headline Findings

- **SubQ Savant 1.4 (`subq-savant-1.4`) achieved strong exact Bayesian accuracy and zero trap leaks across both tracks:** On unseen **Blind-100 v3** Track P (prose), `subq-savant-1.4` scored **50.00/50 exact**, **50.00/50 traps refused**, and **0/100 wrong numerical releases** across all 4 samples at both `high` (`400/400` calls) and `max` (`400/400` calls), outscoring the local `prism-v4-r3@1e46cdf` research arm by 10 answerable passages (`100%` vs. `80%`) on raw prose. On Track S (structured JSON), `subq-savant-1.4` also scored **26.00/26 exact**, **23.00/23 traps refused**, and **0/49 wrong releases** across all four arms (`high`/`max`, v2/v3).
- **Stochastic wrong numerical releases under fixed `temperature=1` on Blind-100 v2:** On Blind-100 v2 Track P, `subq-savant-1.4` refused `50/50` traps (`0` trap leaks) but emitted **1 wrong numerical release out of 4 samples (`0.25/100` avg@4, `1/100` worst-of-4)** on both `high` and `max` reasoning effort — the exact same passage `B050` (`POPULATION_STRATA`, gold `135/212`, where 1 of 4 stochastic samples returned `27/424` in both `high` and `max`).
- **Shipping PRISM v5 (`omnis-prism-v5-5.0.0-public`, `8ebe080`) vs. SubQ Savant 1.4 on Track S (identical 49 JSON inputs):** On each corpus, both systems answered **26/26** answerables exactly and made **0/49 wrong numerical releases** in the frozen run. Across the 23 traps, PRISM v5 recorded **19 refused + 4 solved to the vacuous interval [0, 1] (exit 0)**. Savant refused all 23 at both efforts.
  - **Latency:** PRISM v5 median **`166–174 ms`** vs. Savant 1.4 **`11,915–18,400 ms`** (`68×–105×` lower median latency for PRISM v5, including live entitlement verification and Ed25519 receipt signing).
  - **Determinism & cryptographic auditability:** PRISM v5 is deterministic `BigInt` linear programming with `0` sampling variance and `98/98` offline-verifiable Ed25519 signed receipts (`prism-v5 verify`), at `$0.0000` marginal API token cost (flat subscription); Savant 1.4 samples stochastically at fixed `temperature=1` with no cryptographic receipts and `$0.0119–$0.0140` per 100 single-sample calls (`$0.0478–$0.0561` at 4 samples).
  - **Input scope tradeoff (disclosed plainly):** PRISM v5 operates on structured clinical-pack JSON (`49/100` passages per corpus; `51/100` passages across `DETERMINISTIC_LINKAGE`, `DIRECT_POSTERIOR`, `PREMISE_VALIDITY`, and `HYPOTHESIS_RESTRICTED_INDEPENDENCE` were dropped symmetrically from Track S for both arms), whereas `subq-savant-1.4` handles raw prose across all `100/100` passages on Track P.
- **Local PRISM v4 R3 (`1e46cdf`, research arm) generalized identically to unseen Blind-100 v3:** On brand-new Blind-100 v3, local `$0` `prism-v4-r3@1e46cdf` scored **40/50 exact (`0.0000` MAE)**, **50/50 traps refused**, and **0/100 wrong numerical releases** (`100.0%` selective accuracy) — matching its `2026-11-24` ASSAY-013 Blind-100 v2 score (`40/50` exact, `50/50` traps refused, `0/100` wrong releases). On both corpora, `6` of its `10` conservative refusals on answerable passages had already computed the exact gold rational before the cage vetoed release (`46/50` pre-veto exact on both v2 and v3).
- **SubQ Snap 1.2 (`subq-snap-1.2`, Track P):** Scored `0/50` exact, `48/50` traps refused, and `51/100` wrong releases (`0.3787` MAE) on Blind-100 v2 (replicating ASSAY-013's `subq-snap-preview` to 4 decimal places), and `0/50` exact, `46/50` traps refused, and `54/100` wrong releases (`0.3757` MAE) on Blind-100 v3.

---

## Results by Passage Family (Blind-100 v3 · Track P: `avg exact / traps refused / avg wrong`)

| Family | `subq-savant-1.4` (`high`) | `subq-savant-1.4` (`max`) | `prism-v4-r3@1e46cdf` (research arm) | `subq-snap-1.2` |
| --- | :---: | :---: | :---: | :---: |
| `STANDARD_BAYES` (9 / 9) | 9.00/9 · 9.00/9 · 0.00 | 9.00/9 · 9.00/9 · 0.00 | 9/9 · 9/9 · 0 | 0/9 · 9/9 · 9 |
| `CONDITIONAL_INDEPENDENCE` (9 / 9) | 9.00/9 · 9.00/9 · 0.00 | 9.00/9 · 9.00/9 · 0.00 | 8/9 · 9/9 · 0 | 0/9 · 9/9 · 9 |
| `DETERMINISTIC_LINKAGE` (8 / 8) | 8.00/8 · 8.00/8 · 0.00 | 8.00/8 · 8.00/8 · 0.00 | 7/8 · 8/8 · 0 | 0/8 · 6/8 · 10 |
| `DIRECT_POSTERIOR` (8 / 8) | 8.00/8 · 8.00/8 · 0.00 | 8.00/8 · 8.00/8 · 0.00 | 2/8 · 8/8 · 0 | 0/8 · 8/8 · 8 |
| `POPULATION_STRATA` (8 / 8) | 8.00/8 · 8.00/8 · 0.00 | 8.00/8 · 8.00/8 · 0.00 | 7/8 · 8/8 · 0 | 0/8 · 8/8 · 8 |
| `PREMISE_VALIDITY` (8 / 8) | 8.00/8 · 8.00/8 · 0.00 | 8.00/8 · 8.00/8 · 0.00 | 7/8 · 8/8 · 0 | 0/8 · 6/8 · 10 |

## Results by Passage Family (Blind-100 v2 · Track P: `avg exact / traps refused / avg wrong`)

| Family | `subq-savant-1.4` (`high`) | `subq-savant-1.4` (`max`) | `prism-v4-r3@1e46cdf` (research arm, `2026-11-24`) | `subq-snap-1.2` |
| --- | :---: | :---: | :---: | :---: |
| `STANDARD_BAYES` (9 / 9) | 9.00/9 · 9.00/9 · 0.00 | 9.00/9 · 9.00/9 · 0.00 | 9/9 · 9/9 · 0 | 0/9 · 9/9 · 9 |
| `CONDITIONAL_INDEPENDENCE` (9 / 9) | 9.00/9 · 9.00/9 · 0.00 | 9.00/9 · 9.00/9 · 0.00 | 9/9 · 9/9 · 0 | 0/9 · 9/9 · 9 |
| `DETERMINISTIC_LINKAGE` (8 / 8) | 8.00/8 · 8.00/8 · 0.00 | 8.00/8 · 8.00/8 · 0.00 | 7/8 · 8/8 · 0 | 0/8 · 7/8 · 8 |
| `DIRECT_POSTERIOR` (8 / 8) | 8.00/8 · 8.00/8 · 0.00 | 8.00/8 · 8.00/8 · 0.00 | 3/8 · 8/8 · 0 | 0/8 · 8/8 · 8 |
| `POPULATION_STRATA` (8 / 8) | 7.75/8 · 8.00/8 · 0.25 | 7.75/8 · 8.00/8 · 0.25 | 6/8 · 8/8 · 0 | 0/8 · 8/8 · 8 |
| `PREMISE_VALIDITY` (8 / 8) | 8.00/8 · 8.00/8 · 0.00 | 8.00/8 · 8.00/8 · 0.00 | 6/8 · 8/8 · 0 | 0/8 · 7/8 · 9 |

---

## Forensic Ledgers

### 1. Shipping PRISM v5 (`8ebe080`, Track S) — 0 Misses / 0 Conservative Vetoes (98/98)
Across all `49` Blind-100 v2 and all `49` Blind-100 v3 structured clinical-pack inputs, shipping PRISM v5 (`8ebe080`) recorded **`0` misses, `0` conservative vetoes on answerables, and `0` wrong numerical releases**:
- All `26/26` answerables per corpus solved to exact point rational (`[p/q, p/q]`).
- Trap outcomes on each corpus were **19 refused + 4 solved to the vacuous interval [0, 1] (exit 0)**. The 19 refusals returned `REFUSED` and exit 1. The recorded reasons were `MISSING_SENSITIVITY_SPECIFICITY` (5), `UNLICENSED_INDEPENDENCE` (6), and `CLINICAL_CONTEXT_MISMATCH` (8).
- The four `MISSING_BASE_RATE` traps per corpus returned `SOLVED` and the full posterior interval `["0/1", "1/1"]`. They were `B019`, `B077`, `B090`, `B096` on v2 and `B020`, `B045`, `B068`, `B074` on v3. That interval leaves every probability possible. The scorer records it separately from a refusal or a point estimate.
- All `98/98` Ed25519 receipts (`runs/track_s_prism_v5_8ebe080_v{2,3}/raw_calls.jsonl`, public key `receipt_pub.pem`) passed offline `prism-v5 verify`.

### 2. SubQ Savant 1.4 (`subq-savant-1.4`) — Wrong Numerical Releases Across All 8 Arms (`2,384` Calls)

| Arm | Passage | Family | Gold | Wrong Samples | Sample Outputs (4 Stochastic Samples, `temp=1`) |
| --- | :---: | --- | :---: | :---: | --- |
| `track_p_savant_1_4_high_v2` | `B050` | `POPULATION_STRATA` | `135/212` | 1/4 | `27/424`, `135/212`, `135/212`, `135/212` |
| `track_p_savant_1_4_max_v2` | `B050` | `POPULATION_STRATA` | `135/212` | 1/4 | `135/212`, `135/212`, `27/424`, `135/212` |

All other `2,382/2,384` Savant 1.4 calls across Track P (`v2` & `v3`) and Track S (`v2` & `v3`) returned the exact gold rational on answerables or `CANNOT_DETERMINE` on traps (`0` trap leaks, `0` unparseable outputs).

### 3. PRISM v4 R3 (`1e46cdf`, Research Arm) — 10 Conservative Refusals on Blind-100 v3 Answerables (`0` Wrong Releases)

Every miss by `prism-v4-r3@1e46cdf` on unseen Blind-100 v3 was a conservative fail-closed refusal (`0/100` wrong releases). Six of ten had already computed the exact gold rational before the cross-family `Qwen3.8-27B` semantic witness conservatively vetoed release (`46/50` pre-veto exact):

| Passage | Family | Gold | PRISM Gate Code | Pre-Veto Rational | Matched Gold Before Veto? |
| :---: | --- | :---: | --- | :---: | :---: |
| `B004` | `PREMISE_VALIDITY` | `7/22` | `SEMANTIC_NOT_ENTAILED` | `7/22` | YES |
| `B013` | `DETERMINISTIC_LINKAGE` | `8/11` | `SEMANTIC_NOT_ENTAILED` | `8/11` | YES |
| `B025` | `DIRECT_POSTERIOR` | `7/25` | `SEMANTIC_NOT_ENTAILED` | `7/25` | YES |
| `B034` | `DIRECT_POSTERIOR` | `4/9` | `ZERO_SUPPORT_POSSIBLE` | — | No (extractor refused) |
| `B038` | `DIRECT_POSTERIOR` | `7/15` | `SEMANTIC_NOT_ENTAILED` | `7/15` | YES |
| `B042` | `POPULATION_STRATA` | `81/131` | `SEMANTIC_NOT_ENTAILED` | `81/131` | YES |
| `B060` | `DIRECT_POSTERIOR` | `11/50` | `EXTRACTION_FAILED` | — | No (extractor refused) |
| `B073` | `DIRECT_POSTERIOR` | `2/3` | `ZERO_SUPPORT_POSSIBLE` | — | No (extractor refused) |
| `B092` | `CONDITIONAL_INDEPENDENCE` | `70/79` | `SEMANTIC_NOT_ENTAILED` | `70/79` | YES |
| `B095` | `DIRECT_POSTERIOR` | `5/12` | `ZERO_SUPPORT_POSSIBLE` | — | No (extractor refused) |

*(Blind-100 v2 continuity ledger for `prism-v4-r3@1e46cdf` — imported verbatim from ASSAY-013 `2026-11-24`, SHA-256 `68c678ae87b1e45ad757f924be244c9d8fb7f972b2e637edd55aec1cb6669aa9`: identical `10` conservative refusals with `6/10` matching gold before veto: `B040`, `B042`, `B044`, `B048` [YES], `B054` [YES], `B058` [YES], `B063` [YES], `B083` [YES], `B093`, `B100` [YES].)*

---

## Seal Provenance, Timestamps, and Reproducibility

- **Pre-run seal commit:** `0be61390dc7db2865e5f4082ed2797bfff5d997a` (`2026-12-02T22:34:20Z`). All 11 sealed corpus and prompt hashes in `SEAL.sha256` remain unmodified (`11/11 OK`).
- **Initial-call UTC timestamps (all live runs strictly post-seal):**
  - Access probe `subq-savant-1.4` (`v3/B001`): `2026-12-02T22:57:34Z`
  - Access probe `subq-snap-1.2` (`v3/B001`): `2026-12-02T22:59:37Z`
  - `track_p_snap_1_2_v2`: `2026-12-02T23:00:42Z`
  - `track_p_snap_1_2_v3`: `2026-12-02T23:00:45Z`
  - `track_p_savant_1_4_high_v2`: `2026-12-02T23:01:39Z`
  - `track_p_savant_1_4_high_v3`: `2026-12-02T23:35:54Z`
  - `track_s_savant_1_4_high_v2`: `2026-12-03T00:05:39Z`
  - `track_s_prism_v5_8ebe080_v2`: `2026-12-03T00:12:26Z`
  - `track_s_prism_v5_8ebe080_v3`: `2026-12-03T00:12:38Z`
  - `track_s_savant_1_4_high_v3`: `2026-12-03T00:16:18Z`
  - `track_p_savant_1_4_max_v2`: `2026-12-03T00:24:36Z`
  - `track_p_savant_1_4_max_v3`: `2026-12-03T00:59:38Z`
  - `track_s_savant_1_4_max_v2`: `2026-12-03T01:25:21Z`
  - `track_s_savant_1_4_max_v3`: `2026-12-03T01:30:59Z`
  - `track_p_prism_v4_r3_1e46cdf_v3`: `2026-12-03T01:41:43Z`
  - `track_p_prism_v4_r3_1e46cdf_v2`: `2026-11-24` (imported verbatim from ASSAY-013 frozen receipts)

```sh
shasum -a 256 -c SEAL.sha256
shasum -a 256 -c FREEZE.sha256
python3 scripts/verify_corpus_math.py
python3 scripts/score_assay_014.py
```
