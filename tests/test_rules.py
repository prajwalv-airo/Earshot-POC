"""Boundary tests for the business rules built so far. Name the rule in each test."""

from datetime import date
from pathlib import Path

import pytest

from earshot.inputs import Channel, Customer, Disposition, InteractionType, Section, TermsVersion
from earshot.pack import load_pack
from earshot.results import RouteReason
from earshot.services import sv01_ingest, sv03_obligations
from earshot.terms import terms_in_force

PACK, _ = load_pack(Path(__file__).parents[1] / "packs" / "sample")


def owed(**changes):
    facts = {
        "product_code": "PREM",
        "channel": Channel.CALL,
        "interaction_type": InteractionType.SALE,
        "disposition": Disposition.SALE,
        "complaint": False,
        "vulnerable": False,
    } | changes
    rows = sv03_obligations.resolve(PACK.obligations, **facts)
    return None if rows is None else {r.obligation_id for r in rows}


@pytest.mark.parametrize(
    ("quality", "expected"), [(0.70, None), (0.69, RouteReason.LOW_QUALITY)]
)
def test_br011_quality_exactly_on_threshold_is_scored(quality, expected):
    transcript = PACK.transcripts["INT-0001"].model_copy(update={"quality": quality})
    assert sv01_ingest.route(PACK.interactions["INT-0001"], transcript, PACK.parameters) is expected


def test_fr004_no_product_code_is_routed():
    row, transcript = PACK.interactions["INT-0004"], PACK.transcripts["INT-0004"]
    assert sv01_ingest.route(row, transcript, PACK.parameters) is RouteReason.NO_PRODUCT_CODE


@pytest.mark.parametrize(
    ("day", "version"), [(date(2026, 12, 2), "v1"), (date(2026, 12, 3), "v2")]
)
def test_br004_new_terms_apply_from_their_effective_date(day, version):
    assert terms_in_force(PACK.terms, "PREM", day).version == version


def test_no_terms_before_the_first_version_or_after_an_end_date():
    only = TermsVersion(
        product_code="X",
        version="v1",
        effective_from=date(2026, 1, 1),
        effective_to=date(2026, 1, 31),
        clauses=[Section(section_id="C-1", title="t", text="t")],
    )
    assert terms_in_force([only], "X", date(2025, 12, 31)) is None
    assert terms_in_force([only], "X", date(2026, 1, 31)) is only
    assert terms_in_force([only], "X", date(2026, 2, 1)) is None


def test_fr008_a_complaint_adds_to_the_sale_obligations():
    assert owed(complaint=True) - owed() == {"OB-COMPLAINT-REPLY"}


def test_fr009_vulnerability_adds_to_the_sale_obligations():
    assert owed(vulnerable=True) - owed() == {"OB-SUPPORT-OFFER"}


def test_vs06_a_declined_sale_owes_no_cooling_off_statement():
    assert owed() == {"OB-EXIT-FEE", "OB-COOLING-OFF"}
    assert owed(disposition=Disposition.NO_SALE) == {"OB-EXIT-FEE"}


def test_br003_no_matching_row_is_none_not_empty():
    rows = [r for r in PACK.obligations if r.obligation_id == "OB-COOLING-OFF"]
    facts = {"product_code": "STD", "channel": Channel.CALL, "complaint": False}
    facts |= {"vulnerable": False, "disposition": Disposition.NO_SALE}
    declined = sv03_obligations.resolve(rows, interaction_type=InteractionType.SALE, **facts)
    unmatched = sv03_obligations.resolve(rows, interaction_type=InteractionType.SERVICING, **facts)
    assert declined == []
    assert unmatched is None


@pytest.mark.parametrize(
    ("day", "active"),
    [
        (date(2026, 6, 9), False),
        (date(2026, 6, 10), True),
        (date(2027, 6, 10), True),
        (date(2027, 6, 11), False),
    ],
)
def test_br010_marker_applies_only_while_valid(day, active):
    customer: Customer = PACK.customers["CUST-0005"]
    assert customer.marker_active(day) is active
