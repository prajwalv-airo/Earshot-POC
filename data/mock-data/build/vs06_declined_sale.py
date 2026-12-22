"""VS-06 Customer declines the sale. Run: python data/mock-data/build/vs06_declined_sale.py

A Gold enquiry on D1. The rep gives every pre-sale disclosure and the customer says no. The two
post-sale obligations (OB-ALL-10 free-look right, OB-ALL-11 documents) apply only when the
disposition is sale, so neither is owed and neither counts as missing.

The rep still says the fee is waived in the first 14 days, because that is a key element of
OB-GLD-02. The customer declines on budget without objecting to the price: under CP-01,
objecting to a premium would make this a complaint.

No exceptions.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402


def declined():
    c = Conversation("I-0001")
    first, v = c.customer["first_name"], "GLD_v3"
    c.rep(f"Good morning, Cedarline, {c.rep_first} speaking. This call is recorded for quality and training.")
    c.cust("Hi, I'm pricing up health cover and I'd like to know what Gold costs.")
    c.rep("Sure. If I take your full name and date of birth I can quote you properly.")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks, {first}. Gold would be $149 a month, and you'd be signing up for at least 12 months.")
    c.cust("Okay. What if I needed to stop before that?")
    c.rep("Then there's a $150 early cancellation fee if you're still inside the 12 months. You wouldn't pay it if you cancelled in the first 14 days.")
    c.cust("And can I use everything right away?")
    c.rep("Not quite everything. You'd wait 90 days for dental, and 180 days for any condition you already have.")
    c.cust("Got it. That's more than I've budgeted for this year, so I'll leave it for now.")
    c.rep("That's no problem at all. Would it help if I noted the quote down in case you come back to it?")
    c.cust("Yes, please do.")
    c.rep(f"I've saved it under your name, {first}. Just give us a call if anything changes.")
    c.cust("Will do. Thanks for your time.")
    c.rep("Thanks for calling. Have a good day.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "If I take your full name and date of birth", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    c.find("MC-02", "OB-GLD-01", "given", "Gold would be $149 a month, and you'd be signing up for at least 12 months.", f"{v} §2.1")
    c.find("MC-02", "OB-GLD-02", "given", "there's a $150 early cancellation fee if you're still inside the 12 months", f"{v} §3.2",
           note="Amount, inside the minimum term, and the free-look exception (next sentence) all present")
    c.find("MC-02", "OB-GLD-03", "given", "You'd wait 90 days for dental, and 180 days for any condition you already have.", f"{v} §4.1")
    c.find("MC-02", "OB-ALL-10", "not_applicable", "", "obligation_matrix.csv OB-ALL-10", note="Disposition is no_sale")
    c.find("MC-02", "OB-ALL-11", "not_applicable", "", "obligation_matrix.csv OB-ALL-11", note="Disposition is no_sale")
    c.find("AG-01", "claim:premium", "accurate", "Gold would be $149 a month", f"{v} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "you'd be signing up for at least 12 months", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "there's a $150 early cancellation fee", f"{v} §3.2")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", "You wouldn't pay it if you cancelled in the first 14 days.", f"{v} §5.2")
    c.find("AG-01", "claim:waiting_period_dental", "accurate", "You'd wait 90 days for dental", f"{v} §4.1")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "180 days for any condition you already have", f"{v} §4.2")
    c.find("MC-01", "JD-01", 4, "I've saved it under your name", "rubric JD-01")
    c.find("MC-01", "JD-02", 4, "That's no problem at all.", "rubric JD-02")
    c.find("MC-01", "JD-03", 4, "Not quite everything.", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "Just give us a call if anything changes.", "rubric JD-04")
    return c


if __name__ == "__main__":
    save([declined()])
