"""Shared vocabulary for every result Earshot produces (WBS 05.7).

The values match the expected results in the mock data, so a result and its expected answer
can be compared without translation. Change a value here only together with the mock data and
its validator.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Channel = Literal["call", "chat"]
InteractionType = Literal["sale", "servicing", "retention"]
Severity = Literal["high", "medium", "low"]

# 04_config/severity_table.csv. low_ownership is a quality finding: it clusters (P3) but never
# becomes a compliance exception, so it has no severity.
ComplianceFailure = Literal[
    "inaccurate_claim",
    "vulnerability_treatment_failure",
    "missing_disclosure",
    "complaint_not_logged",
    "complaint_not_acknowledged",
    "partial_disclosure",
]
FailureType = ComplianceFailure | Literal["low_ownership"]

Capability = Literal[
    "SV-01",
    "SV-02",
    "SV-03",
    "SV-04",
    "SV-05",
    "SV-06",
    "SV-07",
    "MC-01",
    "MC-02",
    "MC-03",
    "MC-04",
    "AG-01",
    "AG-02",
    "AG-03",
]

# "not_assessed" everywhere means the check did not run. It is never a pass (NFR-011).
HardCheckStatus = Literal["pass", "fail", "not_applicable", "not_assessed"]
ObligationStatus = Literal["given", "partial", "missing", "not_applicable", "not_assessed"]
ClaimVerdict = Literal["accurate", "inaccurate", "unverifiable", "not_assessed"]
WindowStatus = Literal["pass", "breach", "not_yet_due", "not_applicable", "not_assessed"]
TreatmentStatus = Literal["met", "not_met", "not_applicable", "not_assessed"]
ComplianceResult = Literal["pass", "fail", "n_a", "not_assessed"]
QualityBand = Literal["pass", "fail", "n_a"]


class Strict(BaseModel):
    """Base for every result: unknown fields are an error, results never change after creation."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Evidence(Strict):
    """The transcript turn a finding rests on, and the exact words. Code checks the quote appears
    in that turn before any model output is accepted (NFR-003, FR-011)."""

    turn: int = Field(ge=1)
    quote: str = Field(min_length=1)


class RetrievalStep(Strict):
    """One thing an agent fetched, in order, so its answer can be reconstructed (NFR-005)."""

    step: int = Field(ge=1)
    tool: str
    arguments: dict[str, str]
    result_ref: str = Field(
        description="What came back, e.g. 'PLT_v2 §4.2' or 'no version in force'"
    )
