"""What the services pass between each other: the normalised interaction, the obligations it
owes, complaint timings, the score breakdown and cluster figures (WBS 07.2 to 07.15).

The results themselves (HardCheckResult, InteractionAssessment, Cluster, DraftException) are in
results.py and batch.py. These models hold the working detail the screens and the audit trail
need: deadlines, points per item, counts per day.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.batch import Cluster, Decision
from app.schemas.common import (
    Channel,
    ComplianceResult,
    FailureType,
    InteractionType,
    QualityBand,
    Strict,
    WindowStatus,
)
from app.schemas.results import ComplaintResult, InteractionAssessment

RoutedReason = Literal["low_quality", "no_product_code", "no_obligation_row"]


# ---------------------------------------------------------------- SV-01


class Turn(Strict):
    """One transcript line. Times are seconds from the transcript's own clock (calls start at
    zero, chats use time of day)."""

    turn: int = Field(ge=1)
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    speaker: str = Field(pattern=r"^(R-\d{2}|CUSTOMER|HOLD|SYSTEM)$")
    text: str = ""

    @property
    def is_rep(self) -> bool:
        return self.speaker.startswith("R-")


class NormalisedInteraction(Strict):
    """SV-01's output: metadata and transcript joined and checked."""

    interaction_id: str = Field(pattern=r"^I-\d{4}$")
    channel: Channel
    rep_id: str = Field(pattern=r"^R-\d{2}$")
    queue: str
    shift: str
    interaction_type: InteractionType
    product_code: str | None = None
    customer_id: str = Field(pattern=r"^C-\d{4}$")
    disposition: str
    started_at: datetime
    ended_at: datetime
    transcript_quality: float | None = Field(None, ge=0, le=1)
    transfer_rep_ids: list[str] = []
    transcript_ref: str
    turns: list[Turn] = Field(min_length=1)
    routed_reason: RoutedReason | None = None

    def text(self, turn: int) -> str:
        """The words of one turn, or '' when there is no such turn."""
        return next((t.text for t in self.turns if t.turn == turn), "")

    def has_quote(self, turn: int, quote: str) -> bool:
        """True when `quote` appears word for word in that turn (NFR-003, FR-011)."""
        return bool(quote) and quote in self.text(turn)

    def rep_holding(self, turn: int) -> str:
        """The rep who held the contact at that turn. After a transfer, what was owed before it
        still belongs to the earlier rep (BR-017)."""
        holder = self.rep_id
        for t in self.turns:
            if t.turn > turn:
                break
            if t.speaker == "SYSTEM" and t.text.startswith("transfer to "):
                holder = t.text.removeprefix("transfer to ").strip()
        return holder


class IngestIssue(Strict):
    """A row SV-01 could not turn into an interaction. Shown as not assessed, never dropped."""

    interaction_id: str
    code: Literal[
        "duplicate_id",
        "missing_field",
        "invalid_field",
        "bad_timestamp",
        "missing_transcript",
        "malformed_transcript",
    ]
    detail: str


class IngestResult(Strict):
    """Every row of the batch lands in exactly one of the two lists."""

    interactions: list[NormalisedInteraction] = []
    issues: list[IngestIssue] = []

    @property
    def ready(self) -> list[NormalisedInteraction]:
        return [i for i in self.interactions if i.routed_reason is None]

    @property
    def routed(self) -> list[NormalisedInteraction]:
        return [i for i in self.interactions if i.routed_reason is not None]


# ---------------------------------------------------------------- SV-03


class ResolvedObligation(Strict):
    """One matrix row that bears on this interaction."""

    obligation_id: str = Field(pattern=r"^OB-[A-Z]{3}-\d{2}$")
    obligation: str
    key_elements: list[str] = Field(min_length=1)
    trigger: Literal["none", "complaint", "vulnerable"]
    stage: str
    owed: bool
    reason: str = Field(min_length=1, description="Why it is owed, or why it does not apply")
    condition: str | None = Field(
        None, description="A condition in the conversation that MC-02 must see before judging"
    )
    judged_by: Literal["MC-02", "AG-02"]
    source_ref: str
    version: str


class ObligationResolution(Strict):
    """SV-03's answer. `no_row` is routed, never passed (BR-003). `nothing_owed` is different:
    the matrix covers this product but asks nothing of this kind of contact."""

    interaction_id: str
    outcome: Literal["resolved", "nothing_owed", "no_row"]
    obligations: list[ResolvedObligation] = []
    unknown_flags: list[Literal["complaint", "vulnerable"]] = Field(
        [], description="Flags not established yet, so their rows may still be missing"
    )

    @property
    def for_mc02(self) -> list[ResolvedObligation]:
        return [o for o in self.obligations if o.owed and o.judged_by == "MC-02"]

    @property
    def for_ag02(self) -> list[ResolvedObligation]:
        return [o for o in self.obligations if o.owed and o.judged_by == "AG-02"]


# ---------------------------------------------------------------- SV-04


class ComplaintHandling(Strict):
    """SV-04's working: which case matched, and both deadlines."""

    interaction_id: str
    logged: WindowStatus
    acknowledged: WindowStatus
    case_id: str | None = None
    logged_at: datetime | None = None
    log_due: date | None = None
    acknowledged_at: datetime | None = None
    ack_due: date | None = None
    needs_review: bool = False
    reason: str
    as_of: date

    def merge(self, detection: ComplaintResult) -> ComplaintResult:
        """MC-03's detection with this handling filled in, re-validated."""
        return ComplaintResult(
            **detection.model_dump(
                exclude={"case_id", "logged", "acknowledged", "needs_review"},
            ),
            case_id=self.case_id,
            logged=self.logged,
            acknowledged=self.acknowledged,
            needs_review=self.needs_review,
        )


# ---------------------------------------------------------------- SV-05


class ScoreOverride(Strict):
    """C3: a QA analyst's new score for one judgement item, always with a reason (OQ-22)."""

    item_id: str = Field(pattern=r"^JD-\d{2}$")
    new_score: int = Field(ge=1, le=5)
    decision: Decision

    @model_validator(mode="after")
    def _who_and_why(self):
        if self.decision.role != "qa_analyst":
            raise ValueError("only a QA analyst overrides a score (FR-031)")
        if not self.decision.reason.strip():
            raise ValueError("an override needs a reason (FR-032)")
        return self


class ScoreLine(Strict):
    """Points for one rubric item, so a reviewer can add the score up by hand."""

    item_id: str
    name: str
    result: str = Field(description="pass, fail, not_applicable, not_assessed, or 1 to 5")
    weight: float
    points: float | None = Field(description="None when the item was not assessed")
    override: ScoreOverride | None = None


class ScoreBreakdown(Strict):
    """SV-05: quality and compliance side by side, never merged (BR-001)."""

    interaction_id: str
    rubric_version: str
    lines: list[ScoreLine]
    quality_score: float | None = Field(ge=0, le=100)
    quality_band: QualityBand
    original_quality_score: float | None = Field(ge=0, le=100, description="Before any override")
    auto_failed: list[str] = Field([], description="Hard items that fail the interaction")
    compliance: ComplianceResult
    compliance_failures: list[str] = []
    not_assessed: list[str] = Field([], description="Checks that did not run (NFR-011)")
    review_reasons: list[str] = Field([], description="Why a QA analyst should look")


class ScoreResult(Strict):
    assessment: InteractionAssessment
    breakdown: ScoreBreakdown


# ---------------------------------------------------------------- SV-06


class ClusterReport(Strict):
    """A cluster with the figures behind it: size, spread, trend and the rule that formed it."""

    cluster: Cluster
    finding_count: int = Field(ge=1)
    group_size: int = Field(ge=1, description="Assessed interactions sharing the group value")
    by_day: dict[date, int]
    by_rep: dict[str, int]
    by_queue: dict[str, int]
    by_product: dict[str, int]
    window_start: date
    window_end: date
    threshold: int


# ---------------------------------------------------------------- shared by SV-06 and SV-07


class Failure(Strict):
    """One failed check, ready to cluster (SV-06) or to become an exception (SV-07)."""

    interaction_id: str
    failure_type: FailureType
    check_id: str
    rep_id: str
    turn: int | None = None
    quote: str = ""
    source_ref: str = ""
