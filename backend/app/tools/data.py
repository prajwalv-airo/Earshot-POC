"""Read the mock data inputs (folders 01 to 04 only). The expected results folder is off
limits, and a test enforces it."""

import csv
from pathlib import Path

import yaml

from app.core.config import settings


def read_csv(name: str, data_dir: Path | None = None) -> list[dict[str, str]]:
    path = (data_dir or settings.data_dir) / "03_structured" / name
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_config(name: str, data_dir: Path | None = None) -> dict:
    path = (data_dir or settings.data_dir) / "04_config" / name
    return yaml.safe_load(path.read_text(encoding="utf-8"))
