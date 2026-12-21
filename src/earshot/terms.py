"""Which product terms applied on a given day (BR-004).

AG-01's lookup tool should call this with the interaction date already filled in, so the
model never chooses a version itself.
"""

from __future__ import annotations

from datetime import date

from earshot.inputs import TermsVersion


def terms_in_force(terms: list[TermsVersion], product_code: str, on: date) -> TermsVersion | None:
    """A new version applies from the start of its effective date. None means no version was
    in force, which makes any claim about that product unverifiable (BRD 13.3)."""
    started = [t for t in terms if t.product_code == product_code and t.effective_from <= on]
    if not started:
        return None
    latest = max(started, key=lambda t: t.effective_from)
    if latest.effective_to is not None and on > latest.effective_to:
        return None
    return latest
