"""AG-03 on the four clusters of the answer key, from recordings.

Re-record after a prompt change (needs Azure credentials in backend/.env):
    LLM_MODE=record pytest tests/agents/test_ag03_golden.py -s
"""

import os

import pytest
from ag03_helpers import clusters

from app.core.config import settings
from app.graphs.agents.ag03_root_cause import UNASSESSED, attribute_cause

RECORDING = os.environ.get("LLM_MODE") == "record"

P1_DECOYS = ["KA-130 v7", "TC-01", "TM-30 2026-11-10"]
# cluster: (cause, changes the key lists as rejected)
EXPECTED = {
    "CL-P1a": ("SC-03", P1_DECOYS),
    "CL-P1b": ("SC-03", P1_DECOYS),
    "CL-P2": ("KA-212 v4", ["SC-00", "TM-21 2026-08-10", "SC-03"]),
    "CL-P3": (None, ["KA-140 v3", "SC-04", "TM-31 2026-11-09"]),
}


@pytest.fixture(scope="module")
def results():
    patch = pytest.MonkeyPatch()
    if not RECORDING:
        patch.setattr(settings, "llm_mode", "replay")
    yield {cid: attribute_cause(c) for cid, c in clusters().items() if cid in EXPECTED}
    patch.undo()


def test_report(results):
    """Not a check: each answer, for the build notes (run with -s)."""
    for cid, a in results.items():
        print(cid, a.status, a.cause_ref, a.reason)
        for e in a.examined:
            print("   ", "+" if e.accepted else "-", e.ref, "|", e.reason)


@pytest.mark.parametrize("cid", EXPECTED)
def test_the_cause_matches_the_answer_key(results, cid):
    cause, _ = EXPECTED[cid]
    status = "attributed" if cause else "not_attributable"
    assert (results[cid].status, results[cid].cause_ref) == (status, cause)


@pytest.mark.parametrize("cid", EXPECTED)
def test_the_decoys_are_examined_and_rejected(results, cid):
    listed = {e.ref: e for e in results[cid].examined}
    for ref in EXPECTED[cid][1]:
        assert ref in listed, ref
        assert not listed[ref].accepted, ref
        assert listed[ref].reason != UNASSESSED, ref
