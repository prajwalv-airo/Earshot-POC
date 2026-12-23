"""AG-03's code-side guards, with a scripted model that misbehaves on purpose."""

import pytest
from ag03_helpers import clusters
from scripted import Scripted, call

from app.core.replay import ReplayMiss
from app.graphs.agents.ag03_root_cause import UNASSESSED, attribute_cause
from app.schemas.batch import Cluster

P1 = clusters()["CL-P1a"]  # first occurrence 10 Nov
LOOKUP = call("change_history", start="2026-05-01", end="2026-11-13")


def item(ref, accepted=False):
    return {"ref": ref, "accepted": accepted, "reason": "because"}


def submit(cause=None, *examined):
    return call("submit_attribution", "s1", cause_ref=cause, examined=list(examined))


def run(*replies, cluster=P1):
    return attribute_cause(cluster, model=Scripted(replies=list(replies)))


def test_a_cause_takes_its_date_from_the_history_and_every_change_is_listed():
    a = run(LOOKUP, submit("SC-03", item("SC-03", True), item("KA-130 v7")))
    assert (a.status, a.cause_ref, str(a.cause_dated)) == ("attributed", "SC-03", "2026-11-10")
    listed = {e.ref: e for e in a.examined}
    assert not listed["KA-130 v7"].accepted
    assert listed["TC-01"].reason == UNASSESSED  # retrieved, skipped by the model
    assert [s.tool for s in a.retrieval] == ["change_history"]
    Cluster(**{**P1.model_dump(), "attribution": a})  # the batch schema accepts it


def test_no_cause_is_not_attributable():
    a = run(LOOKUP, submit(None, item("SC-04")))
    assert (a.status, a.cause_ref, a.cause_dated) == ("not_attributable", None, None)


@pytest.mark.parametrize(
    "window",
    [
        {"start": "2026-10-01", "end": "2026-11-13"},  # too short
        {"start": "2026-05-01", "end": "2026-11-09"},  # stops before the first occurrence
        {"start": "2026-05-01", "end": "2026-11-13", "product": "GLD"},  # filtered
    ],
)
def test_no_cause_from_a_narrow_search_is_not_assessed(window):
    a = run(call("change_history", **window), submit(None, item("SC-01")))
    assert a.status == "not_assessed"
    assert "searched" in a.reason


def test_a_change_the_run_did_not_retrieve_is_not_listed():
    a = run(LOOKUP, submit(None, item("SC-04"), item("SC-99")))
    assert "SC-99" not in [e.ref for e in a.examined]
    assert "SC-99" in a.reason


@pytest.mark.parametrize(
    "answer",
    [
        submit("SC-99", item("SC-99", True)),  # never retrieved
        submit("KA-130 v6", item("KA-130 v6", True)),  # real, but outside this run's window
        submit("SC-02", item("SC-02", True)),  # 12 Nov, after the first occurrence (BR-013)
        submit("SC-03", item("SC-03")),  # named but rejected
        submit("SC-03", item("KA-130 v7")),  # named but not listed
        submit("SC-03", item("SC-03", True), item("SC-03")),  # both ways
        submit(None, item("SC-03", True)),  # accepted but not named
        submit(None),  # nothing examined
        submit(None, item("SC-99")),
    ],
)
def test_an_answer_that_fails_a_check_is_not_assessed(answer):
    a = run(LOOKUP, answer)
    assert (a.status, a.cause_ref, a.examined) == ("not_assessed", None, [])
    assert a.reason


@pytest.mark.parametrize(
    "replies",
    [
        [submit(None, item("SC-04"))],  # no lookup
        [call("change_history", start="2025-01-01", end="2025-02-01"), submit()],  # empty
        [call("change_history", start="2026-11-13", end="2026-10-01"), submit()],  # bad window
        [LOOKUP] * 7,  # step limit
        [],  # the model fails
    ],
)
def test_a_run_that_cannot_finish_is_not_assessed(replies):
    a = run(*replies)
    assert a.status == "not_assessed"
    assert a.reason


def test_a_missing_recording_is_not_hidden(monkeypatch, tmp_path):
    from app.core.config import settings

    monkeypatch.setattr(settings, "llm_mode", "replay")
    monkeypatch.setattr(settings, "replay_dir", tmp_path)
    with pytest.raises(ReplayMiss):
        attribute_cause(P1)
