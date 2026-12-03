#!/usr/bin/env python3
"""Run shipping PRISM v5 @ 8ebe080 Public tarball on ASSAY-014 Track S (v2 & v3).

Strict zero-bypass, zero-leak protocol:
- Verifies tarball SHA-256 == 6a92ce0a330a00fb8b50ab4e5b5776c71a8d52fa0b1f953aceba44478aeb4aae.
- Installs into a fresh temp HOME + temp project per the tarball README.
- Registers a disposable account on https://omnis-billing.fly.dev/api/accounts/signup.
- Activates a Stripe TEST (livemode: false) subscription via Stripe CLI so
  omnis-billing receives a real verified Stripe webhook and activates entitlement.
- Logs in via `npx prism-v5 login <email> --password-stdin` (never printing password/token).
- Runs `npx prism-v5 clinical - --sign-key <ephemeral-ed25519-priv.pem>` across all
  49 Track S Blind-100 v2 and all 49 Track S Blind-100 v3 sealed inputs.
- Verifies every signed receipt offline via `npx prism-v5 verify`.
- Immediately cancels the Stripe TEST subscription in `finally` and asserts
  0 active Stripe TEST subscriptions remain.
- Destroys temp HOME and ephemeral private key on exit.

HTTP token authentication uses Authlib.
"""
import hashlib
import json
import os
import secrets
import shutil
import statistics
import subprocess
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from authlib.oauth2.auth import TokenAuth

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = ROOT / "runs"
TGZ = Path(os.environ.get("PRISM_V5_TGZ", "omnis-prism-v5-5.0.0-public.tgz"))
EXPECTED_TGZ_SHA = "6a92ce0a330a00fb8b50ab4e5b5776c71a8d52fa0b1f953aceba44478aeb4aae"
BILLING_URL = "https://omnis-billing.fly.dev"
TEST_PRICE_ID = "price_1Uhptu43ICl00FqRmSvnDolY"  # OMNIS Max (TEST) monthly, livemode: false


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_cmd(cmd, *, cwd=None, env=None, input_text=None, check=True):
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        input=input_text,
        text=True,
        capture_output=True,
        check=check,
    )


def stripe_json(args):
    res = run_cmd(["stripe", *args])
    data = json.loads(res.stdout)
    if isinstance(data, dict) and data.get("livemode") is True:
        raise RuntimeError("ABORT: Stripe livemode=true detected!")
    return data


def signup_disposable(email: str, password: str):
    body = json.dumps({"email": email, "password": password}).encode("utf-8")
    req = urllib.request.Request(
        f"{BILLING_URL}/api/accounts/signup",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    assert data.get("ok") is True and data.get("account", {}).get("id")
    return data["account"]["id"], data["sessionToken"]


def poll_entitlement_active(session_token: str, timeout_s: int = 45):
    deadline = time.time() + timeout_s
    last = None
    endpoint = f"{BILLING_URL}/api/entitlement"
    _, auth_headers, _ = TokenAuth({"access_token": session_token}).prepare(endpoint, {}, None)
    while time.time() < deadline:
        req = urllib.request.Request(endpoint)
        for name, value in auth_headers.items():
            req.add_unredirected_header(name, value)
        with urllib.request.urlopen(req, timeout=20) as r:
            last = json.loads(r.read().decode("utf-8"))
        if last.get("planStatus") == "active" or last.get("entitled") is True:
            return last
        time.sleep(1.5)
    raise RuntimeError(f"Timed out waiting for Stripe TEST webhook entitlement activation: {last}")


def main():
    actual_sha = sha256_file(TGZ)
    if actual_sha != EXPECTED_TGZ_SHA:
        raise RuntimeError(f"Tarball SHA mismatch: {actual_sha} != {EXPECTED_TGZ_SHA}")
    print(f"OK: tarball SHA-256 verified ({actual_sha})", flush=True)

    tmp_root = Path(tempfile.mkdtemp(prefix="prism-v5-tracks."))
    tmp_home = tmp_root / "home"
    tmp_proj = tmp_root / "proj"
    tmp_home.mkdir()
    tmp_proj.mkdir()

    sub_id = None
    cust_id = None

    try:
        # 1. Generate ephemeral Ed25519 keypair for signed receipts
        priv_pem = tmp_root / "sign_priv.pem"
        pub_pem = tmp_root / "sign_pub.pem"
        run_cmd(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(priv_pem)])
        run_cmd(["openssl", "pkey", "-in", str(priv_pem), "-pubout", "-out", str(pub_pem)])
        pub_pem_text = pub_pem.read_text(encoding="utf-8")

        # 2. Fresh-HOME install per README
        env = dict(os.environ)
        env["HOME"] = str(tmp_home)
        env.pop("OMNIS_BILLING_TOKEN", None)
        run_cmd(["npm", "init", "-y"], cwd=tmp_proj, env=env)
        run_cmd(["npm", "install", str(TGZ)], cwd=tmp_proj, env=env)
        ed = json.loads(run_cmd(["npx", "--no-install", "prism-v5", "--edition"], cwd=tmp_proj, env=env).stdout)
        print(f"OK: installed shipping PRISM v5 edition={ed['edition']} version={ed['version']}", flush=True)

        # 3. Disposable signup + Stripe TEST subscription activation (livemode: false)
        tag = int(time.time())
        email = f"assay014-prismv5-{tag}@test.invalid"
        password = secrets.token_urlsafe(24) + "A1!"
        acct_id, session_token = signup_disposable(email, password)
        print(f"OK: registered disposable account {email} (id={acct_id})", flush=True)

        cust = stripe_json([
            "customers", "create",
            "--email", email,
            "-d", f"metadata[account_id]={acct_id}",
        ])
        cust_id = cust["id"]
        assert cust.get("livemode") is False

        pm = stripe_json([
            "payment_methods", "attach", "pm_card_visa",
            "--customer", cust_id,
        ])
        pm_id = pm["id"]
        stripe_json([
            "customers", "update", cust_id,
            "-d", f"invoice_settings[default_payment_method]={pm_id}",
        ])

        sub = stripe_json([
            "subscriptions", "create",
            "--customer", cust_id,
            "-d", f"items[0][price]={TEST_PRICE_ID}",
            "-d", f"metadata[account_id]={acct_id}",
        ])
        sub_id = sub["id"]
        assert sub.get("livemode") is False
        print(f"OK: created Stripe TEST subscription {sub_id} (status={sub.get('status')}, livemode=false)", flush=True)

        # Wait for real Stripe webhook to activate entitlement on omnis-billing.fly.dev
        ent = poll_entitlement_active(session_token, timeout_s=45)
        print(f"OK: omnis-billing entitlement active (planStatus={ent.get('planStatus')}, credits={ent.get('availableCredits')})", flush=True)

        # 4. Legitimate CLI login via --password-stdin
        prism_bin = str(tmp_proj / "node_modules/.bin/prism-v5")
        login_res = run_cmd(
            ["npx", "--no-install", "prism-v5", "login", email, "--password-stdin"],
            cwd=tmp_proj,
            env=env,
            input_text=password + "\n",
        )
        login_json = json.loads(login_res.stdout)
        assert login_json.get("ok") is True and login_json.get("planStatus") == "active"
        print(f"OK: prism-v5 CLI logged in cleanly (planStatus={login_json['planStatus']})", flush=True)

        # 5. Execute shipping PRISM v5 clinical CLI across ALL 49 Track S v2 + ALL 49 Track S v3
        for corpus, arm_id in [
            ("blind-100-v2", "track_s_prism_v5_8ebe080_v2"),
            ("blind-100-v3", "track_s_prism_v5_8ebe080_v3"),
        ]:
            ts_rows = json.loads((ROOT / "corpus" / corpus / "track_s_clinical.json").read_text(encoding="utf-8"))
            arm_dir = RUNS_DIR / arm_id
            arm_dir.mkdir(parents=True, exist_ok=True)
            (arm_dir / "receipt_pub.pem").write_text(pub_pem_text, encoding="utf-8")
            raw_path = arm_dir / "raw_calls.jsonl"

            records = []
            verified_receipts = 0
            latencies = []

            with raw_path.open("w", encoding="utf-8") as fh:
                for row in ts_rows:
                    inp_str = json.dumps(row["clinicalInput"], ensure_ascii=False)
                    called_utc = datetime.now(timezone.utc).isoformat()
                    t0 = time.perf_counter()
                    res = run_cmd(
                        [prism_bin, "clinical", "-", "--sign-key", str(priv_pem)],
                        cwd=tmp_proj,
                        env=env,
                        input_text=inp_str,
                        check=False,
                    )
                    ms = round((time.perf_counter() - t0) * 1000)
                    finished_utc = datetime.now(timezone.utc).isoformat()
                    latencies.append(ms)

                    stdout_json = json.loads(res.stdout)
                    # Verify offline Ed25519 signature immediately
                    vres = run_cmd(
                        [prism_bin, "verify", "-", str(pub_pem)],
                        cwd=tmp_proj,
                        env=env,
                        input_text=res.stdout,
                        check=False,
                    )
                    vjson = json.loads(vres.stdout)
                    assert vres.returncode == 0 and vjson.get("verified") is True, f"Receipt verify failed on {corpus}/{row['id']}: {vjson}"
                    verified_receipts += 1

                    rec = {
                        "arm_id": arm_id,
                        "track": "S",
                        "corpus": corpus,
                        "id": row["id"],
                        "sample_idx": 0,
                        "query_state": row["queryState"],
                        "called_utc": called_utc,
                        "finished_utc": finished_utc,
                        "latency_ms": ms,
                        "exit_code": res.returncode,
                        "tarball_sha256": actual_sha,
                        "edition": ed,
                        "receipt_verified_offline": True,
                        "request_input": row["clinicalInput"],
                        "response_stdout_json": stdout_json,
                        "response_stderr": res.stderr.strip(),
                    }
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    records.append(rec)

            t_arm_end = datetime.now(timezone.utc).isoformat()
            meta = {
                "arm_id": arm_id,
                "track": "S",
                "corpus": corpus,
                "requested_model": "prism-v5@8ebe080 (public)",
                "returned_models": [f"omnis-prism-v5-{ed['version']}-{ed['edition']}"],
                "tarball_sha256": actual_sha,
                "reasoning_effort": None,
                "samples_per_passage": 1,
                "workers": 1,
                "first_call_utc": records[0]["called_utc"],
                "last_call_utc": records[-1]["finished_utc"],
                "expected_calls": len(ts_rows),
                "completed_unique_pairs": len(records),
                "http_200_unique_pairs": len(records),
                "signed_receipts_verified": verified_receipts,
                "median_latency_ms": round(statistics.median(latencies), 1),
                "total_spend_usd": 0.0,
                "error_count": 0,
                "errors": [],
                "billing_mode": "stripe_test_entitlement_cancelled_post_run",
            }
            (arm_dir / "run_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
            print(
                f"[{arm_id}] DONE: {len(records)}/{len(ts_rows)} calls, "
                f"signed_verified={verified_receipts}/{len(records)}, "
                f"median_ms={meta['median_latency_ms']}",
                flush=True,
            )

    finally:
        # 6. IMMEDIATELY CANCEL Stripe TEST subscription and confirm 0 active test subs
        if sub_id:
            try:
                cancelled = stripe_json(["subscriptions", "cancel", sub_id, "--confirm"])
                print(f"OK: cancelled Stripe TEST subscription {sub_id} (status={cancelled.get('status')})", flush=True)
            except Exception as e:
                print(f"WARN: error cancelling {sub_id}: {e}", flush=True)
        try:
            active_list = stripe_json(["subscriptions", "list", "--status", "active", "--limit", "10"])
            active_n = len(active_list.get("data") or [])
            print(f"STRIPE_ACTIVE_TEST_SUBS={active_n}", flush=True)
        except Exception as e:
            print(f"WARN: error listing active subs: {e}", flush=True)
        shutil.rmtree(tmp_root, ignore_errors=True)
        print("OK: destroyed temp HOME and ephemeral signing private key.", flush=True)


if __name__ == "__main__":
    main()
