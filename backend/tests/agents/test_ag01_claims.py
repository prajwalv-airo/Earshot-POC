"""AG-01's code-side guards, with a scripted model that misbehaves on purpose."""

import pytest
from ag01_helpers import interactions, transcript
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.core.replay import ReplayMiss
from app.graphs.agents.ag01_claims import assess_claims

ROW = interactions()["I-0054"]  # Gold, 11 Nov: the rep says the fee is $100, turn 9
TURNS = transcript(ROW)
QUOTE = "an early cancellation fee of a hundred dollars"


class Scripted(BaseChatModel):
    replies: list[AIMessage]
    calls: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        reply = self.replies[self.calls]
        self.calls += 1
        return ChatResult(generations=[ChatGeneration(message=reply)])


def call(name, _id="c1", **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": _id}])


LOOKUP = call("dated_terms", product_code="GLD", claim_words=["cancellation fee"])


def submit(**over):
    claim = {
        "claim_type": "early_cancellation_fee",
        "turn": 9,
        "quote": QUOTE,
        "verdict": "inaccurate",
        "product_code": "GLD",
        "terms_version": "GLD_v3",
        "clause": "§3.2",
    } | over
    return call("submit_claims", "s1", claims=[claim])


def run(*replies, row=ROW):
    return assess_claims(row, TURNS, model=Scripted(replies=list(replies)))


def test_a_good_run_keeps_the_verdict_and_the_trail():
    [c] = run(LOOKUP, call("customer_context", "c2"), submit())
    assert (c.verdict, c.source_ref, c.reason) == ("inaccurate", "GLD_v3 §3.2", "")
    assert [(s.step, s.tool) for s in c.retrieval] == [(1, "dated_terms"), (2, "customer_context")]


def test_date_and_customer_come_from_the_row_whatever_the_model_passes():
    terms = call("dated_terms", product_code="GLD", at="2026-09-01T00:00:00-06:00")
    who = call("customer_context", "c2", customer_id="C-0001", at="2020-01-01T00:00:00")
    [c] = run(terms, who, submit())
    assert c.retrieval[0].arguments["at"] == ROW["started_at"]
    assert c.retrieval[1].arguments["customer_id"] == ROW["customer_id"]
    assert c.terms_version == "GLD_v3"


@pytest.mark.parametrize(
    "over",
    [
        {"quote": "an early cancellation fee of $100"},
        {"quote": "early cancellation fee of a hundred dollar"},
        {"turn": 8},
        {"turn": 99},
        {"clause": "§9.9"},
        {"terms_version": "GLD_v2"},
        {"product_code": "PLT"},
    ],
)
def test_a_claim_that_fails_a_check_is_not_assessed(over):
    [c] = run(LOOKUP, submit(**over))
    assert c.verdict == "not_assessed" and c.reason and c.clause is None
    assert c.evidence.quote in next(t.text for t in TURNS if t.turn == c.evidence.turn)


def test_a_clause_read_only_alongside_the_submit_does_not_count():
    both = AIMessage("", tool_calls=LOOKUP.tool_calls + submit().tool_calls)
    [c] = run(both)
    assert c.verdict == "not_assessed"


@pytest.mark.parametrize(
    "over",
    [{"clause": None}, {"terms_version": None}, {"verdict": "unverifiable"}],
)
def test_no_version_or_clause_is_unverifiable(over):
    [c] = run(LOOKUP, submit(**over))
    assert (c.verdict, c.clause) == ("unverifiable", None)


def test_unverifiable_without_ever_looking_is_not_assessed():
    [c] = run(submit(verdict="unverifiable", clause=None))
    assert c.verdict == "not_assessed"


@pytest.mark.parametrize(
    "replies",
    [
        [LOOKUP] * 20,  # never submits: step limit
        [AIMessage("No claims.")],
        [submit(verdict="probably fine")],
        [submit(claim_type="made_up")],
        [],  # the model call fails
    ],
)
def test_a_run_that_cannot_finish_is_not_assessed_never_empty(replies):
    [c] = run(*replies)
    assert c.verdict == "not_assessed" and c.reason


def test_a_valid_empty_submit_means_no_claims():
    assert run(call("submit_claims", claims=[])) == []


def test_a_missing_recording_is_not_hidden(tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "llm_mode", "replay")
    monkeypatch.setattr(settings, "replay_dir", tmp_path)
    with pytest.raises(ReplayMiss):
        assess_claims(ROW, TURNS)


def test_one_false_statement_listed_twice_is_one_claim():
    claim = submit().tool_calls[0]["args"]["claims"][0]
    again = claim | {"claim_type": "other", "quote": "early cancellation fee"}
    different = claim | {"claim_type": "minimum_term", "quote": "12-month minimum term"}
    out = run(LOOKUP, call("submit_claims", "s1", claims=[again, claim, different]))
    assert [c.claim_type for c in out] == ["early_cancellation_fee", "minimum_term"]


def test_a_recapitalised_quote_is_kept_in_the_turns_own_words():
    [c] = run(LOOKUP, submit(quote="An early cancellation fee of a hundred dollars"))
    assert (c.verdict, c.evidence.quote) == ("inaccurate", QUOTE)
