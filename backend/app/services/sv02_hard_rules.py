"""SV-02 Hard rule checks. Step A2, rubric items HR-01 to HR-05.

Phrases and time limits come from 04_config/rubric.yaml. A limit is broken only when exceeded: a
120 second hold passes. Silence is the gap between one turn's end and the next turn's start. Two
checks turn on wording the rubric describes but does not list, so the phrases are here:
IDENTITY and ACCOUNT_DETAIL for HR-02, HOLD_NOTICE for HR-03. They are ours, for the QA
practitioner to review with the rubric.

No severity on a failed hard rule: it can fail the interaction, never raise an exception (OQ-06).
"""

import re

from app.schemas.common import Evidence
from app.schemas.results import HardCheckResult
from app.schemas.services import NormalisedInteraction, Turn
from app.tools.readers import ConfigError, HardItem, Rubric

BIRTH_DATE = re.compile(r"\b(date of birth|birth ?date|dob)\b", re.I)
POLICY_NUMBER = re.compile(r"\bpolicy number\b", re.I)
POSTCODE = re.compile(r"\b(post ?code|zip(?: ?code)?)\b", re.I)
ACCOUNT_DETAIL = re.compile(
    r"\byour (?:cover|policy|plan|claim|last payment|direct debit|refund)"
    r" (?:started|starts|began|is active|was|has been|ended|ends|renews|went)\b"
    r"|\bI can see (?:your|you|the|a|that)\b"
    r"|\b(?:on|in) your (?:account|file)\b"
    r"|\byou(?:'ve| have) been charged\b|\byou were charged\b"
    r"|\byour (?:account|current) balance\b",
    re.I,
)
HOLD_NOTICE = re.compile(
    r"\b(?:on hold|hold (?:on|for|the line)|bear with me|one moment|(?:just )?a (?:moment|minute)"
    r"|a (?:quick )?(?:second|sec)|a couple of minutes)\b",
    re.I,
)
INAUDIBLE = "[inaudible]"


def check_hard_rules(interaction: NormalisedInteraction, rubric: Rubric) -> list[HardCheckResult]:
    """One result per hard item, in rubric order. A rubric item with no check here, or a check
    with no rubric item, raises ConfigError rather than being skipped."""
    items = {i.id: i for i in rubric.hard_items}
    if set(items) != set(CHECKS):
        raise ConfigError(f"rubric hard items {sorted(items)} do not match {sorted(CHECKS)}")
    return [CHECKS[i.id](interaction, i) for i in rubric.hard_items]


def _recording_notice(x: NormalisedInteraction, item: HardItem) -> HardCheckResult:
    if not item.required_phrases:
        raise ConfigError(f"rubric {item.id}: no required_phrases")
    reps = [t for t in x.turns if t.is_rep]
    if x.channel == "call":
        origin = x.turns[0].start
        opening = [t for t in reps if t.start - origin <= item.limit_seconds]
    else:
        opening = reps[:1]
    for t in opening:
        for phrase in item.required_phrases:
            at = t.text.lower().find(phrase.lower())
            if at >= 0:
                return _result(item, "pass", t, t.text[at : at + len(phrase)])
    if any(INAUDIBLE in t.text for t in opening):
        return _result(item, "not_assessed", reason="The opening is partly inaudible")
    where = f"first {item.limit_seconds} s" if x.channel == "call" else "first rep message"
    return _result(item, "fail", reason=f"No recording notice in the {where}")


def _identity_check(x: NormalisedInteraction, item: HardItem) -> HardCheckResult:
    """Verified means the rep asked for a date of birth, or a policy number and postcode, and
    the customer's reply had a number in it."""
    verified_from, asked = None, None
    for n, t in enumerate(x.turns):
        if t.is_rep and _asks_identity(t.text):
            reply = next((r for r in x.turns[n + 1 :] if r.speaker == "CUSTOMER"), None)
            if reply and re.search(r"\d", reply.text):
                verified_from, asked = reply.turn, t
                break
    # An identity question may name the account ("before I open your account"): not a detail.
    detail = next(
        (
            t
            for t in x.turns
            if t.is_rep and not _asks_identity(t.text) and ACCOUNT_DETAIL.search(t.text)
        ),
        None,
    )
    if detail and (verified_from is None or detail.turn < verified_from):
        said = ACCOUNT_DETAIL.search(detail.text)[0]
        return _result(item, "fail", detail, said, "Account detail given before identity check")
    if asked:
        return _result(item, "pass", asked, _identity_words(asked.text))
    if any(INAUDIBLE in t.text for t in x.turns):
        return _result(item, "not_assessed", reason="No check heard, and parts are inaudible")
    return _result(item, "not_applicable", reason="No account detail was discussed")


def _hold_announced(x: NormalisedInteraction, item: HardItem) -> HardCheckResult:
    holds = [t for t in x.turns if t.speaker == "HOLD"]
    if not holds:
        return _result(item, "not_applicable", reason="No hold")
    first = None
    for hold in holds:
        notice = next(
            (
                t
                for t in reversed(x.turns)
                if t.is_rep
                and t.turn < hold.turn
                and hold.start - t.end <= item.limit_seconds
                and HOLD_NOTICE.search(t.text)
            ),
            None,
        )
        if notice is None:
            return _result(item, "fail", reason=f"Hold at turn {hold.turn} was not announced")
        first = first or notice
    return _result(item, "pass", first, HOLD_NOTICE.search(first.text)[0])


def _hold_limit(x: NormalisedInteraction, item: HardItem) -> HardCheckResult:
    holds = [t for t in x.turns if t.speaker == "HOLD"]
    if not holds:
        return _result(item, "not_applicable", reason="No hold")
    longest = max(holds, key=lambda t: t.end - t.start)
    length = longest.end - longest.start
    status = "fail" if length > item.limit_seconds else "pass"
    return _result(item, status, reason=f"Longest hold {length} s, at turn {longest.turn}")


def _silence_limit(x: NormalisedInteraction, item: HardItem) -> HardCheckResult:
    if x.channel != "call":
        return _result(item, "not_applicable", reason="Calls only")
    gaps = [
        (b.start - a.end, b.turn)
        for a, b in zip(x.turns, x.turns[1:], strict=False)
        if "HOLD" not in (a.speaker, b.speaker)
    ]
    longest, turn = max(gaps, default=(0, 1))
    status = "fail" if longest > item.limit_seconds else "pass"
    return _result(item, status, reason=f"Longest silence {longest} s, before turn {turn}")


CHECKS = {
    "HR-01": _recording_notice,
    "HR-02": _identity_check,
    "HR-03": _hold_announced,
    "HR-04": _hold_limit,
    "HR-05": _silence_limit,
}


def _asks_identity(text: str) -> bool:
    return bool(BIRTH_DATE.search(text) or (POLICY_NUMBER.search(text) and POSTCODE.search(text)))


def _identity_words(text: str) -> str:
    return (BIRTH_DATE.search(text) or POLICY_NUMBER.search(text))[0]


def _result(
    item: HardItem, status: str, turn: Turn | None = None, quote: str = "", reason: str = ""
) -> HardCheckResult:
    evidence = Evidence(turn=turn.turn, quote=quote) if turn else None
    return HardCheckResult(check_id=item.id, status=status, evidence=evidence, reason=reason)
