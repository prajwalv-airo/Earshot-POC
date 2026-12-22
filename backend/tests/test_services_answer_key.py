"""SV-01 to SV-07 over the whole mock batch, against the expected results.

The model calls and agents are not built, so their answers are taken from the answer key. The
services never see it: whatever a service computes is computed from folders 01 to 04, then
compared. Tests may read the answer key; the app may not (test_no_answer_key_leak.py).
"""

import csv
from datetime import date
from functools import lru_cache

import pytest
from test_result_models import BY_ID, KEY, STATUS, assessment_from_key

from app.schemas import ComplaintResult, VulnerabilityResult
from app.services.sv01_ingest import ingest_batch, unscored_assessment
from app.services.sv02_hard_rules import check_hard_rules
from app.services.sv03_obligations import (
    not_applicable_results,
    obligation_matrix,
    resolve_obligations,
)
from app.services.sv04_complaint_handling import check_complaint_handling, holidays
from app.services.sv05_scoring import score_interaction
from app.services.sv06_clustering import build_clusters, script_log
from app.services.sv07_exception_log import ExceptionLog, compile_exceptions, severity_table
from app.tools.data import read_csv
from app.tools.readers import parameters, rubric

P = parameters()
DAY1, DAY5 = date(2026, 11, 9), date(2026, 11, 13)
NOT_VULNERABLE = VulnerabilityResult(status="not_vulnerable")
NO_COMPLAINT = ComplaintResult(detected=False, confidence=1.0)


def expected(iid):
    return {r["check_id"]: r for r in BY_ID[iid]}


@lru_cache
def run():
    """{interaction_id: (interaction, resolution, handling, score result)} for the batch."""
    batch, out = ingest_batch(), {}
    assert batch.issues == []
    cases, closed = read_csv("case_log.csv"), holidays()
    for x in batch.interactions:
        if x.routed_reason:
            out[x.interaction_id] = (x, None, None, None)
            continue
        key = assessment_from_key(x.interaction_id)
        detection = (
            ComplaintResult(detected=True, confidence=1.0, evidence=key.complaint.evidence)
            if key.complaint
            else NO_COMPLAINT
        )
        vulnerability = key.vulnerability or NOT_VULNERABLE
        on = x.started_at.date()
        resolution = resolve_obligations(
            x, obligation_matrix(on), detection.detected, vulnerability.status == "vulnerable"
        )
        handling = check_complaint_handling(x, detection, cases, P, closed)
        judged = [o for o in key.obligations if o.status != "not_applicable"]
        # MC-02 names who owed it (BR-017). The answer key says so only in a note.
        owed = {
            o.obligation_id: expected(x.interaction_id)[o.obligation_id]["note"] for o in judged
        }
        judged = [
            o.model_copy(update={"owed_by": owed[o.obligation_id].split()[2].strip(",;.")})
            if owed[o.obligation_id].startswith("Owed by R-")
            else o
            for o in judged
        ]
        score = score_interaction(
            x,
            rubric(on),
            resolution,
            check_hard_rules(x, rubric(on)),
            judged + not_applicable_results(resolution),
            key.claims,
            handling.merge(detection),
            vulnerability,
            key.judgement,
        )
        out[x.interaction_id] = (x, resolution, handling, score)
    return out


def scored():
    return {i: r for i, r in run().items() if r[3]}


def test_every_interaction_is_accounted_for():
    assert set(run()) == set(STATUS)
    assert len(run()) == 112


@pytest.mark.parametrize("iid", sorted(STATUS))
def test_status_score_and_compliance(iid):
    s, (x, _, _, result) = STATUS[iid], run()[iid]
    if s["expected_status"] == "routed":
        got = unscored_assessment(x)
        assert (got.status, got.routed_reason) == ("routed", s["routed_reason"])
        return
    a = result.assessment
    assert a.status == s["expected_status"]
    assert a.compliance == s["expected_compliance"]
    assert a.quality_band == s["quality_band"]
    assert a.quality_score == float(s["expected_quality_score"])


@pytest.mark.parametrize("iid", sorted(STATUS))
def test_hard_rules(iid):
    x, _, _, result = run()[iid]
    if result is None:
        return
    got = {h.check_id: h for h in result.assessment.hard_checks}
    for check_id, row in expected(iid).items():
        if check_id.startswith("HR-"):
            assert got[check_id].status == row["expected_result"], check_id
            if row["turn"]:
                assert got[check_id].evidence.turn == int(row["turn"]), check_id
    for h in got.values():
        assert h.evidence is None or x.has_quote(h.evidence.turn, h.evidence.quote)


@pytest.mark.parametrize("iid", sorted(STATUS))
def test_obligations(iid):
    _, resolution, _, _ = run()[iid]
    if resolution is None:
        return
    want = {k: r["expected_result"] for k, r in expected(iid).items() if k.startswith("OB-")}
    assert {o.obligation_id for o in resolution.for_mc02} == {
        k for k, v in want.items() if v != "not_applicable"
    }
    assert {o.obligation_id for o in resolution.obligations if not o.owed} == {
        k for k, v in want.items() if v == "not_applicable"
    }


def test_complaint_handling():
    seen = 0
    for iid, (_, _, handling, _) in scored().items():
        want = expected(iid)
        if "complaint_logged" not in want:
            assert handling.logged == "not_applicable"
            continue
        seen += 1
        assert handling.logged == want["complaint_logged"]["expected_result"], iid
        acknowledged = want.get("complaint_acknowledged", {"expected_result": "not_applicable"})
        assert handling.acknowledged == acknowledged["expected_result"], iid
    assert seen == 5


def clusters(as_of=DAY5):
    assessed = [(x, r.assessment) for x, _, _, r in scored().values()]
    return build_clusters(assessed, script_log(), P, as_of)


def test_clusters():
    with open(KEY / "expected_clusters.csv", encoding="utf-8") as f:
        want = {
            (
                r["failure_type"],
                r["grouped_by"],
                "evening" if r["grouped_by"] == "shift" else r["group_value"],
                tuple(sorted(r["member_interaction_ids"].split(";"))),
                r["first_occurrence"],
            )
            for r in csv.DictReader(f)
        }
    got = {
        (
            c.cluster.failure_type,
            c.cluster.grouped_by,
            c.cluster.group_value,
            tuple(c.cluster.member_interaction_ids),
            c.cluster.first_occurrence.isoformat(),
        )
        for c in clusters()
    }
    assert got == want


def test_daily_runs_settle_on_the_same_clusters():
    """Clusters are rebuilt each day (OQ-16). On Tuesday five wrong claims, about two different
    plans, share only the sales queue; from Wednesday each pattern is big enough to stand alone.
    From then on a cluster keeps its ID as it grows."""
    ids = {d: {c.cluster.cluster_id for c in clusters(date(2026, 11, d))} for d in range(9, 14)}
    assert ids[9] == set()
    assert "CL-inaccurate_claim-queue-sales" in ids[10]
    assert ids[11] == ids[12] == ids[13]


def drafts():
    severities = severity_table(DAY1)
    return [
        d
        for x, _, _, r in scored().values()
        for d in compile_exceptions(x, r.assessment, severities)
    ]


def test_exceptions():
    want = {
        (r["interaction_id"], r["check_id"], r["severity"])
        for rows in BY_ID.values()
        for r in rows
        if r["severity"]
    }
    got = {(d.interaction_id, d.check_id, d.severity) for d in drafts()}
    assert got == want
    assert len(drafts()) == 52


def test_a_missed_disclosure_before_a_transfer_belongs_to_the_first_rep():
    (d,) = [d for d in drafts() if d.interaction_id == "I-0084"]
    assert d.rep_id == "R-15"


def test_running_the_batch_twice_adds_nothing():
    log, ids = ExceptionLog(), list(run())
    assert len(log.sync(ids, drafts()).added) == 52
    again = log.sync(ids, drafts())
    assert (again.added, again.redrafted, again.not_found_again) == ([], [], [])
    assert len(log.store.events()) == 52
