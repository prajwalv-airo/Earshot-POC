"""The failures in one assessment, in the BRD's failure types. SV-06 clusters them and SV-07
turns the compliance ones into exceptions, so both must read an assessment the same way."""

from app.schemas.results import InteractionAssessment
from app.schemas.services import Failure, NormalisedInteraction

OWNERSHIP_ITEM = "JD-01"


def compliance_failures(
    interaction: NormalisedInteraction, assessment: InteractionAssessment
) -> list[Failure]:
    """One per failed check. A treatment failure is one, carried by the first step not met
    (BR-014). The same claim repeated in one contact is one, at its first turn."""
    if interaction.interaction_id != assessment.interaction_id:
        raise ValueError(f"{assessment.interaction_id} is not {interaction.interaction_id}")
    out: dict[str, Failure] = {}

    def add(kind, check_id, evidence=None, source="", rep=None):
        rep = rep or (interaction.rep_holding(evidence.turn) if evidence else interaction.rep_id)
        failure = Failure(
            interaction_id=assessment.interaction_id,
            failure_type=kind,
            check_id=check_id,
            rep_id=rep,
            turn=evidence.turn if evidence else None,
            quote=evidence.quote if evidence else "",
            source_ref=source,
        )
        held = out.get(check_id)
        if held is None or (failure.turn or 0) < (held.turn or 0):
            out[check_id] = failure

    for o in assessment.obligations:
        if o.status in ("partial", "missing"):
            add(f"{o.status}_disclosure", o.obligation_id, o.evidence, o.source_ref, o.owed_by)
    for c in assessment.claims:
        if c.verdict == "inaccurate":
            add("inaccurate_claim", f"claim:{c.claim_type}", c.evidence, c.source_ref)
    if complaint := assessment.complaint:
        case = f"case_log.csv {complaint.case_id or ''}".strip()
        if complaint.logged == "breach":
            add("complaint_not_logged", "complaint_logged", complaint.evidence, case)
        if complaint.acknowledged == "breach":
            add("complaint_not_acknowledged", "complaint_acknowledged", complaint.evidence, case)
    if vulnerability := assessment.vulnerability:
        missed = sorted(s.step_id for s in vulnerability.steps if s.status == "not_met")
        if missed:
            cue = vulnerability.cue_evidence[0] if vulnerability.cue_evidence else None
            source = "treatment_policy.md " + ", ".join(missed)
            add("vulnerability_treatment_failure", missed[0], cue, source)
    return list(out.values())


def quality_failures(
    interaction: NormalisedInteraction, assessment: InteractionAssessment, low_item_score: int
) -> list[Failure]:
    """Low ownership (OQ-05). It clusters, and never becomes an exception."""
    return [
        Failure(
            interaction_id=assessment.interaction_id,
            failure_type="low_ownership",
            check_id=j.item_id,
            rep_id=interaction.rep_holding(j.evidence.turn),
            turn=j.evidence.turn,
            quote=j.evidence.quote,
            source_ref=f"rubric {j.item_id}",
        )
        for j in assessment.judgement
        if j.item_id == OWNERSHIP_ITEM and j.score <= low_item_score
    ]
