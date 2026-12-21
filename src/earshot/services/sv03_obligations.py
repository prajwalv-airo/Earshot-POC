"""SV-03 Obligation resolver. FR-007 to FR-009, BR-003."""

from __future__ import annotations

from earshot.inputs import Channel, Disposition, InteractionType, Obligation


def resolve(
    matrix: list[Obligation],
    *,
    product_code: str,
    channel: Channel,
    interaction_type: InteractionType,
    disposition: Disposition,
    complaint: bool,
    vulnerable: bool,
) -> list[Obligation] | None:
    """The obligations that apply, or None when no matrix row matches.

    None means the interaction is routed, never passed (BR-003). An empty list is different:
    rows matched, but only for a completed sale that did not happen (VS-06).
    """
    matched = [
        row
        for row in matrix
        if (row.products is None or product_code in row.products)
        and (row.channels is None or channel in row.channels)
        and (row.interaction_types is None or interaction_type in row.interaction_types)
        and (complaint or not row.needs_complaint)
        and (vulnerable or not row.needs_vulnerable)
    ]
    if not matched:
        return None
    sold = disposition is Disposition.SALE
    return [row for row in matched if sold or not row.needs_completed_sale]
