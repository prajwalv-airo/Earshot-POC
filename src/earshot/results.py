"""The answers Earshot gives about an interaction.

The mock data labels and the capabilities both use these models, so measuring accuracy
later is a straight comparison of like with like.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field, model_validator

from earshot.inputs import Model


class Quote(Model):
    """An evidence span: a turn number and the exact words found in that turn."""

    turn: int
    text: str = Field(min_length=1)


class RouteReason(StrEnum):
    LOW_QUALITY = "low_quality"
    NO_PRODUCT_CODE = "no_product_code"
    NO_MATRIX_ROW = "no_matrix_row"


class FailureType(StrEnum):
    DISCLOSURE_MISSING = "disclosure_missing"
    DISCLOSURE_PARTIAL = "disclosure_partial"
    CLAIM_INACCURATE = "claim_inaccurate"
    COMPLAINT_NOT_LOGGED = "complaint_not_logged"
    COMPLAINT_NOT_ACKNOWLEDGED = "complaint_not_acknowledged"
    TREATMENT_MISSED = "treatment_missed"
    HARD_RULE_FAILED = "hard_rule_failed"
    LOW_RUBRIC_SCORE = "low_rubric_score"  # can form a cluster, never an exception


class ObligationOutcome(StrEnum):
    GIVEN = "given"
    PARTIAL = "partial"
    MISSING = "missing"


class ObligationResult(Model):
    obligation_id: str
    outcome: ObligationOutcome
    quote: Quote | None = None
    missing_elements: list[str] = []
    rep_id: str | None = None  # who owed it; needed when there is no quote (BR-017)

    @model_validator(mode="after")
    def _evidence_fits_outcome(self) -> ObligationResult:
        if self.outcome is ObligationOutcome.MISSING:
            if self.quote:
                raise ValueError("a missing disclosure cannot have a quote")
            if not self.rep_id:
                raise ValueError("a missing disclosure needs the rep_id who owed it")
        elif not self.quote:
            raise ValueError(f"a {self.outcome} disclosure needs a quote")
        if (self.outcome is ObligationOutcome.PARTIAL) != bool(self.missing_elements):
            raise ValueError("list missing_elements for a partial disclosure, and only then")
        return self


class Verdict(StrEnum):
    ACCURATE = "accurate"
    INACCURATE = "inaccurate"
    UNVERIFIABLE = "unverifiable"


class ClaimResult(Model):
    quote: Quote
    verdict: Verdict
    product_code: str
    terms_version: str | None = None
    clause_id: str | None = None

    @model_validator(mode="after")
    def _clause_fits_verdict(self) -> ClaimResult:
        cited = self.terms_version is not None and self.clause_id is not None
        if self.verdict is Verdict.UNVERIFIABLE:
            if self.clause_id is not None:
                raise ValueError("an unverifiable claim has no clause to cite")
        elif not cited:
            raise ValueError(f"an {self.verdict} claim needs terms_version and clause_id")
        return self


class ComplaintHandling(StrEnum):
    COMPLIANT = "compliant"
    NOT_LOGGED = "not_logged"
    NOT_ACKNOWLEDGED = "not_acknowledged"
    NOT_YET_DUE = "not_yet_due"
    NOT_ASSESSED = "not_assessed"


class ComplaintResult(Model):
    quote: Quote
    handling: ComplaintHandling


class VulnerabilityBasis(StrEnum):
    CUE = "cue"
    MARKER = "marker"
    BOTH = "both"


class StepOutcome(StrEnum):
    MET = "met"
    NOT_MET = "not_met"
    NOT_APPLICABLE = "not_applicable"


class StepResult(Model):
    step_id: str
    outcome: StepOutcome


class VulnerabilityResult(Model):
    basis: VulnerabilityBasis
    cues: list[Quote] = []
    steps: list[StepResult] = Field(min_length=1)

    @model_validator(mode="after")
    def _cues_fit_basis(self) -> VulnerabilityResult:
        if (self.basis is VulnerabilityBasis.MARKER) == bool(self.cues):
            raise ValueError("give cues for basis 'cue' or 'both', and none for 'marker'")
        return self


class RuleOutcome(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"
