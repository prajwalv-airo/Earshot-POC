"""The app must never read the answer key."""

from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def test_app_code_never_mentions_the_answer_key():
    leaks = [
        str(p.relative_to(APP))
        for p in APP.rglob("*.py")
        if "05_answer_key" in p.read_text(encoding="utf-8")
        or "answer_key" in p.read_text(encoding="utf-8")
    ]
    assert leaks == []
