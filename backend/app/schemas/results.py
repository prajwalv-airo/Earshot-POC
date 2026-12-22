"""Per-interaction results: what each capability returns, and the assessment that holds them.

Phase A (BRD 6.2) produces one InteractionAssessment per interaction. Its findings() flattens it
into Finding rows, the same shape as the expected findings in the mock data, which is what gets
stored, clustered, turned into exceptions and compared with the expected results.

The validators enforce the BRD rules a result must never break, whatever produced it:
  FR-011  a disclosure marked given or partial cites its transcript span
  FR-015  an accurate or inaccurate claim cites the terms version and clause
  BR-005  an unverifiable claim cites no clause
  BR-001  any compliance failure fails the interaction, whatever the quality score
  NFR-011 a routed or failed check is never reported as passed
"""

from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import (
    Capability,
    ClaimVerdict,
    ComplianceResult,
    Evidence,
    HardCheckStatus,
    ObligationStatus,
    QualityBand,
    RetrievalStep,
    Severity,
    Strict,
    TreatmentStatus,
    WindowStatus,
)


class HardCheckResult(Strict):
    """SV-02: one fixed-answer rubric item (HR-01 to HR-05)."""

    check_id: str = Field(pattern=r"^HR-\d{2}$")
    status: HardCheckStatus
    evidence: Evidence | None = None
    reason: str = ""


class ObligationResult(Strict):
    """MC-02: whether one obligation from SV-03's list was given (FR-010 to FR-012)."""

    obligation_id: str = Field(pattern=r"^OB-[A-Z]{3}-\d{2}$")
    status: ObligationStatus
    owed_by: str | None = Field(
        None, pattern=r"^R-\d{2}$", description="BR-017: rep holding the turn"
    )
    missing_elements: list[str] = []
    evidence: Evidence | None = None
    source_ref: str = ""

    @model_validator(mode="after")
    def _span_rules(self):
        if self.status in ("given", "partial") and self.evidence is None:
            raise ValueError(
                f"{self.obligation_id}: {self.status} needs a transcript span (FR-011)"
            )
        if self.status == "partial" and not self.missing_elements:
            raise ValueError(
                f"{self.obligation_id}: partial must name the missing or wrong elements"
            )
        if self.status == "missing" and self.evidence is not None:
            raise ValueError(f"{self.obligation_id}: words never said have no span")
        return self


class ClaimResult(Strict):
    """AG-01: one factual statement the rep made, checked against the terms in force that day."""

    claim_type: str = Field(pattern=r"^[a-z_]+$", description="e.g. early_cancellation_fee")
    evidence: Evidence
    verdict: ClaimVerdict
    product_code: str | None = None
    terms_version: str | None = Field(None, description="e.g. GLD_v3")
    clause: str | None = Field(None, description="e.g. §3.2")
    retrieval: list[RetrievalStep] = []

    @model_validator(mode="after")
    def _citation_rules(self):
        if self.verdict in ("accurate", "inaccurate") and not (self.terms_version and self.clause):
            raise ValueError(
                f"{self.claim_type}: {self.verdict} must cite terms version and clause (FR-015)"
            )
        if self.verdict == "unverifiable" and self.clause:
            raise ValueError(
                f"{self.claim_type}: unverifiable means no clause addresses it (BR-005)"
            )
        return self

    @property
    def source_ref(self) -> str:
        return f"{self.terms_version} {self.clause}" if self.clause else (self.terms_version or "")


class ComplaintResult(Strict):
    """MC-03 detection plus SV-04 handling for one interaction."""

    detected: bool
    confidence: float = Field(ge=0, le=1)
    evidence: Evidence | None = None
    needs_review: bool = Field(False, description="BR-009: below COMPLAINT_CONFIDENCE")
    case_id: str | None = None
    logged: WindowStatus = "not_applicable"
    acknowledged: WindowStatus = "not_applicable"

    @model_validator(mode="after")
    def _detected_rules(self):
        if self.detected and self.evidence is None:
            raise ValueError("a detected complaint cites its transcript span (FR-005)")
        if not self.detected and (
            self.logged != "not_applicable" or self.acknowledged != "not_applicable"
        ):
            raise ValueError("no complaint, so nothing to log or acknowledge")
        return self


class TreatmentStep(Strict):
    """One treatment policy step (TP-1 to TP-4) and the words that show it was met (FR-022)."""

    step_id: str = Field(pattern=r"^TP-\d$")
    status: TreatmentStatus
    evidence: Evidence | None = None

    @model_validator(mode="after")
    def _met_rules(self):
        if self.status == "met" and self.evidence is None:
            raise ValueError(f"{self.step_id}: met cites the words that show it")
        return self


class VulnerabilityResult(Strict):
    """AG-02: vulnerability status and each treatment policy step (FR-019 to FR-023)."""

    status: Literal["vulnerable", "not_vulnerable", "not_assessed"]
    basis: list[Literal["cues", "marker"]] = []
    cue_evidence: list[Evidence] = []
    marker_id: str | None = None
    steps: list[TreatmentStep] = []
    retrieval: list[RetrievalStep] = []

    @model_validator(mode="after")
    def _basis_rules(self):
        if self.status == "vulnerable" and not self.basis:
            raise ValueError("vulnerable needs a basis: cues, an active marker, or both")
        if "cues" in self.basis and not self.cue_evidence:
            raise ValueError("vulnerability by cues cites the turns (FR-019)")
        if self.status == "not_vulnerable" and any(
            s.status != "not_applicable" for s in self.steps
        ):
            raise ValueError("no treatment steps apply to a customer who is not vulnerable")
        return self

    @property
    def treatment_failed(self) -> bool:
        return any(s.status == "not_met" for s in self.steps)


class JudgementScore(Strict):
    """MC-01: one judgement item (JD-01 to JD-04), scored 1-5 with the turn it rests on."""

    item_id: str = Field(pattern=r"^JD-\d{2}$")
    score: int = Field(ge=1, le=5)
    evidence: Evidence


class Finding(Strict):
    """One check result, flat. Same columns as the expected findings in the mock data."""

    interaction_id: str = Field(pattern=r"^I-\d{4}$")
    capability: Capability
    check_id: str
    expected_result: str = Field(
        description="The result, in the same words as the expected results"
    )
    turn: int | None = None
    quote: str = ""
    source_ref: str = ""
    severity: Severity | None = None
    note: str = ""


class InteractionAssessment(Strict):
    """Everything phase A concluded about one interaction."""

    interaction_id: str = Field(pattern=r"^I-\d{4}$")
    status: Literal["scored", "routed", "review", "not_assessed"]
    routed_reason: Literal["low_quality", "no_product_code", "no_obligation_row"] | None = None
    hard_checks: list[HardCheckResult] = []
    obligations: list[ObligationResult] = []
    claims: list[ClaimResult] = []
    complaint: ComplaintResult | None = None
    vulnerability: VulnerabilityResult | None = None
    judgement: list[JudgementScore] = []
    quality_score: float | None = Field(None, ge=0, le=100)
    quality_band: QualityBand = "n_a"
    compliance: ComplianceResult = "not_assessed"

    def compliance_failures(self) -> list[str]:
        """Every reason this interaction fails compliance, in the BRD's terms."""
        out = [
            f"{o.obligation_id} {o.status}"
            for o in self.obligations
            if o.status in ("partial", "missing")
        ]
        out += [
            f"claim:{c.claim_type} inaccurate" for c in self.claims if c.verdict == "inaccurate"
        ]
        if self.complaint:
            out += ["complaint not logged"] if self.complaint.logged == "breach" else []
            out += ["complaint not acknowledged"] if self.complaint.acknowledged == "breach" else []
        if self.vulnerability and self.vulnerability.treatment_failed:
            out.append("vulnerability treatment failure")
        return out

    @model_validator(mode="after")
    def _outcome_rules(self):
        if self.status == "routed":
            if not self.routed_reason:
                raise ValueError("a routed interaction says why")
            if (
                self.quality_score is not None
                or self.compliance != "n_a"
                or self.quality_band != "n_a"
            ):
                raise ValueError("a routed interaction is not scored (FR-003, FR-004)")
            return self
        failures = self.compliance_failures()
        if failures and self.compliance != "fail":
            raise ValueError(f"compliance must be fail: {failures} (BR-001)")
        if (
            self.compliance == "pass"
            and any(c.verdict == "not_assessed" for c in self.claims)
            or self.compliance == "pass"
            and any(o.status == "not_assessed" for o in self.obligations)
        ):
            raise ValueError("a check that did not run is never a pass (NFR-011)")
        return self

    def findings(self) -> list[Finding]:
        """Flatten into the answer-key row shape, in a stable order."""
        iid, rows = self.interaction_id, []

        def add(cap, check, result, ev=None, source="", severity=None):
            rows.append(
                Finding(
                    interaction_id=iid,
                    capability=cap,
                    check_id=check,
                    expected_result=str(result),
                    turn=ev.turn if ev else None,
                    quote=ev.quote if ev else "",
                    source_ref=source,
                    severity=severity,
                )
            )

        if self.status == "routed":
            add("SV-01", "routing", self.routed_reason)
            return rows
        for h in self.hard_checks:
            add("SV-02", h.check_id, h.status, h.evidence, f"rubric {h.check_id}")
        if self.complaint and self.complaint.detected:
            add("MC-03", "complaint", "detected", self.complaint.evidence)
        for o in self.obligations:
            sev = {"partial": "low", "missing": "medium"}.get(o.status)
            add("MC-02", o.obligation_id, o.status, o.evidence, o.source_ref, sev)
        for c in self.claims:
            add(
                "AG-01",
                f"claim:{c.claim_type}",
                c.verdict,
                c.evidence,
                c.source_ref,
                "high" if c.verdict == "inaccurate" else None,
            )
        if self.complaint and self.complaint.detected:
            add(
                "SV-04",
                "complaint_logged",
                self.complaint.logged,
                severity="medium" if self.complaint.logged == "breach" else None,
            )
            add(
                "SV-04",
                "complaint_acknowledged",
                self.complaint.acknowledged,
                severity="medium" if self.complaint.acknowledged == "breach" else None,
            )
        if self.vulnerability:
            v = self.vulnerability
            add("AG-02", "vulnerability", v.status, v.cue_evidence[0] if v.cue_evidence else None)
            # BR-014: a treatment failure is one high exception, carried by the first step not met
            first_miss = next((t.step_id for t in v.steps if t.status == "not_met"), None)
            for t in sorted(v.steps, key=lambda t: t.step_id):
                add(
                    "AG-02",
                    t.step_id,
                    t.status,
                    t.evidence,
                    severity="high" if t.step_id == first_miss else None,
                )
        for j in self.judgement:
            add("MC-01", j.item_id, j.score, j.evidence, f"rubric {j.item_id}")
        return rows
