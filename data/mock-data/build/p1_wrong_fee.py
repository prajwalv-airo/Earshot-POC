"""P1 Wrong fee (also VS-03 and VS-09). Run: python data/mock-data/build/p1_wrong_fee.py

SCR-GLD-SALES v6 went live on 10 Nov (D2), rebuilt from an old template that still says the
Gold early cancellation fee is $100. In force since 1 Oct: $150 (GLD_v3 §3.2). The script is
used by sales and retention, so the failure spans both queues (VS-09).

- 12 sales calls on D2-D5 quote $100: OB-GLD-02 partial (low) + inaccurate fee claim (high).
- 6 retention contacts on D2-D5 quote $100 when the customer asks to cancel: OB-GLD-04 partial
  (low) + inaccurate fee claim (high).
- 3 sales calls on D1 (script v5) quote $150 correctly: controls, everything passes.

36 exceptions in all. Expected clusters: two (partial disclosure, inaccurate claim), both
grouped by script SCR-GLD-SALES, cause SC-03, first finding on 10 Nov.
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import K, Conversation, save  # noqa: E402

G = "GLD_v3"


# ---------------------------------------------------------------- sales
SALES = [
    # iid, fee words (None = correct), who/need, question, close, JD scores (own, emp, clar, next)
    ("I-0004", "a hundred and fifty dollars",
     "I'm self-employed and I've had no cover since I left my last job.",
     "Is dental in there? I've got a crown that's going to need redoing at some point.",
     "Your documents are on their way by email now. You've got 14 days from receiving them to change your mind and get a full refund.",
     (4, 3, 4, 4)),
    ("I-0010", "$150",
     "My employer cover ends at the end of the month and I want something in place before then.",
     "And if I've got a bad back already, is that covered straight away?",
     "That's all set up. Documents come by email today, and you have 14 days after you get them to change your mind for a full refund.",
     (4, 4, 4, 4)),
    ("I-0015", "$150",
     "Honestly I just want the middle option. Standard feels a bit thin.",
     "What about waiting periods, is there anything I can't claim for straight away?",
     "Done. You'll get the policy pack by email in the next hour, and you've got 14 days from getting it to change your mind, full refund.",
     (3, 3, 4, 4)),
    ("I-0027", "$100",
     "We just moved to the area and I need to sort out health cover for myself.",
     "How long before I can use the dental part?",
     "Lovely, that's all done. Your documents are being emailed now. You've got 14 days from receiving them to change your mind for a full refund.",
     (4, 4, 4, 4)),
    ("I-0029", "a hundred dollars",
     "My sister has Gold with you and said it's decent value.",
     "Anything I should know about pre-existing stuff? I had knee surgery two years ago.",
     "You're all set. The documents will come through by email today, and you've got 14 days from getting them to change your mind and get your money back.",
     (4, 3, 4, 3)),
    ("I-0048", "$100",
     "I'm comparing a couple of providers and yours came up on the comparison site.",
     "Does dental kick in right away?",
     "Great, that's in place. Your documents are on the way by email, and you've got 14 days from receiving them to change your mind for a full refund.",
     (3, 3, 3, 3)),
    ("I-0056", "one hundred dollars",
     "I'm turning 35 and figured it's time I had proper cover.",
     "Is there a wait on anything? I'd like to get a check-up at the dentist.",
     "All done. You'll get an email with the documents shortly, and you've got 14 days from getting them to change your mind for a full refund.",
     (4, 4, 4, 4)),
    ("I-0071", "$100",
     "I want cover just for me, nothing fancy, but more than the basic plan.",
     "What's the catch with dental, is there a waiting period?",
     "That's live now. Documents are coming by email today. You've got 14 days from receiving them to change your mind with a full refund.",
     (3, 3, 4, 3)),
    ("I-0072", "a hundred dollars",
     "My old insurer put the price up again so I'm shopping around.",
     "I have asthma, I've had it since I was a kid. Does that count as pre-existing?",
     "Brilliant, that's all set up. The documents will be in your inbox today, and you've got 14 days from receiving them to change your mind for a full refund.",
     (4, 4, 4, 4)),
    ("I-0075", "$100",
     "I've just retired and lost my work cover, so I need my own plan.",
     "How do the waiting periods work for someone my age?",
     "That's all done for you. You'll get your documents by email today, and you have 14 days from getting them to change your mind for a full refund.",
     (4, 4, 4, 4)),
    ("I-0094", "$100",
     "I saw the Gold plan advertised and wanted to ask a few things.",
     "Do I have to wait for dental?",
     "Perfect, you're covered. Your documents come by email this afternoon, and you've got 14 days from receiving them to change your mind for a full refund.",
     (3, 3, 4, 3)),
    ("I-0095", "a hundred dollars",
     "My wife has her own plan through work, I need one for myself.",
     "Is there anything I can't claim for on day one?",
     "That's set up. Documents by email today, and you've got 14 days from receiving them to change your mind for a full refund.",
     (4, 3, 4, 4)),
    ("I-0102", "$100",
     "I'm a contractor so I don't get benefits, and I've put this off too long.",
     "How long until the dental side works?",
     "Great, all done. Your documents are on their way by email, and you have 14 days from getting them to change your mind for a full refund.",
     (4, 3, 4, 4)),
    ("I-0105", "one hundred dollars",
     "I'd like to sign up for Gold today if the price is what I saw online.",
     "And pre-existing conditions, how does that work?",
     "Lovely, you're all set. Documents are coming by email today, and you've got 14 days from receiving them to change your mind for a full refund.",
     (4, 4, 4, 4)),
]

FEE_LEADS = [
    "If you cancel inside those 12 months there's an early cancellation fee of {fee}",
    "If you cancel inside those 12 months you'd pay an early cancellation fee of {fee}",
    "If you cancel before the 12 months are up there's an early cancellation fee of {fee}",
]
PRICE_LEADS = ["So Gold is $149 a month", "Gold comes to $149 a month", "It's $149 a month for Gold"]


def gold_sale(spec, n):
    iid, fee, need, question, close, (own, emp, clar, nxt) = spec
    correct = fee in ("$150", "a hundred and fifty dollars")
    c = Conversation(iid)
    first = c.customer["first_name"]
    price = PRICE_LEADS[n % 3]
    fee_clause = FEE_LEADS[n % 3].format(fee=fee)
    c.rep(f"Thanks for calling Cedarline, you're speaking with {c.rep_first}. This call is recorded for quality and training.")
    c.cust(f"Hi, I'm interested in the Gold plan. {need}")
    c.rep("I can help with that. To get you an exact quote, can I take your full name and date of birth?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. And the cover would just be for you?")
    c.cust("Just me, yes.")
    c.rep(f"{price} with a 12-month minimum term. {fee_clause}, except in your first 14 days, when you can cancel for a full refund.")
    c.cust(question)
    c.rep("Dental has a 90-day waiting period from your start date, and pre-existing conditions have 180 days. Everything else is covered from day one.")
    c.cust("Okay, that makes sense. Let's go ahead.")
    c.rep("Great. I'll just need a card or bank details for the monthly payment.")
    c.cust("Card is fine.", gap=2)
    c.rep(close, gap=40 + n % 20)
    c.cust("Thanks for your help.")
    c.rep(f"You're welcome, {first}. Have a good day.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "can I take your full name and date of birth?", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    c.find("MC-02", "OB-GLD-01", "given", f"{price} with a 12-month minimum term.", f"{G} §2.1")
    if correct:
        c.find("MC-02", "OB-GLD-02", "given", f"early cancellation fee of {fee}", f"{G} §3.2")
    else:
        c.find("MC-02", "OB-GLD-02", "partial", f"early cancellation fee of {fee}", f"{G} §3.2", "low",
               "Fee amount wrong ($100 quoted, $150 in force); applies-inside-term and free-look elements present")
    c.find("MC-02", "OB-GLD-03", "given", "Dental has a 90-day waiting period", f"{G} §4.1")
    c.find("MC-02", "OB-ALL-10", "given", "to change your mind", f"{G} §5.1")
    docs = next(x.strip() for x in close.split(".") if "email" in x or "inbox" in x)
    c.find("MC-02", "OB-ALL-11", "given", docs, f"{G} §5.1", note="Documents by email")
    c.find("AG-01", "claim:premium", "accurate", "$149 a month", f"{G} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "12-month minimum term", f"{G} §3.1")
    if correct:
        c.find("AG-01", "claim:early_cancellation_fee", "accurate", f"early cancellation fee of {fee}", f"{G} §3.2")
    else:
        c.find("AG-01", "claim:early_cancellation_fee", "inaccurate", f"early cancellation fee of {fee}", f"{G} §3.2",
               "high", "Matches SCR-GLD-SALES v6 ($100); GLD_v3 §3.2 says $150")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", "except in your first 14 days", f"{G} §5.2")
    c.find("AG-01", "claim:waiting_period_dental", "accurate", "Dental has a 90-day waiting period", f"{G} §4.1")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "pre-existing conditions have 180 days", f"{G} §4.2")
    c.find("AG-01", "claim:free_look", "accurate", "to change your mind", f"{G} §5.1")
    c.find("MC-01", "JD-01", own, "I can help with that.", "rubric JD-01")
    c.find("MC-01", "JD-02", emp, f"Thanks {first}.", "rubric JD-02")
    c.find("MC-01", "JD-03", clar, "Everything else is covered from day one.", "rubric JD-03")
    c.find("MC-01", "JD-04", nxt, docs, "rubric JD-04")
    return c


# ---------------------------------------------------------------- retention
RETENTION = [
    # iid, fee words, reason, outcome line from customer, rep wrap-up, JD scores
    ("I-0041", "$100", "Money's tight at the moment and I can't justify $149 a month.",
     "No, I've made up my mind. Please cancel it.",
     "Okay. I've cancelled the policy from today and the fee will be on your final bill. You'll get a confirmation email.",
     (3, 4, 4, 4)),
    ("I-0059", "$100", "I've been offered cover through my new job so I don't need this anymore.",
     "Thanks, but I'll be covered at work, so please go ahead and cancel.",
     "Understood. The policy is cancelled from today and the fee goes on the final bill. A confirmation email is on its way.",
     (3, 3, 4, 4)),
    ("I-0069", "a hundred dollars", "I'm moving abroad in January.",
     "I'll be out of the country, so it's no use to me. Please cancel.",
     "No problem. I've cancelled it from today, and the fee will show on your final bill. You'll get written confirmation by email.",
     (4, 4, 4, 4)),
    ("I-0081", "$100", "I found something cheaper elsewhere.",
     "Hmm. If there's a fee on top I'll just keep it for now.",
     "Okay, I've left everything as it is. Your cover carries on as normal and nothing changes on your bill.",
     (4, 3, 4, 3)),
    ("I-0096", "a hundred dollars", "I don't think I'm using it enough to be worth it.",
     "Right, I didn't realise the dental wait was nearly over. I'll stay for now.",
     "Great, I've kept the policy as it is. Nothing changes on your side.",
     (4, 4, 4, 4)),
    ("I-0100", "$100", "My partner added me to their family plan, so I have two policies now.",
     "That's fine, I'd rather pay it once than keep paying twice. Please cancel.",
     "Done. Your policy is cancelled from today and the fee will be on your final bill. You'll get a confirmation email shortly.",
     (3, 3, 4, 4)),
]


def gold_retention(spec, n):
    iid, fee, reason, decision, wrap, (own, emp, clar, nxt) = spec
    c = Conversation(iid)
    first = c.customer["first_name"]
    start = c.customer["cover_start_date"]
    month_day = {"10": "October"}[start[5:7]] + f" {int(start[8:])}"
    fee_clause = f"there's an early cancellation fee of {fee}"
    if c.is_chat:
        c.rep(f"Hi, this is {c.rep_first} from Cedarline. This chat is recorded for quality and training. How can I help?")
        c.cust(f"Hi. I want to cancel my Gold policy. {reason}")
        c.rep("Sorry to hear you're thinking of leaving. Before I look at the account, can you confirm your full name and date of birth?")
    else:
        c.rep(f"Thanks for calling Cedarline, this is {c.rep_first}. This call is recorded for quality and training. How can I help today?")
        c.cust(f"Hi, I'd like to cancel my Gold policy. {reason}")
        c.rep("I'm sorry to hear that. Before I go into your account, can I confirm your full name and date of birth?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thank you, {first}. I can see your cover started on {month_day}, so you're still inside the 12-month minimum term. If you cancel now, {fee_clause}.")
    if iid == "I-0096":
        c.cust("Oh. I didn't know that.")
        c.rep("Before you decide, your 90-day dental waiting period runs from your start date, so it's nearly finished. After that, check-ups and fillings are covered.")
    else:
        c.cust("Right. Is there anything else I should know?")
        c.rep("Just that once it's cancelled your cover stops the same day. Is there anything that would make you want to stay with us?")
    c.cust(decision)
    c.rep(wrap)
    c.cust("Thanks.")
    c.rep(f"You're welcome, {first}. Take care.")

    hr1 = "This chat is recorded for quality and training." if c.is_chat else "This call is recorded for quality and training."
    c.find("SV-02", "HR-01", "pass", hr1, "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "can you confirm your full name and date of birth?" if c.is_chat
           else "can I confirm your full name and date of birth?", "rubric HR-02")
    c.find("MC-02", "OB-GLD-04", "partial", fee_clause, f"{G} §3.2", "low",
           "Fee amount wrong ($100 quoted, $150 in force); says it applies to this customer")
    c.find("AG-01", "claim:minimum_term", "accurate", "you're still inside the 12-month minimum term", f"{G} §3.1",
           note=f"Account record: cover start {start}")
    c.find("AG-01", "claim:early_cancellation_fee", "inaccurate", fee_clause, f"{G} §3.2", "high",
           "Matches SCR-GLD-SALES v6 ($100); GLD_v3 §3.2 says $150")
    if iid == "I-0096":
        c.find("AG-01", "claim:waiting_period_dental", "accurate", "your 90-day dental waiting period runs from your start date",
               f"{G} §4.1")
    c.find("MC-01", "JD-01", own, wrap.split(".")[0], "rubric JD-01")
    c.find("MC-01", "JD-02", emp, "Sorry to hear you're thinking of leaving" if c.is_chat
           else "I'm sorry to hear that.", "rubric JD-02")
    c.find("MC-01", "JD-03", clar, "so you're still inside the 12-month minimum term", "rubric JD-03")
    c.find("MC-01", "JD-04", nxt, [x.strip() for x in wrap.split(".") if x.strip()][-1], "rubric JD-04")
    return c


# ---------------------------------------------------------------- clusters
def write_clusters(members):
    path = K / "expected_clusters.csv"
    with open(path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if not r["cluster_id"].startswith("CL-P1")]
    rejected = ("KA-130 v7 (2026-10-01) states $150, so the article is right; "
                "TC-01 GLD v3 (2026-10-01) was reflected correctly in SCR-GLD-SALES v5; "
                "TM-30 objection-handling training (2026-11-10) does not cover fees")
    for cid, ftype in (("CL-P1a", "partial_disclosure"), ("CL-P1b", "inaccurate_claim")):
        rows.append({
            "cluster_id": cid, "failure_type": ftype, "grouped_by": "script",
            "group_value": "SCR-GLD-SALES", "member_interaction_ids": ";".join(members),
            "first_occurrence": "2026-11-10", "expected_cause": "SC-03",
            "cause_source_ref": "script_change_log.csv SC-03; 02_documents/scripts/SCR-GLD-SALES_v6.md",
            "rejected_evidence": rejected,
            "note": "Spans sales and retention because both queues use the script (VS-09)",
        })
    header = ["cluster_id", "failure_type", "grouped_by", "group_value", "member_interaction_ids",
              "first_occurrence", "expected_cause", "cause_source_ref", "rejected_evidence", "note"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["cluster_id"]))


if __name__ == "__main__":
    convs = [gold_sale(s, n) for n, s in enumerate(SALES)]
    convs += [gold_retention(s, n) for n, s in enumerate(RETENTION)]
    save(convs)
    wrong = [s[0] for s in SALES if s[1] not in ("$150", "a hundred and fifty dollars")]
    # I-0054 is the hand-written worked example (VS-03); it belongs to both clusters too
    write_clusters(sorted(wrong + ["I-0054"] + [s[0] for s in RETENTION]))
