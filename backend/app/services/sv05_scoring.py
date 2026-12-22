"""SV-05 Scoring engine. FR-028 to FR-032, BR-001, BR-002.

Quality score and compliance result are separate values. Any compliance failure fails the
interaction. A check that did not run makes the result not assessed, never pass. A failed
auto_fail item (HR-01, HR-02) fails the quality band and leaves compliance alone (OQ-06).

Points follow 04_config/rubric.yaml: weight x (score - 1) / 4 for a judgement item, the full
weight or nothing for a hard one. If that wording changes, scoring stops until this code is
changed to match (OQ-23).

Pass None for a check that did not run. An empty list means it ran and found nothing.
"""

from app.schemas.results import (
    ClaimResult,
    ComplaintResult,
    HardCheckResult,
    InteractionAssessment,
    JudgementScore,
    ObligationResult,
    VulnerabilityResult,
)
from app.schemas.services import (
    NormalisedInteraction,
    ObligationResolution,
    ScoreBreakdown,
    ScoreLine,
    ScoreOverride,
    ScoreResult,
)
from app.tools.readers import ConfigError, Rubric

FORMULAS = {
    "judgement_points": "weight * (score - 1) / 4",
    "hard_points": "weight if pass or not applicable, 0 if fail",
}


def score_interaction(
    interaction: NormalisedInteraction,
    rubric: Rubric,
    resolution: ObligationResolution,
    hard_checks: list[HardCheckResult] | None,
    obligations: list[ObligationResult] | None,
    claims: list[ClaimResult] | None,
    complaint: ComplaintResult | None,
    vulnerability: VulnerabilityResult | None,
    judgement: list[JudgementScore] | None,
) -> ScoreResult:
    _check_formulas(rubric)
    iid = interaction.interaction_id
    if interaction.routed_reason or resolution.outcome == "no_row":
        raise ValueError(f"{iid} is routed: it waits for a QA analyst and is not scored")
    if resolution.interaction_id != iid:
        raise ValueError(f"obligations are for {resolution.interaction_id}, not {iid}")

    lines = _lines(rubric, hard_checks or [], judgement or [])
    score = _total(lines)
    auto_failed = [i.id for i in rubric.hard_items if i.auto_fail and _failed(lines, i.id)]
    band = _band(score, auto_failed, rubric)

    gaps = _compliance_gaps(resolution, obligations, claims, complaint, vulnerability)
    review = [
        f"claim:{c.claim_type} is unverifiable (BR-005)"
        for c in claims or []
        if c.verdict == "unverifiable"
    ]
    if complaint and complaint.needs_review:
        review.append("Low-confidence complaint (BR-009)")

    fields = {
        "interaction_id": iid,
        "hard_checks": hard_checks or [],
        "obligations": obligations or [],
        "claims": claims or [],
        "complaint": complaint,
        "vulnerability": vulnerability,
        "judgement": judgement or [],
        "quality_score": score,
        "quality_band": band,
    }
    # Unvalidated, only to ask the model for its own list of failures before the outcome is set.
    failures = InteractionAssessment.model_construct(**fields).compliance_failures()
    compliance = "fail" if failures else "not_assessed" if gaps else "pass"
    unscored = [line.item_id for line in lines if line.points is None]
    if review:
        status = "review"
    elif gaps or unscored:
        status = "not_assessed"
    else:
        status = "scored"

    assessment = InteractionAssessment(**fields, status=status, compliance=compliance)
    breakdown = ScoreBreakdown(
        interaction_id=iid,
        rubric_version=rubric.version,
        lines=lines,
        quality_score=score,
        quality_band=band,
        original_quality_score=score,
        auto_failed=auto_failed,
        compliance=compliance,
        compliance_failures=failures,
        not_assessed=[*unscored, *gaps],
        review_reasons=review,
    )
    return ScoreResult(assessment=assessment, breakdown=breakdown)


def apply_overrides(
    breakdown: ScoreBreakdown, rubric: Rubric, overrides: list[ScoreOverride]
) -> ScoreBreakdown:
    """The breakdown with a QA analyst's scores in place (gate C3). Each line keeps its original
    result, `original_quality_score` never moves, and neither does compliance (BR-001).
    The assessment itself is not touched: it stays the record of what Earshot concluded."""
    if breakdown.rubric_version != rubric.version:
        raise ValueError(f"scored under rubric {breakdown.rubric_version}, not {rubric.version}")
    by_item = {o.item_id: o for o in overrides}
    if len(by_item) != len(overrides):
        raise ValueError("one override per item")
    weights = {i.id: i.weight for i in rubric.judgement_items}
    if unknown := set(by_item) - set(weights):
        raise ValueError(f"not a judgement item: {', '.join(sorted(unknown))}")
    lines = [
        line.model_copy(
            update={
                "override": by_item[line.item_id],
                "points": _judgement_points(weights[line.item_id], by_item[line.item_id].new_score),
            }
        )
        if line.item_id in by_item
        else line
        for line in breakdown.lines
    ]
    score = _total(lines)
    return ScoreBreakdown(
        **{
            **dict(breakdown),
            "lines": lines,
            "quality_score": score,
            "quality_band": _band(score, breakdown.auto_failed, rubric),
            "not_assessed": [n for n in breakdown.not_assessed if n not in by_item],
        }
    )


def _check_formulas(rubric: Rubric) -> None:
    for name, formula in FORMULAS.items():
        if rubric.scoring.get(name) != formula:
            raise ConfigError(
                f"rubric scoring.{name} is {rubric.scoring.get(name)!r}; "
                f"this code implements {formula!r}"
            )


def _lines(rubric: Rubric, hard, judgement) -> list[ScoreLine]:
    checks, scores = _by_id(hard, "check_id"), _by_id(judgement, "item_id")
    known = {i.id for i in (*rubric.hard_items, *rubric.judgement_items)}
    if extra := (set(checks) | set(scores)) - known:
        raise ValueError(f"not in rubric {rubric.version}: {', '.join(sorted(extra))}")
    lines = []
    for item in rubric.hard_items:
        status = checks[item.id].status if item.id in checks else "not_assessed"
        points = {"fail": 0.0, "not_assessed": None}.get(status, item.weight)
        lines.append(
            ScoreLine(
                item_id=item.id, name=item.name, result=status, weight=item.weight, points=points
            )
        )
    for item in rubric.judgement_items:
        given = scores.get(item.id)
        lines.append(
            ScoreLine(
                item_id=item.id,
                name=item.name,
                result=str(given.score) if given else "not_assessed",
                weight=item.weight,
                points=_judgement_points(item.weight, given.score) if given else None,
            )
        )
    return lines


def _by_id(results, key: str) -> dict:
    out = {getattr(r, key): r for r in results}
    if len(out) != len(results):
        raise ValueError(f"two results for one {key}")
    return out


def _judgement_points(weight: float, score: int) -> float:
    return weight * (score - 1) / 4


def _failed(lines: list[ScoreLine], item_id: str) -> bool:
    return any(line.item_id == item_id and line.result == "fail" for line in lines)


def _total(lines: list[ScoreLine]) -> float | None:
    """No score unless every item was assessed: a part score would look like a low one."""
    if any(line.points is None for line in lines):
        return None
    return round(sum(line.points for line in lines), 1)


def _band(score: float | None, auto_failed: list[str], rubric: Rubric) -> str:
    if auto_failed:
        return "fail"
    if score is None:
        return "n_a"
    return "pass" if score >= rubric.pass_quality_score else "fail"


def _compliance_gaps(resolution, obligations, claims, complaint, vulnerability) -> list[str]:
    """Compliance checks with no answer. Any one of these rules out a pass."""
    gaps = [f"{flag} flag" for flag in resolution.unknown_flags]
    judged = {o.obligation_id: o.status for o in obligations or []}
    gaps += [
        o.obligation_id
        for o in resolution.for_mc02
        if judged.get(o.obligation_id, "not_assessed") == "not_assessed"
    ]
    if claims is None:
        gaps.append("AG-01 claims")
    gaps += [f"claim:{c.claim_type}" for c in claims or [] if c.verdict == "not_assessed"]
    if complaint is None:
        gaps.append("MC-03 complaint")
    elif complaint.detected and "not_assessed" in (complaint.logged, complaint.acknowledged):
        gaps.append("SV-04 complaint handling")
    if vulnerability is None or vulnerability.status == "not_assessed":
        gaps.append("AG-02 vulnerability")
    elif vulnerability.status == "vulnerable":
        steps = {s.step_id: s.status for s in vulnerability.steps}
        owed = {o.obligation.split()[0] for o in resolution.for_ag02}  # "TP-2 Check ..."
        gaps += [
            step
            for step in sorted(owed | set(steps))
            if steps.get(step, "not_assessed") == "not_assessed"
        ]
    return gaps
