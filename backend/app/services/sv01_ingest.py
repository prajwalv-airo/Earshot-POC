"""SV-01 Interaction ingest. FR-001 to FR-004, BR-011.

Joins interactions.csv with the transcripts. Routes to the QA analyst, unscored, when call
quality is below MIN_TRANSCRIPT_QUALITY (exactly on it is scored) or the product code is blank.
A row that cannot be read becomes an IngestIssue: it is counted and shown as not assessed, never
silently dropped. The interaction type comes from interactions.csv (OQ-04).
"""

import re
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from app.schemas.results import InteractionAssessment
from app.schemas.services import IngestIssue, IngestResult, NormalisedInteraction, Turn
from app.tools.data import read_csv
from app.tools.readers import Parameters, parameters, read_text

REQUIRED = (
    "interaction_id",
    "channel",
    "rep_id",
    "queue",
    "shift",
    "interaction_type",
    "customer_id",
    "disposition",
    "started_at",
    "ended_at",
    "transcript_path",
)
LINE = re.compile(
    r"^(\d+) \| (\d{2}):([0-5]\d):([0-5]\d) \| (\d{2}):([0-5]\d):([0-5]\d)"
    r" \| (R-\d{2}|CUSTOMER|HOLD|SYSTEM) \|(.*)$"
)


class IngestError(ValueError):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code, self.detail = code, detail


def parse_transcript(interaction_id: str, text: str, allowed_reps: set[str]) -> list[Turn]:
    """Turns of one transcript. Any line that does not fit the format rejects the whole file:
    a finding must never rest on a turn number we are unsure of."""
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != f"interaction_id: {interaction_id}":
        raise IngestError("malformed_transcript", f"does not start with id {interaction_id}")
    if lines[1].strip() != "---":
        raise IngestError("malformed_transcript", "no '---' after the header")
    turns: list[Turn] = []
    for n, line in enumerate(lines[2:], 1):
        m = LINE.match(line.rstrip())
        if not m:
            raise IngestError("malformed_transcript", f"turn {n}: cannot read {line[:60]!r}")
        h1, m1, s1, h2, m2, s2 = (int(m[i]) for i in range(2, 8))
        start, end = h1 * 3600 + m1 * 60 + s1, h2 * 3600 + m2 * 60 + s2
        if int(m[1]) != n:
            raise IngestError("malformed_transcript", f"turn {m[1]} is out of sequence")
        if end < start or (turns and start < turns[-1].end):
            raise IngestError("bad_timestamp", f"turn {n}: times overlap or run backwards")
        speaker = m[8]
        if speaker.startswith("R-") and speaker not in allowed_reps:
            raise IngestError("malformed_transcript", f"turn {n}: {speaker} is not on this contact")
        turns.append(Turn(turn=n, start=start, end=end, speaker=speaker, text=m[9].strip()))
    return turns


def normalise(row: dict[str, str], transcript: str, params: Parameters) -> NormalisedInteraction:
    """One metadata row and its transcript text, as one checked record. Raises IngestError."""
    blank = [f for f in REQUIRED if not (row.get(f) or "").strip()]
    if blank:
        raise IngestError("missing_field", f"blank: {', '.join(blank)}")
    started, ended = _timestamp(row, "started_at"), _timestamp(row, "ended_at")
    if ended <= started:
        raise IngestError("bad_timestamp", "ended_at is not after started_at")

    quality = None
    if row["channel"] == "call":
        raw = (row.get("transcript_quality") or "").strip()
        if not raw:
            raise IngestError("missing_field", "a call needs transcript_quality")
        try:
            quality = float(raw)
        except ValueError as e:
            raise IngestError("invalid_field", f"transcript_quality {raw!r}") from e

    product = (row.get("product_code") or "").strip() or None
    transfers = [r for r in (row.get("transfer_rep_ids") or "").split(";") if r]
    if quality is not None and quality < params.min_transcript_quality:
        routed = "low_quality"
    elif product is None:
        routed = "no_product_code"
    else:
        routed = None

    turns = parse_transcript(row["interaction_id"], transcript, {row["rep_id"], *transfers})
    try:
        return NormalisedInteraction(
            interaction_id=row["interaction_id"],
            channel=row["channel"],
            rep_id=row["rep_id"],
            queue=row["queue"],
            shift=row["shift"],
            interaction_type=row["interaction_type"],
            product_code=product,
            customer_id=row["customer_id"],
            disposition=row["disposition"],
            started_at=started,
            ended_at=ended,
            transcript_quality=quality,
            transfer_rep_ids=transfers,
            transcript_ref=row["transcript_path"],
            turns=turns,
            routed_reason=routed,
        )
    except ValidationError as e:
        bad = ", ".join(str(x["loc"][0]) for x in e.errors() if x["loc"])
        raise IngestError("invalid_field", f"not valid: {bad}") from e


def ingest_batch(day: date | None = None, data_dir: Path | None = None) -> IngestResult:
    """The whole batch, or one day of it for a daily run (OQ-16). `day` is the local date the
    contact started, in the TIMEZONE parameter."""
    params = parameters(data_dir)
    return ingest_rows(read_csv("interactions.csv", data_dir), params, day, data_dir)


def ingest_rows(
    rows: list[dict[str, str]],
    params: Parameters,
    day: date | None = None,
    data_dir: Path | None = None,
) -> IngestResult:
    by_id: dict[str, list[dict[str, str]]] = defaultdict(list)
    for n, row in enumerate(rows, 1):
        by_id[(row.get("interaction_id") or "").strip() or f"row {n}"].append(row)

    interactions, issues = [], []
    for iid, copies in by_id.items():
        if day and not _maybe_on(copies, day, params.timezone):
            continue
        try:
            if any(c != copies[0] for c in copies[1:]):
                raise IngestError("duplicate_id", f"{len(copies)} rows that disagree")
            row = copies[0]
            try:
                text = read_text((row.get("transcript_path") or "").strip(), data_dir)
            except (OSError, UnicodeDecodeError) as e:
                blank = not (row.get("transcript_path") or "").strip()
                code = "missing_field" if blank else "missing_transcript"
                raise IngestError(code, f"transcript {row.get('transcript_path')!r}") from e
            interactions.append(normalise(row, text, params))
        except IngestError as e:
            issues.append(IngestIssue(interaction_id=iid, code=e.code, detail=e.detail))
    return IngestResult(interactions=interactions, issues=issues)


def unscored_assessment(item: NormalisedInteraction | IngestIssue) -> InteractionAssessment:
    """The assessment for something SV-01 stopped, so coverage still counts it."""
    if isinstance(item, NormalisedInteraction):
        if item.routed_reason is None:
            raise ValueError(f"{item.interaction_id} is not routed: score it")
        return InteractionAssessment(
            interaction_id=item.interaction_id,
            status="routed",
            routed_reason=item.routed_reason,
            compliance="n_a",
        )
    return InteractionAssessment(interaction_id=item.interaction_id, status="not_assessed")


def _timestamp(row: dict[str, str], field: str) -> datetime:
    try:
        value = datetime.fromisoformat(row[field].strip())
    except ValueError as e:
        raise IngestError("bad_timestamp", f"{field} {row[field]!r}") from e
    if value.tzinfo is None:
        raise IngestError("bad_timestamp", f"{field} has no UTC offset")
    return value


def _maybe_on(copies: list[dict[str, str]], day: date, tz: str) -> bool:
    """True when any copy started on `day`. An unreadable start is kept, so it surfaces as an
    issue in every daily run instead of vanishing from all of them."""
    for row in copies:
        try:
            started = datetime.fromisoformat((row.get("started_at") or "").strip())
        except ValueError:
            return True
        if started.tzinfo is None or started.astimezone(ZoneInfo(tz)).date() == day:
            return True
    return False
