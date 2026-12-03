#!/usr/bin/env python3
"""Post-freeze Track S latency protocol.

Run v2 high, v2 max, v3 high, then v3 max, in sealed passage order. Submit
one sample per input using the original prompt and payload, synchronously,
with no retries. Measure wall latency through the complete HTTP response.
Summarize successful responses within each arm. Keep errors in the ledger.
"""
import fcntl
import json
import os
import statistics

from run_subq_arms import (
    ARMS, HARD_SPEND_ABORT_USD, RUNS_DIR, build_jobs, compute_call_cost,
    existing_global_spend, load_key, post_json, scrub,
)


def run_arm(version, effort, key, cumulative_spend):
    original = f"track_s_savant_1_4_{effort}_{version}"
    arm_id = f"latency_sequential_savant_1_4_{effort}_{version}"
    cfg = {**ARMS[original], "samples": 1}
    jobs = build_jobs(original, cfg)
    if len(jobs) != 49 or len({pid for pid, *_ in jobs}) != 49:
        raise ValueError(f"Unexpected sealed Track S input count for {arm_id}")

    arm = RUNS_DIR / arm_id
    arm.mkdir(exist_ok=True)
    raw = arm / "raw_calls.jsonl"
    meta_path = arm / "run_meta.json"
    rows = [json.loads(line) for line in raw.read_text().splitlines()] if raw.exists() else []
    if len(rows) > len(jobs):
        raise ValueError(f"Extra receipts in {raw}")
    for row, (pid, sample, endpoint, body) in zip(rows, jobs):
        if (row["arm_id"], row["id"], row["sample_idx"], row["endpoint"], row["request_body"]) != (
            arm_id, pid, sample, endpoint, body
        ):
            raise ValueError(f"Receipt does not match declared order or input in {raw}")
    if meta_path.exists() and len(rows) != len(jobs):
        raise ValueError(f"Incomplete receipts for finalized {arm_id}")

    # A crash after dispatch but before a durable receipt leaves the outcome
    # ambiguous. Preserve the pending ID instead of automatically resending.
    pending = arm / "pending_call"
    if pending.exists():
        if rows and rows[-1]["id"] == pending.read_text():
            pending.unlink()
        else:
            raise RuntimeError(f"Unresolved dispatch in {pending}; inspect before resuming")
    for pid, sample, endpoint, body in jobs[len(rows):]:
        # Preserve the assay's $3 reserve under its $25 total cap. There is
        # only one request in flight, and charged reasoning is in completion.
        if cumulative_spend >= HARD_SPEND_ABORT_USD:
            raise RuntimeError("Assay spend guard reached before dispatch")
        with pending.open("x") as handle:
            handle.write(pid)
            handle.flush()
            os.fsync(handle.fileno())
        result = post_json(endpoint, body, key, max_tries=1)
        response = result["response_json"]
        model = response.get("model") if isinstance(response, dict) else None
        usage = response.get("usage") if isinstance(response, dict) else None
        if result["http_status"] == 200 and (model != cfg["model"] or not usage):
            result["error"] = "Unexpected response model or missing usage"
        cost = round(compute_call_cost("savant", usage), 8)
        receipt = scrub({
            "arm_id": arm_id, "track": "S", "corpus": cfg["corpus"],
            "id": pid, "sample_idx": sample, "endpoint": endpoint,
            "request_body": body, **result, "echoed_model": model,
            "usage": usage, "cost_usd": cost,
        }, key)
        with raw.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(receipt, ensure_ascii=False) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        pending.unlink()
        rows.append(receipt)
        cumulative_spend += cost

    ok = [r for r in rows if r["http_status"] == 200 and r["error"] is None]
    meta = {
        "arm_id": arm_id, "track": "S", "corpus": cfg["corpus"],
        "post_freeze": True, "workers": 1, "concurrency": 1,
        "samples_per_passage": 1, "requested_model": cfg["model"],
        "returned_models": sorted({r["echoed_model"] for r in rows if r["echoed_model"]}),
        "reasoning_effort": effort, "endpoint": jobs[0][2],
        "first_call_utc": rows[0]["called_utc"], "last_call_utc": rows[-1]["finished_utc"],
        "call_count": len(rows), "error_count": len(rows) - len(ok),
        "median_latency_ms": statistics.median(r["latency_ms"] for r in ok) if ok else None,
        "total_spend_usd": round(sum(r["cost_usd"] for r in rows), 8),
    }
    if meta_path.exists():
        if json.loads(meta_path.read_text()) != meta:
            raise ValueError(f"Final metadata disagrees with receipts in {arm}")
    else:
        # An interrupted metadata write can be regenerated from the ledger.
        staging = arm / "run_meta.tmp"
        staging.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        staging.replace(meta_path)
    print(json.dumps(meta), flush=True)
    return cumulative_spend


def main():
    # Serialize all four arms across invocations, including resumed runs.
    directory_fd = os.open(RUNS_DIR, os.O_RDONLY)
    try:
        fcntl.flock(directory_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        key = load_key()
        spend = existing_global_spend()
        print(f"Initial cumulative spend USD {spend:.8f}", flush=True)
        for version in ("v2", "v3"):
            for effort in ("high", "max"):
                spend = run_arm(version, effort, key, spend)
        print(f"Final cumulative spend USD {spend:.8f}", flush=True)
    finally:
        os.close(directory_fd)


if __name__ == "__main__":
    main()
