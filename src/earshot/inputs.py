"""What a mock data pack contains: one model per CSV row, document or config file.

Unknown fields are rejected, so a misspelt column name is reported instead of ignored.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


def _split(value: object) -> object:
    """CSV cells hold lists as 'PREM;ADDON'. A blank cell is an empty list."""
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.split(";") if part.strip()]
    return value


CsvList = Annotated[list[str], BeforeValidator(_split)]


class Channel(StrEnum):
    CALL = "call"
    CHAT = "chat"


class InteractionType(StrEnum):
    SALE = "sale"
    SERVICING = "servicing"


class Disposition(StrEnum):
    """Placeholder list. The BRD names only 'sale' and 'no sale'."""

    SALE = "sale"
    NO_SALE = "no_sale"
    SERVICED = "serviced"


class Shift(StrEnum):
    DAY = "day"
    EVENING = "evening"


# ---------------------------------------------------------------- CSV rows


class Interaction(Model):
    interaction_id: str = Field(pattern=r"^INT-\d{4}$")
    channel: Channel
    queue: str
    rep_id: str  # the first rep; after a transfer, the turns show who spoke
    product_code: str | None = None  # blank on purpose for some rows (FR-004)
    customer_id: str
    disposition: Disposition
    started_at: datetime
    ended_at: datetime

    @model_validator(mode="after")
    def _ends_after_start(self) -> Interaction:
        if self.ended_at <= self.started_at:
            raise ValueError("ended_at must be later than started_at")
        return self


class Rep(Model):
    rep_id: str = Field(pattern=r"^REP-\d{3}$")
    name: str
    team_id: str
    team_leader: str
    queue: str
    shift: Shift


class Customer(Model):
    customer_id: str
    name: str
    account_opened_on: date
    account_status: str
    products: CsvList
    vulnerability_marker: str | None = None
    marker_set_on: date | None = None
    marker_expires_on: date | None = None  # the last day the marker applies

    @model_validator(mode="after")
    def _marker_is_dated(self) -> Customer:
        if self.vulnerability_marker and self.marker_set_on is None:
            raise ValueError("a vulnerability marker needs marker_set_on")
        return self

    def marker_active(self, on: date) -> bool:
        """BR-010: an expired marker does not apply."""
        if not self.vulnerability_marker or self.marker_set_on is None:
            return False
        if on < self.marker_set_on:
            return False
        return self.marker_expires_on is None or on <= self.marker_expires_on


class PriorContact(Model):
    contact_id: str
    customer_id: str
    contacted_on: date
    channel: Channel
    summary: str


class Case(Model):
    case_id: str
    customer_id: str | None = None  # blank only to test the BRD 13.3 exception
    logged_on: date
    acknowledged_on: date | None = None
    status: str
    summary: str


class ScriptChange(Model):
    change_id: str
    script_id: str
    queues: CsvList
    changed_on: date
    summary: str
    text_removed: str | None = None
    text_added: str | None = None


class TermsChange(Model):
    change_id: str
    product_code: str
    from_version: str | None = None
    to_version: str
    effective_from: date
    summary: str


class Training(Model):
    rep_id: str
    course_id: str
    course_name: str
    completed_on: date


# ---------------------------------------------------------------- documents


class Turn(Model):
    number: int
    start: int  # seconds from the start of the interaction
    end: int
    speaker: str = Field(pattern=r"^(REP-\d{3}|CUSTOMER|HOLD|SYSTEM)$")
    text: str

    @property
    def is_rep(self) -> bool:
        return self.speaker.startswith("REP-")


class Transcript(Model):
    interaction_id: str
    quality: float | None = Field(default=None, ge=0, le=1)  # calls only
    turns: list[Turn]


class Section(Model):
    """A '## ID Title' block in a terms or policy document."""

    section_id: str
    title: str
    text: str


class TermsVersion(Model):
    product_code: str
    version: str
    effective_from: date
    # Leave out effective_to and the version runs until the next one starts.
    # Set it only to leave a deliberate gap with no terms in force.
    effective_to: date | None = None
    clauses: list[Section]


class ArticleVersion(Model):
    article_id: str
    version: str
    published_on: date
    title: str
    product_codes: list[str]
    body: str


# ---------------------------------------------------------------- config


class Parameters(BaseModel):
    """BRD section 10 parameters, under their BRD names, plus five it does not define."""

    model_config = ConfigDict(extra="forbid", frozen=True, alias_generator=str.upper)

    min_transcript_quality: float
    complaint_confidence: float
    log_window: int
    ack_window: int
    first_contact_exempt: bool
    history_window: int
    cluster_min: int
    cluster_window: int
    coach_min: int
    # Not in the BRD. See docs/open-questions.md.
    batch_start: date
    batch_end: date
    evaluation_date: date
    holidays: list[date]
    low_item_score: int


class RuleKind(StrEnum):
    PHRASE = "phrase"
    MAX_HOLD = "max_hold"
    MAX_SILENCE = "max_silence"


class HardRule(Model):
    rule_id: str
    name: str
    kind: RuleKind
    channels: list[Channel]
    weight: int
    any_of_phrases: list[str] = []
    max_seconds: int | None = None


class JudgementItem(Model):
    item_id: str
    name: str
    weight: int
    guidance: str


class Rubric(Model):
    hard_rules: list[HardRule]
    judgement_items: list[JudgementItem]

    @model_validator(mode="after")
    def _weights_total_100(self) -> Rubric:
        total = sum(r.weight for r in self.hard_rules) + sum(i.weight for i in self.judgement_items)
        if total != 100:
            raise ValueError(f"weights must add up to 100, not {total}")
        return self


class KeyElement(Model):
    element_id: str
    description: str


class Obligation(Model):
    """One matrix row. A condition left out matches anything."""

    obligation_id: str
    name: str
    products: list[str] | None = None
    channels: list[Channel] | None = None
    interaction_types: list[InteractionType] | None = None
    needs_complaint: bool = False
    needs_vulnerable: bool = False
    needs_completed_sale: bool = False  # e.g. the cooling-off statement (VS-06)
    key_elements: list[KeyElement] = Field(min_length=1)
