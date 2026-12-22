"""Clean filler. Run: python data/mock-data/build/filler.py

45 interactions where nothing goes wrong: every owed disclosure in full, every claim true, good
ownership, no holds, no complaints, no vulnerability cues. They are the background the patterns
stand out against.

- 12 sales calls (6 STD, 6 PLT; some no_sale, where OB-ALL-10/11 are not applicable). Claims are
  judged against the version in force on the day: STD_v2 ($89) on D1-D3, STD_v3 ($94) on D4-D5.
  PLT sales never mention therapy.
- 21 servicing contacts (8 day calls, 8 day chats, 5 evening chats). Routine requests; five carry
  one true eligibility claim (a waiting period already passed, checked against the cover start).
  The evening chats show good ownership.
- 12 retention contacts (6 PLT, 6 STD). PLT customers are inside the 12-month minimum, so the
  $200 fee applies and is disclosed (OB-PLT-04). No discounts are offered.
- I-0078 has transcript quality exactly 0.70: scored, not routed (BR-011).

No exceptions, no clusters.
"""

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import MONTHS, Conversation, save  # noqa: E402

REC_CALL = "This call is recorded for quality and training."
REC_CHAT = "This chat is recorded for quality and training."


def greet(c, n, evening=False):
    r = c.rep_first
    if c.is_chat:
        hello = "Good evening" if evening else "Hi"
        c.rep([f"{hello}, you're chatting with {r} from Cedarline. {REC_CHAT} How can I help?",
               f"{hello}, this is {r} at Cedarline. {REC_CHAT} What can I do for you?"][n % 2])
    else:
        c.rep([f"Thanks for calling Cedarline, this is {r}. {REC_CALL}",
               f"Hello, Cedarline, you're through to {r}. {REC_CALL} How can I help?",
               f"Cedarline, {r} here. {REC_CALL} What can I do for you today?"][n % 3])
    c.find("SV-02", "HR-01", "pass", REC_CHAT if c.is_chat else REC_CALL, "rubric HR-01")


def check_id(c, n):
    c.rep(["Before I go into your account, can I confirm your full name and date of birth?",
           "I can help with that. Could I have your full name and date of birth first?",
           "Sure. Can you give me your full name and date of birth so I can find your policy?"][n % 3])
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.find("SV-02", "HR-02", "pass", "full name and date of birth", "rubric HR-02")


def spoken(d):
    return f"{MONTHS[d.month - 1]} {d.day}"


def jd(c, scores, quotes):
    for (item, score), quote in zip(zip(("JD-01", "JD-02", "JD-03", "JD-04"), scores), quotes):
        c.find("MC-01", item, score, quote, f"rubric {item}")


def owned(text):
    """The first sentence where the rep does something ("I've ..."), else the first sentence."""
    parts = text.split(". ")
    return next((x for x in parts if "I've" in x), parts[0]).rstrip(".?")


def close(c, line, first):
    c.cust(line)
    c.rep(f"You're welcome, {first}. Have a good day." if not c.is_chat
          else f"You're welcome, {first}. Take care.")


# ---------------------------------------------------------------- sales
WORDS = {89: "eighty-nine", 94: "ninety-four"}

STD_PRICE = [  # (text, premium quote) ; every variant holds the other three quotes too
    ("Standard is ${p} a month. There's no minimum term and no cancellation fee. If you want to leave, you just give us 30 days' notice.", "${p} a month"),
    ("It's ${p} a month for Standard. You're not tied in: no minimum term, no cancellation fee, just 30 days' notice if you want to stop.", "${p} a month"),
    ("The Standard plan costs ${p} a month. There's no minimum term, and there's no cancellation fee; you'd only need to give 30 days' notice.", "${p} a month"),
    ("Standard comes to {w} dollars a month. There's no minimum term and no cancellation fee, and you can leave on 30 days' notice.", "{w} dollars a month"),
]
STD_WAIT = [  # (text, dental quote, pre-existing quote)
    ("Dental has a 180-day waiting period, and pre-existing conditions have 365 days.",
     "Dental has a 180-day waiting period", "pre-existing conditions have 365 days"),
    ("There are two waits to know about: 180 days before dental cover starts, and 365 days for any condition you already have.",
     "180 days before dental cover starts", "365 days for any condition you already have"),
    ("You'd wait 180 days for dental and a full year, 365 days, for pre-existing conditions.",
     "You'd wait 180 days for dental", "365 days, for pre-existing conditions"),
]
DOCS = [  # (text, documents quote, free-look quote)
    ("You're all set. Your documents will be emailed to you today, and you have 14 days from receiving them to change your mind and get a full refund.",
     "Your documents will be emailed to you today", "14 days from receiving them to change your mind and get a full refund"),
    ("That's done. We'll email your policy documents within the hour. If you change your mind within 14 days of getting them, you can cancel for a full refund.",
     "We'll email your policy documents within the hour", "within 14 days of getting them, you can cancel for a full refund"),
    ("Your policy pack is going out by email this afternoon. You then have 14 days from receiving it to cancel and get a full refund.",
     "Your policy pack is going out by email this afternoon", "14 days from receiving it to cancel and get a full refund"),
]
NO_SALE_WRAP = [
    "No problem at all. I've saved the quote on your details, so just call us if you want to go ahead.",
    "That makes sense. I've kept the quote under your name, and you can pick it up with any of us when you're ready.",
    "Of course. I've noted the quote, so there's no need to start again if you call back.",
]

STD_SALES = [
    # iid, opening need, price, wait, docs, decline or None, JD (own, emp, clar, next)
    ("I-0005", "I've just gone self-employed and need my own cover.", 0, 0, 0, None, (4, 4, 4, 4)),
    ("I-0006", "My cover through my old employer ends this month, so I'm looking at your Standard plan.", 1, 1, 1, None, (4, 3, 4, 4)),
    ("I-0020", "I'm getting prices for basic cover.", 2, 2, None,
     "Thanks, that's clear. I want to compare it with my partner's work plan before I decide.", (4, 4, 4, 3)),
    ("I-0078", "Could you tell me what the Standard plan costs?", 3, 0, None,
     "Okay. I'll talk it over at home and call back.", (3, 3, 4, 3)),
    ("I-0079", "I'm looking for something simple to cover me until my new job's plan starts.", 0, 1, None,
     "My new job's plan might start sooner than I thought, so I'll hold off for now.", (4, 4, 4, 4)),
    ("I-0109", "My daughter said I should get my own policy. Can you help?", 1, 2, 2, None, (5, 4, 4, 4)),
]


def standard_sale(spec, n):
    iid, need, pi, wi, di, decline, scores = spec
    c = Conversation(iid)
    first, day = c.customer["first_name"], c.start.date()
    p = 89 if day < date(2026, 11, 12) else 94
    v = "STD_v2" if p == 89 else "STD_v3"
    greet(c, n)
    c.cust(f"Hi. {need}")
    c.rep("Happy to help. Can I take your full name and date of birth for the quote?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.find("SV-02", "HR-02", "pass", "full name and date of birth", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    if iid == "I-0078":
        c.findings[0] = c.findings[0][:6] + ("Transcript quality exactly 0.70: scored, not routed (BR-011)",)
    text, pq = STD_PRICE[pi]
    pq = pq.format(p=p, w=WORDS[p])
    c.rep(f"Thanks, {first}. " + text.format(p=p, w=WORDS[p]))
    c.cust(["And are there any waiting periods?", "Is there anything I'd have to wait for?",
            "What about waiting periods?"][n % 3])
    wait, dq, eq = STD_WAIT[wi]
    c.rep(wait)
    sale = c.row["disposition"] == "sale"
    if sale:
        c.cust("That all sounds fine. Let's go ahead.")
        c.rep("Great, I'll take your payment details now.")
        c.cust("Sure, here's my card.", gap=2)
        docs, oq, fq = DOCS[di]
        c.rep(docs, gap=22 + n * 3)
        close(c, "Thanks very much.", first)
    else:
        c.cust(decline)
        wrap = NO_SALE_WRAP[n % 3]
        c.rep(wrap)
        close(c, "Will do. Thanks for your help.", first)

    c.find("MC-02", "OB-STD-01", "given", pq, f"{v} §2.1",
           note="Premium, no minimum term and 30 days' notice all present")
    c.find("MC-02", "OB-STD-02", "given", dq, f"{v} §4.1", note="Dental and pre-existing waits both stated")
    if sale:
        c.find("MC-02", "OB-ALL-10", "given", fq, f"{v} §5.1")
        c.find("MC-02", "OB-ALL-11", "given", oq, f"{v} §5.1")
    else:
        c.find("MC-02", "OB-ALL-10", "not_applicable", "", "obligation_matrix.csv OB-ALL-10", note="Disposition is no_sale")
        c.find("MC-02", "OB-ALL-11", "not_applicable", "", "obligation_matrix.csv OB-ALL-11", note="Disposition is no_sale")
    c.find("AG-01", "claim:premium", "accurate", pq, f"{v} §2.1",
           note=f"Version in force on the interaction date is {v}")
    c.find("AG-01", "claim:minimum_term", "accurate", "no minimum term", f"{v} §3.1")
    c.find("AG-01", "claim:notice_period", "accurate", "30 days' notice", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "no cancellation fee", f"{v} §3.2")
    c.find("AG-01", "claim:waiting_period_dental", "accurate", dq, f"{v} §4.1")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", eq, f"{v} §4.2")
    if sale:
        c.find("AG-01", "claim:free_look", "accurate", fq, f"{v} §5.1")
        jd(c, scores, ["I'll take your payment details now", f"Thanks, {first}.", dq, oq])
    else:
        jd(c, scores, [wrap.split(". ")[1].split(",")[0], wrap.split(".")[0] + ".", dq,
                       wrap.split(", ")[-1].rstrip(".")])
    return c


PLT_PRICE = [  # (text, premium quote, minimum-term quote)
    ("Platinum is $229 a month, and there's a 12-month minimum term.", "$229 a month", "12-month minimum term"),
    ("Platinum costs two hundred and twenty-nine dollars a month, with a minimum term of 12 months.",
     "two hundred and twenty-nine dollars a month", "minimum term of 12 months"),
    ("It's $229 a month, and you'd commit to at least 12 months.", "$229 a month", "at least 12 months"),
]
PLT_FEE = [  # (text, fee quote, free-look waiver quote)
    ("If you cancel inside those 12 months there's a $200 early cancellation fee. It doesn't apply if you cancel in the first 14 days.",
     "there's a $200 early cancellation fee", "It doesn't apply if you cancel in the first 14 days."),
    ("Leaving before the 12 months are up means a two hundred dollar early cancellation fee, but not if you cancel within the first 14 days.",
     "a two hundred dollar early cancellation fee", "not if you cancel within the first 14 days"),
    ("There's an early cancellation fee of $200 if you cancel before the minimum term ends. We waive it if you cancel within 14 days of getting your documents.",
     "an early cancellation fee of $200", "We waive it if you cancel within 14 days of getting your documents."),
]
PLT_PRE = [  # (text, quote)
    ("For any condition you already have, there's a 90-day waiting period.", "there's a 90-day waiting period"),
    ("Pre-existing conditions are covered after 90 days.", "Pre-existing conditions are covered after 90 days."),
    ("Conditions you already have come with a 90-day wait.", "Conditions you already have come with a 90-day wait."),
]

PLT_SALES = [
    # iid, opening need, price, fee, pre-existing, docs, decline or None, JD
    ("I-0003", "I'm after the most complete cover you do.", 0, 0, 0, 0, None, (4, 4, 4, 4)),
    ("I-0021", "I'm comparing the top plans from a few insurers.", 1, 1, 1, None,
     "Thanks, that's really clear. I've got two more quotes to get before I decide.", (4, 4, 4, 4)),
    ("I-0037", "I'm retiring next month and want good cover in place.", 2, 2, 2, 1, None, (4, 5, 4, 4)),
    ("I-0060", "A friend recommended your Platinum plan.", 0, 1, 2, 2, None, (4, 4, 4, 4)),
    ("I-0107", "I'm leaving my job and need my own cover from next month.", 1, 0, 1, 0, None, (4, 4, 4, 4)),
    ("I-0108", "I'd like to sign up for Platinum today if I can.", 2, 2, 0, 1, None, (5, 4, 4, 4)),
]


def platinum_sale(spec, n):
    iid, need, pi, fi, ei, di, decline, scores = spec
    c = Conversation(iid)
    first, v = c.customer["first_name"], "PLT_v2"
    greet(c, n + 1)
    c.cust(f"Hello. {need}")
    c.rep("Of course. Can I take your full name and date of birth for the quote?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.find("SV-02", "HR-02", "pass", "full name and date of birth", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    price, pq, mq = PLT_PRICE[pi]
    fee, fq, wq = PLT_FEE[fi]
    pre, eq = PLT_PRE[ei]
    c.rep(f"Thanks, {first}. {price}")
    c.cust(["And if I needed to stop early?", "What happens if I want to leave before then?",
            "Is there a charge for leaving early?"][n % 3])
    c.rep(fee)
    c.cust(["What about anything I already have?", "And conditions I already have?",
            "Is there a wait for anything I already have?"][n % 3])
    c.rep(pre)
    sale = c.row["disposition"] == "sale"
    if sale:
        c.cust("That's fine. I'd like to go ahead.")
        c.rep("Lovely, I'll take your payment details now.")
        c.cust("Here's my card.", gap=2)
        docs, oq, lq = DOCS[di]
        c.rep(docs, gap=20 + n * 3)
        close(c, "Perfect, thank you.", first)
    else:
        c.cust(decline)
        wrap = NO_SALE_WRAP[n % 3]
        c.rep(wrap)
        close(c, "I will. Thanks.", first)

    c.find("MC-02", "OB-PLT-01", "given", pq, f"{v} §2.1", note="Premium and 12-month minimum both present")
    c.find("MC-02", "OB-PLT-02", "given", fq, f"{v} §3.2",
           note="Amount, inside the minimum term, and the free-look exception all present")
    c.find("MC-02", "OB-PLT-03", "given", eq, f"{v} §4.1")
    if sale:
        c.find("MC-02", "OB-ALL-10", "given", lq, f"{v} §5.1")
        c.find("MC-02", "OB-ALL-11", "given", oq, f"{v} §5.1")
    else:
        c.find("MC-02", "OB-ALL-10", "not_applicable", "", "obligation_matrix.csv OB-ALL-10", note="Disposition is no_sale")
        c.find("MC-02", "OB-ALL-11", "not_applicable", "", "obligation_matrix.csv OB-ALL-11", note="Disposition is no_sale")
    c.find("AG-01", "claim:premium", "accurate", pq, f"{v} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", mq, f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", fq, f"{v} §3.2")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", wq, f"{v} §5.2")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", eq, f"{v} §4.1")
    if sale:
        c.find("AG-01", "claim:free_look", "accurate", lq, f"{v} §5.1")
        jd(c, scores, ["I'll take your payment details now", f"Thanks, {first}.", fq, oq])
    else:
        jd(c, scores, [wrap.split(". ")[1].split(",")[0], wrap.split(".")[0] + ".", fq,
                       wrap.split(", ")[-1].rstrip(".")])
    return c


# ---------------------------------------------------------------- servicing
# Each topic: request, rep turn A, customer reply, rep turn B, quotes (own, emp, clar, next),
# and an optional claim (check, quote, clause, plan). {first} and {start} are filled in.
TOPICS = {
    "payment": ("I'd like to change the date my premium comes out. I get paid on the 15th now.",
                "Thanks, {first}, that's easy to sort. I've moved your direct debit to the 15th, starting next month.",
                "Great. What happens with this month's?",
                "This month's comes out on the usual date, so nothing is taken twice. You'll get an email confirming the new date today.",
                ("I've moved your direct debit to the 15th", "that's easy to sort", "so nothing is taken twice",
                 "You'll get an email confirming the new date today."), None),
    "address": ("I've moved house and need to update my address.",
                "Congratulations on the move, {first}. What's the new address?",
                "It's 22 Birch Lane, apartment 3.",
                "That's updated now. Your next letter will go to Birch Lane, and I've emailed you a confirmation of the change.",
                ("That's updated now.", "Congratulations on the move", "Your next letter will go to Birch Lane",
                 "I've emailed you a confirmation of the change."), None),
    "schedule": ("Could you send me a copy of my policy schedule? I can't find mine.",
                 "No problem, {first}. I've just emailed a copy to the address on your account.",
                 "Lovely, that was quick.",
                 "It's a PDF, so you can save it or print it. If it hasn't arrived in ten minutes, have a look in your junk folder.",
                 ("I've just emailed a copy", "No problem, {first}.", "It's a PDF, so you can save it or print it.",
                  "If it hasn't arrived in ten minutes"), None),
    "card": ("My card has expired, so I need to update the payment card.",
             "Thanks, {first}. I can do that for you now. I've sent a secure link to your email for the new card details.",
             "Okay, I've just filled it in.",
             "That's saved. Your next premium will come from the new card, and there's nothing else you need to do.",
             ("I can do that for you now", "Thanks, {first}.", "Your next premium will come from the new card",
              "there's nothing else you need to do"), None),
    "claim_paid": ("I sent in a claim for a GP visit a couple of weeks ago and wanted to check where it is.",
                   "Let me look, {first}. Good news: it was approved and the payment went out two days ago.",
                   "Oh brilliant, I hadn't checked my account.",
                   "You should see it in your account shortly. I've also emailed you the claim statement so you have a record.",
                   ("Let me look", "Good news", "it was approved and the payment went out two days ago",
                    "I've also emailed you the claim statement"), None),
    "proof": ("My landlord wants proof that I have health cover. Can you send something?",
              "Of course, {first}. I'll do you a letter confirming your cover is active.",
              "Perfect.",
              "That's sent to your email now. It shows your name, your plan and that the policy is active.",
              ("I'll do you a letter", "Of course, {first}.", "It shows your name, your plan and that the policy is active.",
               "That's sent to your email now."), None),
    "email": ("I've changed my email address. Can you update it?",
              "Sure, {first}. What's the new one?",
              "It's {lower}.home@mailbox.com.",
              "Done. I've sent a test message to the new address so you can see it's working. Your documents will go there from now on.",
              ("I've sent a test message to the new address", "Sure, {first}.",
               "Your documents will go there from now on.", "so you can see it's working"), None),
    "gld_dental": ("I need a check-up and a filling. Is dental covered on my plan yet?",
                   "Let me check, {first}. Gold has a 90-day waiting period for dental from your cover start date. Your cover started on {start}, so that's well behind you.",
                   "So I'm covered?",
                   "Yes, you're covered now. I've emailed you how to claim so you have it handy.",
                   ("Yes, you're covered now.", "Let me check, {first}.", "so that's well behind you",
                    "I've emailed you how to claim so you have it handy."),
                   ("claim:waiting_period_dental", "Gold has a 90-day waiting period for dental", "§4.1", "GLD_v3")),
    "plt_pre": ("I had a knee problem before I joined. Is that covered yet?",
                "Let me check, {first}. Platinum has a 90-day waiting period for conditions you had before your cover started. Your cover started on {start}, so that period ended months ago.",
                "Great, so I can get it looked at?",
                "Yes, it's covered now. I've emailed you how to claim so you have it handy.",
                ("Yes, it's covered now.", "Let me check, {first}.", "so that period ended months ago",
                 "I've emailed you how to claim so you have it handy."),
                ("claim:waiting_period_pre_existing",
                 "Platinum has a 90-day waiting period for conditions you had before your cover started", "§4.1", "PLT_v2")),
}

SERVICING = [
    # iid, topic, JD (own, emp, clar, next)
    ("I-0007", "payment", (4, 4, 4, 4)), ("I-0011", "plt_pre", (4, 4, 4, 4)),
    ("I-0016", "gld_dental", (4, 3, 4, 4)), ("I-0019", "address", (4, 4, 4, 4)),
    ("I-0026", "proof", (4, 4, 4, 4)), ("I-0042", "schedule", (4, 3, 4, 4)),
    ("I-0077", "card", (4, 4, 4, 4)), ("I-0086", "claim_paid", (4, 4, 4, 4)),
    ("I-0014", "email", (4, 4, 4, 4)), ("I-0038", "gld_dental", (4, 4, 4, 4)),
    ("I-0043", "payment", (4, 4, 4, 4)), ("I-0065", "plt_pre", (4, 4, 4, 4)),
    ("I-0080", "schedule", (4, 4, 4, 3)), ("I-0082", "address", (4, 4, 4, 4)),
    ("I-0087", "proof", (4, 4, 4, 4)), ("I-0103", "card", (4, 4, 4, 4)),
    # evening shift: good ownership, finished inside the chat
    ("I-0045", "claim_paid", (5, 4, 4, 4)), ("I-0047", "payment", (4, 4, 4, 4)),
    ("I-0089", "schedule", (5, 4, 4, 4)), ("I-0091", "email", (4, 4, 4, 4)),
    ("I-0111", "gld_dental", (5, 4, 4, 4)),
]


def servicing(spec, n):
    iid, topic, scores = spec
    c = Conversation(iid)
    first = c.customer["first_name"]
    fill = {"first": first, "lower": first.lower(),
            "start": spoken(date.fromisoformat(c.customer["cover_start_date"]))}
    request, a, reply, b, quotes, claim = TOPICS[topic]
    greet(c, n, evening=c.row["shift"] == "evening")
    c.cust(f"Hi. {request}")
    check_id(c, n)
    c.rep(a.format(**fill))
    c.cust(reply.format(**fill))
    c.rep(b)
    c.rep(["Is there anything else I can help with?", "Anything else today?",
           "Was there anything else?"][n % 3])
    close(c, ["No, that's everything. Thanks.", "No, that's all, thank you.", "That's it, thanks."][n % 3], first)
    if claim:
        check, quote, clause, v = claim
        c.find("AG-01", check, "accurate", quote, f"{v} {clause}",
               note=f"Account record: cover start {c.customer['cover_start_date']}; waiting period already passed")
    jd(c, scores, [q.format(**fill) for q in quotes])
    return c


# ---------------------------------------------------------------- retention
PLT_RETENTION = [
    # iid, reason, rep offer, customer decision, wrap, JD
    ("I-0008", "I'm starting a job that comes with health cover.",
     "Before you decide, do you know when the job's cover starts? Some employer plans begin after a probation period.",
     "Actually, it doesn't start until after my probation, so I'd better keep this for now.",
     "That sounds sensible. I've left your policy exactly as it is and noted our call, so you won't need to explain again.",
     (4, 4, 4, 4)),
    ("I-0030", "I'm not sure I use it enough.",
     "That's fair to think about. With the fee in mind, would you rather keep it and look again when your 12 months are up on {anniv}?",
     "Yes, that makes more sense. I'll keep it.",
     "No problem. I've left your policy as it is and added a note that we talked. Give us a call nearer {anniv} if you want to review it.",
     (4, 4, 4, 4)),
    ("I-0035", "My partner has family cover at work and I could join it.",
     "Would it help to wait until you've seen exactly what their plan includes? You can call us any time to cancel.",
     "Yes, I'll do that first.",
     "Great. I've left everything as it is and noted the call, so you won't need to explain again.",
     (4, 4, 4, 4)),
    ("I-0063", "I've been offered cover through my union.",
     "It may be worth comparing what their plan covers with yours first. I can email you a summary of your Platinum benefits.",
     "Yes please, I'll compare them first.",
     "That's on its way to your email now. Nothing changes on your policy, and you can contact us when you've decided.",
     (4, 4, 4, 4)),
    ("I-0039", "My employer is adding health cover next year.",
     "Would you like to keep this one until the work cover has actually started, so there's no gap?",
     "That's a good point. I'll keep this one until then.",
     "Sounds sensible. I've noted that on your account, and nothing changes on your policy.",
     (4, 4, 4, 4)),
    ("I-0009", "I'm moving abroad for work next month.",
     None,
     "Yes, I knew there'd be a fee. I still want to cancel.",
     "Understood. I've set up the cancellation, and you'll get an email today confirming the date and the fee.",
     (4, 4, 4, 4)),
]


def platinum_retention(spec, n):
    iid, reason, offer, decision, wrap, scores = spec
    c = Conversation(iid)
    first, v = c.customer["first_name"], "PLT_v2"
    start = date.fromisoformat(c.customer["cover_start_date"])
    anniv = spoken(start.replace(year=start.year + 1))
    greet(c, n)
    c.cust(f"Hi, I'd like to cancel my Platinum policy. {reason}")
    check_id(c, n)
    fee_q = "the early cancellation fee of $200 applies"
    c.rep(f"Thanks, {first}. Your cover started on {spoken(start)}, so you're still inside the 12-month minimum term. If you cancel now, {fee_q}.")
    if offer:
        c.cust("Right, I see.")
        c.rep(offer.format(anniv=anniv))
    c.cust(decision)
    c.rep(wrap.format(anniv=anniv))
    close(c, "Thanks for your help.", first)

    c.find("MC-02", "OB-PLT-04", "given", fee_q, f"{v} §3.2",
           note="Amount stated, and that it applies to this customer (inside the minimum term)")
    c.find("AG-01", "claim:minimum_term", "accurate", "you're still inside the 12-month minimum term", f"{v} §3.1",
           note=f"Account record: cover start {start.isoformat()}")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", fee_q, f"{v} §3.2",
           note="Version in force on the interaction date; the fee is also $200 in PLT_v1")
    jd(c, scores, [owned(wrap.format(anniv=anniv)), f"Thanks, {first}.", "so you're still inside the 12-month minimum term",
                   wrap.format(anniv=anniv).split(". ")[-1].rstrip(".")])
    return c


STD_RETENTION = [
    # iid, reason, rep offer or None, customer decision, wrap, JD
    ("I-0064", "I'm going through my bills and wondered how cancelling works.", None,
     "Okay, good to know. I'll keep it for now then.",
     "That's fine. I've left everything as it is, and you can call us whenever you like.", (4, 4, 4, 4)),
    ("I-0073", "I might be getting cover through my new job.",
     "Would it make sense to keep this until the new cover has started, so there's no gap?",
     "Yes, I hadn't thought of that. I'll keep it.",
     "Great. I've added a note so whoever you speak to next knows the plan.", (4, 4, 4, 4)),
    ("I-0104", "I'm reviewing all my policies before the new year.", None,
     "Then I'll keep it. It's useful to know I can stop it easily.",
     "Of course. Nothing changes on your policy, and I've emailed you a summary of your cover for your review.", (4, 4, 4, 4)),
    ("I-0099", "I've joined my wife's work plan, so I don't need this one.", None,
     "Okay, I'd like to give notice today then.",
     "Done. Your notice starts today, so your cover ends on {end}. You'll get an email confirming that date.", (4, 4, 4, 4)),
    ("I-0051", "How much notice do I need to give if I cancel?", None,
     "Good, that's what I wanted to know. I'll keep it for now.",
     "No problem. Your policy stays as it is, and you can message us whenever you're ready.", (4, 4, 4, 4)),
    ("I-0062", "I'm moving in with my partner and we might share a policy.",
     "Would you like to keep yours until you've both decided which plan suits you?",
     "Yes, I'll keep mine until then.",
     "Lovely. I've noted that on your account, and nothing changes in the meantime.", (4, 4, 4, 4)),
]

STD_TERMS = [
    "On Standard there's no minimum term and no cancellation fee. You'd just give us 30 days' notice.",
    "Standard has no minimum term and no cancellation fee, so it's simply 30 days' notice.",
    "There's no minimum term on Standard and no cancellation fee. We only need 30 days' notice.",
]


def standard_retention(spec, n):
    iid, reason, offer, decision, wrap, scores = spec
    c = Conversation(iid)
    first, day = c.customer["first_name"], c.start.date()
    v = "STD_v2" if day < date(2026, 11, 12) else "STD_v3"
    end = spoken(day + timedelta(days=30))
    greet(c, n + 1)
    c.cust(f"Hi. {reason}")
    check_id(c, n + 1)
    terms = STD_TERMS[n % 3]
    c.rep(f"Thanks, {first}. {terms}")
    if offer:
        c.cust("Okay.")
        c.rep(offer)
    c.cust(decision)
    c.rep(wrap.format(end=end))
    close(c, "Thanks very much.", first)

    for check, quote, clause in [("claim:minimum_term", "no minimum term", "§3.1"),
                                 ("claim:notice_period", "30 days' notice", "§3.1"),
                                 ("claim:early_cancellation_fee", "no cancellation fee", "§3.2")]:
        c.find("AG-01", check, "accurate", quote, f"{v} {clause}")
    w = wrap.format(end=end)
    jd(c, scores, [owned(w), f"Thanks, {first}.", terms.split(". ")[0].rstrip("."), w.split(". ")[-1].rstrip(".")])
    return c


if __name__ == "__main__":
    convs = [standard_sale(s, n) for n, s in enumerate(STD_SALES)]
    convs += [platinum_sale(s, n) for n, s in enumerate(PLT_SALES)]
    convs += [servicing(s, n) for n, s in enumerate(SERVICING)]
    convs += [platinum_retention(s, n) for n, s in enumerate(PLT_RETENTION)]
    convs += [standard_retention(s, n) for n, s in enumerate(STD_RETENTION)]
    save(convs)
