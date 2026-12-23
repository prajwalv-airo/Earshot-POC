"""Customer context (WBS 07.17, AG-01 and AG-02): the account record, vulnerability markers
flagged active or expired on the interaction date (BR-010), and contacts in the look-back
window (FR-021). Reads the repo files (OQ-33)."""

from datetime import date, datetime, timedelta
from pathlib import Path

from app.schemas.common import RetrievalStep
from app.schemas.tools import Account, Contact, CustomerContextResult, Marker
from app.tools.data import check_id, read_config, read_csv


def customer_context(
    customer_id: str,
    at: datetime,
    lookback_days: int | None = None,
    data_dir: Path | None = None,
) -> CustomerContextResult:
    """OQ-24 readings, both inclusive:
    - A marker applies from `set_on` through `expires_on`: it is active on its expiry date and
      expired the day after. A marker set after the interaction date did not exist yet and is
      left out.
    - The contact window runs from (interaction date - lookback_days) to the interaction date,
      both days included, by the date in each timestamp's own offset. Contacts later than `at`
      are left out when both times carry an offset.
    `lookback_days` defaults to HISTORY_WINDOW.
    """
    check_id(customer_id, "customer_id")
    if not isinstance(at, datetime):
        raise ValueError(f"at must be a datetime: {at!r}")
    if lookback_days is None:
        lookback_days = int(read_config("parameters.yaml", data_dir)["HISTORY_WINDOW"])
    if not isinstance(lookback_days, int) or not 0 <= lookback_days <= 3650:
        raise ValueError(f"lookback_days must be a whole number from 0 to 3650: {lookback_days!r}")
    on = at.date()
    args = {"customer_id": customer_id, "at": at.isoformat(), "lookback_days": str(lookback_days)}

    def result(status, ref, **kw) -> CustomerContextResult:
        return CustomerContextResult(
            status=status,
            customer_id=customer_id,
            on=on,
            lookback_days=lookback_days,
            retrieval=RetrievalStep(
                step=1, tool="customer_context", arguments=args, result_ref=ref
            ),
            **kw,
        )

    row = next(
        (r for r in read_csv("customers.csv", data_dir) if r["customer_id"] == customer_id), None
    )
    if row is None:
        return result("not_found", "customer not found", reason=f"no customer {customer_id}")

    markers = []
    for m in read_csv("vulnerability_markers.csv", data_dir):
        if m["customer_id"] != customer_id:
            continue
        set_on, expires_on = date.fromisoformat(m["set_on"]), date.fromisoformat(m["expires_on"])
        if set_on > on:
            continue
        markers.append(
            Marker(
                marker_id=m["marker_id"],
                marker_type=m["marker_type"],
                set_on=set_on,
                expires_on=expires_on,
                status="active" if on <= expires_on else "expired",
            )
        )

    first = on - timedelta(days=lookback_days)
    contacts = []
    for c in read_csv("contact_history.csv", data_dir):
        if c["customer_id"] != customer_id:
            continue
        when = datetime.fromisoformat(c["contact_at"])
        if not first <= when.date() <= on:
            continue
        if when.tzinfo and at.tzinfo and when > at:
            continue
        contacts.append((when, c))
    contacts.sort(key=lambda p: (p[0], p[1]["contact_id"]))

    ref = f"{row['customer_id']}: {len(markers)} markers, {len(contacts)} contacts"
    return result(
        "found",
        ref,
        account=Account(
            customer_id=customer_id,
            product_code=row["product_code"] or None,
            cover_start_date=row["cover_start_date"] or None,
            terms_version_at_start=row["terms_version_at_start"] or None,
            policy_status=row["policy_status"],
        ),
        markers=markers,
        contacts=[
            Contact(
                **{k: c[k] for k in ("contact_id", "contact_at", "channel", "reason", "summary")}
            )
            for _, c in contacts
        ],
        source_paths=[
            "03_structured/customers.csv",
            "03_structured/vulnerability_markers.csv",
            "03_structured/contact_history.csv",
        ],
    )
