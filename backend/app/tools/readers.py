"""Typed readers for the config and documents, shared by the services and the agent tools.

`tools/data.py` opens the raw files; this module turns them into checked values. Bad config
fails closed: a missing key, a version not yet in force or a rule we cannot read raises
ConfigError, so a check never runs on a guess (WBS 07.4). Files only, for now: when the
database exists, only the functions here change, not the services that call them.
"""

import csv
import re
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import settings
from app.tools.data import read_config

INPUT_FOLDERS = ("01_transcripts", "02_documents", "03_structured", "04_config")


class ConfigError(ValueError):
    """The configuration is missing, malformed or not in force. Never guess past it."""


class Parameters(BaseModel):
    """04_config/parameters.yaml, the values the code uses."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    min_transcript_quality: float = Field(alias="MIN_TRANSCRIPT_QUALITY", ge=0, le=1)
    complaint_confidence: float = Field(alias="COMPLAINT_CONFIDENCE", ge=0, le=1)
    history_window: int = Field(alias="HISTORY_WINDOW", ge=0)
    cluster_min: int = Field(alias="CLUSTER_MIN", ge=1)
    cluster_window: int = Field(alias="CLUSTER_WINDOW", ge=1)
    low_item_score: int = Field(alias="LOW_ITEM_SCORE", ge=1, le=5)
    log_window: int = Field(alias="LOG_WINDOW", ge=0)
    ack_window: int = Field(alias="ACK_WINDOW", ge=0)
    first_contact_exempt: bool = Field(alias="FIRST_CONTACT_EXEMPT")
    coach_min: int = Field(alias="COACH_MIN", ge=1)
    batch_start: date = Field(alias="BATCH_START")
    batch_end: date = Field(alias="BATCH_END")
    evaluation_date: date = Field(alias="EVALUATION_DATE")
    timezone: str = Field(alias="TIMEZONE")


class HardItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    id: str = Field(pattern=r"^HR-\d{2}$")
    name: str
    rule: str
    weight: float = Field(ge=0)
    auto_fail: bool
    required_phrases: tuple[str, ...] = ()

    @property
    def limit_seconds(self) -> int:
        """The one time limit in the rule's wording, e.g. 'longer than 120 seconds'."""
        found = re.findall(r"(\d+) seconds", self.rule)
        if len(found) != 1:
            raise ConfigError(f"rubric {self.id}: expected one 'N seconds' limit in {self.rule!r}")
        return int(found[0])


class JudgementItem(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    id: str = Field(pattern=r"^JD-\d{2}$")
    name: str
    guide: str
    weight: float = Field(ge=0)


class Rubric(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    version: str
    effective_from: date
    pass_quality_score: float = Field(ge=0, le=100)
    scoring: dict[str, str]
    hard_items: tuple[HardItem, ...] = Field(min_length=1)
    judgement_items: tuple[JudgementItem, ...] = Field(min_length=1)


def parameters(data_dir: Path | None = None) -> Parameters:
    return _parse(Parameters, read_config("parameters.yaml", data_dir), "parameters.yaml")


def rubric(on: date, data_dir: Path | None = None) -> Rubric:
    """The QA rubric in force on `on`. Weights must total 100 or the score means nothing."""
    r = _parse(Rubric, read_config("rubric.yaml", data_dir), "rubric.yaml")
    if r.effective_from > on:
        raise ConfigError(f"rubric {r.version} is not in force on {on}")
    ids = [i.id for i in (*r.hard_items, *r.judgement_items)]
    if len(ids) != len(set(ids)):
        raise ConfigError("rubric.yaml: an item id is used twice")
    total = sum(i.weight for i in (*r.hard_items, *r.judgement_items))
    if total != 100:
        raise ConfigError(f"rubric.yaml: weights total {total:g}, not 100")
    return r


def config_rows(name: str, key: str, on: date, data_dir: Path | None = None) -> list[dict]:
    """Rows of a versioned 04_config CSV in force on `on`: the latest version of each `key`."""
    path = (data_dir or settings.data_dir) / "04_config" / name
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    latest: dict[str, dict] = {}
    for row in rows:
        try:
            start = date.fromisoformat(row["effective_from"])
        except (KeyError, TypeError, ValueError) as e:
            raise ConfigError(f"{name}: every row needs an effective_from date") from e
        if not row.get("version") or not row.get(key):
            raise ConfigError(f"{name}: every row needs {key} and version")
        if start > on:
            continue
        held = latest.get(row[key])
        if held and held["effective_from"] == row["effective_from"]:
            raise ConfigError(f"{name}: two rows for {row[key]} from {start}")
        if not held or held["effective_from"] < row["effective_from"]:
            latest[row[key]] = row
    if not latest:
        raise ConfigError(f"{name}: no rows in force on {on}")
    return list(latest.values())


def read_text(ref: str, data_dir: Path | None = None) -> str:
    """Text of an input file by its data-relative path, e.g. '02_documents/terms/GLD_v3.md'.

    Refuses anything outside the four input folders, whatever the path says: some callers pass
    a path that came from a data file or, later, from a model."""
    root = (data_dir or settings.data_dir).resolve()
    path = (root / ref).resolve()
    if not any(path.is_relative_to(root / folder) for folder in INPUT_FOLDERS):
        raise PermissionError(f"{ref} is not an input file")
    return path.read_text(encoding="utf-8")


def _parse(model, raw, name):
    try:
        return model.model_validate(raw)
    except ValidationError as e:
        raise ConfigError(f"{name}: {e}") from e
