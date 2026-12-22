"""Load interactions and transcripts from the mock data for the AG-01 tests."""

from app.core.config import settings
from app.graphs.agents.ag01_claims import Turn
from app.tools.data import read_csv


def interactions() -> dict[str, dict[str, str]]:
    return {r["interaction_id"]: r for r in read_csv("interactions.csv")}


def transcript(row: dict[str, str]) -> list[Turn]:
    text = (settings.data_dir / row["transcript_path"]).read_text(encoding="utf-8")
    turns = []
    for line in text.split("---\n", 1)[1].splitlines():
        if not line.strip():
            continue
        number, _start, _end, speaker, *words = line.split("|", 4)
        turns.append(Turn(turn=int(number), speaker=speaker.strip(), text="".join(words).strip()))
    return turns
