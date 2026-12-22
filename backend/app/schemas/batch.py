"""Batch results (phase B) and human decisions (phase C).

  Cluster         SV-06 groups findings; AG-03 gives a cause or says it can't (FR-033 to 038)
  DraftException  SV-07 compiles one per compliance failure; the compliance officer
                  decides (FR-039 to 043)
  CoachingPacket  MC-04 drafts from locked findings; the team leader edits and approves
                  (FR-044 to 048)

Confirmed exceptions and approved packets are frozen (BR-016): every model here is immutable,
and a re-run creates a new draft rather than changing a decided one.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import ComplianceFailure, FailureType, RetrievalStep, Severity, Strict


class EvidenceItem(Strict):
    """Something AG-03 examined: a script, article, terms or training change (FR-038)."""

    ref: str = Field(description="e.g. 'script_change_log SC-03' or 'KA-212 v4'")
    dated: date
    accepted: bool
    reason: str = Field(min_length=1, description="Why it explains the cluster, or why it does not")


class Attribution(Strict):
    """AG-03's answer for one cluster. Not attributable is a valid answer (P3)."""

    status: Literal["attributed", "not_attributable", "not_assessed"]
    cause_ref: str | None = None
    cause_dated: date | None = None
    examined: list[EvidenceItem] = []
    retrieval: list[RetrievalStep] = []

    @model_validator(mode="after")
    def _cause_rules(self):
        if self.status == "attributed" and not (self.cause_ref and self.cause_dated):
            raise ValueError("an attributed cause names the change and its date")
        if self.status == "not_attributable" and self.cause_ref:
            raise ValueError("not attributable has no cause")
        if self.status != "not_assessed" and not self.examined:
            raise ValueError("list every evidence item examined, rejected ones included (FR-038)")
        return self


class Cluster(Strict):
    """SV-06: findings of one failure type sharing a rep, queue, product, script or shift."""

    cluster_id: str
    failure_type: FailureType
    grouped_by: Literal["rep", "queue", "product", "script", "shift"]
    group_value: str
    member_interaction_ids: list[str] = Field(min_length=1)
    first_occurrence: date
    last_occurrence: date
    attribution: Attribution = Attribution(status="not_assessed")

    @model_validator(mode="after")
    def _chronology(self):
        if self.last_occurrence < self.first_occurrence:
            raise ValueError("last occurrence before first")
        a = self.attribution
        if a.status == "attributed" and a.cause_dated and a.cause_dated > self.first_occurrence:
            raise ValueError("a cause must be dated on or before the first finding (BR-013)")
        return self


class Decision(Strict):
    """A named human's decision at a gate (NFR-007): who, when, what, why."""

    by: str = Field(min_length=1)
    role: Literal["qa_analyst", "compliance_officer", "team_leader"]
    at: datetime
    action: str
    reason: str = ""


class DraftException(Strict):
    """SV-07: one compliance failure, waiting for the compliance officer (C1)."""

    exception_id: str
    interaction_id: str = Field(pattern=r"^I-\d{4}$")
    rep_id: str = Field(pattern=r"^R-\d{2}$")
    queue: str
    product_code: str
    failure_type: ComplianceFailure
    severity: Severity
    check_id: str = Field(description="The obligation or claim concerned, e.g. OB-GLD-02")
    finding_turn: int | None = None
    quote: str = ""
    source_ref: str = ""
    status: Literal["draft", "confirmed", "dismissed", "escalated"] = "draft"
    severity_override: Severity | None = None
    decision: Decision | None = None

    @model_validator(mode="after")
    def _decision_rules(self):
        if self.status == "draft" and self.decision is not None:
            raise ValueError("a draft has no decision yet")
        if self.status != "draft":
            if self.decision is None or self.decision.role != "compliance_officer":
                raise ValueError("only the compliance officer decides an exception (FR-041)")
            if self.status == "dismissed" and not self.decision.reason:
                raise ValueError("a dismissal needs a reason (FR-042)")
            if self.severity_override and not self.decision.reason:
                raise ValueError("a severity override needs a reason")
        return self


class CoachingPacket(Strict):
    """MC-04 draft for one rep; findings are locked, only the prose is editable (FR-045, FR-047)."""

    packet_id: str
    rep_id: str = Field(pattern=r"^R-\d{2}$")
    period_start: date
    period_end: date
    finding_ids: list[str] = Field(min_length=1)
    organisational_cause_notes: list[str] = Field(
        [], description="FR-046: findings that belong to a cluster with an attributed cause"
    )
    draft_text: str
    practice_points: list[str] = Field([], max_length=3)
    status: Literal["draft", "approved"] = "draft"
    approval: Decision | None = None

    @model_validator(mode="after")
    def _approval_rules(self):
        if self.status == "approved" and (
            self.approval is None or self.approval.role != "team_leader"
        ):
            raise ValueError("only the rep's team leader releases a packet (FR-048)")
        return self
