"""Typed results for every capability, gate and screen (WBS 05.7).

common   shared vocabulary (statuses, severities, evidence, retrieval steps)
results  per-interaction results and the InteractionAssessment that holds them
batch    clusters, draft exceptions, coaching packets and human decisions
"""

from app.schemas.batch import (
    Attribution,
    Cluster,
    CoachingPacket,
    Decision,
    DraftException,
    EvidenceItem,
)
from app.schemas.common import Evidence, RetrievalStep
from app.schemas.results import (
    ClaimResult,
    ComplaintResult,
    Finding,
    HardCheckResult,
    InteractionAssessment,
    JudgementScore,
    ObligationResult,
    TreatmentStep,
    VulnerabilityResult,
)

__all__ = [
    "Attribution",
    "ClaimResult",
    "Cluster",
    "CoachingPacket",
    "ComplaintResult",
    "Decision",
    "DraftException",
    "Evidence",
    "EvidenceItem",
    "Finding",
    "HardCheckResult",
    "InteractionAssessment",
    "JudgementScore",
    "ObligationResult",
    "RetrievalStep",
    "TreatmentStep",
    "VulnerabilityResult",
]
