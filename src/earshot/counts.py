"""Counts what a pack contains, from its labels, and compares that with targets.yaml."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from earshot.pack import Pack, Problem, load_pack, read_yaml
from earshot.results import (
    ComplaintHandling,
    ObligationOutcome,
    Verdict,
    VulnerabilityBasis,
)
from earshot.truth import InteractionTruth, expected_exceptions, load_truth


def count_pack(pack_dir: Path) -> Counter[str]:
    """Problems are ignored here, so a half-finished pack can still be counted."""
    ignored: list[Problem] = []
    pack, _ = load_pack(pack_dir)
    truths, clusters = load_truth(pack_dir, ignored)
    counts: Counter[str] = Counter()
    counts["interactions"] = len(pack.interactions)
    counts["reps"] = len(pack.reps)
    reps_with_exceptions: set[str] = set()
    for i in pack.interactions.values():
        counts[f"channel:{i.channel}"] += 1
    for truth in truths.values():
        if truth.routed:
            counts[f"routed:{truth.routed}"] += 1
        for o in truth.obligations:
            if o.outcome is not ObligationOutcome.GIVEN:
                counts[f"disclosure_{o.outcome}:{o.obligation_id}"] += 1
        for c in truth.claims:
            if c.verdict is Verdict.INACCURATE:
                counts[f"claim_inaccurate:{c.product_code}"] += 1
            elif c.verdict is Verdict.UNVERIFIABLE:
                counts["claim_unverifiable"] += 1
        if truth.complaint:
            counts["complaints"] += 1
            if truth.complaint.handling is not ComplaintHandling.COMPLIANT:
                counts[f"complaint:{truth.complaint.handling}"] += 1
        if truth.vulnerability:
            counts["vulnerable"] += 1
            if truth.vulnerability.basis is VulnerabilityBasis.MARKER:
                counts["vulnerable_by_marker_only"] += 1
        exceptions = expected_exceptions(truth)
        counts["exceptions"] += len(exceptions)
        counts["treatment_missed"] += exceptions.count("treatment_missed")
        reps_with_exceptions |= _reps_at_fault(pack, truth)
    counts["reps_with_exceptions"] = len(reps_with_exceptions)
    for cluster in clusters:
        counts[f"cluster:{cluster.cluster_id}"] = len(cluster.members)
    return counts


def _reps_at_fault(pack: Pack, truth: InteractionTruth) -> set[str]:
    """Findings belong to the rep who held the turn (BR-017)."""
    interaction = pack.interactions.get(truth.interaction_id)
    transcript = pack.transcripts.get(truth.interaction_id)
    if interaction is None or transcript is None:
        return set()
    speakers = {t.number: t.speaker for t in transcript.turns}
    reps, tied_to_a_turn = set(), 0
    for o in truth.obligations:
        if o.outcome is not ObligationOutcome.GIVEN:
            tied_to_a_turn += 1
            reps.add(o.rep_id or speakers.get(o.quote.turn))
    for c in truth.claims:
        if c.verdict is Verdict.INACCURATE:
            tied_to_a_turn += 1
            reps.add(speakers.get(c.quote.turn))
    if len(expected_exceptions(truth)) > tied_to_a_turn:  # complaint or treatment failure
        reps.add(interaction.rep_id)
    return reps - {None}


def load_targets(pack_dir: Path) -> dict[str, int]:
    path = pack_dir / "targets.yaml"
    return (read_yaml(path, "targets.yaml", []) or {}) if path.is_file() else {}
