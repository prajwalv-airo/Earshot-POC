"""The answer key for a mock data pack.

Only the checker, the counts and the later accuracy tests may import this module. The
services, model calls and agents must not, or they would be marking their own homework.
tests/test_no_answer_key_leak.py enforces that.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, model_validator

from earshot.inputs import InteractionType, Model
from earshot.pack import Problem, read_yaml, validate
from earshot.results import (
    ClaimResult,
    ComplaintHandling,
    ComplaintResult,
    FailureType,
    ObligationOutcome,
    ObligationResult,
    RouteReason,
    RuleOutcome,
    StepOutcome,
    Verdict,
    VulnerabilityResult,
)


class InteractionTruth(Model):
    interaction_id: str
    scenario: str  # 'main', or the BRD 13.2 variant such as 'VS-01'
    note: str | None = None
    routed: RouteReason | None = None
    interaction_type: InteractionType | None = None
    complaint: ComplaintResult | None = None
    vulnerability: VulnerabilityResult | None = None
    obligations: list[ObligationResult] = []
    claims: list[ClaimResult] = []
    hard_rules: dict[str, RuleOutcome] = {}
    rubric: dict[str, int] = {}  # item id to a score from 1 to 5

    @model_validator(mode="after")
    def _routed_or_labelled(self) -> InteractionTruth:
        labels = (
            self.interaction_type,
            self.complaint,
            self.vulnerability,
            self.obligations,
            self.claims,
            self.hard_rules,
            self.rubric,
        )
        if self.routed and any(labels):
            raise ValueError("a routed interaction is not scored, so it takes no other labels")
        if not self.routed and not (self.interaction_type and self.hard_rules and self.rubric):
            raise ValueError("needs interaction_type, hard_rules and rubric unless it is routed")
        return self


class ClusterTruth(Model):
    cluster_id: str
    failure_type: FailureType
    members: list[str] = Field(min_length=1)
    attributable: bool
    cause_refs: list[str] = []  # change, article or course ids
    note: str | None = None

    @model_validator(mode="after")
    def _cause_fits_status(self) -> ClusterTruth:
        if self.attributable != bool(self.cause_refs):
            raise ValueError("give cause_refs when attributable is true, and only then")
        return self


def expected_exceptions(truth: InteractionTruth) -> list[FailureType]:
    """The exceptions SV-07 should draft (FR-039). Hard rule failures are not counted yet:
    the BRD gives them no severity. See docs/open-questions.md, question 6."""
    found: list[FailureType] = []
    for result in truth.obligations:
        if result.outcome is ObligationOutcome.MISSING:
            found.append(FailureType.DISCLOSURE_MISSING)
        elif result.outcome is ObligationOutcome.PARTIAL:
            found.append(FailureType.DISCLOSURE_PARTIAL)
    found += [FailureType.CLAIM_INACCURATE for c in truth.claims if c.verdict is Verdict.INACCURATE]
    if truth.complaint:
        if truth.complaint.handling is ComplaintHandling.NOT_LOGGED:
            found.append(FailureType.COMPLAINT_NOT_LOGGED)
        elif truth.complaint.handling is ComplaintHandling.NOT_ACKNOWLEDGED:
            found.append(FailureType.COMPLAINT_NOT_ACKNOWLEDGED)
    # One exception per interaction, however many steps were missed (BRD 13.1 counts it so).
    if truth.vulnerability and any(
        s.outcome is StepOutcome.NOT_MET for s in truth.vulnerability.steps
    ):
        found.append(FailureType.TREATMENT_MISSED)
    return found


def load_truth(
    pack_dir: Path, problems: list[Problem]
) -> tuple[dict[str, InteractionTruth], list[ClusterTruth]]:
    folder = pack_dir / "truth"
    truths: dict[str, InteractionTruth] = {}
    paths = sorted((folder / "interactions").glob("*.yaml"))
    if not paths:
        problems.append(Problem("truth/interactions", "no label files found"))
    for path in paths:
        where = f"truth/interactions/{path.name}"
        item = validate(InteractionTruth, read_yaml(path, where, problems), where, problems)
        if item is None:
            continue
        if item.interaction_id != path.stem:
            problems.append(Problem(where, f"file name does not match {item.interaction_id}"))
        truths[item.interaction_id] = item

    where = "truth/clusters.yaml"
    raw = read_yaml(folder / "clusters.yaml", where, problems)
    clusters = [
        cluster
        for n, row in enumerate(raw or [], 1)
        if (cluster := validate(ClusterTruth, row, f"{where} item {n}", problems))
    ]
    return truths, clusters
