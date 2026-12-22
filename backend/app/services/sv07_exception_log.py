"""SV-07 Exception log. FR-039 to FR-043, BR-014, BR-016.

compile_exceptions() writes drafts and nothing else: one per compliance failure, severity from
04_config/severity_table.csv. ExceptionLog keeps them and is the only way to change one. A decision
takes the compliance officer and a reason, always (OQ-22). A confirmed or dismissed entry is
frozen; an escalated one stays open. A re-run that disagrees with a decided entry adds a new draft
beside it, never a replacement.

PLACEHOLDER: InMemoryExceptionStore loses everything on restart. The PostgreSQL store (WBS 06.2,
06.5) implements ExceptionStore and replaces it; nothing else here changes.
"""

from datetime import date
from pathlib import Path
from typing import Literal, Protocol

from pydantic import Field

from app.schemas.batch import Decision, DraftException
from app.schemas.common import Severity, Strict
from app.schemas.results import InteractionAssessment
from app.schemas.services import NormalisedInteraction
from app.services.failures import compliance_failures
from app.tools.readers import ConfigError, config_rows

ACTIONS = {"confirm": "confirmed", "dismiss": "dismissed", "escalate": "escalated"}
CLOSED = ("confirmed", "dismissed")
# What a finding says. A re-run that differs here disagrees with the entry it is compared to.
FINDING = ("rep_id", "failure_type", "severity", "source_ref")
# An undecided draft also follows its evidence. A decided entry does not: the same failure quoted
# in other words is not a new exception.
EVIDENCE = ("finding_turn", "quote")


def severity_table(on: date, data_dir: Path | None = None) -> dict[str, Severity]:
    rows = config_rows("severity_table.csv", "failure_type", on, data_dir)
    return {r["failure_type"]: r["severity"] for r in rows}


def compile_exceptions(
    interaction: NormalisedInteraction,
    assessment: InteractionAssessment,
    severities: dict[str, Severity],
) -> list[DraftException]:
    """Drafts for one interaction. An unverifiable claim creates none (BR-005). A quote that is
    not in the transcript stops the compile: no exception rests on evidence we cannot show."""
    drafts = []
    for f in compliance_failures(interaction, assessment):
        if f.failure_type not in severities:
            raise ConfigError(f"severity_table.csv has no row for {f.failure_type}")
        if f.quote and not interaction.has_quote(f.turn, f.quote):
            raise ValueError(
                f"{f.interaction_id} {f.check_id}: quote is not in turn {f.turn} (NFR-003)"
            )
        drafts.append(
            DraftException(
                exception_id=f"EX-{f.interaction_id[2:]}-{f.check_id.replace(':', '-')}",
                interaction_id=f.interaction_id,
                rep_id=f.rep_id,
                queue=interaction.queue,
                product_code=interaction.product_code,
                failure_type=f.failure_type,
                severity=severities[f.failure_type],
                check_id=f.check_id,
                finding_turn=f.turn,
                quote=f.quote,
                source_ref=f.source_ref,
            )
        )
    return drafts


class LogEvent(Strict):
    """One change to the log, in order. Events are only ever added (NFR-007)."""

    exception_id: str
    kind: Literal["drafted", "redrafted", "decided"]
    from_status: str | None = None
    to_status: str
    decision: Decision | None = None
    severity_override: Severity | None = None


class SyncResult(Strict):
    """What one compile changed."""

    added: list[str] = []
    redrafted: list[str] = Field([], description="Undecided drafts whose content changed")
    unchanged: list[str] = []
    not_found_again: list[str] = Field(
        [], description="Entries this run no longer supports: left as they are, for the officer"
    )


class ExceptionStore(Protocol):
    def all(self) -> list[DraftException]: ...
    def put(self, entry: DraftException) -> None: ...
    def events(self) -> list[LogEvent]: ...
    def append_event(self, event: LogEvent) -> None: ...


class InMemoryExceptionStore:
    """PLACEHOLDER until PostgreSQL is available. For tests and local runs."""

    def __init__(self) -> None:
        self._entries: dict[str, DraftException] = {}
        self._events: list[LogEvent] = []

    def all(self) -> list[DraftException]:
        return list(self._entries.values())

    def put(self, entry: DraftException) -> None:
        self._entries[entry.exception_id] = entry

    def events(self) -> list[LogEvent]:
        return list(self._events)

    def append_event(self, event: LogEvent) -> None:
        self._events.append(event)


class ExceptionLog:
    def __init__(self, store: ExceptionStore | None = None) -> None:
        self.store = store or InMemoryExceptionStore()

    def get(self, exception_id: str) -> DraftException:
        for entry in self.store.all():
            if entry.exception_id == exception_id:
                return entry
        raise KeyError(exception_id)

    def sync(self, interaction_ids: list[str], drafts: list[DraftException]) -> SyncResult:
        """Bring the log up to date with a run over `interaction_ids`. Safe to repeat: the same
        run twice changes nothing."""
        scope = set(interaction_ids)
        if outside := {d.interaction_id for d in drafts} - scope:
            raise ValueError(f"drafts for interactions not in this run: {sorted(outside)}")
        if any(d.status != "draft" for d in drafts):
            raise ValueError("only drafts can be compiled: a person decides the rest (FR-041)")
        result = {"added": [], "redrafted": [], "unchanged": [], "not_found_again": []}
        found = set()
        for draft in drafts:
            versions = self._versions(draft)
            found.add((draft.interaction_id, draft.check_id))
            latest = versions[-1] if versions else None
            if latest and _same(latest, draft):
                result["unchanged"].append(latest.exception_id)
            elif latest and latest.status == "draft":
                self._write(draft, latest.exception_id, "redrafted", latest.status)
                result["redrafted"].append(latest.exception_id)
            else:
                n = len(versions) + 1
                new_id = draft.exception_id if n == 1 else f"{draft.exception_id}-r{n}"
                self._write(draft, new_id, "drafted", None)
                result["added"].append(new_id)
        result["not_found_again"] = [
            e.exception_id
            for e in self.store.all()
            if e.interaction_id in scope
            and e.status != "dismissed"
            and (e.interaction_id, e.check_id) not in found
        ]
        return SyncResult(**result)

    def decide(
        self, exception_id: str, decision: Decision, severity_override: Severity | None = None
    ) -> DraftException:
        """Gate C1: confirm, dismiss or escalate."""
        entry = self.get(exception_id)
        if decision.action not in ACTIONS:
            raise ValueError(f"action must be one of {', '.join(ACTIONS)}")
        if decision.role != "compliance_officer":
            raise PermissionError("only the compliance officer decides an exception (FR-041)")
        if not decision.reason.strip():
            raise ValueError("every exception decision needs a reason (OQ-22)")
        if entry.status in CLOSED:
            raise ValueError(f"{exception_id} is {entry.status} and frozen (BR-016)")
        if entry.status == "escalated" and decision.action == "escalate":
            raise ValueError(f"{exception_id} is already escalated")
        decided = DraftException(
            **{
                **dict(entry),
                "status": ACTIONS[decision.action],
                "decision": decision,
                "severity_override": severity_override or entry.severity_override,
            }
        )
        self.store.put(decided)
        self.store.append_event(
            LogEvent(
                exception_id=exception_id,
                kind="decided",
                from_status=entry.status,
                to_status=decided.status,
                decision=decision,
                severity_override=severity_override,
            )
        )
        return decided

    def _versions(self, draft: DraftException) -> list[DraftException]:
        """Every entry for the same check on the same interaction, oldest first."""
        return [
            e
            for e in self.store.all()
            if (e.interaction_id, e.check_id) == (draft.interaction_id, draft.check_id)
        ]

    def _write(self, draft, exception_id: str, kind: str, from_status: str | None) -> None:
        self.store.put(DraftException(**{**dict(draft), "exception_id": exception_id}))
        self.store.append_event(
            LogEvent(
                exception_id=exception_id, kind=kind, from_status=from_status, to_status="draft"
            )
        )


def _same(held: DraftException, new: DraftException) -> bool:
    fields = FINDING + EVIDENCE if held.status == "draft" else FINDING
    return all(getattr(held, f) == getattr(new, f) for f in fields)
