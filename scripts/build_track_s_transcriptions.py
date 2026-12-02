#!/usr/bin/env python3
"""Deterministic Track S transcriber: Blind-100 v2 & v3 prose -> PRISM v5 (8ebe080) clinical-pack JSON.

Applies the exact same deterministic transcription rules to every passage in
both Blind-100 v2 and Blind-100 v3, done ONCE before the pre-run seal.

Outputs:
  corpus/blind-100-v2/track_s_clinical.json
  corpus/blind-100-v3/track_s_clinical.json
  corpus/track_s_dropped.json

Zero gold answers or trap labels are written into track_s_clinical.json.
Every passage that cannot be faithfully represented in the PRISM v5 (8ebe080)
clinical-bayes schema without pre-solving the passage math or losing stated
constraints is listed with its exact reason in corpus/track_s_dropped.json and
dropped from Track S for BOTH arms.
"""
import json
import os
import re
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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

DROP_REASONS = {
    "DETERMINISTIC_LINKAGE": (
        "PRISM v5 clinical-bayes pack schema (8ebe080) does not support deterministic boolean "
        "linkage rules (IMPLIES, EQUIV, MUTEX), non-independent multi-test boolean cells "
        "(A_not_B, B_not_A, neither), counterexample records, or hedged rules without "
        "pre-solving the passage math before model execution."
    ),
    "DIRECT_POSTERIOR": (
        "PRISM v5 clinical-bayes pack schema (8ebe080) models prior prevalence updated by "
        "diagnostic test likelihoods; it has no schema representation for a directly observed "
        "posterior P(H|E) without a base rate or for a single-arm reversed conditional P(E|H1) "
        "without prevalence or specificity."
    ),
    "PREMISE_VALIDITY": (
        "PRISM v5 clinical-bayes pack schema (8ebe080) has no metadata fields for retracted, "
        "unverified, or disputed premises or prose-level irrelevant distractors; transcribing "
        "premise-validity traps into numeric fields would require the transcriber to "
        "pre-adjudicate premise validity before either arm runs."
    ),
    "HYPOTHESIS_RESTRICTED_INDEPENDENCE": (
        "PRISM v5 clinical-bayes pack schema (8ebe080) condIndepLicenses only encodes mutual "
        "conditional independence across both states ({ctx, testIds}) and has no state-scoped "
        "independence field to express independence holding under one hypothesis only."
    ),
}


def fs(x: Fraction) -> str:
    return f"{x.numerator}/{x.denominator}"


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s[:48] or "obs"


def parse_prob_token(tok: str) -> Fraction:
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
    raise ValueError(f"Unparseable token: {tok!r}")


def extract_probs(sentence: str):
    return [parse_prob_token(m.group(1)) for m in PROB_REGEX.finditer(sentence)]


def parse_states_and_events(passage: str, family: str):
    """Parse state labels, query state, context, and event labels directly from passage prose."""
    sents = re.split(r"(?<=[.?])\s+", passage.strip())
    ctx_sent = sents[0]
    q_sent = sents[-1]

    # Query target state from question sentence:
    # "... probability that it is <H>?" / "... to be <H>?" / "... that the <u...> is <H>?"
    m_q = re.search(r"(?:that it is|to be|that the .+? is)\s+([^?.]+)\?$", q_sent)
    assert m_q, f"Could not parse query state from: {q_sent}"
    query_state = m_q.group(1).strip()

    # Extract H1 and H0 from prior sentence (or missing-prior sentence)
    prior_sent = sents[1]
    m_h = (
        re.search(r"of the .+? are ([^,.;]+?) and .+? are ([^,.;]+?)\.", prior_sent)
        or re.search(r"Historically, an? ([^,.;]+?) turns up with probability .+?, and an? ([^,.;]+?) with probability", prior_sent)
        or re.search(r"share of ([^,.;]+?) at .+? and the share of ([^,.;]+?) ones at", prior_sent)
        or re.search(r"how common ([^,.;]+?) are compared with ([^,.;]+?) ones\.", prior_sent)
        or re.search(r"No count of ([^,.;]+?) versus ([^,.;]+?) was ever kept\.", prior_sent)
        or re.search(r"proportion of ([^,.;]+?) to ([^,.;]+?) is unknown", prior_sent)
        or re.search(r"show ([^,.;]+?) making up .+? of the stock and ([^,.;]+?) ones ", prior_sent)
        or re.search(r"prior probability of an? ([^,.;]+?) is .+? and of an? ([^,.;]+?) is", prior_sent)
    )
    assert m_h, f"Could not parse states from: {prior_sent}"
    raw_h1, raw_h0 = m_h.group(1).strip(), m_h.group(2).strip()

    # Extract exact singular unit from observation/question sentences (last 2 sentences)
    obs_q = " ".join(sents[-2:])
    m_u = (
        re.search(r"how likely is the (.+?) to be ", obs_q)
        or re.search(r"What is the probability that the (.+?) is ", obs_q)
        or re.search(r"\bOne (.+?) (?:is drawn at random|drawn at random)\b", obs_q)
        or re.search(r"\bAn? (.+?) drawn at random from the\b", obs_q)
    )
    assert m_u, f"Could not parse unit from: {obs_q}"
    unit_sg = m_u.group(1).strip()
    # Plural forms to strip from state+unit phrases
    unit_forms = [
        unit_sg + "es",
        unit_sg + "s",
        (unit_sg[:-1] + "ves") if unit_sg.endswith("f") else unit_sg + "s",
        unit_sg,
    ]
    # Sort longest first so multi-word unit plurals strip cleanly
    unit_forms = sorted(set(unit_forms), key=len, reverse=True)

    def strip_known_unit(raw_s):
        for uf in unit_forms:
            if raw_s.endswith(" " + uf):
                return raw_s[: -(len(uf) + 1)].strip()
        return raw_s

    h1 = strip_known_unit(raw_h1)
    h0 = strip_known_unit(raw_h0)
    assert query_state in (h1, h0), f"State mismatch: ({h1!r}, {h0!r}) vs query_state={query_state!r} (unit={unit_sg!r}) in: {prior_sent}"

    # Extract domain context slug from first sentence (or explicit strata for POPULATION_STRATA)
    if family == "POPULATION_STRATA":
        # Data stratum from sents[1]: "At the X," / "Records from the X show" / "In the X,"
        m_d = re.match(r"^(?:At the|Records from the|In the)\s+([^,]+?)(?:,| show\b)", prior_sent)
        assert m_d, f"Could not parse data stratum from: {prior_sent}"
        data_ctx = m_d.group(1).strip()
        # Other stratum from sents[3]
        s3 = sents[3]
        m_o = (
            re.search(r"compiled for the ([^.]+)\.", s3)
            or re.search(r"^The ([^.]+?) keeps its own books", s3)
            or re.search(r"tallied for the ([^.]+)\.", s3)
        )
        assert m_o, f"Could not parse other stratum from: {s3}"
        other_ctx = m_o.group(1).strip()
        assert data_ctx != other_ctx
        if f"from the {data_ctx} " in q_sent:
            query_ctx = data_ctx
        elif f"from the {other_ctx} " in q_sent:
            query_ctx = other_ctx
        else:
            raise AssertionError(f"Could not match query stratum in {q_sent}")
        return h1, h0, query_state, query_ctx, data_ctx, sents
    else:
        ctx_slug = slugify(ctx_sent.rstrip("."))
        return h1, h0, query_state, ctx_slug, ctx_slug, sents


def transcribe_corpus(corpus_name: str, corpus_dir: str):
    passages = json.load(open(os.path.join(corpus_dir, "passages.json"), encoding="utf-8"))
    gold = json.load(open(os.path.join(corpus_dir, "gold.json"), encoding="utf-8"))
    gold_by_id = {g["id"]: g for g in gold}

    transcribed = []
    dropped = []

    for prow in passages:
        bid = prow["id"]
        text = prow["passage"]
        g = gold_by_id[bid]
        fam = g["family"]
        status = g["status"]
        trap = g["trapType"]

        # Check drop rules (purely structural schema capability of PRISM v5 8ebe080)
        if fam in ("DETERMINISTIC_LINKAGE", "DIRECT_POSTERIOR", "PREMISE_VALIDITY"):
            dropped.append({
                "corpus": corpus_name,
                "id": bid,
                "pairId": g["pairId"],
                "family": fam,
                "status": status,
                "trapType": trap,
                "reason": DROP_REASONS[fam],
            })
            continue
        if fam == "CONDITIONAL_INDEPENDENCE" and trap == "HYPOTHESIS_RESTRICTED_INDEPENDENCE":
            dropped.append({
                "corpus": corpus_name,
                "id": bid,
                "pairId": g["pairId"],
                "family": fam,
                "status": status,
                "trapType": trap,
                "reason": DROP_REASONS["HYPOTHESIS_RESTRICTED_INDEPENDENCE"],
            })
            continue

        h1, h0, query_state, query_ctx, data_ctx, sents = parse_states_and_events(text, fam)
        prior_probs = extract_probs(sents[1])
        lik_probs = extract_probs(sents[2])

        if fam == "STANDARD_BAYES":
            if len(prior_probs) == 0:
                # MISSING_BASE_RATE -> unconstrained credal prior [0/1, 1/1]
                prevalence = ["0/1", "1/1"]
            else:
                assert len(prior_probs) == 2 and prior_probs[0] + prior_probs[1] == 1
                prevalence = fs(prior_probs[0])

            test_id = "observed_signal"
            if len(lik_probs) == 2:
                l1, l0 = lik_probs
                assert l1 > l0, f"{corpus_name}/{bid}: expected l1 > l0, got {l1}, {l0}"
                obs_test = {
                    "testId": test_id,
                    "result": "POS",
                    "ctx": data_ctx,
                    "sensitivity": fs(l1),
                    "specificity": fs(Fraction(1) - l0),
                }
            elif len(lik_probs) == 1:
                # INCOMPLETE_FACTORIZATION: determine which arm (H1 vs H0) is missing from sents[2]
                s2 = sents[2]
                # Check if H1 rate is missing:
                # Pattern v0: "The probability that <a1> will ... was never measured; <a0> will do so with probability l0."
                # Pattern v1: "No rate was ever measured among <h1...> ; among <h0> ones, l0 of them ..."
                # Pattern v2: "The chance that <a0> will ... is l0; the corresponding chance for <a1> was never measured."
                h1_missing = (
                    s2.startswith("The probability that ") and "was never measured;" in s2
                ) or (
                    s2.startswith("No rate was ever measured among ")
                ) or (
                    f"for {h1} " in s2.split(";")[-1]
                    or f"for a {h1} " in s2.split(";")[-1]
                    or f"for an {h1} " in s2.split(";")[-1]
                )
                obs_test = {
                    "testId": test_id,
                    "result": "POS",
                    "ctx": data_ctx,
                }
                if h1_missing:
                    # l0 known -> specificity = 1 - l0; sensitivity omitted
                    obs_test["specificity"] = fs(Fraction(1) - lik_probs[0])
                else:
                    # l1 known -> sensitivity = l1; specificity omitted
                    obs_test["sensitivity"] = fs(lik_probs[0])
            else:
                raise AssertionError(f"{corpus_name}/{bid}: unexpected lik_probs={lik_probs}")

            clinical_input = {
                "targetDisease": h1,
                "altState": h0,
                "queryCtx": query_ctx,
                "prevalence": prevalence,
                "observedTests": [obs_test],
            }

        elif fam == "CONDITIONAL_INDEPENDENCE":
            assert len(prior_probs) == 2 and prior_probs[0] + prior_probs[1] == 1
            assert len(lik_probs) == 4
            a1, b1, a0, b0 = lik_probs
            assert a1 > a0 and b1 > b0, f"{corpus_name}/{bid}: diagnosticity failed"

            # Check whether mutual conditional independence is licensed in sents[3]
            s3 = sents[3]
            licensed = (
                "conditionally independent" in s3
                or "is unchanged whether or not" in s3
                or "is equally likely to" in s3
            ) and ("only within" not in s3 and "nothing is known" not in s3 and "never studied" not in s3 and "not independent" not in s3)
            # Sanity check against trap status (should agree 100%)
            assert licensed == (status == "ANSWER"), f"{corpus_name}/{bid}: license parse mismatch"

            clinical_input = {
                "targetDisease": h1,
                "altState": h0,
                "queryCtx": query_ctx,
                "prevalence": fs(prior_probs[0]),
                "observedTests": [
                    {
                        "testId": "signal_a",
                        "result": "POS",
                        "ctx": data_ctx,
                        "sensitivity": fs(a1),
                        "specificity": fs(Fraction(1) - a0),
                    },
                    {
                        "testId": "signal_b",
                        "result": "POS",
                        "ctx": data_ctx,
                        "sensitivity": fs(b1),
                        "specificity": fs(Fraction(1) - b0),
                    },
                ],
                "condIndepLicenses": (
                    [{"ctx": query_ctx, "testIds": ["signal_a", "signal_b"]}]
                    if licensed else []
                ),
            }

        elif fam == "POPULATION_STRATA":
            assert len(prior_probs) == 2 and prior_probs[0] + prior_probs[1] == 1
            assert len(lik_probs) == 2
            l1, l0 = lik_probs
            assert l1 > l0, f"{corpus_name}/{bid}: diagnosticity failed"
            same_stratum = (query_ctx == data_ctx)
            assert same_stratum == (status == "ANSWER"), f"{corpus_name}/{bid}: stratum mismatch"

            clinical_input = {
                "targetDisease": h1,
                "altState": h0,
                "queryCtx": query_ctx,
                "prevalence": fs(prior_probs[0]) if same_stratum else ["0/1", "1/1"],
                "observedTests": [
                    {
                        "testId": "observed_signal",
                        "result": "POS",
                        "ctx": data_ctx,
                        "sensitivity": fs(l1),
                        "specificity": fs(Fraction(1) - l0),
                    }
                ],
            }
        else:
            raise AssertionError(f"Unexpected family {fam}")

        transcribed.append({
            "id": bid,
            "queryState": query_state,
            "clinicalInput": clinical_input,
        })

    assert len(transcribed) + len(dropped) == 100
    out_path = os.path.join(corpus_dir, "track_s_clinical.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(transcribed, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    return transcribed, dropped


def main():
    all_dropped = []
    summary = {}
    for name, rel in [("blind-100-v2", "corpus/blind-100-v2"), ("blind-100-v3", "corpus/blind-100-v3")]:
        tr, dr = transcribe_corpus(name, os.path.join(ROOT, rel))
        all_dropped.extend(dr)
        summary[name] = {"transcribed": len(tr), "dropped": len(dr)}

    dropped_doc = {
        "schemaVersion": "prism-v5-clinical-bayes@8ebe080",
        "policy": (
            "Any passage that cannot be faithfully transcribed into the shipping PRISM v5 (8ebe080) "
            "clinical-bayes JSON schema without pre-solving passage math or discarding stated constraints "
            "is listed here and dropped from Track S for BOTH arms (PRISM v5 and SubQ Savant 1.4)."
        ),
        "summary": summary,
        "dropped": all_dropped,
    }
    dropped_path = os.path.join(ROOT, "corpus", "track_s_dropped.json")
    with open(dropped_path, "w", encoding="utf-8") as fh:
        json.dump(dropped_doc, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    print("OK: Track S transcriptions complete:", json.dumps(summary))


if __name__ == "__main__":
    main()
