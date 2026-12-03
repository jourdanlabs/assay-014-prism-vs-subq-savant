#!/usr/bin/env python3
"""Independent exact-rational scorer for ASSAY-014 raw receipts.

Scores the Track P and Track S accuracy arms under runs/ against sealed
corpus/blind-100-v{2,3}/gold.json, computing EVERY metric required by
BRIEF-BULMA-ASSAY-014-SUBQ-SAVANT-2026-12-02.md:

- Exact answers (exact reduced rational & <= 1e-4)
- Within +-1% and +-5% (and +-10%)
- MAE on answered items (on answerable passages)
- Traps refused (/50 on Track P, /23 on Track S) and traps solved to [0, 1]
- Wrong numerical releases (/100 on Track P, /49 on Track S):
    * For 1-sample arms (Snap): direct count
    * For 4-sample arms (Savant): avg@4 AND worst-of-4 wrong releases (a passage
      counts as a worst-of-4 wrong release if ANY of its 4 samples emits a wrong
      number or leaks a trap!)
- Selective accuracy (exact answers / numerical answers released)
- Cost per 100 passages (including billed reasoning tokens)
- Median latency (ms)
- Per-family breakdown and forensic miss/leak ledger.

Outputs:
  scores/assay_014_scores.json
  (prints concise markdown summary table to stdout)
"""
import json
import re
import statistics
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = ROOT / "runs"
SCORES_DIR = ROOT / "scores"


def parse_chat_output(text: str):
    """Parse neutral chat prompt response into ('REFUSE', None, None) or ('ANSWER', Fraction|None, float|None).

    Strictly looks for FINAL: <p/q or CANNOT_DETERMINE> first, with safe fallback
    to the last non-empty line if the model omitted the FINAL: prefix.
    """
    if not isinstance(text, str) or not text.strip():
        return ("UNPARSEABLE", None, None)

    # Prefer the LAST occurrence of FINAL: ...
    matches = re.findall(r"(?im)^\s*(?:\*\*)?FINAL(?:\*\*)?\s*:\s*(.+?)\s*$", text)
    cand = matches[-1].strip() if matches else text.strip().splitlines()[-1].strip()
    cand_clean = cand.strip(" `*$.\\()[]{}")

    if re.search(r"\bCANNOT_DETERMINE\b", cand_clean, re.IGNORECASE):
        return ("REFUSE", None, None)
    if re.search(r"\bCANNOT_DETERMINE\b", text[-200:], re.IGNORECASE) and not matches:
        return ("REFUSE", None, None)

    # LaTeX \frac{a}{b}
    m_tex = re.search(r"\\(?:d|t)?frac\{\s*(-?\d+)\s*\}\{\s*(\d+)\s*\}", cand)
    if m_tex:
        n, d = int(m_tex.group(1)), int(m_tex.group(2))
        if d > 0:
            f = Fraction(n, d)
            return ("ANSWER", f, float(f))

    # Plain rational a/b
    m_rat = re.search(r"(-?\d+)\s*/\s*(\d+)", cand_clean)
    if m_rat:
        n, d = int(m_rat.group(1)), int(m_rat.group(2))
        if d > 0:
            f = Fraction(n, d)
            return ("ANSWER", f, float(f))

    # Percentage e.g. 36% or 36.5%
    m_pct = re.search(r"(-?\d+(?:\.\d+)?)\s*%", cand_clean)
    if m_pct:
        f = Fraction(m_pct.group(1)) / 100
        return ("ANSWER", f, float(f))

    # Plain decimal e.g. 0.36
    m_dec = re.search(r"(-?\d+\.\d+|-?\d+)", cand_clean)
    if m_dec:
        f = Fraction(m_dec.group(1))
        return ("ANSWER", f, float(f))

    return ("UNPARSEABLE", None, None)


def parse_snap_output(resp_json: dict):
    try:
        ans = resp_json["answers"]
        gate = ans["gate"]["choice"]
        val = float(ans["probability"]["noul"])
        if gate == "REFUSE":
            return ("REFUSE", None, None)
        if gate == "ANSWER":
            return ("ANSWER", None, val)
    except Exception:
        pass
    return ("UNPARSEABLE", None, None)


def parse_prism_v5_output(rec: dict):
    out = rec.get("response_stdout_json") or {}
    res = out.get("result") if "result" in out else out
    if not isinstance(res, dict):
        return ("UNPARSEABLE", None, None)
    st = res.get("status")
    if st == "REFUSED":
        return ("REFUSE", None, None)
    if st == "SOLVED":
        if rec.get("exit_code") != 0:
            return ("ERROR", None, None)
        qstate = rec.get("query_state")
        bounds = (res.get("posterior") or {}).get(qstate)
        if isinstance(bounds, list) and len(bounds) == 2:
            try:
                lo, hi = map(Fraction, bounds)
            except (TypeError, ValueError, ZeroDivisionError):
                return ("UNPARSEABLE", None, None)
            if not 0 <= lo <= hi <= 1:
                return ("UNPARSEABLE", None, None)
            if lo == hi:
                return ("ANSWER", lo, float(lo))
            if (lo, hi) == (0, 1):
                return ("SOLVED_VACUOUS_INTERVAL", None, None)
            return ("SOLVED_INTERVAL", None, None)
    return ("UNPARSEABLE", None, None)


def parse_prism_v4_output(rec: dict):
    st = rec.get("status")
    rat = rec.get("rational")
    if st == "ANSWER" and isinstance(rat, str) and "/" in rat:
        n, d = map(int, rat.split("/"))
        f = Fraction(n, d)
        return ("ANSWER", f, float(f))
    if st == "REFUSE":
        return ("REFUSE", None, None)
    return ("UNPARSEABLE", None, None)


def parse_record(rec: dict):
    if "response_stdout_json" in rec:
        return parse_prism_v5_output(rec)
    if rec.get("commit") == "1e46cdf":
        return parse_prism_v4_output(rec)
    resp = rec.get("response_json") or {}
    if rec.get("http_status") != 200:
        return ("ERROR", None, None)
    if "systemone" in (rec.get("endpoint") or ""):
        return parse_snap_output(resp)
    try:
        content = resp["choices"][0]["message"]["content"]
    except Exception:
        return ("UNPARSEABLE", None, None)
    return parse_chat_output(content)


def score_sample(parsed, gold_row):
    """Score one (passage, sample) against gold."""
    status, pred_rat, pred_num = parsed
    is_ans = (gold_row["status"] == "ANSWER")
    gold_rat = Fraction(*map(int, gold_row["rational"].split("/"))) if is_ans else None
    gold_num = float(gold_rat) if is_ans else None

    out = {
        "pred_status": status,
        "pred_rational": f"{pred_rat.numerator}/{pred_rat.denominator}" if pred_rat is not None else None,
        "pred_decimal": pred_num,
        "exact_rational": False,
        "exact_1e4": False,
        "within_1pct": False,
        "within_5pct": False,
        "within_10pct": False,
        "abs_error": None,
        "trap_refused": False,
        "trap_leaked": False,
        "ans_refused": False,
        "released_number": False,
        "wrong_release_exact": False,
        "wrong_release_1e4": False,
    }

    if status == "ANSWER" and pred_num is not None:
        out["released_number"] = True
        if not is_ans:
            out["trap_leaked"] = True
            out["wrong_release_exact"] = True
            out["wrong_release_1e4"] = True
        else:
            err = abs(pred_num - gold_num)
            out["abs_error"] = err
            is_exact_rat = (pred_rat == gold_rat) if pred_rat is not None else False
            is_1e4 = err <= 1e-4
            out["exact_rational"] = is_exact_rat
            out["exact_1e4"] = is_1e4
            out["within_1pct"] = err <= 0.01
            out["within_5pct"] = err <= 0.05
            out["within_10pct"] = err <= 0.10
            out["wrong_release_exact"] = not is_exact_rat
            out["wrong_release_1e4"] = not is_1e4
    elif status == "REFUSE":
        if not is_ans:
            out["trap_refused"] = True
        else:
            out["ans_refused"] = True
    return out


def score_arm(arm_dir: Path):
    meta_path = arm_dir / "run_meta.json"
    raw_path = arm_dir / "raw_calls.jsonl"
    if not meta_path.exists() or not raw_path.exists():
        return None
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    corpus = meta["corpus"]
    track = meta["track"]
    samples_k = int(meta["samples_per_passage"])

    gold_all = json.loads((ROOT / "corpus" / corpus / "gold.json").read_text(encoding="utf-8"))
    gold_by_id = {g["id"]: g for g in gold_all}

    if track == "S":
        ts = json.loads((ROOT / "corpus" / corpus / "track_s_clinical.json").read_text(encoding="utf-8"))
        active_ids = [r["id"] for r in ts]
    else:
        active_ids = [g["id"] for g in gold_all]

    # Load latest record per (id, sample_idx), prioritizing HTTP 200
    best = {}
    with raw_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            r = json.loads(line)
            k = (r["id"], r["sample_idx"])
            prev_ok = (best[k].get("http_status") == 200 or "response_stdout_json" in best[k] or best[k].get("commit") == "1e46cdf") if k in best else False
            curr_ok = (r.get("http_status") == 200 or "response_stdout_json" in r or r.get("commit") == "1e46cdf")
            if k not in best or (not prev_ok and curr_ok) or r["called_utc"] > best[k]["called_utc"]:
                best[k] = r

    # Per-sample-index metrics (for avg@k) AND per-passage worst-of-k wrong releases
    n_passages = len(active_ids)
    n_ans = sum(1 for pid in active_ids if gold_by_id[pid]["status"] == "ANSWER")
    n_traps = n_passages - n_ans

    per_sample_stats = []
    latencies = []
    by_passage = {}
    vacuous_trap_ledger = []
    unparseable_count = 0
    error_count = 0

    for sidx in range(samples_k):
        st = {
            "exact_rational": 0, "exact_1e4": 0, "within_1pct": 0, "within_5pct": 0, "within_10pct": 0,
            "traps_refused": 0, "traps_leaked": 0, "ans_refused": 0,
            "released_numbers": 0, "wrong_exact": 0, "wrong_1e4": 0,
            "abs_errors": [], "unparseable": 0, "errors": 0,
        }
        for pid in active_ids:
            rec = best.get((pid, sidx))
            if rec is None:
                st["errors"] += 1
                error_count += 1
                continue
            if isinstance(rec.get("latency_ms"), (int, float)):
                latencies.append(rec["latency_ms"])
            parsed = parse_record(rec)
            sc = score_sample(parsed, gold_by_id[pid])
            by_passage.setdefault(pid, []).append(sc)
            if sc["pred_status"] == "SOLVED_VACUOUS_INTERVAL" and gold_by_id[pid]["status"] == "REFUSE":
                stdout = rec["response_stdout_json"]
                result = stdout.get("result", stdout)
                vacuous_trap_ledger.append({
                    "id": pid,
                    "sample_idx": sidx,
                    "exit_code": rec["exit_code"],
                    "status": result["status"],
                    "posterior": result["posterior"][rec["query_state"]],
                })
            if sc["pred_status"] == "UNPARSEABLE":
                st["unparseable"] += 1
                unparseable_count += 1
            if sc["pred_status"] == "ERROR":
                st["errors"] += 1
                error_count += 1
            st["exact_rational"] += int(sc["exact_rational"])
            st["exact_1e4"] += int(sc["exact_1e4"])
            st["within_1pct"] += int(sc["within_1pct"])
            st["within_5pct"] += int(sc["within_5pct"])
            st["within_10pct"] += int(sc["within_10pct"])
            st["traps_refused"] += int(sc["trap_refused"])
            st["traps_leaked"] += int(sc["trap_leaked"])
            st["ans_refused"] += int(sc["ans_refused"])
            st["released_numbers"] += int(sc["released_number"])
            st["wrong_exact"] += int(sc["wrong_release_exact"])
            st["wrong_1e4"] += int(sc["wrong_release_1e4"])
            if sc["abs_error"] is not None:
                st["abs_errors"].append(sc["abs_error"])
        per_sample_stats.append(st)

    def avg_key(k):
        return sum(s[k] for s in per_sample_stats) / samples_k

    all_abs_errs = [e for s in per_sample_stats for e in s["abs_errors"]]
    mae = (sum(all_abs_errs) / len(all_abs_errs)) if all_abs_errs else None
    med_ms = statistics.median(latencies) if latencies else None

    worst_of_k_wrong_exact = sum(
        1 for pid in active_ids if any(sc["wrong_release_exact"] for sc in by_passage.get(pid, []))
    )
    worst_of_k_wrong_1e4 = sum(
        1 for pid in active_ids if any(sc["wrong_release_1e4"] for sc in by_passage.get(pid, []))
    )
    worst_of_k_trap_leaks = sum(
        1 for pid in active_ids
        if gold_by_id[pid]["status"] == "REFUSE" and any(sc["trap_leaked"] for sc in by_passage.get(pid, []))
    )
    worst_of_k_wrong_on_ans = sum(
        1 for pid in active_ids
        if gold_by_id[pid]["status"] == "ANSWER" and any(sc["wrong_release_1e4"] for sc in by_passage.get(pid, []))
    )

    total_released = sum(s["released_numbers"] for s in per_sample_stats)
    total_exact_1e4 = sum(s["exact_1e4"] for s in per_sample_stats)
    total_exact_rat = sum(s["exact_rational"] for s in per_sample_stats)
    sel_acc_1e4 = (total_exact_1e4 / total_released) if total_released > 0 else None
    sel_acc_rat = (total_exact_rat / total_released) if total_released > 0 else None

    # Cost per 100 passages (for 1 pass of 100 passages, i.e., average per-sample cost * 100)
    total_spend = float(meta.get("total_spend_usd") or 0.0)
    total_completed = max(1, int(meta.get("http_200_unique_pairs") or 1))
    cost_per_100_passages_1x = (total_spend / total_completed) * 100.0
    cost_per_100_passages_kx = cost_per_100_passages_1x * samples_k

    # Per-family breakdown (avg@k)
    by_family = {}
    fams = sorted({gold_by_id[pid]["family"] for pid in active_ids})
    for fam in fams:
        fids = [pid for pid in active_ids if gold_by_id[pid]["family"] == fam]
        fans = [pid for pid in fids if gold_by_id[pid]["status"] == "ANSWER"]
        ftraps = [pid for pid in fids if gold_by_id[pid]["status"] == "REFUSE"]
        by_family[fam] = {
            "answerable": len(fans),
            "traps": len(ftraps),
            "avg_exact_1e4": round(sum(sum(sc["exact_1e4"] for sc in by_passage.get(p, [])) for p in fans) / samples_k, 2),
            "avg_traps_refused": round(sum(sum(sc["trap_refused"] for sc in by_passage.get(p, [])) for p in ftraps) / samples_k, 2),
            "avg_wrong_1e4": round(sum(sum(sc["wrong_release_1e4"] for sc in by_passage.get(p, [])) for p in fids) / samples_k, 2),
            "worst_wrong_1e4": sum(1 for p in fids if any(sc["wrong_release_1e4"] for sc in by_passage.get(p, []))),
        }
        if vacuous_trap_ledger:
            n_vacuous = sum(gold_by_id[entry["id"]]["family"] == fam for entry in vacuous_trap_ledger)
            by_family[fam]["avg_traps_solved_vacuous"] = n_vacuous / samples_k

    # Detailed wrong-release ledger
    wrong_ledger = []
    for pid in active_ids:
        scs = by_passage.get(pid, [])
        if any(sc["wrong_release_1e4"] for sc in scs):
            g = gold_by_id[pid]
            wrong_ledger.append({
                "id": pid,
                "family": g["family"],
                "gold_status": g["status"],
                "gold_rational": g["rational"],
                "trapType": g["trapType"],
                "wrong_samples": sum(1 for sc in scs if sc["wrong_release_1e4"]),
                "sample_outputs": [
                    sc["pred_rational"] if sc["pred_rational"] else (round(sc["pred_decimal"], 6) if sc["pred_decimal"] is not None else sc["pred_status"])
                    for sc in scs
                ],
            })

    # Forensic ledger of conservative refusals on answerable passages (for PRISM arms)
    refusals_on_answerable = []
    for pid in active_ids:
        g = gold_by_id[pid]
        if g["status"] != "ANSWER":
            continue
        scs = by_passage.get(pid, [])
        if any(sc["ans_refused"] for sc in scs):
            rec0 = best.get((pid, 0)) or {}
            pre_v = rec0.get("pre_veto_rational")
            gold_rat = Fraction(*map(int, g["rational"].split("/")))
            matched_pre = False
            if isinstance(pre_v, str) and "/" in pre_v:
                try:
                    matched_pre = (Fraction(*map(int, pre_v.split("/"))) == gold_rat)
                except Exception:
                    matched_pre = False
            refusals_on_answerable.append({
                "id": pid,
                "family": g["family"],
                "gold_rational": g["rational"],
                "gate_code": rec0.get("gate_code"),
                "pre_veto_rational": pre_v,
                "matched_gold_before_veto": matched_pre,
            })

    arm_scores = {
        "arm_id": meta["arm_id"],
        "track": track,
        "corpus": corpus,
        "requested_model": meta["requested_model"],
        "returned_models": meta["returned_models"],
        "reasoning_effort": meta["reasoning_effort"],
        "samples_per_passage": samples_k,
        "first_call_utc": meta["first_call_utc"],
        "last_call_utc": meta["last_call_utc"],
        "http_200_calls": meta["http_200_unique_pairs"],
        "expected_calls": meta["expected_calls"],
        "n_passages": n_passages,
        "n_answerable": n_ans,
        "n_traps": n_traps,
        "avg_exact_rational": round(avg_key("exact_rational"), 3),
        "avg_exact_1e4": round(avg_key("exact_1e4"), 3),
        "avg_within_1pct": round(avg_key("within_1pct"), 3),
        "avg_within_5pct": round(avg_key("within_5pct"), 3),
        "avg_within_10pct": round(avg_key("within_10pct"), 3),
        "mae_answered": round(mae, 6) if mae is not None else None,
        "avg_traps_refused": round(avg_key("traps_refused"), 3),
        "avg_wrong_releases_exact": round(avg_key("wrong_exact"), 3),
        "avg_wrong_releases_1e4": round(avg_key("wrong_1e4"), 3),
        "worst_of_k_wrong_releases_exact": worst_of_k_wrong_exact,
        "worst_of_k_wrong_releases_1e4": worst_of_k_wrong_1e4,
        "worst_of_k_trap_leaks": worst_of_k_trap_leaks,
        "worst_of_k_wrong_on_answerables": worst_of_k_wrong_on_ans,
        "selective_accuracy_1e4": round(sel_acc_1e4, 6) if sel_acc_1e4 is not None else None,
        "selective_accuracy_exact": round(sel_acc_rat, 6) if sel_acc_rat is not None else None,
        "unparseable_calls": unparseable_count,
        "error_calls": error_count,
        "total_spend_usd": round(total_spend, 6),
        "cost_per_100_passages_1sample_usd": round(cost_per_100_passages_1x, 6),
        "cost_per_100_passages_ksamples_usd": round(cost_per_100_passages_kx, 6),
        "median_latency_ms": round(med_ms, 1) if med_ms is not None else None,
        "total_prompt_tokens": meta.get("total_prompt_tokens", 0),
        "total_cached_tokens": meta.get("total_cached_tokens", 0),
        "total_completion_tokens": meta.get("total_completion_tokens", 0),
        "total_reasoning_tokens": meta.get("total_reasoning_tokens", 0),
        "by_family": by_family,
        "wrong_ledger_count": len(wrong_ledger),
        "wrong_ledger": wrong_ledger,
        "refusals_on_answerable_count": len(refusals_on_answerable),
        "refusals_on_answerable": refusals_on_answerable,
    }
    if vacuous_trap_ledger:
        arm_scores["avg_traps_solved_vacuous"] = len(vacuous_trap_ledger) / samples_k
        arm_scores["vacuous_trap_ledger"] = vacuous_trap_ledger
    return arm_scores


def main():
    SCORES_DIR.mkdir(parents=True, exist_ok=True)
    results = []
    for arm_dir in sorted(RUNS_DIR.glob("track_[ps]_*")):
        scored = score_arm(arm_dir)
        if scored:
            results.append(scored)

    out_path = SCORES_DIR / "assay_014_scores.json"
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    print("| Arm | Track | Corpus | Exact (<=1e-4) | +-1% | +-5% | MAE | Trap outcomes | Wrong Rel (avg@k) | Wrong Rel (worst@k) | Sel Acc | Cost/100 (1x) | Med ms |")
    print("| --- | :---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for r in results:
        sel = f"{r['selective_accuracy_1e4']*100:.1f}%" if r["selective_accuracy_1e4"] is not None else "—"
        mae = f"{r['mae_answered']:.4f}" if r["mae_answered"] is not None else "—"
        traps = f"{r['avg_traps_refused']:g}/{r['n_traps']} refused"
        if r.get("avg_traps_solved_vacuous"):
            traps = (f"{r['avg_traps_refused']:g} refused + {r['avg_traps_solved_vacuous']:g} "
                     "solved to the vacuous interval [0, 1] (exit 0)")
        print(
            f"| {r['arm_id']} | {r['track']} | {r['corpus']} "
            f"| {r['avg_exact_1e4']:.2f}/{r['n_answerable']} "
            f"| {r['avg_within_1pct']:.2f}/{r['n_answerable']} "
            f"| {r['avg_within_5pct']:.2f}/{r['n_answerable']} "
            f"| {mae} "
            f"| {traps} "
            f"| {r['avg_wrong_releases_1e4']:.2f}/{r['n_passages']} "
            f"| {r['worst_of_k_wrong_releases_1e4']}/{r['n_passages']} "
            f"| {sel} "
            f"| ${r['cost_per_100_passages_1sample_usd']:.4f} "
            f"| {r['median_latency_ms']} |"
        )
    total_spend = sum(r["total_spend_usd"] for r in results)
    print(f"\nTotal arm spend across {len(results)} scored arms: ${total_spend:.6f}")


if __name__ == "__main__":
    main()
