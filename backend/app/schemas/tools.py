"""Typed results of the agent tools (WBS 07.16 to 07.19).

Every result carries a RetrievalStep (NFR-005). Not found is a result with a `status` and a
`reason`, never an exception and never an empty success. The tool returns `step=1`; the agent
loop renumbers it with `model_copy(update={"step": n})`.
"""

from datetime import date
from typing import Literal

from pydantic import Field

from app.schemas.common import RetrievalStep, Strict

ToolStatus = Literal["found", "not_found"]
# Terms add a third state: a version was in force but no clause addresses the claim words.
TermsStatus = Literal["found", "no_version", "no_clause"]
ChangeType = Literal["script", "article", "terms", "training"]
CueType = Literal["health", "life_event", "low_resilience", "low_capability"]


class Clause(Strict):
    id: str = Field(description="e.g. 'GLD_v3 §3.2', 'TP-2'")
    text: str


class DatedTermsResult(Strict):
    status: TermsStatus
    reason: str | None = None
    product_code: str
    on: date
    version: str | None = None
    effective_from: date | None = None
    effective_to: date | None = Field(default=None, description="None means open-ended")
    clauses: list[Clause] = []
    source_path: str | None = None
    retrieval: RetrievalStep


class Account(Strict):
    customer_id: str
    product_code: str | None = Field(description="None for a prospect")
    cover_start_date: date | None
    terms_version_at_start: str | None
    policy_status: str


class Marker(Strict):
    marker_id: str
    marker_type: str
    set_on: date
    expires_on: date
    status: Literal["active", "expired"]


class Contact(Strict):
    contact_id: str
    contact_at: str
    channel: str
    reason: str
    summary: str


class CustomerContextResult(Strict):
    status: ToolStatus
    reason: str | None = None
    customer_id: str
    on: date
    lookback_days: int
    account: Account | None = None
    markers: list[Marker] = []
    contacts: list[Contact] = []
    source_paths: list[str] = []
    retrieval: RetrievalStep


class PolicyResult(Strict):
    status: ToolStatus
    reason: str | None = None
    policy_id: str
    cue_types: list[CueType] = []
    items: list[Clause] = []
    source_path: str | None = None
    retrieval: RetrievalStep


class Change(Strict):
    type: ChangeType
    id: str = Field(description="script id, article id, product code or training module id")
    version: str | None
    date: date
    summary: str
    ref: str = Field(description="The log row or document it came from, e.g. 'SC-03', 'KA-212 v4'")


class ChangeHistoryResult(Strict):
    status: ToolStatus
    reason: str | None = None
    start: date
    end: date
    changes: list[Change] = []
    retrieval: RetrievalStep
