"""SV-06 Clustering. FR-033, FR-034, BR-012.

Groups failures of one type by script, product, shift, queue or rep, within CLUSTER_WINDOW
calendar days ending on `as_of`. CLUSTER_MIN interactions or more form a cluster; exactly
CLUSTER_MIN does. We count interactions, not findings, so one bad call cannot be a pattern.

A failure usually fits several groups: wrong Gold fees share a script, a product and the day
shift. Each failure goes in one cluster only (OQ-07), and which one is decided by arithmetic: take
the grouping least likely to have gathered that many failures by chance, given how many
interactions it holds (the hypergeometric tail), remove its members, and repeat. So a script
behind 18 of its 23 contacts beats a shift that merely holds most of the batch. Same input, same
clusters, and the counts behind each choice are in the report.
"""

from collections import Counter, defaultdict
from datetime import date, timedelta
from fractions import Fraction
from math import comb
from pathlib import Path
from zoneinfo import ZoneInfo

from app.schemas.batch import Cluster
from app.schemas.results import InteractionAssessment
from app.schemas.services import ClusterReport, Failure, NormalisedInteraction
from app.services.failures import compliance_failures, quality_failures
from app.tools.data import read_csv
from app.tools.readers import Parameters

# Order only settles exact ties.
DIMENSIONS = ("script", "product", "shift", "queue", "rep")

Assessed = list[tuple[NormalisedInteraction, InteractionAssessment]]


def script_log(data_dir: Path | None = None) -> list[dict[str, str]]:
    return read_csv("script_change_log.csv", data_dir)


def script_for(interaction: NormalisedInteraction, log: list[dict[str, str]]) -> str | None:
    """The script this contact ran on. No table says, so it is read from the change log: scripts
    are named SCR-<product or area>-<name> and list the queues that use them. A script for the
    product wins over a queue's GENERAL script."""
    used = sorted({r["script_id"] for r in log if interaction.queue in _queues(r)})
    own = [s for s in used if s.split("-")[1] == interaction.product_code]
    general = [s for s in used if s.endswith("-GENERAL")]
    return next(iter(own or general), None)


def build_clusters(
    assessed: Assessed, scripts: list[dict[str, str]], params: Parameters, as_of: date
) -> list[ClusterReport]:
    """`assessed` is every interaction in the batch so far with its assessment, clean ones too:
    they are what a group's failures are measured against."""
    tz = ZoneInfo(params.timezone)
    first_day = as_of - timedelta(days=params.cluster_window - 1)
    population: dict[str, NormalisedInteraction] = {}
    day: dict[str, date] = {}
    failures: dict[str, list[Failure]] = defaultdict(list)
    for x, a in assessed:
        when = x.started_at.astimezone(tz).date()
        if a.status == "routed" or not first_day <= when <= as_of:
            continue
        if x.interaction_id in population:
            raise ValueError(f"{x.interaction_id} appears twice")
        population[x.interaction_id], day[x.interaction_id] = x, when
        for f in compliance_failures(x, a) + quality_failures(x, a, params.low_item_score):
            failures[f.failure_type].append(f)

    reports = []
    for kind in sorted(failures):
        remaining = failures[kind]
        while best := _best_group(remaining, population, scripts, params.cluster_min):
            (dimension, value), members, size = best
            reports.append(
                _report(kind, dimension, value, members, size, population, day, params, as_of)
            )
            taken = {f.interaction_id for f in members}
            remaining = [f for f in remaining if f.interaction_id not in taken]
    return reports


def _best_group(remaining, population, scripts, minimum):
    failing = {f.interaction_id for f in remaining}
    if len(failing) < minimum:
        return None
    # The failing rep is the one who owed it, who after a transfer is not the contact's last rep.
    rep_of = {f.interaction_id: f.rep_id for f in remaining}
    groups: dict[tuple[str, str], set[str]] = defaultdict(set)
    for iid, x in population.items():
        values = {
            "script": script_for(x, scripts),
            "product": x.product_code,
            "shift": x.shift,
            "queue": x.queue,
            "rep": rep_of.get(iid, x.rep_id),
        }
        for dimension, value in values.items():
            if value:
                groups[dimension, value].add(iid)
    ranked = []
    for (dimension, value), inside in groups.items():
        hits = len(inside & failing)
        if hits >= minimum:
            chance = _chance(hits, len(inside), len(failing), len(population))
            ranked.append((chance, -hits, DIMENSIONS.index(dimension), value, dimension))
    if not ranked:
        return None
    *_, value, dimension = min(ranked)
    inside = groups[dimension, value]
    return (dimension, value), [f for f in remaining if f.interaction_id in inside], len(inside)


def _chance(hits: int, group: int, failing: int, population: int) -> Fraction:
    """Probability that `group` interactions drawn at random hold `hits` or more of the failing
    ones. Exact fractions, so ranking never depends on rounding."""
    ways = sum(
        comb(failing, k) * comb(population - failing, group - k)
        for k in range(hits, min(group, failing) + 1)
    )
    return Fraction(ways, comb(population, group))


def _report(kind, dimension, value, members, size, population, day, params, as_of):
    ids = sorted({f.interaction_id for f in members})
    days = Counter(day[i] for i in ids)
    window_start = as_of - timedelta(days=params.cluster_window - 1)
    reps = {f.interaction_id: f.rep_id for f in members}
    return ClusterReport(
        cluster=Cluster(
            # Named by what it groups, so a daily re-run updates the same cluster.
            cluster_id=f"CL-{kind}-{dimension}-{value}",
            failure_type=kind,
            grouped_by=dimension,
            group_value=value,
            member_interaction_ids=ids,
            first_occurrence=min(days),
            last_occurrence=max(days),
        ),
        finding_count=len(members),
        group_size=size,
        by_day={d: days[d] for d in sorted(days)},
        by_rep=_counts(reps[i] for i in ids),
        by_queue=_counts(population[i].queue for i in ids),
        by_product=_counts(population[i].product_code for i in ids),
        window_start=window_start,
        window_end=as_of,
        threshold=params.cluster_min,
    )


def _counts(values) -> dict[str, int]:
    return dict(sorted(Counter(values).items()))


def _queues(row: dict[str, str]) -> list[str]:
    return [q.strip() for q in row["used_by_queues"].split(";")]
