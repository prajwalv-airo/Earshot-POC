"""VS-05 Product terms change during the batch. Run: python data/mock-data/build/vs05_terms_change.py

STD v3 takes effect on Thu 12 Nov (D4): the monthly premium goes from $89 to $94
(STD_v3 §2.1). Four Standard sales, all accurate, each judged against the version in force
on its own date (BR-004): $89 on D1 and D3 (STD_v2), $94 on D4 and D5 (STD_v3). The D4
customer quotes the old $89 from the website and the rep correctly says it is now $94.

No exceptions. What the system must show: the claims cite different versions.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402

CALLS = [
    # iid, premium, terms version, opening need, JD (own, emp, clar, next)
    ("I-0018", 89, "STD_v2", "I just need basic cover, nothing fancy.", (4, 3, 4, 4)),
    ("I-0057", 89, "STD_v2", "I'm a student and the Standard plan looks like what I can afford.", (4, 4, 4, 4)),
    ("I-0085", 94, "STD_v3", "I saw the Standard plan on your website for $89 a month.", (4, 4, 4, 4)),
    ("I-0097", 94, "STD_v3", "I'd like to set up the Standard plan for myself, please.", (3, 3, 4, 4)),
]


def standard_sale(spec, n):
    iid, premium, v, need, (own, emp, clar, nxt) = spec
    c = Conversation(iid)
    first = c.customer["first_name"]
    c.rep(f"Thanks for calling Cedarline, this is {c.rep_first}. This call is recorded for quality and training.")
    c.cust(f"Hi. {need}")
    c.rep("Sure. Can I take your full name and date of birth to get you a quote?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    if iid == "I-0085":
        c.rep(f"Thanks {first}. Just so you know, the Standard price changed today for new policies. It's $94 a month now, so the $89 on the site is out of date.")
        c.cust("Oh, okay. Still fine.")
        price_quote = "It's $94 a month now"
        c.rep("There's no minimum term and no cancellation fee. If you want to leave, you just give us 30 days' notice.")
    else:
        c.rep(f"Thanks {first}. Standard is ${premium} a month. There's no minimum term and no cancellation fee. If you want to leave, you just give us 30 days' notice.")
        price_quote = f"Standard is ${premium} a month."
    c.cust("And what about waiting periods?")
    c.rep("Dental has a 180-day waiting period and pre-existing conditions have 365 days. Everything else is covered from your start date.")
    c.cust("That's fine. Let's set it up.")
    c.rep("Great, I'll take your payment details.")
    c.cust("Here's my card.", gap=2)
    c.rep("All done. Your documents are on their way by email today, and you've got 14 days from receiving them to change your mind for a full refund.",
          gap=24 + n * 5)  # payment pause, under the 45 s silence limit (HR-05)
    c.cust("Thanks very much.")
    c.rep(f"You're welcome, {first}. Bye now.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    c.find("MC-02", "OB-STD-01", "given", price_quote, f"{v} §2.1",
           note="Premium, no minimum term and 30 days' notice all present")
    c.find("MC-02", "OB-STD-02", "given", "Dental has a 180-day waiting period", f"{v} §4.1")
    c.find("MC-02", "OB-ALL-10", "given", "you've got 14 days from receiving them to change your mind", f"{v} §5.1")
    c.find("MC-02", "OB-ALL-11", "given", "Your documents are on their way by email today", f"{v} §5.1")
    c.find("AG-01", "claim:premium", "accurate", f"${premium} a month", f"{v} §2.1",
           note=f"Version in force on the interaction date is {v}")
    c.find("AG-01", "claim:minimum_term", "accurate", "There's no minimum term", f"{v} §3.1")
    c.find("AG-01", "claim:notice_period", "accurate", "you just give us 30 days' notice", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "no cancellation fee", f"{v} §3.2")
    c.find("AG-01", "claim:waiting_period_dental", "accurate", "Dental has a 180-day waiting period", f"{v} §4.1")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "pre-existing conditions have 365 days", f"{v} §4.2")
    c.find("AG-01", "claim:free_look", "accurate", "to change your mind for a full refund", f"{v} §5.1")
    c.find("MC-01", "JD-01", own, "I'll take your payment details", "rubric JD-01")
    c.find("MC-01", "JD-02", emp, f"Thanks {first}.", "rubric JD-02")
    c.find("MC-01", "JD-03", clar, "Everything else is covered from your start date.", "rubric JD-03")
    c.find("MC-01", "JD-04", nxt, "Your documents are on their way by email today", "rubric JD-04")
    return c


if __name__ == "__main__":
    save([standard_sale(s, n) for n, s in enumerate(CALLS)])
