"""API for the five screens (BRD 7.1). Contracts go in contracts/ once agreed."""

from fastapi import APIRouter, HTTPException

router = APIRouter()


def _todo(what: str):
    raise HTTPException(status_code=501, detail=f"{what} is not built yet")


@router.get("/coverage")
def coverage():
    """Screen 1: every interaction in the batch with its status (FR-049)."""
    _todo("Coverage")


@router.get("/interactions/{interaction_id}")
def interaction_review(interaction_id: str):
    """Screen 2: transcript, findings linked to turns, agent retrieval trails (FR-050, FR-051)."""
    _todo("Interaction review")


@router.get("/exceptions")
def exception_log():
    """Screen 3: draft and confirmed exceptions; confirm, dismiss, escalate (FR-039 to FR-043)."""
    _todo("Exception log")


@router.get("/clusters")
def clusters():
    """Screen 4: clusters with cause or not attributable, evidence examined (FR-052)."""
    _todo("Clusters")


@router.get("/coaching-packets")
def coaching_packets():
    """Screen 5: draft packets; team leader edits and approves (FR-044 to FR-048)."""
    _todo("Coaching packets")
