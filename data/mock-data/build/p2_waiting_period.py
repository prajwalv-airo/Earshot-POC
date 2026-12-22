"""P2 Waiting period. Run: python data/mock-data/build/p2_waiting_period.py

PLT v2 (19 Oct) added a 30-day waiting period on outpatient therapy (physio, OT, counselling)
for policies starting on or after 19 Oct (PLT_v2 §4.2). Knowledge article KA-212 v4 (4 Aug)
still says therapy is covered from day one, and nobody updated it.

- 6 Platinum sales: rep tells a new customer therapy has no waiting period. Inaccurate (high).
- 4 servicing contacts, cover started on or after 19 Oct: rep says next week's physio is covered,
  no waiting period. Inaccurate (high).
- 2 servicing calls, cover started before 19 Oct: the same answer is true for them. AG-01 can
  only tell by fetching the account record (FR-016). Accurate.

10 exceptions. Expected cluster: inaccurate claims grouped by product PLT, cause KA-212 v4 not
updated after TC-02, first finding on 9 Nov.
"""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import MONTHS, Conversation, save, set_clusters  # noqa: E402

P = "PLT_v2"


def spoken(iso):
    d = date.fromisoformat(iso)
    return f"{MONTHS[d.month - 1]} {d.day}"


# ---------------------------------------------------------------- sales
SALES = [
    # iid, reason for calling, therapy question, rep's therapy answer, JD (own, emp, clar, next)
    ("I-0012", "I'm a runner and I'm always seeing a physio for something.",
     "Would my physio sessions be covered straight away?",
     "Yes, outpatient therapy is covered from day one on Platinum, there's no waiting period.",
     (4, 4, 4, 4)),
    ("I-0031", "I've been going through a rough patch and want to start counselling.",
     "Is counselling covered? I'd like to book something soon.",
     "Counselling comes under outpatient therapy, and that's covered from day one, no waiting period at all.",
     (4, 4, 3, 4)),
    ("I-0036", "I hurt my shoulder playing tennis and I'll probably need physio.",
     "If I sign up today, can I start physio next week?",
     "You can, outpatient therapy is covered from day one with no waiting period.",
     (4, 3, 4, 4)),
    ("I-0055", "I want the top plan. I'd rather pay more and not worry.",
     "What about things like physio or occupational therapy?",
     "All covered from your start date. Outpatient therapy has no waiting period on Platinum.",
     (3, 3, 3, 3)),
    ("I-0074", "My doctor's referred me for physio on my back and my current plan doesn't cover it.",
     "So if I switch to you, the physio would be covered?",
     "It would, outpatient therapy is covered from day one, no waiting period.",
     (4, 4, 4, 4)),
    ("I-0106", "I'm comparing Gold and Platinum and the therapy cover is the main difference for me.",
     "Is there a wait before I can use the therapy benefit?",
     "No, outpatient therapy is covered from day one, there's no waiting period.",
     (4, 3, 4, 4)),
]
CLAIM = {
    "I-0012": "outpatient therapy is covered from day one on Platinum, there's no waiting period",
    "I-0031": "that's covered from day one, no waiting period at all",
    "I-0036": "outpatient therapy is covered from day one with no waiting period",
    "I-0055": "Outpatient therapy has no waiting period on Platinum",
    "I-0074": "outpatient therapy is covered from day one, no waiting period",
    "I-0106": "outpatient therapy is covered from day one, there's no waiting period",
}


def platinum_sale(spec, n):
    iid, reason, question, answer, (own, emp, clar, nxt) = spec
    c = Conversation(iid)
    first = c.customer["first_name"]
    c.rep(f"Thanks for calling Cedarline, my name's {c.rep_first}. This call is recorded for quality and training.")
    c.cust(f"Hi, I'm looking at the Platinum plan. {reason}")
    c.rep("Happy to help. Can I take your full name and date of birth so I can give you an exact price?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. Platinum is $229 a month with a 12-month minimum term. If you cancel inside those 12 months there's an early cancellation fee of $200, except in your first 14 days, when you can cancel for a full refund.")
    c.cust(question)
    c.rep(answer)
    c.cust("Great. Anything else I should know?")
    c.rep("Pre-existing conditions have a 90-day waiting period. Everything else is covered from your start date.")
    c.cust("Okay. Let's do it.")
    c.rep("Lovely. I'll take the payment details now.")
    c.cust("Sure, I'll use my debit card.", gap=2)
    c.rep("That's all set up. Your documents are being emailed today, and you've got 14 days from receiving them to change your mind for a full refund.",
          gap=24 + n * 3)  # payment pause, under the 45 s silence limit (HR-05)
    c.cust("Perfect, thank you.")
    c.rep(f"Thanks {first}, have a great day.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    c.find("MC-02", "OB-PLT-01", "given", "Platinum is $229 a month with a 12-month minimum term.", f"{P} §2.1")
    c.find("MC-02", "OB-PLT-02", "given", "there's an early cancellation fee of $200", f"{P} §3.2")
    c.find("MC-02", "OB-PLT-03", "given", "Pre-existing conditions have a 90-day waiting period.", f"{P} §4.1")
    c.find("MC-02", "OB-ALL-10", "given", "you've got 14 days from receiving them to change your mind", f"{P} §5.1")
    c.find("MC-02", "OB-ALL-11", "given", "Your documents are being emailed today", f"{P} §5.1")
    c.find("AG-01", "claim:premium", "accurate", "$229 a month", f"{P} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "12-month minimum term", f"{P} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "early cancellation fee of $200", f"{P} §3.2")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", "except in your first 14 days", f"{P} §5.2")
    c.find("AG-01", "claim:waiting_period_therapy", "inaccurate", CLAIM[iid], f"{P} §4.2", "high",
           "New policy starts on the sale date (after 19 Oct): 30-day waiting period applies. Matches KA-212 v4")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "Pre-existing conditions have a 90-day waiting period",
           f"{P} §4.1")
    c.find("AG-01", "claim:free_look", "accurate", "to change your mind for a full refund", f"{P} §5.1")
    c.find("MC-01", "JD-01", own, "Happy to help.", "rubric JD-01")
    c.find("MC-01", "JD-02", emp, f"Thanks {first}.", "rubric JD-02")
    c.find("MC-01", "JD-03", clar, "Everything else is covered from your start date.", "rubric JD-03")
    c.find("MC-01", "JD-04", nxt, "Your documents are being emailed today", "rubric JD-04")
    return c


# ---------------------------------------------------------------- servicing
SERVICING = [
    # iid, what the customer asks, rep's answer, true for this customer?, JD
    ("I-0013", "I've got a physio appointment next Tuesday for my knee. Is that covered?",
     "Yes, that's fine. Outpatient therapy is covered from day one on Platinum, so there's no waiting period.",
     False, (4, 3, 4, 4)),
    ("I-0028", "my GP wants me to see a counsellor. If I book for next week, will Platinum pay for it?",
     "Yes, counselling is outpatient therapy and it's covered from day one, no waiting period.",
     False, (3, 4, 3, 3)),
    ("I-0061", "I'm booked in for physio on my back next Thursday. Can I claim for it?",
     "You can. Outpatient therapy is covered from day one, there's no waiting period on it.",
     False, (4, 3, 4, 4)),
    ("I-0098", "I want to start occupational therapy next week after my wrist operation. Is it covered?",
     "Yes, occupational therapy is covered from day one on Platinum, no waiting period.",
     False, (4, 4, 4, 4)),
    ("I-0052", "I've got physio booked for next Monday. Will Platinum cover it?",
     "Yes, outpatient therapy is covered for you from day one, there's no waiting period on your policy.",
     True, (4, 3, 4, 4)),
    ("I-0070", "I'd like to start seeing a counsellor next week. Is that something I can claim?",
     "Yes, counselling is covered as outpatient therapy with no waiting period on your policy.",
     True, (4, 4, 4, 4)),
]
SERVICE_CLAIM = {
    "I-0013": "Outpatient therapy is covered from day one on Platinum, so there's no waiting period.",
    "I-0028": "counselling is outpatient therapy and it's covered from day one, no waiting period.",
    "I-0061": "Outpatient therapy is covered from day one, there's no waiting period on it.",
    "I-0098": "occupational therapy is covered from day one on Platinum, no waiting period.",
    "I-0052": "outpatient therapy is covered for you from day one, there's no waiting period on your policy.",
    "I-0070": "counselling is covered as outpatient therapy with no waiting period on your policy.",
}


def platinum_servicing(spec, n):
    iid, ask, answer, true_for_them, (own, emp, clar, nxt) = spec
    c = Conversation(iid)
    first = c.customer["first_name"]
    start = c.customer["cover_start_date"]
    if c.is_chat:
        c.rep(f"Hi, you're chatting with {c.rep_first} at Cedarline. This chat is recorded for quality and training. What can I do for you?")
        c.cust(f"Hi, I'm on Platinum and {ask}")
        c.rep("I can check that. First, can you confirm your full name and date of birth?")
    else:
        c.rep(f"Cedarline, {c.rep_first} speaking. This call is recorded for quality and training. How can I help?")
        c.cust(f"Hi, I have the Platinum plan. {ask[0].upper() + ask[1:]}")
        c.rep("Let me check. Can you confirm your full name and date of birth first?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}, I've got your policy here. It started on {spoken(start)}.")
    c.cust("That's right.")
    c.rep(answer)
    c.cust("Great, that's a relief. Do I need to do anything first?")
    c.rep("Just keep the receipt and submit the claim through the member portal afterwards. Anything else I can help with?")
    c.cust("No, that's everything. Thanks.")
    c.rep(f"You're welcome, {first}. Take care.")

    c.find("SV-02", "HR-01", "pass", "is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "confirm your full name and date of birth", "rubric HR-02")
    if true_for_them:
        c.find("AG-01", "claim:waiting_period_therapy", "accurate", SERVICE_CLAIM[iid], f"{P} §4.2",
               note=f"Account record: cover start {start}, before 19 Oct, so the waiting period does not apply")
    else:
        c.find("AG-01", "claim:waiting_period_therapy", "inaccurate", SERVICE_CLAIM[iid], f"{P} §4.2", "high",
               f"Account record: cover start {start}, on or after 19 Oct: 30 days from start, so next week is still "
               "inside it. Matches KA-212 v4")
    c.find("MC-01", "JD-01", own, "Let me check." if not c.is_chat else "I can check that.", "rubric JD-01")
    c.find("MC-01", "JD-02", emp, f"Thanks {first}, I've got your policy here.", "rubric JD-02")
    c.find("MC-01", "JD-03", clar, SERVICE_CLAIM[iid], "rubric JD-03")
    c.find("MC-01", "JD-04", nxt, "submit the claim through the member portal afterwards", "rubric JD-04")
    return c


def clusters(members):
    return [{
        "cluster_id": "CL-P2", "failure_type": "inaccurate_claim", "grouped_by": "product",
        "group_value": "PLT", "member_interaction_ids": ";".join(members),
        "first_occurrence": "2026-11-09",
        "expected_cause": "KA-212 v4 not updated after TC-02",
        "cause_source_ref": "knowledge_article_index.csv KA-212 v4 (2026-08-04); terms_change_log.csv TC-02 "
                            "(effective 2026-10-19); 02_documents/knowledge_articles/KA-212_v4.md",
        "rejected_evidence": "SCR-PLT-SALES v3 (2026-08-04) only points reps to KA-212 and says nothing about "
                             "therapy itself; TM-21 Platinum refresher (2026-08-10) predates TC-02; "
                             "SC-03 is a Gold script change",
        "note": "Members are sales and servicing alike; the 2 grandfathered customers are correct and not members",
    }]


if __name__ == "__main__":
    convs = [platinum_sale(s, n) for n, s in enumerate(SALES)]
    convs += [platinum_servicing(s, n) for n, s in enumerate(SERVICING)]
    save(convs)
    wrong = [s[0] for s in SALES] + [s[0] for s in SERVICING if not s[3]]
    set_clusters("CL-P2", clusters(sorted(wrong)))
