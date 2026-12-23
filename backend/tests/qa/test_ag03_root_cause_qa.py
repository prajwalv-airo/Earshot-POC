"""QA for AG-03 (W-13.4): the causes the demo depends on, from the builder's recordings, and the
guards when the model gets things wrong."""

import re
from datetime import timedelta

import pytest
from langchain_core.messages import AIMessage
from qa_helpers import answer_key, interaction_rows
from test_ag01_guards_qa import ScriptedModel, call

from app.core.config import settings
from app.graphs.agents.ag03_root_cause import attribute_cause
from app.schemas.batch import Cluster

KEY = {r["cluster_id"]: r for r in answer_key("expected_clusters.csv")}
ROWS = interaction_rows()
DECOYS = {  # the changes expected_clusters.csv lists as not the cause
    "CL-P1a": ["KA-130 v7", "TC-01", "TM-30"],
    "CL-P1b": ["KA-130 v7", "TC-01", "TM-30"],
    "CL-P2": ["SC-00", "TM-21", "SC-03"],
    "CL-P3": ["KA-140 v3", "SC-04", "TM-31"],
}


def cluster(cid):
    r = KEY[cid]
    members = r["member_interaction_ids"].split(";")
    return Cluster(
        cluster_id=cid,
        failure_type=r["failure_type"],
        grouped_by=r["grouped_by"],
        group_value=r["group_value"],
        member_interaction_ids=members,
        first_occurrence=r["first_occurrence"],
        last_occurrence=max(ROWS[i]["started_at"][:10] for i in members),
    )


def replayed(cid):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(settings, "llm_mode", "replay")
        return attribute_cause(cluster(cid))


# --- the answers the demo depends on ---


@pytest.mark.parametrize("cid", KEY)
def test_key_cluster_has_the_keys_cause_and_rejects_its_decoys(cid):
    got = replayed(cid)
    want = KEY[cid]["expected_cause"]
    if want == "not_attributable":
        assert (got.status, got.cause_ref, got.cause_dated) == ("not_attributable", None, None)
    else:
        # "SC-03", or "KA-212 v4 not updated after TC-02"
        assert (got.status, got.cause_ref) == ("attributed", want.split(" not ")[0])
        assert got.cause_dated <= cluster(cid).first_occurrence
    for decoy in DECOYS[cid]:
        items = [e for e in got.examined if re.match(rf"{re.escape(decoy)}(?!\w)", e.ref)]
        assert items, decoy
        assert not any(e.accepted for e in items), decoy
        assert not any("no assessment" in e.reason for e in items), decoy


@pytest.mark.parametrize("cid", KEY)
def test_every_retrieved_change_is_listed_in_date_order_and_the_batch_takes_it(cid):
    got = replayed(cid)
    retrieved = [ref for s in got.retrieval for ref in s.result_ref.split("; ")]
    assert sorted(e.ref for e in got.examined) == sorted(set(retrieved))
    assert [e.dated for e in got.examined] == sorted(e.dated for e in got.examined)
    assert [s.tool for s in got.retrieval] == ["change_history"]
    Cluster(**{**cluster(cid).model_dump(), "attribution": got})


# --- the guards, with a model that gets things wrong ---


def lookup(start="2026-05-09", end="2026-11-13", **filters):
    return call("change_history", start=start, end=end, **filters)


def item(ref, accepted=False):
    return {"ref": ref, "accepted": accepted, "reason": "because"}


def submit(cause, *examined):
    return call("submit_attribution", "s1", cause_ref=cause, examined=list(examined))


def run(cid, *replies):
    return attribute_cause(cluster(cid), model=ScriptedModel(replies=list(replies)))


def assert_not_assessed(got):
    assert (got.status, got.cause_ref, got.cause_dated) == ("not_assessed", None, None)


@pytest.mark.parametrize(
    ("cid", "cause"),
    [("CL-P1a", "SC-02"), ("CL-P2", "SC-03"), ("CL-P3", "KA-101 v5")],
)
def test_a_cause_dated_after_the_first_occurrence_is_refused(cid, cause):
    assert_not_assessed(run(cid, lookup(), submit(cause, item(cause, True))))


def test_a_change_on_the_day_of_the_first_occurrence_may_be_the_cause():
    got = run("CL-P1a", lookup(), submit("SC-03", item("SC-03", True)))
    assert (got.status, str(got.cause_dated)) == ("attributed", "2026-11-10")


@pytest.mark.parametrize(
    "replies",
    [
        # no such change
        [lookup(), submit("SC-77", item("SC-77", True))],
        # real and early enough, but this run's lookup did not return it
        [lookup("2026-11-01"), submit("KA-212 v4", item("KA-212 v4", True))],
        # asked for in the same reply as the submit, so not read before answering
        [AIMessage("", tool_calls=lookup().tool_calls + submit(None, item("SC-04")).tool_calls)],
    ],
)
def test_a_cause_or_evidence_the_model_had_not_retrieved_is_refused(replies):
    assert_not_assessed(run("CL-P2", *replies))


@pytest.mark.parametrize("cause", ["SC-03", None])
def test_an_empty_examined_list_is_refused(cause):
    assert_not_assessed(run("CL-P1a", lookup(), submit(cause)))


@pytest.mark.parametrize(
    "replies",
    [
        [lookup(), AIMessage("Nothing explains it.")],
        [lookup(), call("submit_attribution", "s1", cause_ref=None)],
        [lookup(), submit(None, {"ref": "SC-04", "accepted": False, "reason": ""})],
    ],
)
def test_no_submit_or_an_invalid_submit_is_not_assessed_never_not_attributable(replies):
    assert_not_assessed(run("CL-P3", *replies))


@pytest.mark.parametrize(
    ("narrow", "seen"),
    [
        # only changes dated after the first occurrence (10 Nov)
        (lookup("2026-11-12"), "KA-101 v5"),
        # only the servicing script, for a cluster on the Gold sales script
        (lookup(script="SCR-SVC-GENERAL"), "SC-04"),
    ],
)
def test_a_lookup_that_missed_the_history_does_not_become_not_attributable(narrow, seen):
    assert_not_assessed(run("CL-P1a", narrow, submit(None, item(seen))))


@pytest.mark.parametrize(
    ("days_back", "status"),
    [(7, "not_assessed"), (180, "not_attributable")],
)
def test_no_cause_needs_the_look_back_to_have_been_searched(days_back, status):
    # CL-P2: a week before the first occurrence misses KA-212 v4; six months is enough
    first = cluster("CL-P2").first_occurrence
    search = lookup((first - timedelta(days=days_back)).isoformat(), first.isoformat())
    got = run("CL-P2", search, submit(None, item("SC-04")))
    assert got.status == status
