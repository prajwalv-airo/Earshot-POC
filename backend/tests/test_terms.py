from datetime import date

from app.tools.terms import terms_in_force


def test_new_version_applies_from_the_start_of_its_effective_date():
    assert terms_in_force("STD", date(2026, 11, 11))["version"] == "v2"
    assert terms_in_force("STD", date(2026, 11, 12))["version"] == "v3"  # VS-05


def test_gold_fee_version_during_the_batch():
    assert terms_in_force("GLD", date(2026, 11, 10))["early_cancellation_fee"] == "150"


def test_unknown_product_has_no_terms():
    assert terms_in_force("XYZ", date(2026, 11, 10)) is None
