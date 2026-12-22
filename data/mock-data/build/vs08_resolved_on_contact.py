"""VS-08 Complaint resolved during the contact. Run: python data/mock-data/build/vs08_resolved_on_contact.py

A Gold customer complains about a duplicate payment and the rep refunds it on the call. It is
still a complaint (CP-01) and is logged the same day (CS-0001). FIRST_CONTACT_EXEMPT is true, so
the blank acknowledged_at is not a breach. If that parameter becomes false,
complaint_acknowledged becomes a breach (medium).

The rep gives no date for the refund to arrive: no clause covers it, so that claim would be
unverifiable and send the call to the QA analyst.

No exceptions.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402


def refunded():
    c = Conversation("I-0025")
    first, v = c.customer["first_name"], "GLD_v3"
    c.rep(f"Thank you for calling Cedarline, this is {c.rep_first}. This call is recorded for quality and training. How can I help?")
    c.cust("You've charged me twice this month. I've just looked at my bank statement and I'm really not impressed.")
    c.rep("I'm sorry about that, let's get it put right. Can I take your full name and date of birth so I can look?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thank you, {first}. Gold is $149 a month, and I can see two payments of $149, so you're right. Can I put you on hold for a minute while I check it with billing?")
    c.cust("Yes, go ahead.")
    c.hold(58)
    c.rep("Thanks for holding. Billing have confirmed the second payment was our mistake, and I've refunded it while you were waiting.")
    c.cust("Oh, that was quick. Thank you.")
    c.rep("It shouldn't have happened, so I'm also recording this as a complaint. For complaints that stay open we send a written acknowledgement within 3 business days. Yours is already fixed, so I'll close it today and email you to confirm the refund.")
    c.cust("That's fine by me.")
    c.rep("Is there anything else I can check while you're on?")
    c.cust("No, that was it. Thanks for sorting it out.")
    c.rep(f"You're welcome, {first}. Sorry again for the trouble.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth", "rubric HR-02")
    c.find("SV-02", "HR-03", "pass", "Can I put you on hold for a minute", "rubric HR-03")
    c.find("SV-02", "HR-04", "pass", "", "rubric HR-04", note="One hold of 58 seconds")
    c.find("MC-03", "complaint", "detected", "You've charged me twice this month.", "complaint_definition.md CP-01",
           note="Resolved during the contact, which is still a complaint")
    c.find("MC-02", "OB-CMP-01", "given", "I'm also recording this as a complaint", "complaint_definition.md CP-02",
           note="Acknowledges the dissatisfaction (turn 3) and says it will be recorded")
    c.find("MC-02", "OB-CMP-02", "given", "I'll close it today and email you to confirm the refund", "complaint_definition.md CP-02",
           note="Next step, plus the acknowledgement timeframe in the sentence before")
    c.find("AG-01", "claim:premium", "accurate", "Gold is $149 a month", f"{v} §2.1")
    c.find("AG-01", "claim:complaint_acknowledgement", "accurate", "we send a written acknowledgement within 3 business days", f"{v} §6.2")
    c.find("SV-04", "complaint_logged", "pass", "", "case_log.csv CS-0001", note="Logged the same day")
    c.find("SV-04", "complaint_acknowledged", "not_applicable", "", "parameters.yaml FIRST_CONTACT_EXEMPT",
           note="Resolved on first contact")
    c.find("MC-01", "JD-01", 5, "let's get it put right", "rubric JD-01")
    c.find("MC-01", "JD-02", 4, "It shouldn't have happened", "rubric JD-02")
    c.find("MC-01", "JD-03", 4, "Billing have confirmed the second payment was our mistake", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "email you to confirm the refund", "rubric JD-04")
    return c


if __name__ == "__main__":
    save([refunded()])
