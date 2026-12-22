"""SV-03 Obligation resolver. FR-007 to FR-009, BR-003.

Rows from 04_config/obligation_matrix.csv in force on the interaction date, for its product,
channel and type. Complaint and vulnerability rows are added whatever the original type.
Post-sale rows apply only when the disposition is sale (VS-06): otherwise they are listed as not
applicable, so a reviewer sees they were considered.

BR-003, as the expected results read it: a product the matrix does not know, or a sale with no row
of its own, is routed and never passed. A servicing or Standard retention contact has no row
because nothing is owed; it is `nothing_owed` and is scored.

Vulnerability rows restate treatment steps TP-1 to TP-4, so AG-02 judges them once and MC-02 never
sees them (OQ-08).
"""

from datetime import date
from pathlib import Path

from app.schemas.results import ObligationResult
from app.schemas.services import NormalisedInteraction, ObligationResolution, ResolvedObligation
from app.tools.readers import ConfigError, config_rows

TRIGGERS = ("none", "complaint", "vulnerable")
SPOKEN_CONDITIONS = ("customer asks to cancel",)


def obligation_matrix(on: date, data_dir: Path | None = None) -> list[dict]:
    return config_rows("obligation_matrix.csv", "obligation_id", on, data_dir)


def resolve_obligations(
    interaction: NormalisedInteraction,
    matrix: list[dict],
    complaint: bool | None,
    vulnerable: bool | None,
) -> ObligationResolution:
    """`None` for a flag means the check that sets it did not run or awaits a person. Its rows
    are then left out and the flag is named in `unknown_flags`, so SV-05 cannot report a pass."""
    iid = interaction.interaction_id
    if not _covered(interaction, matrix):
        return ObligationResolution(interaction_id=iid, outcome="no_row")

    flags = {"none": True, "complaint": complaint, "vulnerable": vulnerable}
    out = []
    for row in matrix:
        if row["trigger"] not in TRIGGERS:
            raise ConfigError(f"{row['obligation_id']}: unknown trigger {row['trigger']!r}")
        if not _matches(row, interaction) or not flags[row["trigger"]]:
            continue
        owed, reason, condition = _applies(row, interaction)
        out.append(
            ResolvedObligation(
                obligation_id=row["obligation_id"],
                obligation=row["obligation"],
                key_elements=[e.strip() for e in row["key_elements"].split("|") if e.strip()],
                trigger=row["trigger"],
                stage=row["stage"],
                owed=owed,
                reason=reason,
                condition=condition,
                judged_by="AG-02" if row["trigger"] == "vulnerable" else "MC-02",
                source_ref=f"obligation_matrix.csv {row['obligation_id']}",
                version=row["version"],
            )
        )
    return ObligationResolution(
        interaction_id=iid,
        outcome="resolved" if any(o.owed for o in out) else "nothing_owed",
        obligations=out,
        unknown_flags=[f for f in ("complaint", "vulnerable") if flags[f] is None],
    )


def not_applicable_results(resolution: ObligationResolution) -> list[ObligationResult]:
    """Results for the rows that do not apply. MC-02 is not asked about these."""
    return [
        ObligationResult(
            obligation_id=o.obligation_id, status="not_applicable", source_ref=o.source_ref
        )
        for o in resolution.obligations
        if not o.owed
    ]


def _covered(x: NormalisedInteraction, matrix: list[dict]) -> bool:
    own = [r for r in matrix if x.product_code and r["product"] == x.product_code]
    if x.interaction_type == "sale":
        own = [r for r in own if _matches(r, x)]
    return bool(own)


def _matches(row: dict, x: NormalisedInteraction) -> bool:
    return (
        row["product"] in ("any", x.product_code)
        and row["channel"] in ("any", x.channel)
        and row["interaction_type"] in ("any", x.interaction_type)
    )


def _applies(row: dict, x: NormalisedInteraction) -> tuple[bool, str, str | None]:
    when = row["applies_when"]
    if when == "always":
        why = {"none": "Owed on this contact", "complaint": "The customer complained"}
        return True, why.get(row["trigger"], "The customer is vulnerable"), None
    if when.startswith("disposition="):
        wanted = when.removeprefix("disposition=")
        return x.disposition == wanted, f"Disposition is {x.disposition}", None
    if when in SPOKEN_CONDITIONS:
        return True, f"Owed when: {when}", when
    raise ConfigError(f"{row['obligation_id']}: cannot read applies_when {when!r}")
