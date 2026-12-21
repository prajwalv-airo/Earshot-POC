"""Which product terms applied on a given day (BR-004).

AG-01 calls this with the interaction date already filled in, so the model never chooses a
version itself.
"""

from datetime import date
from pathlib import Path

from app.tools.data import read_csv


def terms_in_force(product_code: str, on: date, data_dir: Path | None = None) -> dict | None:
    """The version in force on `on`, from the start of its effective date. None means no
    version was in force, which makes any claim about that product unverifiable (BRD 13.3)."""
    for row in read_csv("terms_versions.csv", data_dir):
        start = date.fromisoformat(row["effective_from"])
        end = date.fromisoformat(row["effective_to"]) if row["effective_to"] else date.max
        if row["product_code"] == product_code and start <= on <= end:
            return row
    return None
