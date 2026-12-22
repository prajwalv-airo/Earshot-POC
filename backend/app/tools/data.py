"""Read the mock data inputs (folders 01 to 04 only). The expected results folder is off
limits, and a test enforces it."""

import csv
import re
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


_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,39}$")


def check_id(value: str, name: str) -> str:
    """Reject anything that is not a plain identifier (no slashes, spaces or '..')."""
    if not isinstance(value, str) or not _ID.fullmatch(value) or ".." in value:
        raise ValueError(f"{name} is not a valid identifier: {value!r}")
    return value


def read_document(relative_path: str, data_dir: Path | None = None) -> str:
    """Read a file under 02_documents/ only. The path comes from a data table, but is checked
    anyway so a bad row cannot lead out of the data folder."""
    root = ((data_dir or settings.data_dir) / "02_documents").resolve()
    path = (root.parent / relative_path).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"document path leaves the documents folder: {relative_path!r}")
    return path.read_text(encoding="utf-8")


def list_documents(folder: str, data_dir: Path | None = None) -> list[Path]:
    return sorted(((data_dir or settings.data_dir) / "02_documents" / folder).glob("*.md"))
