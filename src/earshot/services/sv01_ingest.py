"""SV-01 Interaction ingest. FR-001 to FR-004, BR-011.

Loading lives in earshot.pack. This module decides what can be scored.
"""

from __future__ import annotations

from earshot.inputs import Disposition, Interaction, InteractionType, Parameters, Transcript
from earshot.results import RouteReason


def route(
    interaction: Interaction, transcript: Transcript, parameters: Parameters
) -> RouteReason | None:
    """Why this interaction goes to the QA analyst unscored, or None if it can be scored."""
    quality = transcript.quality
    if quality is not None and quality < parameters.min_transcript_quality:
        return RouteReason.LOW_QUALITY
    if interaction.product_code is None:
        return RouteReason.NO_PRODUCT_CODE
    return None


def interaction_type(interaction: Interaction) -> InteractionType:
    """Placeholder: trusts the outcome code. The BRD does not say who decides this.
    See docs/open-questions.md, question 4."""
    if interaction.disposition in (Disposition.SALE, Disposition.NO_SALE):
        return InteractionType.SALE
    return InteractionType.SERVICING
