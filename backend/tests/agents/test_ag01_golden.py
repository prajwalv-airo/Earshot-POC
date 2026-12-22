"""AG-01 on the 76 interactions that carry claims in the answer key, from recordings.

Re-record after a prompt change (needs Azure credentials in backend/.env):
    LLM_MODE=record pytest tests/agents/test_ag01_golden.py -s
"""

import csv
import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from ag01_helpers import interactions, transcript

from app.core.config import settings
from app.graphs.agents.ag01_claims import assess_claims

RECORDING = os.environ.get("LLM_MODE") == "record"


def expected() -> dict[tuple[str, str, int], str]:
    path = settings.data_dir / "05_answer_key" / "expected_findings.csv"
    with open(path, newline="", encoding="utf-8") as f:
        return {
            (r["interaction_id"], r["check_id"].removeprefix("claim:"), int(r["turn"])): r[
                "expected_result"
            ]
            for r in csv.DictReader(f)
            if r["capability"] == "AG-01"
        }


@pytest.fixture(scope="module")
def results():
    """{interaction_id: claims} for every interaction with expected claims."""
    patch = pytest.MonkeyPatch()
    if not RECORDING:
        patch.setattr(settings, "llm_mode", "replay")
    rows = interactions()
    ids = sorted({key[0] for key in expected()})
    with ThreadPoolExecutor(4 if RECORDING else 1) as pool:
        out = pool.map(lambda i: assess_claims(rows[i], transcript(rows[i])), ids)
        yield dict(zip(ids, out, strict=True))
    patch.undo()


@pytest.fixture(scope="module")
def predicted(results):
    out: dict[tuple[str, str, int], list] = {}
    for iid, claims in results.items():
        for c in claims:
            out.setdefault((iid, c.claim_type, c.evidence.turn), []).append(c)
    return out


def verdicts(predicted, key):
    return {c.verdict for c in predicted.get(key, [])}


def false_inaccurates(predicted):
    want = expected()
    return sorted(
        k
        for k in predicted
        if "inaccurate" in verdicts(predicted, k) and want.get(k) != "inaccurate"
    )


def test_report(predicted, results):
    """Not a check: the numbers and every miss, for the build notes (run with -s)."""
    want = expected()
    missed = sorted(k for k in want if k not in predicted)
    wrong = sorted(
        (k, v, sorted(verdicts(predicted, k)))
        for k, v in want.items()
        if k in predicted and verdicts(predicted, k) != {v}
    )
    print(f"\ninteractions {len(results)}, expected {len(want)}, found {len(want) - len(missed)}")
    print(f"extra claims {len([k for k in predicted if k not in want])}")
    print("missed", missed)
    print("wrong verdict", wrong)
    print("false inaccurate", false_inaccurates(predicted))
    print(
        "not assessed",
        [(i, c.reason) for i, cs in results.items() for c in cs if c.verdict == "not_assessed"],
    )


def test_every_inaccurate_claim_is_caught(predicted):
    missed = [
        k
        for k, v in expected().items()
        # caught: at least one claim matching it says so, even if the sentence was also split
        if v == "inaccurate" and "inaccurate" not in verdicts(predicted, k)
    ]
    assert missed == []


@pytest.mark.parametrize("iid", ["I-0052", "I-0070"])
def test_grandfathered_platinum_customers_are_accurate(predicted, iid):
    [key] = [k for k in expected() if k[0] == iid and k[1] == "waiting_period_therapy"]
    assert verdicts(predicted, key) == {"accurate"}
    assert any(s.tool == "customer_context" for c in predicted[key] for s in c.retrieval)


def test_the_reinstatement_fee_is_unverifiable(predicted):
    [key] = [k for k, v in expected().items() if v == "unverifiable"]
    assert verdicts(predicted, key) == {"unverifiable"}


def test_at_most_two_other_false_inaccurates(predicted):
    false_bad = false_inaccurates(predicted)
    assert len(false_bad) <= 2, false_bad


def test_at_least_85_percent_of_expected_claims_are_found(predicted):
    want = expected()
    found = sum(k in predicted for k in want)
    assert found / len(want) >= 0.85, f"{found} of {len(want)}"
