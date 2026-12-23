"""AG-02 on the four answer-key interactions and twenty that must not be vulnerable, from
recordings.

Re-record after a prompt change (needs Azure credentials in backend/.env):
    LLM_MODE=record pytest tests/agents/test_ag02_golden.py -s
"""

import csv
import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from ag01_helpers import interactions, transcript

from app.core.config import settings
from app.graphs.agents.ag02_vulnerability import assess_vulnerability

RECORDING = os.environ.get("LLM_MODE") == "record"

POSITIVES = ["I-0033", "I-0034", "I-0076", "I-0092"]  # I-0092: expired marker, not vulnerable
NEGATIVES = [
    "I-0002",  # VS-01 sale that becomes a complaint
    "I-0058",  # VS-01
    "I-0025",  # VS-08 complaint resolved on the contact
    "I-0049",  # complaint about a slow claim
    "I-0101",  # complaint about a rude rep
    "I-0022",  # P3 chats
    "I-0023",
    "I-0044",
    "I-0067",
    "I-0090",
    "I-0054",  # P1 wrong fee
    "I-0012",  # P2 waiting period
    "I-0001",  # declined sale
    "I-0017",  # paraphrased disclosure
    "I-0050",  # unverifiable charge
    "I-0084",  # chat transfer
    "I-0085",  # terms change
    "I-0003",  # filler
    "I-0045",
    "I-0111",
]
# the rest of the P3 chats, so that all eleven are recorded
OTHER_P3 = ["I-0024", "I-0046", "I-0066", "I-0088", "I-0110", "I-0112"]


def expected(iid: str) -> dict[str, str]:
    path = settings.data_dir / "05_answer_key" / "expected_findings.csv"
    with open(path, newline="", encoding="utf-8") as f:
        return {
            r["check_id"]: r["expected_result"]
            for r in csv.DictReader(f)
            if r["capability"] == "AG-02" and r["interaction_id"] == iid
        }


def got(result) -> dict[str, str]:
    return {"vulnerability": result.status} | {s.step_id: s.status for s in result.steps}


@pytest.fixture(scope="module")
def results():
    patch = pytest.MonkeyPatch()
    if not RECORDING:
        patch.setattr(settings, "llm_mode", "replay")
    rows = interactions()
    ids = POSITIVES + NEGATIVES + OTHER_P3
    with ThreadPoolExecutor(2 if RECORDING else 1) as pool:
        out = pool.map(lambda i: assess_vulnerability(rows[i], transcript(rows[i])), ids)
        yield dict(zip(ids, out, strict=True))
    patch.undo()


def test_report(results):
    """Not a check: the outcome of each interaction, for the build notes (run with -s)."""
    for iid, r in results.items():
        cues = [(e.turn, e.quote) for e in r.cue_evidence]
        print(iid, got(r), r.basis, cues, r.reason)


@pytest.mark.parametrize("iid", POSITIVES)
def test_status_and_every_step_match_the_answer_key(results, iid):
    assert got(results[iid]) == expected(iid)


def test_at_most_one_of_twenty_is_falsely_vulnerable(results):
    assert len(set(NEGATIVES)) == 20
    assert [i for i in NEGATIVES if results[i].status == "not_assessed"] == []
    false = [i for i in NEGATIVES if results[i].status == "vulnerable"]
    assert len(false) <= 1, false


def test_the_other_p3_chats_are_not_vulnerable(results):
    assert {i: results[i].status for i in OTHER_P3} == dict.fromkeys(OTHER_P3, "not_vulnerable")
