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


def interaction_rows() -> dict[str, dict[str, str]]:
    with open(DATA / "03_structured" / "interactions.csv", newline="", encoding="utf-8") as f:
        return {r["interaction_id"]: r for r in csv.DictReader(f)}


def transcript(row: dict[str, str]) -> list:
    """The turns of one transcript file: turn | start | end | speaker | words."""
    from app.graphs.agents.ag01_claims import Turn

    body = (DATA / row["transcript_path"]).read_text(encoding="utf-8").split("---\n", 1)[1]
    parts = [line.split("|", 4) for line in body.splitlines() if line.strip()]
    return [Turn(turn=int(p[0]), speaker=p[3].strip(), text=p[4].strip()) for p in parts]


def rep_turns(row: dict[str, str]) -> list:
    return [t for t in transcript(row) if t.speaker.startswith("R-")]
