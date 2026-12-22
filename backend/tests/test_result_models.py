"""The result models must be able to express every expected answer in the answer key.

Tests may read the answer key; the app may not (test_no_answer_key_leak.py).
"""

import csv
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas import (
    Attribution,
    ClaimResult,
    Cluster,
    ComplaintResult,
    Decision,
    DraftException,
    Evidence,
    EvidenceItem,
    Finding,
    HardCheckResult,
    InteractionAssessment,
    JudgementScore,
    ObligationResult,
    TreatmentStep,
    VulnerabilityResult,
)

KEY = Path(__file__).resolve().parents[2] / "data" / "mock-data" / "05_answer_key"
ROWS = list(csv.DictReader(open(KEY / "expected_findings.csv", encoding="utf-8")))
STATUS = {
    r["interaction_id"]: r
    for r in csv.DictReader(open(KEY / "expected_status.csv", encoding="utf-8"))
}
BY_ID = defaultdict(list)
for _r in ROWS:
    BY_ID[_r["interaction_id"]].append(_r)


def _ev(r):
    return Evidence(turn=int(r["turn"]), quote=r["quote"]) if r["quote"] else None


def assessment_from_key(iid):
    """Rebuild the expected InteractionAssessment for one interaction from its answer-key rows."""
    s, rows = STATUS[iid], BY_ID[iid]
    if s["expected_status"] == "routed":
        return InteractionAssessment(
            interaction_id=iid,
            status="routed",
            routed_reason=s["routed_reason"],
            compliance="n_a",
            quality_band="n_a",
        )
    hard, obligations, claims, judgement, steps = [], [], [], [], []
    complaint = vulnerability = None
    detected = next((r for r in rows if r["check_id"] == "complaint"), None)
    logged = next(
        (r["expected_result"] for r in rows if r["check_id"] == "complaint_logged"),
        "not_applicable",
    )
    acked = next(
        (r["expected_result"] for r in rows if r["check_id"] == "complaint_acknowledged"),
        "not_applicable",
    )
    if detected:
        complaint = ComplaintResult(
            detected=True, confidence=1.0, evidence=_ev(detected), logged=logged, acknowledged=acked
        )
    for r in rows:
        c, res = r["check_id"], r["expected_result"]
        if c.startswith("HR-"):
            hard.append(HardCheckResult(check_id=c, status=res, evidence=_ev(r)))
        elif c.startswith("OB-"):
            obligations.append(
                ObligationResult(
                    obligation_id=c,
                    status=res,
                    evidence=_ev(r),
                    source_ref=r["source_ref"],
                    missing_elements=[r["note"] or "unspecified"] if res == "partial" else [],
                )
            )
        elif c.startswith("claim:"):
            version, _, clause = r["source_ref"].partition(" ")
            claims.append(
                ClaimResult(
                    claim_type=c[6:],
                    evidence=_ev(r),
                    verdict=res,
                    terms_version=version or None,
                    clause=clause if clause.startswith("§") else None,
                )
            )
        elif c.startswith("JD-"):
            judgement.append(JudgementScore(item_id=c, score=int(res), evidence=_ev(r)))
        elif c.startswith("TP-"):
            steps.append(TreatmentStep(step_id=c, status=res, evidence=_ev(r)))
    vul = next((r for r in rows if r["check_id"] == "vulnerability"), None)
    if vul:
        cue = _ev(vul)
        vulnerability = VulnerabilityResult(
            status=vul["expected_result"],
            basis=(["cues"] if cue else ["marker"])
            if vul["expected_result"] == "vulnerable"
            else [],
            cue_evidence=[cue] if cue else [],
            steps=steps,
        )
    score = s["expected_quality_score"]
    return InteractionAssessment(
        interaction_id=iid,
        status=s["expected_status"],
        hard_checks=hard,
        obligations=obligations,
        claims=claims,
        complaint=complaint,
        vulnerability=vulnerability,
        judgement=judgement,
        quality_score=float(score) if score else None,
        quality_band=s["quality_band"],
        compliance=s["expected_compliance"],
    )


def _comparable(rows):
    return sorted(
        (
            r["capability"],
            r["check_id"],
            str(r["expected_result"]),
            str(r["turn"] or ""),
            r["quote"],
            r["severity"] or "",
        )
        for r in rows
    )


def test_every_answer_key_row_is_a_valid_finding():
    for r in ROWS:
        Finding(
            **{k: v for k, v in r.items() if k != "finding_id"}
            | {"turn": int(r["turn"]) if r["turn"] else None, "severity": r["severity"] or None}
        )


@pytest.mark.parametrize("iid", sorted(STATUS))
def test_expected_answer_round_trips_through_the_models(iid):
    """Build the expected assessment as models; it must flatten back to exactly the same rows.
    The models' BRD-rule validators run on the answer key along the way."""
    flat = assessment_from_key(iid).findings()
    expected = BY_ID[iid] or [
        {
            "capability": "SV-01",
            "check_id": "routing",
            "expected_result": STATUS[iid]["routed_reason"],
            "turn": "",
            "quote": "",
            "severity": "",
        }
    ]
    got = [f.model_dump() | {"severity": f.severity or ""} for f in flat]
    # SV-04 rows record "not_applicable" acknowledgement only when the answer key lists one
    keys = {(r["check_id"]) for r in expected}
    got = [
        g
        for g in got
        if not (g["check_id"] == "complaint_acknowledged" and g["check_id"] not in keys)
    ]
    assert _comparable(got) == _comparable(expected)


# ---------------------------------------------------------------- the rules the models enforce

EV = Evidence(turn=9, quote="an early cancellation fee of a hundred dollars")


def test_quality_never_offsets_compliance():
    with pytest.raises(ValidationError, match="BR-001"):
        InteractionAssessment(
            interaction_id="I-0054",
            status="scored",
            quality_score=95,
            quality_band="pass",
            compliance="pass",
            claims=[
                ClaimResult(
                    claim_type="early_cancellation_fee",
                    evidence=EV,
                    verdict="inaccurate",
                    terms_version="GLD_v3",
                    clause="§3.2",
                )
            ],
        )


def test_given_or_partial_needs_a_span():
    with pytest.raises(ValidationError, match="FR-011"):
        ObligationResult(obligation_id="OB-GLD-02", status="given")


def test_unverifiable_claim_cites_no_clause():
    with pytest.raises(ValidationError, match="BR-005"):
        ClaimResult(
            claim_type="reinstatement_fee",
            evidence=EV,
            verdict="unverifiable",
            terms_version="STD_v2",
            clause="§3.2",
        )


def test_not_assessed_is_never_a_pass():
    with pytest.raises(ValidationError, match="NFR-011"):
        InteractionAssessment(
            interaction_id="I-0001",
            status="scored",
            compliance="pass",
            quality_band="pass",
            quality_score=80,
            claims=[ClaimResult(claim_type="premium", evidence=EV, verdict="not_assessed")],
        )


def test_routed_interactions_are_not_scored():
    with pytest.raises(ValidationError, match="not scored"):
        InteractionAssessment(
            interaction_id="I-0032",
            status="routed",
            routed_reason="low_quality",
            quality_score=60,
            compliance="n_a",
        )


def test_cause_must_precede_the_first_finding():
    late = Attribution(
        status="attributed",
        cause_ref="SC-99",
        cause_dated=date(2026, 11, 12),
        examined=[EvidenceItem(ref="SC-99", dated=date(2026, 11, 12), accepted=True, reason="x")],
    )
    with pytest.raises(ValidationError, match="BR-013"):
        Cluster(
            cluster_id="CL-X",
            failure_type="inaccurate_claim",
            grouped_by="script",
            group_value="S",
            member_interaction_ids=["I-0054"],
            first_occurrence=date(2026, 11, 10),
            last_occurrence=date(2026, 11, 13),
            attribution=late,
        )


def test_not_attributable_is_a_valid_answer():
    Attribution(
        status="not_attributable",
        examined=[
            EvidenceItem(
                ref="TM-31",
                dated=date(2026, 11, 9),
                accepted=False,
                reason="Hold procedure training; says nothing about ownership",
            )
        ],
    )


def test_dismissal_needs_a_reason_from_the_compliance_officer():
    base = dict(
        exception_id="EX-1",
        interaction_id="I-0054",
        rep_id="R-04",
        queue="sales",
        product_code="GLD",
        failure_type="inaccurate_claim",
        severity="high",
        check_id="claim:early_cancellation_fee",
    )
    with pytest.raises(ValidationError, match="FR-042"):
        DraftException(
            **base,
            status="dismissed",
            decision=Decision(
                by="Maria",
                role="compliance_officer",
                at=datetime(2026, 11, 14, 9, 0),
                action="dismiss",
            ),
        )
    with pytest.raises(ValidationError, match="FR-041"):
        DraftException(
            **base,
            status="confirmed",
            decision=Decision(
                by="Dana", role="team_leader", at=datetime(2026, 11, 14, 9, 0), action="confirm"
            ),
        )


def test_results_are_frozen():
    h = HardCheckResult(check_id="HR-01", status="pass")
    with pytest.raises(ValidationError):
        h.status = "fail"
