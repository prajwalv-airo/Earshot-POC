"""Checks that a mock data pack holds together and that its labels are right.

It cannot tell whether a transcript reads well or whether a claim really contradicts a
clause. Someone still has to read a sample.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from earshot.inputs import Channel, Interaction, Transcript
from earshot.pack import Pack, Problem, load_pack
from earshot.results import Quote, RouteReason, Verdict, VulnerabilityBasis
from earshot.services import sv01_ingest, sv03_obligations
from earshot.terms import terms_in_force
from earshot.truth import ClusterTruth, InteractionTruth, load_truth


def check_pack(pack_dir: Path) -> list[Problem]:
    if not pack_dir.is_dir():
        return [Problem(str(pack_dir), "folder not found")]
    pack, problems = load_pack(pack_dir)
    truths, clusters = load_truth(pack_dir, problems)
    if pack.parameters is None or pack.rubric is None:
        problems.append(Problem("config", "fix the config files, then run this again"))
        return problems
    _check_references(pack, problems)
    _check_transcripts(pack, problems)
    _check_truth(pack, truths, problems)
    _check_clusters(pack, truths, clusters, problems)
    return problems


def _check_references(pack: Pack, problems: list[Problem]) -> None:
    products = {t.product_code for t in pack.terms}

    def known(value: str | None, options: object, where: str, kind: str) -> None:
        if value is not None and value not in options:  # type: ignore[operator]
            problems.append(Problem(where, f"unknown {kind} {value}"))

    for i in pack.interactions.values():
        where = f"interactions.csv {i.interaction_id}"
        known(i.rep_id, pack.reps, where, "rep")
        known(i.customer_id, pack.customers, where, "customer")
        known(i.product_code, products, where, "product")
        if not pack.parameters.batch_start <= i.started_at.date() <= pack.parameters.batch_end:
            problems.append(Problem(where, f"{i.started_at.date()} is outside the batch dates"))
    for c in pack.customers.values():
        for code in c.products:
            known(code, products, f"customers.csv {c.customer_id}", "product")
    for contact in pack.contacts:
        where = f"contact_history.csv {contact.contact_id}"
        known(contact.customer_id, pack.customers, where, "customer")
    for case in pack.cases:
        known(case.customer_id, pack.customers, f"case_log.csv {case.case_id}", "customer")
    for t in pack.training:
        known(t.rep_id, pack.reps, "training.csv", "rep")
    for article in pack.articles:
        for code in article.product_codes:
            known(code, products, f"article {article.article_id}", "product")
    for row in pack.obligations:
        for code in row.products or []:
            known(code, products, f"obligation {row.obligation_id}", "product")
    for change in pack.terms_changes:
        versions = {t.version: t for t in pack.terms if t.product_code == change.product_code}
        where = f"terms_changes.csv {change.change_id}"
        known(change.from_version, versions, where, "terms version")
        new = versions.get(change.to_version)
        if new is None:
            problems.append(Problem(where, f"no document for version {change.to_version}"))
        elif new.effective_from != change.effective_from:
            problems.append(Problem(where, "effective_from differs from the terms document"))

    _no_repeats([o.obligation_id for o in pack.obligations], "obligation_matrix.yaml", problems)
    _no_repeats(
        [f"{t.product_code} from {t.effective_from}" for t in pack.terms], "terms", problems
    )
    for t in pack.terms:
        where = f"terms {t.product_code} {t.version}"
        _no_repeats([c.section_id for c in t.clauses], where, problems)
        if not t.clauses:
            problems.append(Problem(where, "no clauses; use headings like '## C-1.1 Title'"))


def _no_repeats(values: list[str], where: str, problems: list[Problem]) -> None:
    for value, count in Counter(values).items():
        if count > 1:
            problems.append(Problem(where, f"{value} appears {count} times"))


def _check_transcripts(pack: Pack, problems: list[Problem]) -> None:
    for missing in pack.interactions.keys() - pack.transcripts.keys():
        problems.append(Problem(missing, "no transcript or chat file"))
    for extra in pack.transcripts.keys() - pack.interactions.keys():
        problems.append(Problem(extra, "has a transcript but no row in interactions.csv"))
    for key in sorted(pack.interactions.keys() & pack.transcripts.keys()):
        interaction, transcript = pack.interactions[key], pack.transcripts[key]
        is_call = interaction.channel is Channel.CALL
        folder = "transcripts" if is_call else "chats"
        if not (pack.path / "inputs" / folder / f"{key}.txt").is_file():
            problems.append(Problem(key, f"a {interaction.channel} belongs in inputs/{folder}"))
        if is_call and transcript.quality is None:
            problems.append(Problem(key, "a call needs a quality value"))
        _check_turns(pack, interaction, transcript, problems)


def _check_turns(
    pack: Pack, interaction: Interaction, transcript: Transcript, problems: list[Problem]
) -> None:
    key, turns = interaction.interaction_id, transcript.turns
    if [t.number for t in turns] != list(range(1, len(turns) + 1)):
        problems.append(Problem(key, "turn numbers must run 1, 2, 3 with no gaps"))
    for before, after in zip(turns, turns[1:]):
        if after.start < before.start:
            problems.append(Problem(key, f"turn {after.number} starts before turn {before.number}"))
    for t in turns:
        if t.end < t.start:
            problems.append(Problem(key, f"turn {t.number} ends before it starts"))
        if t.is_rep and t.speaker not in pack.reps:
            problems.append(Problem(key, f"turn {t.number}: unknown rep {t.speaker}"))
    length = (interaction.ended_at - interaction.started_at).total_seconds()
    if turns and turns[-1].end > length:
        problems.append(Problem(key, "the turns run past ended_at in interactions.csv"))
    first_rep = next((t.speaker for t in turns if t.is_rep), None)
    if first_rep != interaction.rep_id:
        problems.append(Problem(key, f"rep_id is {interaction.rep_id} but {first_rep} speaks first"))


def _check_truth(
    pack: Pack, truths: dict[str, InteractionTruth], problems: list[Problem]
) -> None:
    for missing in sorted(pack.interactions.keys() - truths.keys()):
        problems.append(Problem(missing, "no label file in truth/interactions"))
    for extra in sorted(truths.keys() - pack.interactions.keys()):
        problems.append(Problem(extra, "has labels but no row in interactions.csv"))
    for key, truth in truths.items():
        if key in pack.interactions and key in pack.transcripts:
            _check_labels(pack, pack.interactions[key], pack.transcripts[key], truth, problems)


def _check_labels(
    pack: Pack,
    interaction: Interaction,
    transcript: Transcript,
    truth: InteractionTruth,
    problems: list[Problem],
) -> None:
    where = f"labels for {interaction.interaction_id}"
    on = interaction.started_at.date()
    turns = {t.number: t for t in transcript.turns}

    def report(what: str) -> None:
        problems.append(Problem(where, what))

    def check_quote(quote: Quote, by_rep: bool, what: str) -> None:
        turn = turns.get(quote.turn)
        if turn is None:
            report(f"{what}: there is no turn {quote.turn}")
        elif quote.text not in turn.text:
            report(f"{what}: turn {quote.turn} does not contain '{quote.text}'")
        elif turn.is_rep != by_rep:
            report(f"{what}: turn {quote.turn} was spoken by {turn.speaker}")

    expected_route = sv01_ingest.route(interaction, transcript, pack.parameters)
    if expected_route or truth.routed not in (None, RouteReason.NO_MATRIX_ROW):
        if truth.routed is not expected_route:
            report(f"routed is {truth.routed}, but the data says {expected_route}")
        return

    kind = sv01_ingest.interaction_type(interaction)
    if truth.routed is None and truth.interaction_type is not kind:
        report(f"interaction_type is {truth.interaction_type}, but the disposition says {kind}")

    # Obligations: the labels must cover exactly the rows the matrix gives.
    rows = sv03_obligations.resolve(
        pack.obligations,
        product_code=interaction.product_code,
        channel=interaction.channel,
        interaction_type=kind,
        disposition=interaction.disposition,
        complaint=truth.complaint is not None,
        vulnerable=truth.vulnerability is not None,
    )
    if (rows is None) != (truth.routed is RouteReason.NO_MATRIX_ROW):
        report("no_matrix_row must be used when no matrix row applies, and only then")
    if truth.routed:
        return
    owed = {row.obligation_id: row for row in rows or []}
    labelled = [r.obligation_id for r in truth.obligations]
    _no_repeats(labelled, where, problems)
    for missing in sorted(owed.keys() - set(labelled)):
        report(f"obligation {missing} applies but has no label")
    for result in truth.obligations:
        name = result.obligation_id
        if name not in owed:
            report(f"obligation {name} is labelled but does not apply")
            continue
        elements = {e.element_id for e in owed[name].key_elements}
        for unknown in sorted(set(result.missing_elements) - elements):
            report(f"obligation {name} has no key element '{unknown}'")
        if result.quote:
            check_quote(result.quote, True, f"obligation {name}")
        if result.rep_id and result.rep_id not in {t.speaker for t in transcript.turns}:
            report(f"obligation {name}: {result.rep_id} never speaks in this interaction")

    for claim in truth.claims:
        what = f"claim '{claim.quote.text}'"
        check_quote(claim.quote, True, what)
        version = terms_in_force(pack.terms, claim.product_code, on)
        if claim.verdict is Verdict.UNVERIFIABLE:
            continue
        if version is None:
            report(f"{what}: no {claim.product_code} terms on {on}, so it is unverifiable")
        elif version.version != claim.terms_version:
            report(f"{what}: {version.version} was in force on {on}, not {claim.terms_version}")
        elif claim.clause_id not in {c.section_id for c in version.clauses}:
            report(f"{what}: {claim.product_code} {version.version} has no {claim.clause_id}")

    if truth.complaint:
        check_quote(truth.complaint.quote, False, "complaint")

    customer = pack.customers.get(interaction.customer_id)
    marker = customer is not None and customer.marker_active(on)
    vulnerability = truth.vulnerability
    if vulnerability is None:
        if marker:
            report("the customer has an active marker, so vulnerability needs labels (BR-010)")
    else:
        if marker == (vulnerability.basis is VulnerabilityBasis.CUE):
            state = "an active" if marker else "no active"
            report(f"basis is {vulnerability.basis}, but the customer has {state} marker")
        for cue in vulnerability.cues:
            check_quote(cue, False, "vulnerability cue")
        steps = [s.step_id for s in vulnerability.steps]
        if sorted(steps) != sorted(s.section_id for s in pack.policy):
            report("steps must list every step in treatment_policy.md once")

    rules = {r.rule_id for r in pack.rubric.hard_rules if interaction.channel in r.channels}
    if set(truth.hard_rules) != rules:
        report(f"hard_rules must be exactly {sorted(rules)}")
    if set(truth.rubric) != {i.item_id for i in pack.rubric.judgement_items}:
        report("rubric must score every judgement item")
    if any(not 1 <= score <= 5 for score in truth.rubric.values()):
        report("rubric scores run from 1 to 5")


def _check_clusters(
    pack: Pack,
    truths: dict[str, InteractionTruth],
    clusters: list[ClusterTruth],
    problems: list[Problem],
) -> None:
    changed = {c.change_id: c.changed_on for c in pack.script_changes}
    changed |= {c.change_id: c.effective_from for c in pack.terms_changes}
    other_refs = {a.article_id for a in pack.articles} | {t.course_id for t in pack.training}
    for cluster in clusters:
        where = f"clusters.yaml {cluster.cluster_id}"
        for member in cluster.members:
            if member not in truths:
                problems.append(Problem(where, f"unknown interaction {member}"))
        dates = [
            pack.interactions[m].started_at.date()
            for m in cluster.members
            if m in pack.interactions
        ]
        for ref in cluster.cause_refs:
            if ref not in changed and ref not in other_refs:
                problems.append(Problem(where, f"unknown cause {ref}"))
            elif ref in changed and dates and changed[ref] > min(dates):
                problems.append(Problem(where, f"{ref} came after the first finding (BR-013)"))
        if len(cluster.members) < pack.parameters.cluster_min:
            problems.append(Problem(where, "has fewer members than CLUSTER_MIN"))
