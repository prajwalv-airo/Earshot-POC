"""Edge cases for SV-01 to SV-07: the ones the WBS asks for (07.3 to 07.15) and the boundaries.

The mock batch has no failed hard rule, no malformed row and no open complaint window, so these
build their own inputs.
"""

from datetime import date, datetime, timedelta

import pytest

from app.schemas import (
    ClaimResult,
    ComplaintResult,
    Decision,
    Evidence,
    HardCheckResult,
    JudgementScore,
    ObligationResult,
    TreatmentStep,
    VulnerabilityResult,
)
from app.schemas.services import ScoreOverride
from app.services.sv01_ingest import ingest_batch, ingest_rows, unscored_assessment
from app.services.sv02_hard_rules import check_hard_rules
from app.services.sv03_obligations import obligation_matrix, resolve_obligations
from app.services.sv04_complaint_handling import (
    add_business_days,
    check_complaint_handling,
    holidays,
)
from app.services.sv05_scoring import apply_overrides, score_interaction
from app.services.sv06_clustering import build_clusters, script_for, script_log
from app.services.sv07_exception_log import ExceptionLog, compile_exceptions, severity_table
from app.tools.data import read_csv
from app.tools.readers import ConfigError, config_rows, parameters, read_text, rubric

DAY = date(2026, 11, 10)
P, R, MATRIX, CLOSED = parameters(), rubric(DAY), obligation_matrix(DAY), holidays()
ROWS = {r["interaction_id"]: r for r in read_csv("interactions.csv")}
BATCH = {x.interaction_id: x for x in ingest_batch().interactions}
EV = Evidence(turn=1, quote="This call is recorded")


def contact(*lines, **changes):
    """An interaction with these (start, end, speaker, words) turns, on I-0004's metadata."""
    turns = [
        {"turn": n, "start": a, "end": b, "speaker": who, "text": text}
        for n, (a, b, who, text) in enumerate(lines, 1)
    ]
    base = BATCH["I-0004"].model_dump() | changes
    return type(BATCH["I-0004"])(**(base | ({"turns": turns} if turns else {})))


# ---------------------------------------------------------------- SV-01


def ingest(**changes):
    return ingest_rows([ROWS["I-0004"] | changes], P)


@pytest.mark.parametrize(
    "changes, code",
    [
        ({"started_at": "09/11/2026 08:48"}, "bad_timestamp"),
        ({"started_at": "2026-11-09T08:48:34"}, "bad_timestamp"),  # no UTC offset
        ({"ended_at": "2026-11-09T08:00:00-06:00"}, "bad_timestamp"),
        ({"transcript_path": "01_transcripts/calls/I-9999.txt"}, "missing_transcript"),
        ({"transcript_path": "../../README.md"}, "missing_transcript"),
        ({"transcript_path": ROWS["I-0010"]["transcript_path"]}, "malformed_transcript"),
        ({"rep_id": "R-01"}, "malformed_transcript"),  # transcript has R-03
        ({"customer_id": ""}, "missing_field"),
        ({"transcript_quality": ""}, "missing_field"),
        ({"transcript_quality": "good"}, "invalid_field"),
        ({"channel": "email"}, "invalid_field"),
    ],
)
def test_a_row_we_cannot_read_becomes_an_issue(changes, code):
    result = ingest(**changes)
    assert result.interactions == []
    assert [i.code for i in result.issues] == [code]
    assert unscored_assessment(result.issues[0]).compliance == "not_assessed"


@pytest.mark.parametrize(
    "changes, reason",
    [
        ({"transcript_quality": "0.69"}, "low_quality"),
        ({"transcript_quality": "0.70"}, None),  # BR-011: exactly on the limit is scored
        ({"product_code": ""}, "no_product_code"),
    ],
)
def test_routing(changes, reason):
    (x,) = ingest(**changes).interactions
    assert x.routed_reason == reason


def test_duplicate_ids():
    row = ROWS["I-0004"]
    assert len(ingest_rows([row, dict(row)], P).interactions) == 1
    clash = ingest_rows([row, row | {"disposition": "no_sale"}], P)
    assert (clash.interactions, clash.issues[0].code) == ([], "duplicate_id")


def test_daily_runs_cover_the_batch_once():
    days = [ingest_batch(date(2026, 11, d)).interactions for d in range(9, 14)]
    ids = [x.interaction_id for day in days for x in day]
    assert sorted(ids) == sorted(BATCH)


def test_reader_stays_inside_the_input_folders():
    for ref in ("05_answer_key/plan.csv", "02_documents/../05_answer_key/plan.csv", "/etc/hosts"):
        with pytest.raises(PermissionError):
            read_text(ref)


# ---------------------------------------------------------------- SV-02

OPEN = (0, 5, "R-03", "Hello, this call is recorded.")
ASK = (10, 14, "R-03", "Can I take your date of birth?")
REPLY = (15, 18, "CUSTOMER", "July 17, 1978.")


def rule(check_id, *lines, **changes):
    results = check_hard_rules(contact(*lines, **changes), R)
    return next(r for r in results if r.check_id == check_id)


@pytest.mark.parametrize(
    "lines, status",
    [
        ([OPEN], "pass"),
        ([(0, 5, "CUSTOMER", "Hi"), (30, 33, "R-03", "This call is recorded.")], "pass"),
        ([(0, 5, "CUSTOMER", "Hi"), (31, 33, "R-03", "This call is recorded.")], "fail"),
        ([(0, 5, "CUSTOMER", "this call is recorded, right?")], "fail"),
        ([(0, 5, "R-03", "Hello, this [inaudible] quality.")], "not_assessed"),
    ],
)
def test_recording_notice(lines, status):
    assert rule("HR-01", *lines).status == status


def test_recording_notice_in_a_chat_is_the_first_rep_message():
    late = [(0, 0, "R-03", "Hello"), (9, 9, "R-03", "This chat is recorded.")]
    assert rule("HR-01", *late, channel="chat").status == "fail"


DETAIL = (20, 25, "R-03", "I can see your cover started on May 2.")


@pytest.mark.parametrize(
    "lines, status",
    [
        ([OPEN, ASK, REPLY, DETAIL], "pass"),
        ([OPEN, (6, 9, "R-03", DETAIL[3]), ASK, REPLY], "fail"),
        ([OPEN, DETAIL], "fail"),
        ([OPEN, ASK, (15, 18, "CUSTOMER", "I'd rather not say."), DETAIL], "fail"),
        ([OPEN, (10, 14, "R-03", "What's your policy number?"), REPLY, DETAIL], "fail"),
        ([OPEN, (10, 14, "R-03", "Policy number and zip code?"), REPLY, DETAIL], "pass"),
        ([OPEN], "not_applicable"),
    ],
)
def test_identity_before_account_detail(lines, status):
    assert rule("HR-02", *lines).status == status


def hold(start, end, words="Can I put you on hold?"):
    return [OPEN, (10, 12, "R-03", words), (start, end, "HOLD", ""), (end, end + 2, "R-03", "Hi")]


@pytest.mark.parametrize(
    "lines, announced, length",
    [
        (hold(27, 147), "pass", "pass"),  # 15 s after the notice, 120 s long
        (hold(28, 149), "fail", "fail"),  # 16 s and 121 s
        (hold(13, 60, "Let me look."), "fail", "pass"),
        ([OPEN], "not_applicable", "not_applicable"),
    ],
)
def test_holds(lines, announced, length):
    assert rule("HR-03", *lines).status == announced
    assert rule("HR-04", *lines).status == length


def test_silence():
    after = lambda s: [OPEN, (5 + s, 60 + s, "CUSTOMER", "Hi")]  # noqa: E731
    assert rule("HR-05", *after(45)).status == "pass"
    assert rule("HR-05", *after(46)).status == "fail"
    assert rule("HR-05", *after(46), channel="chat").status == "not_applicable"
    assert rule("HR-05", *hold(13, 130)).status == "pass"  # a hold is not silence


def test_a_rubric_we_cannot_read_fails_closed():
    no_limit = R.hard_items[3].model_copy(update={"rule": "no long holds"})
    broken = R.model_copy(update={"hard_items": (*R.hard_items[:3], no_limit, R.hard_items[4])})
    with pytest.raises(ConfigError, match="HR-04"):
        check_hard_rules(contact(*hold(13, 60)), broken)
    with pytest.raises(ConfigError, match="do not match"):
        check_hard_rules(contact(OPEN), R.model_copy(update={"hard_items": R.hard_items[:4]}))


# ---------------------------------------------------------------- SV-03


def owed(complaint=False, vulnerable=False, **changes):
    return resolve_obligations(contact(**changes), MATRIX, complaint, vulnerable)


@pytest.mark.parametrize("channel", ["call", "chat"])
@pytest.mark.parametrize(
    "product, kind, count",
    [
        ("STD", "sale", 4),
        ("GLD", "sale", 5),
        ("PLT", "sale", 5),
        ("STD", "retention", 0),
        ("GLD", "retention", 1),
        ("PLT", "retention", 1),
        ("STD", "servicing", 0),
        ("GLD", "servicing", 0),
        ("PLT", "servicing", 0),
    ],
)
def test_every_product_channel_and_type(product, kind, count, channel):
    base = {"product_code": product, "interaction_type": kind, "channel": channel}
    plain = owed(**base)
    assert len(plain.for_mc02) == count
    assert plain.outcome == ("resolved" if count else "nothing_owed")
    # A complaint adds its two rows whatever the type (FR-008).
    assert len(owed(complaint=True, **base).for_mc02) == count + 2
    # Vulnerability rows go to AG-02 only: four on a sale, two otherwise (FR-009, OQ-08).
    both = owed(vulnerable=True, **base)
    assert len(both.for_mc02) == count
    assert len(both.for_ag02) == (4 if kind == "sale" else 2)


def test_a_product_the_matrix_does_not_know_is_routed():
    assert owed(product_code="XYZ").outcome == "no_row"
    assert owed(product_code="XYZ", interaction_type="servicing").outcome == "no_row"


def test_an_unknown_flag_is_named():
    assert owed(complaint=None).unknown_flags == ["complaint"]


def test_a_condition_we_cannot_read_fails_closed():
    row = MATRIX[0] | {"applies_when": "on Tuesdays"}
    with pytest.raises(ConfigError, match="applies_when"):
        resolve_obligations(contact(product_code="STD"), [row], False, False)


# ---------------------------------------------------------------- SV-04

FRIDAY = {"started_at": datetime.fromisoformat("2026-11-13T11:00:00-06:00")}
COMPLAINT = ComplaintResult(detected=True, confidence=0.9, evidence=EV)


def case(opened="2026-11-13T12:00:00-06:00", acked="", **changes):
    row = dict(
        case_id="CS-9001",
        customer_id="C-0004",
        interaction_id="I-0004",
        opened_at=opened,
        category="service",
        acknowledged_at=acked,
        resolved_at="",
        resolved_first_contact="false",
        status="open",
    )
    return row | changes


def handling(*cases, detection=COMPLAINT, as_of=None, confirmed=False, **changes):
    params = P.model_copy(update={"evaluation_date": as_of}) if as_of else P
    x = contact(**(FRIDAY | changes))
    return check_complaint_handling(x, detection, list(cases), params, CLOSED, confirmed)


def outcome(*args, **kwargs):
    h = handling(*args, **kwargs)
    return h.logged, h.acknowledged


@pytest.mark.parametrize(
    "opened, logged",
    [
        ("2026-11-17T23:59:59-06:00", "pass"),  # the window's last day, local time
        ("2026-11-18T05:59:59+00:00", "pass"),  # the same moment, written in UTC
        ("2026-11-18T00:00:00-06:00", "breach"),
        ("2026-11-18T06:00:00+00:00", "breach"),
    ],
)
def test_logging_window_ends_at_local_midnight(opened, logged):
    assert handling(case(opened)).logged == logged


@pytest.mark.parametrize(
    "acked, acknowledged",
    [
        ("2026-11-18T17:00:00-06:00", "pass"),
        ("2026-11-19T09:00:00-06:00", "breach"),
        ("", "breach"),
    ],
)
def test_acknowledgement_window(acked, acknowledged):
    assert outcome(case(acked=acked)) == ("pass", acknowledged)


def test_no_case():
    assert outcome() == ("breach", "not_applicable")
    assert outcome(as_of=date(2026, 11, 18)) == ("breach", "not_applicable")
    # Due on the 17th, so still open when judged on the 17th.
    assert outcome(as_of=date(2026, 11, 17)) == ("not_yet_due", "not_yet_due")


def test_the_log_is_read_as_of_the_evaluation_date():
    late = case("2026-11-17T10:00:00-06:00", acked="2026-11-18T10:00:00-06:00")
    assert outcome(late, as_of=date(2026, 11, 16)) == ("not_yet_due", "not_yet_due")
    assert outcome(late, as_of=date(2026, 11, 17)) == ("pass", "not_yet_due")


def test_which_case_counts():
    loose = {"interaction_id": ""}
    assert handling(case(**loose)).case_id == "CS-9001"  # same customer, opened after
    before = case("2026-08-14T11:00:00-06:00", **loose)
    assert outcome(before) == ("breach", "not_applicable")
    assert outcome(case(interaction_id="I-0010"))[0] == "breach"  # filed for another contact
    twice = handling(case("2026-11-20T09:00:00-06:00", case_id="CS-9002"), case())
    assert (twice.case_id, twice.logged) == ("CS-9001", "pass")


def test_an_ambiguous_log_is_not_a_breach():
    assert outcome(case(customer_id=""))[0] == "not_assessed"  # OQ-09
    assert outcome(case(customer_id="", interaction_id=""))[0] == "not_assessed"
    assert outcome(case(customer_id="C-0099"))[0] == "not_assessed"
    assert outcome(case(opened="yesterday"))[0] == "not_assessed"
    # A bad row about someone else changes nothing.
    other = case(opened="yesterday", customer_id="C-0099", interaction_id="I-0099")
    assert outcome(case(acked="2026-11-16T09:00:00-06:00"), other) == ("pass", "pass")


def test_first_contact_exemption():
    assert outcome(case(resolved_first_contact="true")) == ("pass", "not_applicable")


def test_low_confidence_waits_for_a_person():
    unsure = ComplaintResult(detected=True, confidence=0.74, evidence=EV)
    h = handling(detection=unsure)
    assert (h.logged, h.needs_review) == ("not_assessed", True)
    assert h.merge(unsure).needs_review
    assert outcome(detection=unsure, confirmed=True)[0] == "breach"
    at_limit = ComplaintResult(detected=True, confidence=0.75, evidence=EV)
    assert outcome(detection=at_limit)[0] == "breach"


def test_detection_that_did_not_run():
    assert outcome(detection=None) == ("not_assessed", "not_assessed")


def test_business_days_skip_weekends_and_holidays():
    assert add_business_days(date(2026, 11, 13), 2, CLOSED) == date(2026, 11, 17)
    assert add_business_days(date(2026, 11, 25), 1, CLOSED) == date(2026, 11, 30)
    assert add_business_days(date(2026, 11, 14), 1, CLOSED) == date(2026, 11, 16)


# ---------------------------------------------------------------- SV-05

GOLD = contact(product_code="GLD", interaction_type="retention")
CLEAR = VulnerabilityResult(status="not_vulnerable")
HAPPY = ComplaintResult(detected=False, confidence=0.9)
WRONG = ClaimResult(
    claim_type="early_cancellation_fee",
    evidence=EV,
    verdict="inaccurate",
    terms_version="GLD_v3",
    clause="§3.2",
)


def hard(**changes):
    return [
        HardCheckResult(check_id=i.id, status=changes.get(i.id.replace("-", ""), "pass"))
        for i in R.hard_items
    ]


def judged(*scores):
    return [
        JudgementScore(item_id=i.id, score=s, evidence=EV)
        for i, s in zip(R.judgement_items, scores, strict=False)
    ]


def score(**changes):
    args = {
        "hard_checks": hard(),
        "obligations": [ObligationResult(obligation_id="OB-GLD-04", status="given", evidence=EV)],
        "claims": [],
        "complaint": HAPPY,
        "vulnerability": CLEAR,
        "judgement": judged(5, 5, 5, 5),
        "resolution": resolve_obligations(GOLD, MATRIX, False, False),
    }
    return score_interaction(GOLD, R, **(args | changes))


def test_points():
    b = score(judgement=judged(4, 3, 2, 1), hard_checks=hard(HR05="fail")).breakdown
    assert [line.points for line in b.lines] == [10, 15, 5, 5, 0, 15, 7.5, 3.75, 0]
    assert b.quality_score == 61.2  # 61.25, rounded half to even
    assert b.quality_band == "fail"


def test_a_perfect_score_never_offsets_a_compliance_failure():
    r = score(claims=[WRONG]).assessment
    assert (r.quality_score, r.quality_band, r.compliance) == (100, "pass", "fail")


def test_auto_fail_changes_quality_and_not_compliance():
    r = score(hard_checks=hard(HR01="fail"))
    assert (r.assessment.quality_score, r.assessment.quality_band) == (90, "fail")
    assert (r.assessment.compliance, r.breakdown.auto_failed) == ("pass", ["HR-01"])
    assert score(hard_checks=hard(HR04="fail")).assessment.quality_band == "pass"


@pytest.mark.parametrize(
    "missing",
    ["obligations", "claims", "complaint", "vulnerability"],
)
def test_a_check_that_did_not_run_is_never_a_pass(missing):
    r = score(**{missing: None}).assessment
    assert (r.status, r.compliance) == ("not_assessed", "not_assessed")
    # and a failure we do know about still counts
    if missing != "claims":
        assert score(**{missing: None}, claims=[WRONG]).assessment.compliance == "fail"


def test_an_owed_disclosure_nobody_judged_is_not_assessed():
    r = score(obligations=[])
    assert r.assessment.compliance == "not_assessed"
    assert "OB-GLD-04" in r.breakdown.not_assessed


def test_an_unanswered_treatment_step_is_not_assessed():
    v = VulnerabilityResult(
        status="vulnerable",
        basis=["marker"],
        steps=[TreatmentStep(step_id="TP-1", status="met", evidence=EV)],
    )
    r = score(vulnerability=v, resolution=resolve_obligations(GOLD, MATRIX, False, True))
    assert r.assessment.compliance == "not_assessed"
    assert r.breakdown.not_assessed == ["TP-4"]


@pytest.mark.parametrize("missing", ["hard_checks", "judgement"])
def test_no_quality_score_from_part_of_the_rubric(missing):
    r = score(**{missing: None}).assessment
    assert (r.quality_score, r.quality_band, r.status) == (None, "n_a", "not_assessed")


def test_unverifiable_goes_to_the_qa_analyst_without_failing():
    claim = ClaimResult(claim_type="reinstatement_fee", evidence=EV, verdict="unverifiable")
    r = score(claims=[claim]).assessment
    assert (r.status, r.compliance) == ("review", "pass")


def test_a_routed_interaction_is_not_scored():
    routed = contact(routed_reason="low_quality")
    with pytest.raises(ValueError, match="routed"):
        score_interaction(routed, R, resolve_obligations(routed, MATRIX, False, False), *[None] * 6)


def test_a_changed_formula_stops_scoring():
    changed = R.model_copy(
        update={"scoring": R.scoring | {"judgement_points": "weight * score / 5"}}
    )
    with pytest.raises(ConfigError, match="judgement_points"):
        score_interaction(
            GOLD, changed, resolve_obligations(GOLD, MATRIX, False, False), *[None] * 6
        )


def qa(reason="Recalibrated", role="qa_analyst"):
    at = datetime(2026, 11, 16, 9)
    return Decision(by="Q. Analyst", role=role, at=at, action="override", reason=reason)


def test_override_keeps_the_original_and_leaves_compliance():
    before = score(judgement=judged(1, 5, 5, 5), claims=[WRONG]).breakdown
    after = apply_overrides(before, R, [ScoreOverride(item_id="JD-01", new_score=5, decision=qa())])
    line = next(x for x in after.lines if x.item_id == "JD-01")
    assert (line.result, line.points, line.override.new_score) == ("1", 20, 5)
    assert (after.original_quality_score, after.quality_score) == (80, 100)
    assert after.compliance == "fail"


@pytest.mark.parametrize("decision", [{"reason": " "}, {"role": "team_leader"}])
def test_override_needs_a_qa_analyst_and_a_reason(decision):
    with pytest.raises(ValueError):
        ScoreOverride(item_id="JD-01", new_score=5, decision=qa(**decision))


# ---------------------------------------------------------------- SV-06

SCRIPTS = script_log()


def assessed(n, wrong, **changes):
    """Contact number `n`, with a wrong claim or without."""
    x = GOLD.model_copy(update={"interaction_id": f"I-{n:04d}"} | changes)
    a = score(claims=[WRONG] if wrong else []).assessment
    return x, a.model_copy(update={"interaction_id": x.interaction_id})


def cluster(batch, as_of=date(2026, 11, 13)):
    return build_clusters(batch, SCRIPTS, P, as_of)


def test_threshold():
    clean = [assessed(n, False, product_code="STD") for n in range(50, 60)]
    assert cluster([assessed(n, True) for n in range(4)] + clean) == []
    (c,) = cluster([assessed(n, True) for n in range(5)] + clean)  # exactly CLUSTER_MIN
    assert (c.finding_count, c.group_size, c.by_product) == (5, 5, {"GLD": 5})


def test_window():
    batch = [assessed(n, True) for n in range(5)]  # all on 9 Nov
    assert len(cluster(batch, date(2026, 11, 13))) == 1
    assert cluster(batch, date(2026, 11, 14)) == []
    assert cluster(batch, date(2026, 11, 8)) == []


def test_many_failures_in_one_contact_are_not_a_pattern():
    x, a = assessed(1, True)
    claims = [WRONG.model_copy(update={"claim_type": f"claim_{c}"}) for c in "abcdef"]
    assert cluster([(x, a.model_copy(update={"claims": claims}))]) == []


def test_each_failure_joins_one_cluster_and_order_does_not_matter():
    batch = [assessed(n, True) for n in range(6)]
    batch += [assessed(n, True, product_code="PLT", queue="servicing") for n in range(10, 16)]
    batch += [assessed(n, False, product_code="STD") for n in range(20, 40)]
    found = cluster(batch)
    members = [i for c in found for i in c.cluster.member_interaction_ids]
    assert len(members) == len(set(members)) == 12
    assert cluster(batch[::-1]) == found


def test_script_for():
    def script(product, queue):
        return script_for(contact(product_code=product, queue=queue), SCRIPTS)

    assert script("GLD", "retention") == "SCR-GLD-SALES"
    assert script("GLD", "servicing") == "SCR-SVC-GENERAL"
    assert script("STD", "retention") is None


# ---------------------------------------------------------------- SV-07

SEVERITY = severity_table(DAY)


def wrong_fee(**changes):
    x, a = assessed(4, True)
    quoted = x.text(1)[:20]
    claim = WRONG.model_copy(update={"evidence": Evidence(turn=1, quote=quoted)} | changes)
    return x, a.model_copy(update={"claims": [claim]})


def officer(action, reason="Checked against the clause", role="compliance_officer"):
    at = datetime(2026, 11, 16, 9)
    return Decision(by="C. Officer", role=role, at=at, action=action, reason=reason)


@pytest.fixture
def log():
    log = ExceptionLog()
    log.sync(["I-0004"], compile_exceptions(*wrong_fee(), SEVERITY))
    return log


EX = "EX-0004-claim-early_cancellation_fee"


def test_compile_only_drafts():
    (d,) = compile_exceptions(*wrong_fee(), SEVERITY)
    assert (d.exception_id, d.status, d.severity, d.decision) == (EX, "draft", "high", None)


def test_the_same_claim_twice_is_one_exception():
    x, a = wrong_fee()
    again = a.claims[0].model_copy(update={"evidence": Evidence(turn=7, quote="fee")})
    (d,) = compile_exceptions(x, a.model_copy(update={"claims": [again, *a.claims]}), SEVERITY)
    assert d.finding_turn == 1


def test_a_quote_that_is_not_in_the_transcript_stops_the_compile():
    with pytest.raises(ValueError, match="NFR-003"):
        compile_exceptions(*wrong_fee(evidence=Evidence(turn=1, quote="never said")), SEVERITY)


def test_a_failure_with_no_severity_fails_closed():
    with pytest.raises(ConfigError, match="inaccurate_claim"):
        compile_exceptions(*wrong_fee(), {})


@pytest.mark.parametrize(
    "decision, error",
    [
        (officer("confirm", role="team_leader"), PermissionError),
        (officer("confirm", reason=" "), ValueError),
        (officer("approve"), ValueError),
    ],
)
def test_decisions_that_are_refused(log, decision, error):
    with pytest.raises(error):
        log.decide(EX, decision)
    assert log.get(EX).status == "draft"


@pytest.mark.parametrize("action, status", [("confirm", "confirmed"), ("dismiss", "dismissed")])
def test_a_closed_entry_is_frozen(log, action, status):
    log.decide(EX, officer(action))
    with pytest.raises(ValueError, match="frozen"):
        log.decide(EX, officer("dismiss"))
    assert log.get(EX).status == status


def test_an_escalated_entry_stays_open_and_keeps_its_history(log):
    log.decide(EX, officer("escalate"), severity_override="medium")
    decided = log.decide(EX, officer("confirm"))
    assert (decided.status, decided.severity, decided.severity_override) == (
        "confirmed",
        "high",
        "medium",
    )
    assert [e.to_status for e in log.store.events()] == ["draft", "escalated", "confirmed"]


def test_a_rerun_that_disagrees_adds_a_draft_beside_the_decided_entry(log):
    confirmed = log.decide(EX, officer("confirm"))
    changed = compile_exceptions(*wrong_fee(clause="§3.3"), SEVERITY)
    assert log.sync(["I-0004"], changed).added == [f"{EX}-r2"]
    assert log.get(EX) == confirmed
    assert log.sync(["I-0004"], changed).unchanged == [f"{EX}-r2"]


def test_a_rerun_with_another_quote_does_not_reopen_a_decided_entry(log):
    log.decide(EX, officer("dismiss"))
    x, _ = wrong_fee()
    other = wrong_fee(evidence=Evidence(turn=1, quote=x.text(1)[:10]))
    assert log.sync(["I-0004"], compile_exceptions(*other, SEVERITY)).unchanged == [EX]


def test_an_undecided_draft_follows_the_latest_run(log):
    changed = compile_exceptions(*wrong_fee(clause="§3.3"), SEVERITY)
    assert log.sync(["I-0004"], changed).redrafted == [EX]
    assert log.get(EX).source_ref == "GLD_v3 §3.3"


def test_an_entry_a_rerun_no_longer_supports_is_reported_not_removed(log):
    assert log.sync(["I-0004"], []).not_found_again == [EX]
    assert log.get(EX).status == "draft"
    assert log.sync(["I-0010"], []).not_found_again == []  # not part of that run


# ---------------------------------------------------------------- config versions


def test_config_rows_pick_the_version_in_force(tmp_path):
    (tmp_path / "04_config").mkdir()
    path = tmp_path / "04_config" / "t.csv"
    path.write_text(
        "k,v,version,effective_from\na,1,v1,2026-11-01\na,2,v2,2026-11-12\n", encoding="utf-8"
    )
    on = lambda d: [r["v"] for r in config_rows("t.csv", "k", d, tmp_path)]  # noqa: E731
    assert on(date(2026, 11, 11)) == ["1"]
    assert on(date(2026, 11, 12)) == ["2"]
    with pytest.raises(ConfigError, match="no rows in force"):
        on(date(2026, 10, 1))


def test_a_rubric_from_the_future_is_refused():
    with pytest.raises(ConfigError, match="not in force"):
        rubric(R.effective_from - timedelta(days=1))
