"""Dated terms (WBS 07.16, AG-01): the terms version in force on the interaction date, and the
clauses that address a claim. The date comes from code, so a model never picks a version
(BR-004). Reads the repo files, not Blob (OQ-33)."""

import re
from datetime import date, datetime
from pathlib import Path

from app.schemas.common import RetrievalStep
from app.schemas.tools import Clause, DatedTermsResult
from app.tools.data import check_id, read_document
from app.tools.terms import terms_in_force

_CLAUSE = re.compile(r"^(\d+\.\d+)\s+(.+)$")


def _clauses(stem: str, text: str) -> list[Clause]:
    return [
        Clause(id=f"{stem} §{m.group(1)}", text=m.group(2).strip())
        for line in text.splitlines()
        if (m := _CLAUSE.match(line))
    ]


def dated_terms(
    product_code: str,
    at: datetime,
    claim_words: list[str] | None = None,
    data_dir: Path | None = None,
) -> DatedTermsResult:
    """Terms in force on the calendar date of `at` (in its own timezone); a new version applies
    from the start of its effective day and the end date is inclusive (BR-004).

    With `claim_words`, only clauses containing any word or phrase (case-insensitive) come back.
    Statuses: found; no_version (nothing in force, so AG-01 marks the claim Unverifiable);
    no_clause (a version applies but no clause matches the words, also Unverifiable, BR-005).
    """
    check_id(product_code, "product_code")
    if not isinstance(at, datetime):
        raise ValueError(f"at must be a datetime: {at!r}")
    words = [w.strip().lower() for w in claim_words or [] if w.strip()]
    on = at.date()
    args = {"product_code": product_code, "at": at.isoformat()}
    if words:
        args["claim_words"] = "; ".join(words)

    def step(ref: str) -> RetrievalStep:
        return RetrievalStep(step=1, tool="dated_terms", arguments=args, result_ref=ref)

    row = terms_in_force(product_code, on, data_dir)
    if row is None:
        return DatedTermsResult(
            status="no_version",
            reason=f"no terms version in force for {product_code} on {on}",
            product_code=product_code,
            on=on,
            retrieval=step("no version in force"),
        )
    stem = f"{product_code}_{row['version']}"
    clauses = _clauses(stem, read_document(row["document"], data_dir))
    if words:
        clauses = [c for c in clauses if any(w in c.text.lower() for w in words)]
    found = bool(clauses)
    return DatedTermsResult(
        status="found" if found else "no_clause",
        reason=None if found else f"no clause of {stem} matches the claim words",
        product_code=product_code,
        on=on,
        version=row["version"],
        effective_from=date.fromisoformat(row["effective_from"]),
        effective_to=date.fromisoformat(row["effective_to"]) if row["effective_to"] else None,
        clauses=clauses,
        source_path=row["document"],
        retrieval=step("; ".join(c.id for c in clauses) if found else f"{stem}: no clause"),
    )
