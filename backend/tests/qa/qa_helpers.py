"""QA fixtures for the agent tools. Written from the spec and the mock data."""

import csv
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "data" / "mock-data"


def at(s: str) -> datetime:
    """An interaction time in Central (-06:00 in November)."""
    return (
        datetime.fromisoformat(s + "T12:00:00-06:00") if len(s) == 10 else datetime.fromisoformat(s)
    )


def append_rows(path: Path, rows: list[dict]) -> None:
    with open(path, newline="", encoding="utf-8") as f:
        fields = csv.DictReader(f).fieldnames
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        for r in rows:
            w.writerow(r)


def answer_key(name: str) -> list[dict]:
    with open(DATA / "05_answer_key" / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
