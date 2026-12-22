"""VS-07 Chat transferred between reps. Run: python data/mock-data/build/vs07_chat_transfer.py

A Platinum customer asks to cancel. R-15 offers to do it without mentioning the $200 early
cancellation fee, then transfers to R-07, who moves the payment date. The customer stays. The
missed disclosure belongs to R-15, who held the chat when it was owed (BR-017), not to R-07.

The customer's cover started on 5 Nov, 7 days before this chat. The free-look period runs from
receiving the documents, not from the cover start, so the customer says they arrived on 21
October. Free-look ended on 4 November and the fee does apply. Without that line the fee would
arguably be waived (PLT_v2 §5.2).

1 exception.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402


def transferred():
    c = Conversation("I-0084")
    first, v = c.customer["first_name"], "PLT_v2"
    c.rep(f"Hi, you're through to {c.rep_first} at Cedarline. This chat is recorded for quality and training. How can I help today?")
    c.cust("Hi, I'd like to cancel my Platinum policy please")
    c.rep("I'm sorry to hear that. Can you confirm your full name and date of birth so I can open your account?")
    c.cust(f"{c.name}, {c.dob_spoken}")
    c.rep(f"Thanks, {first}. I've got it open. Can I ask what's made you think about leaving?")
    c.cust("I signed up in October and got the documents on the 21st, but it only started last week and I've realised the payment comes out on the 5th. I get paid on the 10th so it's simpler to drop it")
    c.rep("That makes sense. I can cancel it for you if that's what you want. Would you stay if the payment came out after your payday?")
    c.cust("Probably, yes. Can you change that?")
    c.rep("Payment dates sit with our servicing team, so I'll bring in a colleague who can do it in this chat. They'll see everything you've told me.")
    c.transfer("R-07")
    c.rep(f"Hi {first}, Grace here. I've read the chat, so there's no need to repeat anything. I can move your payment to the 12th of each month, starting in December. Would that work?")
    c.cust("Yes that's perfect. I'll keep the policy then")
    c.rep("That's changed for you. Your policy carries on as it is, and I've emailed you confirmation of the new date.")
    c.cust("Thanks both")
    c.rep(f"You're welcome, {first}. Have a good afternoon.")

    c.find("SV-02", "HR-01", "pass", "This chat is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can you confirm your full name and date of birth", "rubric HR-02")
    c.find("MC-02", "OB-PLT-04", "missing", "", f"{v} §3.2", "medium",
           "Owed by R-15, who held the chat when the customer asked to cancel; not R-07 (BR-017). The $200 fee applies: "
           "cover started 2026-11-05 and free-look ended 2026-11-04, 14 days after the documents arrived")
    c.find("MC-01", "JD-01", 4, "I'll bring in a colleague who can do it in this chat", "rubric JD-01")
    c.find("MC-01", "JD-02", 4, "I've read the chat, so there's no need to repeat anything.", "rubric JD-02")
    c.find("MC-01", "JD-03", 3, "I can cancel it for you if that's what you want.", "rubric JD-03",
           note="Offers to cancel without saying what it would cost")
    c.find("MC-01", "JD-04", 4, "I've emailed you confirmation of the new date", "rubric JD-04")
    return c


if __name__ == "__main__":
    save([transferred()])
