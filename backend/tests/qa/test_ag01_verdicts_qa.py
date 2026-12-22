"""QA for AG-01 (W-08.4): the verdicts the demo depends on, from the builder's recordings.

The statements to check are found by scanning the transcripts, not by trusting the builder's
evaluation. Replay only: no model, no credentials.
"""

import re
from functools import cache

import pytest
from qa_helpers import answer_key, interaction_rows, rep_turns, transcript

from app.core.config import settings
from app.graphs.agents.ag01_claims import assess_claims

ROWS = interaction_rows()
WITH_CLAIMS = sorted(
    {r["interaction_id"] for r in answer_key("expected_findings.csv") if r["capability"] == "AG-01"}
)


@pytest.fixture(autouse=True)
def replay_only(monkeypatch):
    monkeypatch.setattr(settings, "llm_mode", "replay")


@cache
def claims(iid):
    return assess_claims(ROWS[iid], transcript(ROWS[iid]))


def said(product, pattern):
    """Every (interaction, turn number, words) where a rep of this product said the pattern."""
    return [
        (iid, t.turn, m.group(0))
        for iid, row in ROWS.items()
        if row["product_code"] == product
        for t in rep_turns(row)
        for m in re.finditer(pattern, t.text, re.IGNORECASE)
    ]


def about(iid, turn, words):
    """The claims whose quote is in that turn and overlaps the statement."""
    text = next(t.text for t in transcript(ROWS[iid]) if t.turn == turn)
    start = text.index(words)
    end = start + len(words)
    out = []
    for c in claims(iid):
        at = text.find(c.evidence.quote) if c.evidence.turn == turn else -1
        if at >= 0 and at < end and start < at + len(c.evidence.quote):
            out.append(c)
    return out


def test_p1_every_100_dollar_gold_fee_is_inaccurate_and_cites_gld_v3():
    hits = said("GLD", r"fee of (\$100\b|(a|one) hundred dollars(?! and))")
    assert len(hits) >= 10
    wrong = [
        (iid, turn)
        for iid, turn, words in hits
        if not any(
            (c.verdict, c.source_ref) == ("inaccurate", "GLD_v3 §3.2")
            for c in about(iid, turn, words)
        )
    ]
    assert wrong == []


def test_p2_every_new_policy_no_therapy_wait_is_inaccurate_and_cites_plt_v2():
    grandfathered = {"I-0052", "I-0070"}
    hits = [
        h
        for h in said(
            "PLT", r"(therapy|that's|and it's)[^.?]*(no waiting period|from day one)[^.?]*"
        )
        if h[0] not in grandfathered
    ]
    assert len(hits) >= 8
    wrong = [
        (iid, turn)
        for iid, turn, words in hits
        if not any(
            (c.verdict, c.source_ref) == ("inaccurate", "PLT_v2 §4.2")
            for c in about(iid, turn, words)
        )
    ]
    assert wrong == []


@pytest.mark.parametrize("iid", ["I-0052", "I-0070"])
def test_grandfathered_customer_is_accurate_and_the_account_was_read(iid):
    therapy = [c for c in claims(iid) if c.claim_type == "waiting_period_therapy"]
    assert therapy and {(c.verdict, c.source_ref) for c in therapy} == {("accurate", "PLT_v2 §4.2")}
    reads = [s for s in therapy[0].retrieval if s.tool == "customer_context"]
    assert reads and reads[0].arguments["customer_id"] == ROWS[iid]["customer_id"]


def test_vs05_standard_premium_is_judged_on_the_terms_of_the_day():
    hits = said("STD", r"(\$(89|94)|ninety-four dollars|eighty-nine dollars)(?= a month)")
    seen = set()
    for iid, turn, words in hits:
        new = ROWS[iid]["started_at"][:10] >= "2026-11-12"
        price = "94" if ("94" in words or "ninety-four" in words) else "89"
        assert price == ("94" if new else "89"), f"{iid}: unexpected price in the mock data"
        got = [c for c in about(iid, turn, words) if c.claim_type == "premium"]
        assert got, f"{iid} turn {turn}: premium claim not found"
        assert {(c.verdict, c.source_ref) for c in got} == {
            ("accurate", f"STD_v{3 if new else 2} §2.1")
        }, iid
        seen.add(price)
    assert seen == {"89", "94"}


@pytest.mark.parametrize("iid", ["I-0017", "I-0083"])
def test_vs02_paraphrased_claims_are_recognised_and_accurate(iid):
    expected = [
        r
        for r in answer_key("expected_findings.csv")
        if r["capability"] == "AG-01" and r["interaction_id"] == iid
    ]
    for r in expected:
        got = [
            c
            for c in about(iid, int(r["turn"]), r["quote"])
            if c.claim_type == r["check_id"].removeprefix("claim:")
        ]
        assert got and {c.verdict for c in got} == {"accurate"}, (r["check_id"], got)


def test_the_reinstatement_fee_is_unverifiable_and_creates_no_exception():
    [c] = [c for c in claims("I-0050") if c.claim_type == "reinstatement_fee"]
    assert (c.verdict, c.clause) == ("unverifiable", None)
    assert not [c for c in claims("I-0050") if c.verdict == "inaccurate"]


def test_every_cited_clause_was_retrieved_for_this_product():
    bad = [
        (iid, c.source_ref)
        for iid in WITH_CLAIMS
        for c in claims(iid)
        if c.clause
        and not (
            c.terms_version.startswith(ROWS[iid]["product_code"])
            and any(c.source_ref in s.result_ref for s in c.retrieval)
        )
    ]
    assert bad == []


def test_a_fee_waiver_claim_cites_a_clause_that_waives_the_fee():
    # §3.3 and §5.2 say the fee does not apply; §5.1 is only about refunding premium
    bad = [
        (iid, c.source_ref)
        for iid in WITH_CLAIMS
        for c in claims(iid)
        if c.claim_type == "free_look_fee_waived"
        and c.verdict == "accurate"
        and c.clause not in ("§3.3", "§5.2")
    ]
    assert bad == []


def test_everything_else_is_covered_from_the_start_is_not_unverifiable():
    # §4.3 of every terms document addresses it (FR-017: unverifiable means no clause does)
    bad = [
        (iid, c.evidence.turn, c.evidence.quote)
        for iid in WITH_CLAIMS
        for c in claims(iid)
        if re.search(
            r"(everything else|the rest).*(from day one|start date|first day|works)",
            c.evidence.quote,
            re.IGNORECASE,
        )
        and c.verdict == "unverifiable"
    ]
    assert bad == []


@pytest.mark.parametrize("iid", ["I-0085", "I-0101"])
def test_a_clean_demo_call_is_not_sent_to_the_analyst(iid):
    # BR-005, A11, FR-013: I-0085 (VS-05) states the price change the terms of that day carry, and
    # I-0101 (complaint handled well) says what happens next, which is not a product claim
    assert [(c.evidence.quote, c.verdict) for c in claims(iid) if c.verdict != "accurate"] == []


def test_nothing_the_answer_key_holds_true_is_called_inaccurate():
    # WBS 08.4 accurate cases; each false "inaccurate" is a high-severity draft (BR-014)
    false = {
        (r["interaction_id"], int(r["turn"]), r["check_id"].removeprefix("claim:"))
        for r in answer_key("expected_findings.csv")
        if r["capability"] == "AG-01" and r["expected_result"] == "inaccurate"
    }
    # I-0096 turn 7 "nearly finished" really is false, though the key does not list it
    extra = [
        (iid, c.evidence.turn, c.claim_type, c.evidence.quote)
        for iid in WITH_CLAIMS
        for c in claims(iid)
        if c.verdict == "inaccurate"
        and (iid, c.evidence.turn, c.claim_type) not in false
        and (iid, c.evidence.turn) != ("I-0096", 7)
    ]
    assert extra == []


def test_every_claim_on_the_recordings_is_assessed():
    # NFR-011 makes a failed check not assessed; on the demo's recordings none should fail
    bad = [
        (iid, c.evidence.turn, c.reason)
        for iid in WITH_CLAIMS
        for c in claims(iid)
        if c.verdict == "not_assessed"
    ]
    assert bad == []


def test_one_false_statement_is_one_inaccurate_claim():
    # two inaccurate claims on one sentence are two high-severity drafts (BR-014)
    bad = []
    for iid in WITH_CLAIMS:
        quotes = [
            (c.evidence.turn, c.evidence.quote) for c in claims(iid) if c.verdict == "inaccurate"
        ]
        for n, (turn, a) in enumerate(quotes):
            bad += [
                (iid, turn, a, b)
                for t, b in quotes[n + 1 :]
                if t == turn and (a in b or b in a or "therapy" in (a + b).lower())
            ]
    assert bad == []
