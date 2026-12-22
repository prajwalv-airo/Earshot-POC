"""Change history (WBS 07.19, AG-03): dated changes from the script, article, terms and
training logs, oldest first. Reads the repo files (OQ-33). Every change in the window is
returned, including the ones that turn out not to matter: AG-03 must see and reject them."""

from collections import defaultdict
from datetime import date
from pathlib import Path

from app.schemas.common import RetrievalStep
from app.schemas.tools import Change, ChangeHistoryResult
from app.tools.data import check_id, read_csv


def change_history(
    start: date,
    end: date,
    product: str | None = None,
    script: str | None = None,
    rep: str | None = None,
    data_dir: Path | None = None,
) -> ChangeHistoryResult:
    """Changes dated from `start` to `end`, both days included (OQ-24), sorted by date, then
    type, then id. Dates are the effective date (script, terms), `updated_on` (article) and
    `completed_on` (training; one change per module and day).

    A filter drops every change it cannot match: `product` keeps terms and articles of that
    product (articles for ALL included) and scripts whose id names it (SCR-GLD-SALES for GLD);
    `script` keeps that script only; `rep` keeps training completed by that rep only.
    """
    if not isinstance(start, date) or not isinstance(end, date) or start > end:
        raise ValueError(f"need a date window with start <= end: {start!r} to {end!r}")
    for value, name in ((product, "product"), (script, "script"), (rep, "rep")):
        if value is not None:
            check_id(value, name)
    args = {"start": start.isoformat(), "end": end.isoformat()}
    args |= {k: v for k, v in (("product", product), ("script", script), ("rep", rep)) if v}

    def inside(d: str) -> date | None:
        day = date.fromisoformat(d)
        return day if start <= day <= end else None

    changes: list[Change] = []
    for r in read_csv("script_change_log.csv", data_dir):
        if (day := inside(r["effective_from"])) is None:
            continue
        parts = r["script_id"].split("-")
        if product and (len(parts) < 2 or parts[1] != product):
            continue
        if script and r["script_id"] != script:
            continue
        if rep:
            continue
        changes.append(
            Change(
                type="script",
                id=r["script_id"],
                version=r["to_version"],
                date=day,
                summary=r["change_summary"],
                ref=r["change_id"],
            )
        )
    for r in read_csv("knowledge_article_index.csv", data_dir):
        if (day := inside(r["updated_on"])) is None:
            continue
        if (product and r["product_code"] not in (product, "ALL")) or script or rep:
            continue
        changes.append(
            Change(
                type="article",
                id=r["article_id"],
                version=r["version"],
                date=day,
                summary=r["change_summary"],
                ref=f"{r['article_id']} {r['version']}",
            )
        )
    for r in read_csv("terms_change_log.csv", data_dir):
        if (day := inside(r["effective_from"])) is None:
            continue
        if (product and r["product_code"] != product) or script or rep:
            continue
        changes.append(
            Change(
                type="terms",
                id=r["product_code"],
                version=r["to_version"],
                date=day,
                summary=r["change_summary"],
                ref=r["change_id"],
            )
        )
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    if not (product or script):
        for r in read_csv("training_records.csv", data_dir):
            if inside(r["completed_on"]) is None or (rep and r["rep_id"] != rep):
                continue
            groups[(r["module_id"], r["completed_on"])].append(r)
    for (module, day), rows in groups.items():
        n = len(rows)
        changes.append(
            Change(
                type="training",
                id=module,
                version=None,
                date=date.fromisoformat(day),
                summary=f"{rows[0]['module_title']}: completed by {n} rep{'s' * (n != 1)}",
                ref=f"{module} {day}",
            )
        )

    changes.sort(key=lambda c: (c.date, c.type, c.id, c.ref))
    found = bool(changes)
    return ChangeHistoryResult(
        status="found" if found else "not_found",
        reason=None if found else f"no changes between {start} and {end}",
        start=start,
        end=end,
        changes=changes,
        retrieval=RetrievalStep(
            step=1,
            tool="change_history",
            arguments=args,
            result_ref="; ".join(c.ref for c in changes) if found else "no changes in window",
        ),
    )
