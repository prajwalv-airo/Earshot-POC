"""Loads a mock data pack from disk. Reports every problem it meets, not just the first."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, NamedTuple, TypeVar

import yaml
from pydantic import BaseModel, ValidationError

from earshot.inputs import (
    ArticleVersion,
    Case,
    Customer,
    Interaction,
    Obligation,
    Parameters,
    PriorContact,
    Rep,
    Rubric,
    ScriptChange,
    Section,
    TermsChange,
    TermsVersion,
    Training,
    Transcript,
)
from earshot.results import FailureType

M = TypeVar("M", bound=BaseModel)


class Problem(NamedTuple):
    where: str
    what: str


@dataclass
class Pack:
    path: Path
    parameters: Parameters | None = None
    rubric: Rubric | None = None
    obligations: list[Obligation] = field(default_factory=list)
    severity: dict[FailureType, str | None] = field(default_factory=dict)
    complaint_definition: str = ""
    interactions: dict[str, Interaction] = field(default_factory=dict)
    transcripts: dict[str, Transcript] = field(default_factory=dict)
    reps: dict[str, Rep] = field(default_factory=dict)
    customers: dict[str, Customer] = field(default_factory=dict)
    contacts: list[PriorContact] = field(default_factory=list)
    cases: list[Case] = field(default_factory=list)
    script_changes: list[ScriptChange] = field(default_factory=list)
    terms_changes: list[TermsChange] = field(default_factory=list)
    training: list[Training] = field(default_factory=list)
    terms: list[TermsVersion] = field(default_factory=list)
    articles: list[ArticleVersion] = field(default_factory=list)
    policy: list[Section] = field(default_factory=list)


def validate(model: type[M], data: Any, where: str, problems: list[Problem]) -> M | None:
    if data is None:
        return None
    try:
        return model.model_validate(data)
    except ValidationError as err:
        for e in err.errors():
            at = ".".join(str(p) for p in e["loc"])
            message = e["msg"].removeprefix("Value error, ")
            problems.append(Problem(where, f"{at}: {message}" if at else message))
        return None


def read_text(path: Path, where: str, problems: list[Problem]) -> str | None:
    if not path.is_file():
        problems.append(Problem(where, "file not found"))
        return None
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        problems.append(Problem(where, "not saved as UTF-8"))
        return None


def read_yaml(path: Path, where: str, problems: list[Problem]) -> Any:
    text = read_text(path, where, problems)
    if text is None:
        return None
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as err:
        problems.append(Problem(where, f"not valid YAML: {err}"))
        return None


def read_csv(path: Path, model: type[M], where: str, problems: list[Problem]) -> list[M]:
    text = read_text(path, where, problems)
    if text is None:
        return []
    rows = []
    for n, row in enumerate(csv.DictReader(io.StringIO(text)), 2):  # row 1 is the header
        if None in row or None in row.values():
            problems.append(Problem(f"{where} row {n}", "wrong number of columns"))
            continue
        cells = {k: (v.strip() or None) for k, v in row.items()}
        if item := validate(model, cells, f"{where} row {n}", problems):
            rows.append(item)
    return rows


def _seconds(stamp: str) -> int:
    match = re.fullmatch(r"(\d{2}):([0-5]\d):([0-5]\d)", stamp)
    if not match:
        raise ValueError(f"time '{stamp}' is not HH:MM:SS")
    h, m, s = (int(g) for g in match.groups())
    return h * 3600 + m * 60 + s


def read_transcript(path: Path, where: str, problems: list[Problem]) -> Transcript | None:
    """Header lines, a '---' line, then 'number | start | end | speaker | text' per turn."""
    text = read_text(path, where, problems)
    if text is None:
        return None
    header, divider, body = text.partition("\n---\n")
    if not divider:
        problems.append(Problem(where, "no '---' line between the header and the turns"))
        return None
    turns = []
    for line in filter(str.strip, body.splitlines()):
        parts = [p.strip() for p in line.split("|", 4)]
        try:
            number, start, end, speaker, words = parts
            turns.append(
                {
                    "number": int(number),
                    "start": _seconds(start),
                    "end": _seconds(end),
                    "speaker": speaker,
                    "text": words,
                }
            )
        except ValueError as err:
            reason = str(err) if len(parts) == 5 else "expected 5 parts separated by '|'"
            problems.append(Problem(where, f"cannot read turn '{line[:50]}': {reason}"))
            return None
    try:
        fields = yaml.safe_load(header)
    except yaml.YAMLError:
        fields = None
    if not isinstance(fields, dict):
        problems.append(Problem(where, "header is not 'name: value' lines"))
        return None
    return validate(Transcript, {**fields, "turns": turns}, where, problems)


def read_document(
    path: Path, where: str, problems: list[Problem]
) -> tuple[dict[str, Any], str] | None:
    """A Markdown file that starts with a '---' block of details."""
    text = read_text(path, where, problems)
    if text is None:
        return None
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.DOTALL)
    try:
        fields = yaml.safe_load(match[1]) if match else None
    except yaml.YAMLError:
        fields = None
    if not match or not isinstance(fields, dict):
        problems.append(Problem(where, "does not start with a '---' block of details"))
        return None
    return fields, match[2].strip()


def split_sections(body: str) -> list[dict[str, str]]:
    """Splits on headings such as '## C-4.2 Early exit fee'."""
    parts = re.split(r"^## (\S+) (.+)$", body, flags=re.MULTILINE)[1:]
    return [
        {"section_id": parts[i], "title": parts[i + 1].strip(), "text": parts[i + 2].strip()}
        for i in range(0, len(parts), 3)
    ]


def _index(rows: list[M], key: str, where: str, problems: list[Problem]) -> dict[str, M]:
    found: dict[str, M] = {}
    for row in rows:
        value = getattr(row, key)
        if value in found:
            problems.append(Problem(where, f"{value} appears more than once"))
        found[value] = row
    return found


def load_pack(pack_dir: Path) -> tuple[Pack, list[Problem]]:
    problems: list[Problem] = []
    pack = Pack(path=pack_dir)
    config, inputs = pack_dir / "config", pack_dir / "inputs"

    def config_yaml(name: str) -> Any:
        return read_yaml(config / name, f"config/{name}", problems)

    def table(name: str, model: type[M]) -> list[M]:
        return read_csv(inputs / name, model, f"inputs/{name}", problems)

    pack.parameters = validate(
        Parameters, config_yaml("parameters.yaml"), "config/parameters.yaml", problems
    )
    pack.rubric = validate(Rubric, config_yaml("rubric.yaml"), "config/rubric.yaml", problems)
    for n, row in enumerate(config_yaml("obligation_matrix.yaml") or [], 1):
        where = f"config/obligation_matrix.yaml item {n}"
        if item := validate(Obligation, row, where, problems):
            pack.obligations.append(item)
    for name, level in (config_yaml("severity.yaml") or {}).items():
        if name not in list(FailureType) or level not in ("high", "medium", "low", None):
            problems.append(Problem("config/severity.yaml", f"cannot use '{name}: {level}'"))
        else:
            pack.severity[FailureType(name)] = level
    pack.complaint_definition = (
        read_text(
            config / "complaint_definition.md", "config/complaint_definition.md", problems
        )
        or ""
    )

    pack.interactions = _index(
        table("interactions.csv", Interaction), "interaction_id", "inputs/interactions.csv", problems
    )
    pack.reps = _index(table("reps.csv", Rep), "rep_id", "inputs/reps.csv", problems)
    pack.customers = _index(
        table("customers.csv", Customer), "customer_id", "inputs/customers.csv", problems
    )
    pack.contacts = table("contact_history.csv", PriorContact)
    pack.cases = table("case_log.csv", Case)
    pack.script_changes = table("script_changes.csv", ScriptChange)
    pack.terms_changes = table("terms_changes.csv", TermsChange)
    pack.training = table("training.csv", Training)

    for folder in ("transcripts", "chats"):
        for path in sorted((inputs / folder).glob("*.txt")):
            where = f"inputs/{folder}/{path.name}"
            if item := read_transcript(path, where, problems):
                if item.interaction_id != path.stem:
                    problems.append(
                        Problem(where, f"file name does not match {item.interaction_id}")
                    )
                pack.transcripts[item.interaction_id] = item

    for path in sorted((inputs / "terms").glob("*.md")):
        where = f"inputs/terms/{path.name}"
        if doc := read_document(path, where, problems):
            data = {**doc[0], "clauses": split_sections(doc[1])}
            if version := validate(TermsVersion, data, where, problems):
                pack.terms.append(version)
    for path in sorted((inputs / "articles").glob("*.md")):
        where = f"inputs/articles/{path.name}"
        if doc := read_document(path, where, problems):
            if article := validate(ArticleVersion, {**doc[0], "body": doc[1]}, where, problems):
                pack.articles.append(article)

    where = "inputs/treatment_policy.md"
    if policy := read_text(inputs / "treatment_policy.md", where, problems):
        pack.policy = [Section(**s) for s in split_sections(policy)]
        if not pack.policy:
            problems.append(Problem(where, "no steps found; use headings like '## TP-1 Title'"))
    return pack, problems
