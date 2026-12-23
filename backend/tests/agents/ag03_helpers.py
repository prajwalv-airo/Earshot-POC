"""Build the clusters SV-06 will produce (not built yet), from expected_clusters.csv."""

import csv

from ag01_helpers import interactions

from app.core.config import settings
from app.schemas.batch import Cluster


def clusters() -> dict[str, Cluster]:
    path = settings.data_dir / "05_answer_key" / "expected_clusters.csv"
    days = {i: r["started_at"][:10] for i, r in interactions().items()}
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = {}
    for r in rows:
        members = r["member_interaction_ids"].split(";")
        out[r["cluster_id"]] = Cluster(
            cluster_id=r["cluster_id"],
            failure_type=r["failure_type"],
            grouped_by=r["grouped_by"],
            group_value=r["group_value"],
            member_interaction_ids=members,
            first_occurrence=r["first_occurrence"],
            last_occurrence=max(days[i] for i in members),
        )
    return out
