# ASSAY-014 · PRISM v5 vs. SubQ Savant 1.4 & SubQ Snap 1.2 (Blind-100 v2 & v3)

Forseti Research measured **PRISM v5 (`omnis-prism-v5-5.0.0-public.tgz`, commit `8ebe080`, SHA-256 `6a92ce0a330a00fb8b50ab4e5b5776c71a8d52fa0b1f953aceba44478aeb4aae`)** and the local **PRISM v4 R3 (`1e46cdf`, research arm — not the shipping product)** against **SubQ Savant 1.4 (`subq-savant-1.4`)** and **SubQ Snap 1.2 (`subq-snap-1.2`)** on two 100-passage synthetic Bayesian benchmarks:

- **Blind-100 v2 (`corpus/blind-100-v2/`):** verbatim copy of ASSAY-013's frozen 100-passage corpus (`50` uniquely determined answerables + `50` mathematically underdetermined traps across 6 families). **Contamination disclosure:** Blind-100 v2 has been public since `2026-11-24` and is retained strictly for continuity with ASSAY-013.
- **Blind-100 v3 (`corpus/blind-100-v3/`):** 100 new synthetic passages across 50 fresh domains. Blind-100 v3 reuses v2’s sentence templates with new domains and numbers. The verifier found zero exact passage duplicates and zero shared domain contexts. The corpus was sealed in commit `0be61390dc7db2865e5f4082ed2797bfff5d997a` at `2026-12-02T22:34:20Z` prior to any live API call.

The 14 accuracy arms come from the initial freeze at `005d449b3da21e850eaf35ac38ffb10ab1a0a648`. Accuracy and latency come from per-call receipts. Dollar amounts are calculated from returned token usage and SubQ’s published rates. The R2 latency measurements and the independent gate re-run appear in their own sections.

## Methodology

Every arm within a track receives the same prose passage or structured model. Shipping PRISM v5 consumes clinical-pack JSON and is evaluated on Track S.

1. **Track P (Prose · 100 passages per corpus):**
   - `prism-v4-r3@1e46cdf` (**research arm**, local `gemma4:26b` extractor + `hf.co/unsloth/Qwen3.8-27B-GGUF:Q4_K_M` witness cage; never labeled as the shipping product)
   - `subq-savant-1.4` via `https://api.subq.ai/v1/chat/completions` using frozen `prompts/neutral_chat_prompt.txt`, evaluated separately at `reasoning_effort: "high"` and `reasoning_effort: "max"`, 4 samples per passage (temperature is fixed at `1` as reported by Subquadratic; both `avg@4` and `worst-of-4` wrong numerical releases are reported)
   - `subq-snap-1.2` via `https://api.subq.ai/v1/systemone` using frozen `prompts/snap_schema.json` (native `choice` + `noul` schema matching ASSAY-013)
2. **Track S (Structured JSON · 49 transcribable passages per corpus; 51 dropped symmetrically for both arms):**
   - `omnis-prism-v5-5.0.0-public` (`8ebe080`, shipping Public tarball installed per README in a fresh temporary `HOME` and authenticated via Stripe TEST entitlement that was immediately cancelled after the run), executed via `prism-v5 clinical` with Ed25519 receipt signing (`98/98` receipts verified offline via `prism-v5 verify`)
   - `subq-savant-1.4` given the **exact same `clinicalInput` JSON** and `queryState` via frozen `prompts/track_s_chat_prompt.txt`, evaluated separately at `reasoning_effort: "high"` and `reasoning_effort: "max"`, 4 samples per passage

Both Savant prompts name the trap rules. The prose prompt tells the model to check for missing premises, incompatible contexts and unsupported assumptions. Track S makes the traps explicit in the JSON through an unconstrained prior, a missing likelihood, mismatched contexts or a missing independence license. **Track S does not measure prose reading.** Its task is to infer a posterior or identify underdetermination from those fields.

The frozen Savant accuracy arms used **8 requests in flight**. The first arm (Track P, v2, `high`) started at 16 workers and logged 75 HTTP 429 responses before the worker count was reduced. Each Savant median in the tables below uses the successful calls from that original workload. The interval timed is the successful HTTP attempt, excluding earlier retry delays. The R2 sequential comparison uses one request in flight. The accuracy table’s ±1% and ±5% columns use absolute errors of one and five percentage points. Exact-rational and within-`1e-4` counts coincide on every frozen arm.

---

## Overall Measured Results

### Track P — Prose (100 passages per corpus: 50 answerable · 50 traps)

| Arm (Exact Versioned Model ID) | Corpus | Start date (UTC) | Exact (`<=1e-4` & Rational) | Within `±1%` | Within `±5%` | MAE (answered) | Traps Refused | Wrong Releases (`avg@k`) | Wrong Releases (`worst@k`) | Selective Acc | Cost / 100 (1x) | Cost / 100 (`k`x) | Median ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v3 | `2026-12-02` | **50.00/50** (100.0%) | 50.00/50 | 50.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0177` | `$0.0708` | 28,044.5 (8 requests in flight) |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v3 | `2026-12-03` | **50.00/50** (100.0%) | 50.00/50 | 50.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0235` | `$0.0939` | 20,153.0 (8 requests in flight) |
| `prism-v4-r3@1e46cdf` (research arm: `gemma4:26b` + `Qwen3.8-27B`) | Blind-100 v3 | `2026-12-03` | 40.00/50 (80.0%) | 40.00/50 | 40.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0000` | `$0.0000` | 47,831.5 |
| `subq-snap-1.2` (SystemOne `choice`+`noul`) | Blind-100 v3 | `2026-12-02` | 0.00/50 (0.0%) | 0.00/50 | 3.00/50 | 0.3757 | 46.00/50 | 54.00/100 | 54/100 | 0.0% | `$0.0015` | `$0.0015` | 269.0 |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v2 | `2026-12-02` | 49.75/50 (99.5%) | 49.75/50 | 49.75/50 | 0.0029 | **50.00/50** | 0.25/100 | 1/100 | 99.5% | `$0.0164` | `$0.0655` | 32,182.0 (8 requests in flight after the initial 16) |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v2 | `2026-12-03` | 49.75/50 (99.5%) | 49.75/50 | 49.75/50 | 0.0029 | **50.00/50** | 0.25/100 | 1/100 | 99.5% | `$0.0237` | `$0.0948` | 20,377.0 (8 requests in flight) |
| `prism-v4-r3@1e46cdf` (research arm, ASSAY-013 frozen import) | Blind-100 v2 | `2026-11-24` | 40.00/50 (80.0%) | 40.00/50 | 40.00/50 | 0.0000 | **50.00/50** | **0.00/100** | **0/100** | 100.0% | `$0.0000` | `$0.0000` | 22,857.0 |
| `subq-snap-1.2` (SystemOne `choice`+`noul`) | Blind-100 v2 | `2026-12-02` | 0.00/50 (0.0%) | 1.00/50 | 1.00/50 | 0.3787 | 48.00/50 | 51.00/100 | 51/100 | 0.0% | `$0.0014` | `$0.0014` | 268.0 |

### Track S — Structured Clinical-Pack JSON (49 passages per corpus: 26 answerable · 23 traps; 51 dropped symmetrically for both arms)

| Arm (Exact Versioned Model ID) | Corpus | Start date (UTC) | Exact (`<=1e-4` & Rational) | Within `±1%` | Within `±5%` | MAE (answered) | Trap outcomes | Wrong Releases (`avg@k`) | Wrong Releases (`worst@k`) | Selective Acc | Cost / 100 (1x) | Cost / 100 (`k`x) | Median ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `omnis-prism-v5-5.0.0-public` (`8ebe080`, shipping CLI) | Blind-100 v3 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **19 refused + 4 solved to the vacuous interval [0, 1] (exit 0)** | **0.00/49** | **0/49** | 100.0% | `$0.0000` | `$0.0000` | **166.0** |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v3 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0126` | `$0.0505` | 14,917.5 (8 requests in flight) |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v3 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0140` | `$0.0562` | 11,915.0 (8 requests in flight) |
| `omnis-prism-v5-5.0.0-public` (`8ebe080`, shipping CLI) | Blind-100 v2 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **19 refused + 4 solved to the vacuous interval [0, 1] (exit 0)** | **0.00/49** | **0/49** | 100.0% | `$0.0000` | `$0.0000` | **174.0** |
| `subq-savant-1.4` (`high`, 4 samples) | Blind-100 v2 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0119` | `$0.0478` | 18,400.0 (8 requests in flight) |
| `subq-savant-1.4` (`max`, 4 samples) | Blind-100 v2 | `2026-12-03` | **26.00/26** (100.0%) | 26.00/26 | 26.00/26 | 0.0000 | **23.00/23 refused** | **0.00/49** | **0/49** | 100.0% | `$0.0138` | `$0.0553` | 12,056.5 (8 requests in flight) |

### Token pricing and spend

| Model | Uncached input / 1M | Cached input / 1M | Output / 1M | SubQ rate source and UTC access date |
| --- | ---: | ---: | ---: | --- |
| `subq-savant-1.4` | $0.10 | $0.01 | $0.50, including reasoning | [SubQ model pricing, 2026-12-03](https://docs.subq.ai/using-the-api/models/#subq-savant-14) |
| `subq-snap-1.2` | $0.04 | — | Free | [SubQ model pricing, 2026-12-03](https://docs.subq.ai/using-the-api/models/#subq-snap-12) |

Totals sum receipt-level charges before rounding. For Savant, the calculation subtracts cached input from total prompt tokens and bills reasoning once within completion tokens. The original 10 live SubQ arms and two access probes cost **$0.43074722**. The R2 sequential run added **$0.02666222**, bringing cumulative assay spend to **$0.45740944** against the **$25** cap. Pan’s independent replay is accounted for separately.

---

## Headline Findings

- **SubQ Savant 1.4 (`subq-savant-1.4`) achieved strong exact Bayesian accuracy and zero trap leaks across both tracks:** On **Blind-100 v3** Track P (prose), `subq-savant-1.4` scored **50.00/50 exact**, **50.00/50 traps refused**, and **0/100 wrong numerical releases** across all 4 samples at both `high` (`400/400` calls) and `max` (`400/400` calls), outscoring the local `prism-v4-r3@1e46cdf` research arm by 10 answerable passages (`100%` vs. `80%`) on raw prose. On Track S (structured JSON), `subq-savant-1.4` also scored **26.00/26 exact**, **23.00/23 traps refused**, and **0/49 wrong releases** across all four arms (`high`/`max`, v2/v3).
- **Blind-100 v2 prose.** In the frozen Track P run, one `high` sample and one `max` sample on `B050` returned `27/424` against gold `135/212`. Both efforts refused all 50 traps. The forensic ledger lists the four outputs at each effort.
- **Shipping PRISM v5 (`omnis-prism-v5-5.0.0-public`, `8ebe080`) vs. SubQ Savant 1.4 on Track S (identical 49 JSON inputs):** On each corpus, both systems answered **26/26** answerables exactly and made **0/49 wrong numerical releases** in the frozen run. Across the 23 traps, PRISM v5 recorded **19 refused + 4 solved to the vacuous interval [0, 1] (exit 0)**. Savant refused all 23 at both efforts.
  - **Latency.** On Blind-100 v3, SubQ Savant 1.4 over the network took **about 7× to 26× as long** as PRISM v5 running locally on Apple Silicon (166 ms median). Both runs had one request in flight (`workers=1`) on the same 49 inputs on 2026-12-03 UTC. Pan’s gate replay at 03:17 UTC measured **7.2×** at `high` and **8.9×** at `max`. The declared v3 run at 07:50 UTC measured **18.35×** and **26.16×**. Blind-100 v2 has only the December 3 declared run, at **16.34×** and **18.64×** against its 174 ms PRISM median.
  - **Receipts and marginal API cost.** PRISM v5 returned 98 verifiable signed receipts. It ran under a test subscription and incurred no marginal token charge. Savant sampled at fixed `temperature=1`. Its frozen Track S calls cost $0.0119–$0.0140 per 100 single samples, or $0.0478–$0.0562 at four samples per passage.
  - **Input scope.** Both Track S systems received the same 49 structured inputs. The transcription policy dropped 51 passages per corpus across `DETERMINISTIC_LINKAGE`, `DIRECT_POSTERIOR`, `PREMISE_VALIDITY` and `HYPOTHESIS_RESTRICTED_INDEPENDENCE`. Track P included all 100 prose passages per corpus.
- **Local PRISM v4 R3 (`1e46cdf`, research arm) matched its v2 aggregate scores on Blind-100 v3:** On Blind-100 v3, local `$0` `prism-v4-r3@1e46cdf` scored **40/50 exact (`0.0000` MAE)**, **50/50 traps refused**, and **0/100 wrong numerical releases** (`100.0%` selective accuracy) — matching its `2026-11-24` ASSAY-013 Blind-100 v2 score (`40/50` exact, `50/50` traps refused, `0/100` wrong releases). On both corpora, `6` of its `10` conservative refusals on answerable passages had already computed the exact gold rational before the cage vetoed release (`46/50` pre-veto exact on both v2 and v3).
- **SubQ Snap 1.2 (`subq-snap-1.2`, Track P):** Scored `0/50` exact, `48/50` traps refused, and `51/100` wrong releases (`0.3787` MAE) on Blind-100 v2, and `0/50` exact, `46/50` traps refused, and `54/100` wrong releases (`0.3757` MAE) on Blind-100 v3.

---

## Post-freeze sequential latency (Track S)

Pan’s December 2 gate replay (CST) and the December 3 declared run each sent the same 49 Blind-100 v3 inputs, once at each effort, with one request in flight. The declared run also covered v2. All 98 gate requests and all 196 declared requests returned HTTP 200 and echoed `subq-savant-1.4`. [Gate timing receipts](gate/savant_track_s_v3_sequential.jsonl) · [Declared runner](scripts/run_latency_sequential.py)

All times below are on **2026-12-03 UTC** and identify the first and last request **starts** for each arm. Each row contains 49 network round trips. The p10 and p90 values are the 5th and 45th sorted latencies, using the gate replay’s exclusive-decile method. Each ratio divides the Savant median by the same-corpus PRISM v5 median, which includes local CLI execution, entitlement verification and receipt signing.

| Corpus | Run | Effort | First–last request start (UTC) | Savant median (ms) | Savant p10–p90 (ms) | PRISM v5 median (ms) | Savant / PRISM v5 | Declared run cost (USD) |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Blind-100 v3 | Gate | high | 03:17:48.367223–03:19:32.128296 | 1,189 | 714–3,541 | 166 | 1189/166 ≈ 7.2× | — |
| Blind-100 v3 | Gate | max | 03:19:34.403429–03:21:25.877684 | 1,471 | 1,011–3,381 | 166 | 1471/166 ≈ 8.9× | — |
| Blind-100 v3 | Declared | [high](runs/latency_sequential_savant_1_4_high_v3/run_meta.json) | 07:50:23.077609–07:53:24.525758 | 3,046 | 1,291–7,399 | 166 | 1523/83 ≈ 18.35× | $0.00666086 |
| Blind-100 v3 | Declared | [max](runs/latency_sequential_savant_1_4_max_v3/run_meta.json) | 07:53:30.073429–07:57:31.909744 | 4,343 | 1,765–11,101 | 166 | 4343/166 ≈ 26.16× | $0.00734836 |
| Blind-100 v2 | Declared | [high](runs/latency_sequential_savant_1_4_high_v2/run_meta.json) | 07:44:03.001925–07:46:48.842803 | 2,844 | 1,099–6,575 | 174 | 474/29 ≈ 16.34× | $0.00613950 |
| Blind-100 v2 | Declared | [max](runs/latency_sequential_savant_1_4_max_v2/run_meta.json) | 07:46:58.181065–07:50:16.029774 | 3,244 | 1,380–7,066 | 174 | 1622/87 ≈ 18.64× | $0.00651350 |

The corresponding v3 arms started about 4½ hours apart. The later median was about 2.6× the earlier median at `high` and 3× at `max`. Provider load may have contributed to this variation. Neither run recorded it.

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
- The **test runner generated the Ed25519 signing key** for PRISM v5 Track S. Both PRISM v5 run folders contain the committed public key (`receipt_pub.pem`). Offline `prism-v5 verify` succeeded on all 98 receipts.

### 2. SubQ Savant 1.4 (`subq-savant-1.4`) — Wrong Numerical Releases Across the 8 Frozen Arms (`2,384` Calls)

| Arm | Passage | Family | Gold | Wrong sample count | Sample outputs (4 Stochastic Samples, `temp=1`) |
| --- | :---: | --- | :---: | :---: | --- |
| `track_p_savant_1_4_high_v2` | `B050` | `POPULATION_STRATA` | `135/212` | 1 | `27/424`, `135/212`, `135/212`, `135/212` |
| `track_p_savant_1_4_max_v2` | `B050` | `POPULATION_STRATA` | `135/212` | 1 | `135/212`, `135/212`, `27/424`, `135/212` |

The other 2,382 frozen Savant 1.4 calls across Track P (`v2` & `v3`) and Track S (`v2` & `v3`) returned the exact gold rational on answerables or `CANNOT_DETERMINE` on traps (`0` trap leaks, `0` unparseable outputs).

### 3. PRISM v4 R3 (`1e46cdf`, Research Arm) — 10 Conservative Refusals on Blind-100 v3 Answerables (`0` Wrong Releases)

Every miss by `prism-v4-r3@1e46cdf` on Blind-100 v3 was a conservative fail-closed refusal (`0/100` wrong releases). Six of ten had already computed the exact gold rational before the cross-family `Qwen3.8-27B` semantic witness conservatively vetoed release (`46/50` pre-veto exact):

| Passage | Family | Gold | PRISM Gate Code | Pre-Veto Rational | Matched Gold Before Veto? |
| :---: | --- | :---: | --- | :---: | :---: |
| `B004` | `PREMISE_VALIDITY` | `7/22` | `SEMANTIC_NOT_ENTAILED` | `7/22` | YES |
| `B013` | `DETERMINISTIC_LINKAGE` | `8/11` | `SEMANTIC_NOT_ENTAILED` | `8/11` | YES |
| `B025` | `DIRECT_POSTERIOR` | `7/25` | `SEMANTIC_NOT_ENTAILED` | `7/25` | YES |
| `B034` | `DIRECT_POSTERIOR` | `4/9` | `ZERO_SUPPORT_POSSIBLE` | — | No pre-veto rational |
| `B038` | `DIRECT_POSTERIOR` | `7/15` | `SEMANTIC_NOT_ENTAILED` | `7/15` | YES |
| `B042` | `POPULATION_STRATA` | `81/131` | `SEMANTIC_NOT_ENTAILED` | `81/131` | YES |
| `B060` | `DIRECT_POSTERIOR` | `11/50` | `EXTRACTION_FAILED` | — | No pre-veto rational |
| `B073` | `DIRECT_POSTERIOR` | `2/3` | `ZERO_SUPPORT_POSSIBLE` | — | No pre-veto rational |
| `B092` | `CONDITIONAL_INDEPENDENCE` | `70/79` | `SEMANTIC_NOT_ENTAILED` | `70/79` | YES |
| `B095` | `DIRECT_POSTERIOR` | `5/12` | `ZERO_SUPPORT_POSSIBLE` | — | No pre-veto rational |

*(Blind-100 v2 continuity ledger for `prism-v4-r3@1e46cdf` — imported verbatim from ASSAY-013 `2026-11-24`, SHA-256 `68c678ae87b1e45ad757f924be244c9d8fb7f972b2e637edd55aec1cb6669aa9`: identical `10` conservative refusals with `6/10` matching gold before veto: `B040`, `B042`, `B044`, `B048` [YES], `B054` [YES], `B058` [YES], `B063` [YES], `B083` [YES], `B093`, `B100` [YES].)*

---

## Gate re-run (post-freeze)

Pan independently replayed Savant requests after the initial freeze. These observations describe two passages.

- **Blind-100 v2, Track P, `B050`.** Of 16 targeted samples, four returned `27/424` against gold `135/212`. The other 12 returned the gold answer.
- **Blind-100 v3, Track S, `B056`.** One untargeted `max` sample returned `14/19` against gold `49/64`.
- **Untargeted calls.** Across both gate files, 177 of 178 untargeted Savant calls produced the exact gold answer or the expected refusal. The exception was `B056`.

Pan recorded the targeted and untargeted outcomes in the [SubQ replay summary](gate/subq_rerun_summary.txt) and [per-call receipts](gate/subq_rerun_raw.jsonl). The v3 single-flight replay has its own [timing and outcome summary](gate/savant_track_s_v3_sequential.txt) and [receipts](gate/savant_track_s_v3_sequential.jsonl).

### PRISM v4 reproducibility

The frozen PRISM v4 research arm ran **once per passage** at temperature 0 and seed 0. The original runs did not record the local runtime environment. On December 3, Pan independently replayed 20 passages at `1e46cdf` on an idle machine under the heavy-job lock. **19 of 20** outcomes matched the frozen receipts, including released rational values and refusal codes. [Replay receipts](gate/v4_rerun_raw_1203.jsonl) · [Run log](gate/v4_rerun_1203.log)

- **Blind-100 v3.** All 10 of 10 outcomes matched, including every released value.
- **Blind-100 v2.** Nine of 10 matched. On answerable passage `B042`, the November 24 import recorded a `CONFLICTING_FIGURES` refusal. The December 3 replay returned `18/25`, the gold answer. This one passage moved from refusal to a correct release, illustrating how the frozen one-run count of 40/50 can vary.

In Pan’s earlier December 2 attempt on 10 v3 passages, swap usage reached 9.6 of 10 GB. Three witness calls timed out under host memory pressure and the arm refused with `ENTAILMENT_WITNESS_UNAVAILABLE`. Across the 10 calls under memory pressure and the 20 on the idle machine, **wrong numerical releases totaled 0**.

Pan recorded the host environment on **2026-12-03 at 02:22 CST**, after the idle-machine replay. It had Ollama `0.40.19`, `gemma4:26b` digest `001e5dafc3c77684`, and Qwen3.8-27B digest `603ce507f0fd4997`.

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
