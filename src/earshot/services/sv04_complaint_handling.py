"""SV-04 Complaint handling checker. FR-024 to FR-026, BR-006 to BR-008.

Match on customer and date, then test LOG_WINDOW and ACK_WINDOW in business days. The last
day of a window is compliant. Use EVALUATION_DATE, never today's date, or a re-run next
week gives a different answer. A window still open on that date is not_yet_due.
"""

from __future__ import annotations

from earshot.inputs import Case, Interaction, Parameters
from earshot.results import ComplaintHandling


def check(
    interaction: Interaction, cases: list[Case], parameters: Parameters
) -> ComplaintHandling:
    raise NotImplementedError("SV-04 is not built yet")
