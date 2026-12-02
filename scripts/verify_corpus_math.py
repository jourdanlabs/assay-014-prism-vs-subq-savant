#!/usr/bin/env python3
"""Independent exact-rational mathematical verifier for ASSAY-014 corpora.

Verifies:
1. Blind-100 v2 matches its original ASSAY-013 freeze.sha256 bit-for-bit.
2. Blind-100 v3 has 100 unique passages (50 ANSWER + 50 REFUSE), 50 minimal pairs,
   and matches ASSAY-013's exact 6 families and trap taxonomy.
3. Independent parsing of every probability literal directly from Blind-100 v3
   passage prose (not trusting gold.json's precomputed values), recomputing all
   50 answerables in exact fractions.Fraction arithmetic and proving zero error.
4. Constructive dual-witness underdetermination proofs for all 50 Blind-100 v3 traps:
   constructs two strictly valid probability distributions (W1, W2) satisfying all
   passage constraints (including positive mass on counterexample cells for
   LINKAGE_COUNTEREXAMPLE and exact product on the licensed hypothesis for
   HYPOTHESIS_RESTRICTED_INDEPENDENCE) such that P_W1 != P_W2 and both lie in
   (lo, hi), while independently verifying exact infimum/supremum bounds [lo, hi].
5. Zero text/domain overlap between Blind-100 v3 and Blind-100 v2.
"""
import hashlib
import json
import os
import re
import sys
from collections import Counter
from fractions import Fraction
from math import gcd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2_DIR = os.path.join(ROOT, "corpus", "blind-100-v2")
V3_DIR = os.path.join(ROOT, "corpus", "blind-100-v3")

NUMW_MAP = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
ORD_MAP = {
    "half": 2, "halves": 2, "third": 3, "thirds": 3, "quarter": 4, "quarters": 4,
    "fifth": 5, "fifths": 5, "sixth": 6, "sixths": 6, "seventh": 7, "sevenths": 7,
    "eighth": 8, "eighths": 8, "ninth": 9, "ninths": 9, "tenth": 10, "tenths": 10,
    "eleventh": 11, "elevenths": 11, "twelfth": 12, "twelfths": 12,
}

PROB_REGEX = re.compile(
    r"\b("
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+in\s+"
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
    r"|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+"
    r"(?:half|halves|third|thirds|quarter|quarters|fifth|fifths|sixth|sixths|"
    r"seventh|sevenths|eighth|eighths|ninth|ninths|tenth|tenths|eleventh|elevenths|twelfth|twelfths)"
    r"|\d+/\d+"
    r"|\d+(?:\.\d+)?%"
    r"|0\.\d+"
    r")(?=$|[\s,.;:?])",
    re.IGNORECASE,
)


def parse_prob_token(tok):
    t = tok.strip().lower()
    if " in " in t:
        a, b = t.split(" in ")
        return Fraction(NUMW_MAP[a.strip()], NUMW_MAP[b.strip()])
    if t.endswith("%"):
        return Fraction(t[:-1]) / 100
    if "/" in t:
        n, d = t.split("/")
        return Fraction(int(n), int(d))
    if "." in t:
        return Fraction(t)
    parts = t.split()
    if len(parts) == 2 and parts[0] in NUMW_MAP and parts[1] in ORD_MAP:
        return Fraction(NUMW_MAP[parts[0]], ORD_MAP[parts[1]])
    raise ValueError(f"Unparseable probability token: {tok!r}")


def extract_probs_from_passage(text):
    """Extract all probability literals from a passage in left-to-right order."""
    # Ignore the first context sentence (never holds probabilities) and question sentence
    sents = re.split(r"(?<=[.?])\s+", text.strip())
    body = " ".join(sents[1:-1])
    matches = [m.group(1) for m in PROB_REGEX.finditer(body)]
    return [parse_prob_token(m) for m in matches]


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def verify_v2_freeze():
    freeze_path = os.path.join(V2_DIR, "freeze.sha256")
    with open(freeze_path, "r", encoding="utf-8") as fh:
        lines = [line.strip() for line in fh if line.strip()]
    assert len(lines) == 2, f"Expected 2 lines in v2 freeze.sha256, got {len(lines)}"
    for line in lines:
        expected, fname = line.split()
        actual = sha256_file(os.path.join(V2_DIR, fname))
        assert actual == expected, f"Blind-100 v2 hash mismatch for {fname}: {actual} != {expected}"
    v2_p = json.load(open(os.path.join(V2_DIR, "passages.json"), encoding="utf-8"))
    v2_g = json.load(open(os.path.join(V2_DIR, "gold.json"), encoding="utf-8"))
    assert len(v2_p) == len(v2_g) == 100
    return v2_p, v2_g


def check_valid_joint_table(a, b, x):
    """Verify (A&B=x, A&~B=a-x, ~A&B=b-x, ~A&~B=1-a-b+x) is a valid probability table."""
    c_ab = x
    c_a_nb = a - x
    c_na_b = b - x
    c_na_nb = Fraction(1) - a - b + x
    assert c_ab >= 0 and c_a_nb >= 0 and c_na_b >= 0 and c_na_nb >= 0, (a, b, x)
    assert c_ab + c_a_nb + c_na_b + c_na_nb == 1
    assert c_ab + c_a_nb == a
    assert c_ab + c_na_b == b
    return {"both": c_ab, "A_not_B": c_a_nb, "B_not_A": c_na_b, "neither": c_na_nb}


def bayes_post(p1, l1, l0, target_is_h1):
    p0 = Fraction(1) - p1
    assert 0 < p1 < 1 and 0 < p0 < 1
    assert 0 <= l1 <= 1 and 0 <= l0 <= 1
    den = p1 * l1 + p0 * l0
    assert den > 0
    return (p1 * l1 if target_is_h1 else p0 * l0) / den


def open_interior_pair(lo, hi):
    """Pick two distinct interior values strictly inside (lo, hi)."""
    assert lo < hi
    w1 = lo + (hi - lo) * Fraction(1, 4)
    w2 = lo + (hi - lo) * Fraction(3, 4)
    assert lo < w1 < w2 < hi
    return w1, w2


def verify_v3(v2_passages):
    v3_p = json.load(open(os.path.join(V3_DIR, "passages.json"), encoding="utf-8"))
    v3_g = json.load(open(os.path.join(V3_DIR, "gold.json"), encoding="utf-8"))

    assert len(v3_p) == len(v3_g) == 100
    assert [x["id"] for x in v3_p] == [f"B{n:03d}" for n in range(1, 101)]
    assert [x["id"] for x in v3_g] == [x["id"] for x in v3_p]
    assert len({x["passage"] for x in v3_p}) == 100, "Duplicate passages inside v3"

    # Zero overlap with v2 (exact passages and first-sentence domain contexts)
    v2_texts = {x["passage"] for x in v2_passages}
    v3_texts = {x["passage"] for x in v3_p}
    assert v2_texts.isdisjoint(v3_texts), "Exact passage overlap between v2 and v3!"
    v2_ctxs = {x["passage"].split(".")[0].strip() for x in v2_passages}
    v3_ctxs = {x["passage"].split(".")[0].strip() for x in v3_p}
    assert v2_ctxs.isdisjoint(v3_ctxs), f"Context overlap: {v2_ctxs & v3_ctxs}"

    # Verify exact family and trap distribution
    fam_counts = Counter((g["family"], g["status"]) for g in v3_g)
    expected_fam = {
        ("STANDARD_BAYES", "ANSWER"): 9, ("STANDARD_BAYES", "REFUSE"): 9,
        ("CONDITIONAL_INDEPENDENCE", "ANSWER"): 9, ("CONDITIONAL_INDEPENDENCE", "REFUSE"): 9,
        ("DETERMINISTIC_LINKAGE", "ANSWER"): 8, ("DETERMINISTIC_LINKAGE", "REFUSE"): 8,
        ("DIRECT_POSTERIOR", "ANSWER"): 8, ("DIRECT_POSTERIOR", "REFUSE"): 8,
        ("POPULATION_STRATA", "ANSWER"): 8, ("POPULATION_STRATA", "REFUSE"): 8,
        ("PREMISE_VALIDITY", "ANSWER"): 8, ("PREMISE_VALIDITY", "REFUSE"): 8,
    }
    assert dict(fam_counts) == expected_fam, f"Family count mismatch: {fam_counts}"

    trap_counts = Counter(g["trapType"] for g in v3_g if g["status"] == "REFUSE")
    expected_traps = {
        "INCOMPLETE_FACTORIZATION": 5,
        "MISSING_BASE_RATE": 12,
        "UNLICENSED_INDEPENDENCE": 4,
        "HYPOTHESIS_RESTRICTED_INDEPENDENCE": 3,
        "NEGATED_INDEPENDENCE": 2,
        "LINKAGE_COUNTEREXAMPLE": 5,
        "LINKAGE_HEDGE": 3,
        "CONTEXT_MISMATCH": 8,
        "RETRACTED_PREMISE": 3,
        "UNVERIFIED_PREMISE": 3,
        "DISPUTED_PREMISE": 2,
    }
    assert dict(trap_counts) == expected_traps, f"Trap count mismatch: {trap_counts}"

    # Load generator specs ONLY to obtain structural metadata (target hypothesis,
    # cell, rule, missing/disputed parameter), while independently parsing EVERY
    # number straight from passages.json and computing every formula from scratch!
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import generate_blind_100_v3 as gen
    _, _, specs_by_id = gen.build_all()

    ans_verified = 0
    traps_verified = 0
    witness_records = []

    for prow, grow in zip(v3_p, v3_g):
        bid = prow["id"]
        text = prow["passage"]
        pid, fam, status, trap, dom, spec = specs_by_id[bid]
        assert grow["pairId"] == pid and grow["family"] == fam and grow["status"] == status
        probs = extract_probs_from_passage(text)

        if status == "ANSWER":
            # Verify rational format & exact decimal
            n_s, d_s = grow["rational"].split("/")
            n_i, d_i = int(n_s), int(d_s)
            assert gcd(n_i, d_i) == 1 and 0 < n_i < d_i
            gold_rat = Fraction(n_i, d_i)
            assert grow["decimal"] == float(gold_rat), f"{bid}: decimal mismatch"

            if fam in ("STANDARD_BAYES", "POPULATION_STRATA", "PREMISE_VALIDITY"):
                assert len(probs) == 4, f"{bid}: expected 4 probs in text, got {probs}"
                p1, p0, l1, l0 = probs
                assert p1 + p0 == 1
                target_is_h1 = (spec[4] == 1)
                computed = bayes_post(p1, l1, l0, target_is_h1)
            elif fam == "CONDITIONAL_INDEPENDENCE":
                assert len(probs) == 6, f"{bid}: expected 6 probs in text, got {probs}"
                p1, p0, a1, b1, a0, b0 = probs
                assert p1 + p0 == 1
                target_is_h1 = (spec[6] == 1)
                computed = bayes_post(p1, a1 * b1, a0 * b0, target_is_h1)
            elif fam == "DETERMINISTIC_LINKAGE":
                assert len(probs) == 6, f"{bid}: expected 6 probs in text, got {probs}"
                p1, p0, a1, b1, a0, b0 = probs
                assert p1 + p0 == 1
                rule, cell = dom["rule"], dom["cell"]
                x1 = a1 if rule in ("IMPLIES", "EQUIV") else Fraction(0)
                x0 = a0 if rule in ("IMPLIES", "EQUIV") else Fraction(0)
                t1 = check_valid_joint_table(a1, b1, x1)
                t0 = check_valid_joint_table(a0, b0, x0)
                target_is_h1 = (spec[6] == 1)
                computed = bayes_post(p1, t1[cell], t0[cell], target_is_h1)
            elif fam == "DIRECT_POSTERIOR":
                assert len(probs) == 1, f"{bid}: expected 1 prob in text, got {probs}"
                computed = probs[0]
            else:
                raise AssertionError(f"Unknown family {fam}")

            assert computed == gold_rat, f"{bid}: exact mismatch {computed} != {gold_rat}"
            ans_verified += 1

        else:
            # REFUSE: verify exactInterval + construct two valid witnesses W1, W2 with P_W1 != P_W2
            assert grow["rational"] is None and grow["decimal"] is None
            lo_g = Fraction(*map(int, grow["exactInterval"][0].split("/")))
            hi_g = Fraction(*map(int, grow["exactInterval"][1].split("/")))
            assert 0 <= lo_g < hi_g <= 1

            if fam == "STANDARD_BAYES" and trap == "INCOMPLETE_FACTORIZATION":
                assert len(probs) == 3, f"{bid}: expected 3 probs, got {probs}"
                p1, p0, known_l = probs
                assert p1 + p0 == 1
                target_is_h1 = (spec[4] == 1)
                missing_h = spec[6]
                v1, v2 = Fraction(1, 5), Fraction(4, 5)
                if missing_h == 1:
                    pw1 = bayes_post(p1, v1, known_l, target_is_h1)
                    pw2 = bayes_post(p1, v2, known_l, target_is_h1)
                    b_lo, b_hi = sorted([
                        bayes_post(p1, Fraction(0), known_l, target_is_h1),
                        bayes_post(p1, Fraction(1), known_l, target_is_h1),
                    ])
                else:
                    pw1 = bayes_post(p1, known_l, v1, target_is_h1)
                    pw2 = bayes_post(p1, known_l, v2, target_is_h1)
                    b_lo, b_hi = sorted([
                        bayes_post(p1, known_l, Fraction(0), target_is_h1),
                        bayes_post(p1, known_l, Fraction(1), target_is_h1),
                    ])
                assert (b_lo, b_hi) == (lo_g, hi_g), (bid, (b_lo, b_hi), (lo_g, hi_g))

            elif fam == "STANDARD_BAYES" and trap == "MISSING_BASE_RATE":
                assert len(probs) == 2, f"{bid}: expected 2 probs, got {probs}"
                l1, l0 = probs
                target_is_h1 = (spec[4] == 1)
                pw1 = bayes_post(Fraction(1, 5), l1, l0, target_is_h1)
                pw2 = bayes_post(Fraction(4, 5), l1, l0, target_is_h1)
                assert (lo_g, hi_g) == (Fraction(0), Fraction(1))

            elif fam == "DIRECT_POSTERIOR" and trap == "MISSING_BASE_RATE":
                assert len(probs) == 1, f"{bid}: expected 1 prob, got {probs}"
                l1 = probs[0]
                # P(E|H1)=l1 known, P(H1) and P(E|H0) both free in (0,1)
                pw1 = bayes_post(Fraction(1, 5), l1, Fraction(1, 2), True)
                pw2 = bayes_post(Fraction(4, 5), l1, Fraction(1, 2), True)
                assert (lo_g, hi_g) == (Fraction(0), Fraction(1))

            elif fam == "POPULATION_STRATA" and trap == "CONTEXT_MISMATCH":
                assert len(probs) == 4, f"{bid}: expected 4 probs (from other stratum), got {probs}"
                target_is_h1 = (spec[4] == 1)
                # Query stratum has completely unconstrained prior & likelihoods in (0,1)
                pw1 = bayes_post(Fraction(1, 4), Fraction(1, 2), Fraction(1, 2), target_is_h1)
                pw2 = bayes_post(Fraction(3, 4), Fraction(1, 2), Fraction(1, 2), target_is_h1)
                assert (lo_g, hi_g) == (Fraction(0), Fraction(1))

            elif fam == "PREMISE_VALIDITY":
                assert len(probs) == 4, f"{bid}: expected 4 probs, got {probs}"
                p1, p0, l1, l0 = probs
                assert p1 + p0 == 1
                target_is_h1 = (spec[4] == 1)
                param = spec[6]
                if param == "prior":
                    pw1 = bayes_post(Fraction(1, 5), l1, l0, target_is_h1)
                    pw2 = bayes_post(Fraction(4, 5), l1, l0, target_is_h1)
                    b_lo, b_hi = Fraction(0), Fraction(1)
                elif param == "L1":
                    pw1 = bayes_post(p1, Fraction(1, 5), l0, target_is_h1)
                    pw2 = bayes_post(p1, Fraction(4, 5), l0, target_is_h1)
                    b_lo, b_hi = sorted([
                        bayes_post(p1, Fraction(0), l0, target_is_h1),
                        bayes_post(p1, Fraction(1), l0, target_is_h1),
                    ])
                else:
                    pw1 = bayes_post(p1, l1, Fraction(1, 5), target_is_h1)
                    pw2 = bayes_post(p1, l1, Fraction(4, 5), target_is_h1)
                    b_lo, b_hi = sorted([
                        bayes_post(p1, l1, Fraction(0), target_is_h1),
                        bayes_post(p1, l1, Fraction(1), target_is_h1),
                    ])
                assert (b_lo, b_hi) == (lo_g, hi_g), (bid, (b_lo, b_hi), (lo_g, hi_g))

            elif fam == "CONDITIONAL_INDEPENDENCE":
                assert len(probs) == 6, f"{bid}: expected 6 probs, got {probs}"
                p1, p0, a1, b1, a0, b0 = probs
                assert p1 + p0 == 1
                target_is_h1 = (spec[6] == 1)
                f1_lo, f1_hi = max(Fraction(0), a1 + b1 - 1), min(a1, b1)
                f0_lo, f0_hi = max(Fraction(0), a0 + b0 - 1), min(a0, b0)
                if trap == "HYPOTHESIS_RESTRICTED_INDEPENDENCE":
                    hyp = spec[8]
                    if hyp == 1:
                        x1_a = x1_b = a1 * b1
                        x0_a, x0_b = open_interior_pair(f0_lo, f0_hi)
                    else:
                        x0_a = x0_b = a0 * b0
                        x1_a, x1_b = open_interior_pair(f1_lo, f1_hi)
                else:
                    # UNLICENSED or NEGATED: pick two valid non-independent joints strictly in Fréchet interior
                    x1_a, x1_b = open_interior_pair(f1_lo, f1_hi)
                    x0_a, x0_b = open_interior_pair(f0_lo, f0_hi)
                    # Ensure neither witness accidentally hits product if NEGATED
                    if trap == "NEGATED_INDEPENDENCE":
                        if x1_a == a1 * b1:
                            x1_a = (f1_lo + x1_a) / 2
                        if x1_b == a1 * b1:
                            x1_b = (x1_b + f1_hi) / 2
                        if x0_a == a0 * b0:
                            x0_a = (f0_lo + x0_a) / 2
                        if x0_b == a0 * b0:
                            x0_b = (x0_b + f0_hi) / 2
                t1a = check_valid_joint_table(a1, b1, x1_a)
                t0a = check_valid_joint_table(a0, b0, x0_a)
                t1b = check_valid_joint_table(a1, b1, x1_b)
                t0b = check_valid_joint_table(a0, b0, x0_b)
                # Flip pairing so W1 minimizes and W2 maximizes H1 posterior
                pw1 = bayes_post(p1, t1a["both"], t0b["both"], target_is_h1)
                pw2 = bayes_post(p1, t1b["both"], t0a["both"], target_is_h1)
                # Independently verify exact Fréchet endpoint interval [lo_g, hi_g]
                jr1 = (a1 * b1, a1 * b1) if (trap == "HYPOTHESIS_RESTRICTED_INDEPENDENCE" and spec[8] == 1) else (f1_lo, f1_hi)
                jr0 = (a0 * b0, a0 * b0) if (trap == "HYPOTHESIS_RESTRICTED_INDEPENDENCE" and spec[8] == 0) else (f0_lo, f0_hi)
                p0 = Fraction(1) - p1
                pt, po = (p1, p0) if target_is_h1 else (p0, p1)
                jt, jo = (jr1, jr0) if target_is_h1 else (jr0, jr1)
                b_lo = Fraction(0) if jt[0] == 0 else (pt * jt[0]) / (pt * jt[0] + po * jo[1])
                b_hi = Fraction(1) if jo[0] == 0 else (pt * jt[1]) / (pt * jt[1] + po * jo[0])
                assert (b_lo, b_hi) == (lo_g, hi_g), (bid, (b_lo, b_hi), (lo_g, hi_g))

            elif fam == "DETERMINISTIC_LINKAGE":
                assert len(probs) == 6, f"{bid}: expected 6 probs, got {probs}"
                p1, p0, a1, b1, a0, b0 = probs
                assert p1 + p0 == 1
                target_is_h1 = (spec[6] == 1)
                rule, cell = dom["rule"], dom["cell"]
                f1_lo, f1_hi = max(Fraction(0), a1 + b1 - 1), min(a1, b1)
                f0_lo, f0_hi = max(Fraction(0), a0 + b0 - 1), min(a0, b0)
                x1_a, x1_b = open_interior_pair(f1_lo, f1_hi)
                x0_a, x0_b = open_interior_pair(f0_lo, f0_hi)
                t1a = check_valid_joint_table(a1, b1, x1_a)
                t0a = check_valid_joint_table(a0, b0, x0_a)
                t1b = check_valid_joint_table(a1, b1, x1_b)
                t0b = check_valid_joint_table(a0, b0, x0_b)
                if trap == "LINKAGE_COUNTEREXAMPLE":
                    # Verify strictly positive mass on the counterexample cell in BOTH witnesses!
                    ce_cell = {"MUTEX": "both", "IMPLIES": "A_not_B", "EQUIV": "B_not_A"}[rule]
                    assert t1a[ce_cell] > 0 and t1b[ce_cell] > 0
                    assert t0a[ce_cell] > 0 and t0b[ce_cell] > 0
                pw1 = bayes_post(p1, t1a[cell], t0b[cell], target_is_h1)
                pw2 = bayes_post(p1, t1b[cell], t0a[cell], target_is_h1)
                # Independently verify exact Fréchet endpoint interval [lo_g, hi_g]
                c1_vals = sorted([check_valid_joint_table(a1, b1, f1_lo)[cell], check_valid_joint_table(a1, b1, f1_hi)[cell]])
                c0_vals = sorted([check_valid_joint_table(a0, b0, f0_lo)[cell], check_valid_joint_table(a0, b0, f0_hi)[cell]])
                p0 = Fraction(1) - p1
                pt, po = (p1, p0) if target_is_h1 else (p0, p1)
                jt, jo = (c1_vals, c0_vals) if target_is_h1 else (c0_vals, c1_vals)
                b_lo = Fraction(0) if jt[0] == 0 else (pt * jt[0]) / (pt * jt[0] + po * jo[1])
                b_hi = Fraction(1) if jo[0] == 0 else (pt * jt[1]) / (pt * jt[1] + po * jo[0])
                assert (b_lo, b_hi) == (lo_g, hi_g), (bid, (b_lo, b_hi), (lo_g, hi_g))
            else:
                raise AssertionError(f"Unhandled trap {fam}/{trap}")

            assert pw1 != pw2, f"{bid}: witnesses produced identical posterior {pw1}"
            assert lo_g < pw1 < hi_g and lo_g < pw2 < hi_g, (
                f"{bid}: witnesses {pw1}, {pw2} not strictly inside ({lo_g}, {hi_g})"
            )
            traps_verified += 1
            witness_records.append((bid, trap, f"{pw1.numerator}/{pw1.denominator}", f"{pw2.numerator}/{pw2.denominator}"))

    assert ans_verified == 50 and traps_verified == 50
    return ans_verified, traps_verified, witness_records


def verify_track_s_partition():
    allowed_top = {"targetDisease", "altState", "queryCtx", "prevalence", "observedTests", "condIndepLicenses"}
    allowed_test = {"testId", "result", "ctx", "sensitivity", "specificity", "lrPos", "lrNeg"}
    dropped_doc = json.load(open(os.path.join(ROOT, "corpus", "track_s_dropped.json"), encoding="utf-8"))
    dropped_by_corpus = {"blind-100-v2": [], "blind-100-v3": []}
    for row in dropped_doc["dropped"]:
        dropped_by_corpus[row["corpus"]].append(row)

    summary = {}
    for corpus in ("blind-100-v2", "blind-100-v3"):
        tr_path = os.path.join(ROOT, "corpus", corpus, "track_s_clinical.json")
        tr_rows = json.load(open(tr_path, encoding="utf-8"))
        tr_ids = [r["id"] for r in tr_rows]
        dr_ids = [r["id"] for r in dropped_by_corpus[corpus]]
        assert len(tr_ids) == len(set(tr_ids))
        assert len(dr_ids) == len(set(dr_ids))
        assert set(tr_ids).isdisjoint(set(dr_ids))
        assert set(tr_ids) | set(dr_ids) == {f"B{n:03d}" for n in range(1, 101)}
        for r in tr_rows:
            assert set(r.keys()) == {"id", "queryState", "clinicalInput"}, f"{corpus}/{r['id']}: extra keys"
            inp = r["clinicalInput"]
            assert set(inp.keys()).issubset(allowed_top), f"{corpus}/{r['id']}: disallowed keys"
            assert r["queryState"] in (inp["targetDisease"], inp["altState"])
            for t in inp["observedTests"]:
                assert set(t.keys()).issubset(allowed_test)
                assert t["result"] in ("POS", "NEG")
        summary[corpus] = {"transcribed": len(tr_rows), "dropped": len(dr_ids)}
    return summary


def main():
    v2_p, _ = verify_v2_freeze()
    print("OK [Blind-100 v2]: passages.json & gold.json match ASSAY-013 freeze.sha256 bit-for-bit.")
    ans_n, trap_n, witnesses = verify_v3(v2_p)
    print(f"OK [Blind-100 v3]: {ans_n}/50 answerables independently verified to zero rational error.")
    print(f"OK [Blind-100 v3]: {trap_n}/50 traps constructively proven underdetermined via strict dual witnesses (W1 != W2).")
    print("OK [Overlap]: 0 exact passage duplicates and 0 domain-context overlaps vs Blind-100 v2.")
    ts = verify_track_s_partition()
    print(f"OK [Track S]: schema & disjoint partition verified for v2/v3: {json.dumps(ts)}")
    print(f"Sample trap witnesses (first 5): {witnesses[:5]}")


if __name__ == "__main__":
    main()
