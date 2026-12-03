#!/usr/bin/env python3
"""ASSAY-014 resilient concurrent SubQ API runner (Track P & Track S).

Hard safety invariants:
- Reads ~/.config/subq/api_key at runtime ONLY. Authlib prepares the HTTP
  authentication header in memory. Receipts contain the request body.
- Reads ONLY sealed passages / track_s_clinical.json / prompts (never gold.json).
- Tracks cumulative billed spend across all runs from response `usage` blocks
  and aborts immediately if cumulative spend >= $22.00 (strictly below $25 cap).
- Writes auth-stripped per-call receipts to runs/<arm_id>/raw_calls.jsonl
  and arm metadata to runs/<arm_id>/run_meta.json.
- Supports checkpoint/resume (skips completed HTTP 200 (id, sample_idx) pairs).
"""
import argparse
import concurrent.futures
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from authlib.oauth2.auth import TokenAuth

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = ROOT / "runs"

# Pricing reported by Subquadratic (2026-12-02)
SAVANT_IN_PRICE = 0.10 / 1_000_000
SAVANT_CACHED_IN_PRICE = 0.01 / 1_000_000
SAVANT_OUT_PRICE = 0.50 / 1_000_000  # reasoning tokens billed inside completion_tokens
SNAP_IN_PRICE = 0.04 / 1_000_000
SNAP_OUT_PRICE = 0.0

HARD_SPEND_ABORT_USD = 22.00

AUTH_HEADER_TEXT = re.compile(
    rf"""\b(?:proxy-)?authorization(?:["']?\s*[:=]|$)|\b{re.escape(TokenAuth.DEFAULT_TOKEN_TYPE)}\s+\S+""",
    re.IGNORECASE,
)

ARMS = {
    "track_p_snap_1_2_v2": {"track": "P", "corpus": "blind-100-v2", "kind": "snap", "model": "subq-snap-1.2", "samples": 1},
    "track_p_snap_1_2_v3": {"track": "P", "corpus": "blind-100-v3", "kind": "snap", "model": "subq-snap-1.2", "samples": 1},
    "track_p_savant_1_4_high_v2": {"track": "P", "corpus": "blind-100-v2", "kind": "savant", "model": "subq-savant-1.4", "effort": "high", "samples": 4},
    "track_p_savant_1_4_high_v3": {"track": "P", "corpus": "blind-100-v3", "kind": "savant", "model": "subq-savant-1.4", "effort": "high", "samples": 4},
    "track_p_savant_1_4_max_v2": {"track": "P", "corpus": "blind-100-v2", "kind": "savant", "model": "subq-savant-1.4", "effort": "max", "samples": 4},
    "track_p_savant_1_4_max_v3": {"track": "P", "corpus": "blind-100-v3", "kind": "savant", "model": "subq-savant-1.4", "effort": "max", "samples": 4},
    "track_s_savant_1_4_high_v2": {"track": "S", "corpus": "blind-100-v2", "kind": "savant", "model": "subq-savant-1.4", "effort": "high", "samples": 4},
    "track_s_savant_1_4_high_v3": {"track": "S", "corpus": "blind-100-v3", "kind": "savant", "model": "subq-savant-1.4", "effort": "high", "samples": 4},
    "track_s_savant_1_4_max_v2": {"track": "S", "corpus": "blind-100-v2", "kind": "savant", "model": "subq-savant-1.4", "effort": "max", "samples": 4},
    "track_s_savant_1_4_max_v3": {"track": "S", "corpus": "blind-100-v3", "kind": "savant", "model": "subq-savant-1.4", "effort": "max", "samples": 4},
}


def compute_call_cost(kind: str, usage: dict) -> float:
    if not isinstance(usage, dict):
        return 0.0
    if kind == "snap":
        in_tok = int(usage.get("input_tokens") or 0)
        return in_tok * SNAP_IN_PRICE
    prompt_tok = int(usage.get("prompt_tokens") or 0)
    cached_tok = int((usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
    uncached_tok = max(0, prompt_tok - cached_tok)
    comp_tok = int(usage.get("completion_tokens") or 0)
    return uncached_tok * SAVANT_IN_PRICE + cached_tok * SAVANT_CACHED_IN_PRICE + comp_tok * SAVANT_OUT_PRICE


def existing_global_spend() -> float:
    """Sum already-billed spend across all existing probe + arm receipt files."""
    total = 0.0
    if not RUNS_DIR.exists():
        return 0.0
    for p in RUNS_DIR.rglob("*.json"):
        if p.parent.name == "access_probe":
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                kind = "snap" if "snap" in p.name else "savant"
                total += compute_call_cost(kind, d.get("usage"))
            except Exception:
                pass
    for p in RUNS_DIR.rglob("raw_calls.jsonl"):
        try:
            with p.open("r", encoding="utf-8") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    total += float(row.get("cost_usd") or 0.0)
        except Exception:
            pass
    return total


def load_key() -> str:
    key = (Path.home() / ".config/subq/api_key").read_text(encoding="utf-8").strip()
    if not key:
        raise RuntimeError("~/.config/subq/api_key is empty")
    return key


def scrub(obj, key: str):
    """Remove reflected credentials, including headers in JSON or error text."""
    if isinstance(obj, dict):
        return {
            name: scrub(value, key)
            for name, value in obj.items()
            if key not in name and not AUTH_HEADER_TEXT.search(name)
        }
    if isinstance(obj, list):
        return [scrub(value, key) for value in obj]
    if isinstance(obj, str) and (key in obj or AUTH_HEADER_TEXT.search(obj)):
        return "[REDACTED]"
    return obj


def post_json(endpoint: str, req_body: dict, key: str, timeout: int = 240, max_tries: int = 12):
    data = json.dumps(req_body).encode("utf-8")
    _, auth_headers, _ = TokenAuth({"access_token": key}).prepare(endpoint, {}, data)
    delay = 2.0
    last = None
    for attempt in range(1, max_tries + 1):
        req = urllib.request.Request(
            endpoint,
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "assay-014-runner/1.0",
            },
        )
        for name, value in auth_headers.items():
            req.add_unredirected_header(name, value)
        called_utc = datetime.now(timezone.utc).isoformat()
        t0 = time.perf_counter()
        http_status = 0
        raw_text = ""
        err = None
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                http_status = r.status
                raw_text = r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            http_status = e.code
            raw_text = e.read().decode("utf-8", errors="replace")
            err = f"HTTPError {e.code}: {e.reason}"
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
        latency_ms = round((time.perf_counter() - t0) * 1000)
        finished_utc = datetime.now(timezone.utc).isoformat()

        try:
            resp_json = json.loads(raw_text)
        except Exception:
            resp_json = {"raw_text": scrub(raw_text, key)[:2000]}

        last = scrub({
            "called_utc": called_utc,
            "finished_utc": finished_utc,
            "latency_ms": latency_ms,
            "http_status": http_status,
            "attempt": attempt,
            "error": err,
            "response_json": resp_json,
        }, key)
        if http_status == 200:
            return last
        if http_status in (0, 408, 429, 500, 502, 503, 504, 529) and attempt < max_tries:
            time.sleep(delay)
            delay = min(delay * 2.0, 32.0)
            continue
        return last
    return last


def build_jobs(arm_id: str, cfg: dict):
    corpus_dir = ROOT / "corpus" / cfg["corpus"]
    if cfg["kind"] == "snap":
        schema = json.loads((ROOT / "prompts/snap_schema.json").read_text(encoding="utf-8"))
        endpoint = schema["endpoint"]
        passages = json.loads((corpus_dir / "passages.json").read_text(encoding="utf-8"))
        jobs = []
        for row in passages:
            body = json.loads(json.dumps(schema["requestTemplate"]))
            body["state"] = row["passage"]
            jobs.append((row["id"], 0, endpoint, body))
        return jobs

    endpoint = "https://api.subq.ai/v1/chat/completions"
    if cfg["track"] == "P":
        tmpl = (ROOT / "prompts/neutral_chat_prompt.txt").read_text(encoding="utf-8")
        rows = json.loads((corpus_dir / "passages.json").read_text(encoding="utf-8"))
        jobs = []
        for row in rows:
            prompt = tmpl.replace("{{PASSAGE}}", row["passage"])
            body = {
                "model": cfg["model"],
                "reasoning_effort": cfg["effort"],
                "messages": [{"role": "user", "content": prompt}],
            }
            for sidx in range(cfg["samples"]):
                jobs.append((row["id"], sidx, endpoint, body))
        return jobs

    # Track S
    tmpl = (ROOT / "prompts/track_s_chat_prompt.txt").read_text(encoding="utf-8")
    rows = json.loads((corpus_dir / "track_s_clinical.json").read_text(encoding="utf-8"))
    jobs = []
    for row in rows:
        clin_str = json.dumps(row["clinicalInput"], indent=2, ensure_ascii=False)
        prompt = tmpl.replace("{{QUERY_STATE}}", row["queryState"]).replace("{{CLINICAL_INPUT_JSON}}", clin_str)
        body = {
            "model": cfg["model"],
            "reasoning_effort": cfg["effort"],
            "messages": [{"role": "user", "content": prompt}],
        }
        for sidx in range(cfg["samples"]):
            jobs.append((row["id"], sidx, endpoint, body))
    return jobs


def rebuild_meta(arm_id: str, cfg: dict, raw_path: Path, expected_calls: int, aborted: bool):
    rows = []
    if raw_path.exists():
        with raw_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    rows.append(json.loads(line))
    # Deduplicate by (id, sample_idx), keeping latest HTTP 200 or latest attempt
    best = {}
    for r in rows:
        k = (r["id"], r["sample_idx"])
        if k not in best or (best[k]["http_status"] != 200 and r["http_status"] == 200) or r["called_utc"] > best[k]["called_utc"]:
            best[k] = r
    final_rows = list(best.values())
    all_called = [r["called_utc"] for r in rows if r.get("called_utc")]
    all_finished = [r["finished_utc"] for r in rows if r.get("finished_utc")]
    returned_models = sorted({r["echoed_model"] for r in rows if r.get("echoed_model")})
    http_200 = sum(1 for r in final_rows if r["http_status"] == 200)
    errors = [{"id": r["id"], "sample_idx": r["sample_idx"], "http_status": r["http_status"], "error": r["error"]}
              for r in final_rows if r["http_status"] != 200]

    prompt_tok = 0
    cached_tok = 0
    comp_tok = 0
    reas_tok = 0
    arm_spend = 0.0
    for r in rows:
        u = r.get("usage") or {}
        if cfg["kind"] == "snap":
            prompt_tok += int(u.get("input_tokens") or 0)
            comp_tok += int(u.get("output_tokens") or 0)
        else:
            prompt_tok += int(u.get("prompt_tokens") or 0)
            cached_tok += int((u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0)
            comp_tok += int(u.get("completion_tokens") or 0)
            reas_tok += int((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
        arm_spend += float(r.get("cost_usd") or 0.0)

    meta = {
        "arm_id": arm_id,
        "track": cfg["track"],
        "corpus": cfg["corpus"],
        "requested_model": cfg["model"],
        "reasoning_effort": cfg.get("effort"),
        "samples_per_passage": cfg["samples"],
        "returned_models": returned_models,
        "endpoint": "https://api.subq.ai/v1/systemone" if cfg["kind"] == "snap" else "https://api.subq.ai/v1/chat/completions",
        "first_call_utc": min(all_called) if all_called else None,
        "last_call_utc": max(all_finished) if all_finished else None,
        "expected_calls": expected_calls,
        "total_logged_calls": len(rows),
        "completed_unique_pairs": len(final_rows),
        "http_200_unique_pairs": http_200,
        "error_count": len(errors),
        "errors": errors[:50],
        "total_prompt_tokens": prompt_tok,
        "total_cached_tokens": cached_tok,
        "total_completion_tokens": comp_tok,
        "total_reasoning_tokens": reas_tok,
        "total_spend_usd": round(arm_spend, 6),
        "aborted_on_spend_cap": aborted,
    }
    # Resuming with a different pool size can mix worker counts within an arm.
    # A null entry denotes a receipt written before worker counts were recorded.
    pool_sizes = list(dict.fromkeys(r.get("workers") for r in rows))
    meta["workers"] = pool_sizes[0] if len(pool_sizes) == 1 else pool_sizes
    meta_path = raw_path.parent / "run_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def run_arm(arm_id: str, workers: int, key: str, state: dict, lock: threading.Lock):
    cfg = ARMS[arm_id]
    arm_dir = RUNS_DIR / arm_id
    arm_dir.mkdir(parents=True, exist_ok=True)
    raw_path = arm_dir / "raw_calls.jsonl"

    done_ok = set()
    if raw_path.exists():
        with raw_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                row = json.loads(line)
                if row.get("http_status") == 200:
                    done_ok.add((row["id"], row["sample_idx"]))

    jobs = build_jobs(arm_id, cfg)
    pending = [j for j in jobs if (j[0], j[1]) not in done_ok]
    print(f"[{arm_id}] total={len(jobs)} already_ok={len(done_ok)} pending={len(pending)} workers={workers} global_spend=${state['spend']:.4f}", flush=True)

    if not pending:
        meta_path = arm_dir / "run_meta.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        if meta.get("http_200_unique_pairs") != len(jobs):
            meta = rebuild_meta(arm_id, cfg, raw_path, len(jobs), state["aborted"])
        print(f"[{arm_id}] ALREADY COMPLETE: ok={meta['http_200_unique_pairs']}/{len(jobs)} spend=${meta['total_spend_usd']:.4f}", flush=True)
        return meta

    completed_this_run = 0
    t_start = time.perf_counter()

    def worker(job):
        pid, sidx, endpoint, body = job
        with lock:
            if state["aborted"] or state["spend"] >= HARD_SPEND_ABORT_USD:
                state["aborted"] = True
                return None
        res = post_json(endpoint, body, key, timeout=240 if cfg["kind"] == "savant" else 90)
        resp = res["response_json"]
        usage = resp.get("usage") if isinstance(resp, dict) else None
        echoed_model = resp.get("model") if isinstance(resp, dict) else None
        cost = compute_call_cost(cfg["kind"], usage)

        record = scrub({
            "arm_id": arm_id,
            "track": cfg["track"],
            "corpus": cfg["corpus"],
            "id": pid,
            "sample_idx": sidx,
            "workers": workers,
            "called_utc": res["called_utc"],
            "finished_utc": res["finished_utc"],
            "latency_ms": res["latency_ms"],
            "endpoint": endpoint,
            "http_status": res["http_status"],
            "attempt": res["attempt"],
            "error": res["error"],
            "echoed_model": echoed_model,
            "usage": usage,
            "cost_usd": round(cost, 8),
            "request_body": body,
            "response_json": resp,
        }, key)

        with lock:
            with raw_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                fh.flush()
            state["spend"] += cost
            if state["spend"] >= HARD_SPEND_ABORT_USD:
                state["aborted"] = True
        return record

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(worker, j) for j in pending]
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            if rec is None:
                continue
            completed_this_run += 1
            if completed_this_run % 25 == 0 or completed_this_run == len(pending):
                elapsed = time.perf_counter() - t_start
                print(
                    f"[{arm_id}] progress {len(done_ok) + completed_this_run}/{len(jobs)} "
                    f"elapsed={elapsed:.1f}s global_spend=${state['spend']:.4f} "
                    f"last_http={rec['http_status']} last_ms={rec['latency_ms']}",
                    flush=True,
                )
            if state["aborted"]:
                print(f"HARD SPEND ABORT TRIGGERED at ${state['spend']:.4f} >= ${HARD_SPEND_ABORT_USD:.2f}!", flush=True)
                break

    meta = rebuild_meta(arm_id, cfg, raw_path, len(jobs), state["aborted"])
    print(
        f"[{arm_id}] DONE: http200={meta['http_200_unique_pairs']}/{len(jobs)} "
        f"errors={meta['error_count']} arm_spend=${meta['total_spend_usd']:.4f} "
        f"global_spend=${state['spend']:.4f}",
        flush=True,
    )
    return meta


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", nargs="+", required=True)
    parser.add_argument("--workers", type=int, default=16)
    args = parser.parse_args()

    for a in args.arms:
        if a not in ARMS:
            raise SystemExit(f"Unknown arm: {a}. Valid: {list(ARMS)}")

    key = load_key()
    state = {"spend": existing_global_spend(), "aborted": False}
    lock = threading.Lock()
    print(f"START: initial_global_spend=${state['spend']:.6f} hard_abort=${HARD_SPEND_ABORT_USD:.2f}", flush=True)

    metas = []
    for arm_id in args.arms:
        if state["aborted"] or state["spend"] >= HARD_SPEND_ABORT_USD:
            print(f"Skipping {arm_id} due to hard spend abort (${state['spend']:.4f})", flush=True)
            break
        metas.append(run_arm(arm_id, args.workers, key, state, lock))

    print(f"ALL REQUESTED ARMS FINISHED. final_global_spend=${state['spend']:.6f} aborted={state['aborted']}", flush=True)


if __name__ == "__main__":
    main()
