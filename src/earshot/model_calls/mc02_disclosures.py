"""MC-02 Disclosure presence check. FR-010 to FR-012, BR-002, BR-017.

A paraphrase counts as given when every key element is there. One missing or wrong element
makes it partial.
"""

from __future__ import annotations

from earshot.inputs import Obligation, Transcript
from earshot.results import ObligationResult


def check(transcript: Transcript, obligations: list[Obligation]) -> list[ObligationResult]:
    raise NotImplementedError("MC-02 is not built yet")
