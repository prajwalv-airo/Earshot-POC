"""SV-04 Complaint handling checker. FR-024 to FR-026, BR-006 to BR-009.

Finds the case for each detected complaint, then tests LOG_WINDOW and ACK_WINDOW in business days
(holidays.csv), on local dates in TIMEZONE. The last day of a window is compliant, up to
midnight. Judged as of EVALUATION_DATE, never today: a window still open then is not_yet_due,
and anything the log records after that day has not happened yet.

A case is matched by interaction ID first. Without one, by customer: a case with no interaction
ID, opened after the contact began. An older case, or one filed against another contact, is
never borrowed. Where the log is ambiguous the answer is not_assessed, not a breach (OQ-09).
"""

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app.schemas.results import ComplaintResult
from app.schemas.services import ComplaintHandling, NormalisedInteraction
from app.tools.data import read_csv
from app.tools.readers import Parameters


def holidays(data_dir: Path | None = None) -> frozenset[date]:
    return frozenset(date.fromisoformat(r["date"]) for r in read_csv("holidays.csv", data_dir))


def add_business_days(start: date, days: int, closed: frozenset[date]) -> date:
    """The date `days` business days after `start`. Day 0 is `start` itself, whatever day it is."""
    current = start
    while days > 0:
        current += timedelta(days=1)
        if current.weekday() < 5 and current not in closed:
            days -= 1
    return current


def check_complaint_handling(
    interaction: NormalisedInteraction,
    detection: ComplaintResult | None,
    cases: list[dict[str, str]],
    params: Parameters,
    closed: frozenset[date],
    confirmed_by_person: bool = False,
) -> ComplaintHandling:
    """`detection` is MC-03's answer, or None if MC-03 did not run. `confirmed_by_person` is the
    QA analyst's decision on a low-confidence detection (gate A11)."""
    iid, as_of = interaction.interaction_id, params.evaluation_date

    def answer(logged, acknowledged, reason, **extra):
        return ComplaintHandling(
            interaction_id=iid,
            logged=logged,
            acknowledged=acknowledged,
            reason=reason,
            as_of=as_of,
            **extra,
        )

    if detection is None:
        return answer("not_assessed", "not_assessed", "Complaint detection did not run")
    if not detection.detected:
        return answer("not_applicable", "not_applicable", "No complaint")
    if detection.confidence < params.complaint_confidence and not confirmed_by_person:
        return answer(
            "not_assessed",
            "not_assessed",
            f"Confidence {detection.confidence:.2f} is below {params.complaint_confidence:.2f}: "
            "a QA analyst decides first (BR-009)",
            needs_review=True,
        )

    tz = ZoneInfo(params.timezone)
    log_due = add_business_days(
        interaction.started_at.astimezone(tz).date(), params.log_window, closed
    )
    try:
        case, problem = _find_case(interaction, cases, log_due, as_of, tz)
        if problem:
            return answer("not_assessed", "not_assessed", problem, log_due=log_due)
        if case is None:
            if log_due >= as_of:
                return answer(
                    "not_yet_due", "not_yet_due", f"No case yet; due {log_due}", log_due=log_due
                )
            return answer(
                "breach",
                "not_applicable",
                f"No case for {interaction.customer_id}. LOG_WINDOW closed on {log_due}",
                log_due=log_due,
            )
        opened = _stamp(case, "opened_at", tz)
        acked = _stamp(case, "acknowledged_at", tz)
    except ValueError as e:
        return answer("not_assessed", "not_assessed", f"Case log: {e}", log_due=log_due)

    found = {"case_id": case["case_id"], "logged_at": opened, "log_due": log_due}
    logged = "pass" if opened.date() <= log_due else "breach"
    said = f"{case['case_id']} logged {opened.date()}, due {log_due}"

    if params.first_contact_exempt and case["resolved_first_contact"].strip().lower() == "true":
        return answer(logged, "not_applicable", f"{said}. Resolved on first contact", **found)

    ack_due = add_business_days(opened.date(), params.ack_window, closed)
    found["ack_due"] = ack_due
    if acked and acked.date() <= as_of:
        acknowledged = "pass" if acked.date() <= ack_due else "breach"
        return answer(
            logged,
            acknowledged,
            f"{said}. Acknowledged {acked.date()}, due {ack_due}",
            acknowledged_at=acked,
            **found,
        )
    acknowledged = "not_yet_due" if ack_due >= as_of else "breach"
    return answer(logged, acknowledged, f"{said}. Not acknowledged, due {ack_due}", **found)


def _find_case(x: NormalisedInteraction, cases, log_due: date, as_of: date, tz: ZoneInfo):
    """(case or None, reason we cannot tell or None)."""
    # Only rows that could be this complaint's, so a bad row elsewhere cannot spoil the answer.
    ours = [
        c
        for c in cases
        if c["interaction_id"].strip() == x.interaction_id
        or (not c["interaction_id"].strip() and c["customer_id"].strip() in ("", x.customer_id))
    ]
    known = [c for c in ours if _stamp(c, "opened_at", tz, needed=True).date() <= as_of]

    mine = [c for c in known if c["interaction_id"].strip() == x.interaction_id]
    if mine:
        case = min(mine, key=lambda c: (_stamp(c, "opened_at", tz), c["case_id"]))
        if not case["customer_id"].strip():
            return None, f"{case['case_id']} has no customer ID (OQ-09)"
        if case["customer_id"].strip() != x.customer_id:
            return None, f"{case['case_id']} names another customer, {case['customer_id']}"
        if _stamp(case, "opened_at", tz) < x.started_at:
            return None, f"{case['case_id']} was opened before the contact began"
        return case, None

    loose = [
        c
        for c in known
        if not c["interaction_id"].strip() and _stamp(c, "opened_at", tz) >= x.started_at
    ]
    by_customer = [c for c in loose if c["customer_id"].strip() == x.customer_id]
    if by_customer:
        return min(by_customer, key=lambda c: (_stamp(c, "opened_at", tz), c["case_id"])), None

    # An anonymous case opened in time might be this one. We cannot call that a breach.
    anonymous = [
        c
        for c in loose
        if not c["customer_id"].strip() and _stamp(c, "opened_at", tz).date() <= log_due
    ]
    if anonymous:
        return None, f"{anonymous[0]['case_id']} has no customer or interaction ID (OQ-09)"
    return None, None


def _stamp(case: dict, field: str, tz: ZoneInfo, needed: bool = False) -> datetime | None:
    raw = (case.get(field) or "").strip()
    if not raw:
        if needed:
            raise ValueError(f"{case.get('case_id')} has no {field}")
        return None
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        raise ValueError(f"{case.get('case_id')} {field} has no UTC offset")
    return value.astimezone(tz)
