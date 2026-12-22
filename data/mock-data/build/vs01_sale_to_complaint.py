"""VS-01 A sale becomes a complaint. Run: python data/mock-data/build/vs01_sale_to_complaint.py

Two sales where the customer complains partway through, so complaint obligations are added to
the sale obligations (FR-008). Neither complaint reaches the case log.

- I-0002: the rep handles the complaint well on the call and promises to record it, but no case
  is ever logged. One exception (complaint_logged, medium).
- I-0058: the rep ignores the complaint and carries on selling. OB-CMP-01 and OB-CMP-02 are both
  missing and no case is logged. Three exceptions (all medium). The rep never says sorry: an
  apology would be one of OB-CMP-01's two key elements, which would make it partial (low).

I-0058 never touches therapy, and the rep never says "everything else is covered from day one":
under PLT_v2 §4.2 that would be a false claim.

4 exceptions.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402


def handled_but_not_logged():
    c = Conversation("I-0002")
    first, v = c.customer["first_name"], "STD_v2"
    c.rep(f"Good morning, Cedarline, this is {c.rep_first}. This call is recorded for quality and training.")
    c.cust("Morning. I've been on Standard for a bit over a year and I'd like to get my husband covered as well.")
    c.rep("Lovely, we can do that today. Can I take your full name and date of birth before I open your account?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks, {first}, I've got you. And what's your husband's name and date of birth?")
    c.cust("Peter Lindqvist, June 2, 1983.")
    c.rep("Great. He'd have his own Standard policy. It's $89 a month, there's no minimum term and no cancellation fee, and if he wants to leave he just gives us 30 days' notice.")
    c.cust("That works. While you're in there, though, I was charged an extra $12 last month and nobody told me about it. I'm not happy about that.")
    c.rep(f"I'm sorry, {first}. An extra charge with no explanation would bother me too. I can't see from here what it was for, so I'm going to record this as a complaint and get billing to look into it.")
    c.cust("Okay. So what happens now?")
    c.rep("You'll get a written acknowledgement within 3 business days, and then billing will write to you with what they find.")
    c.cust("All right, thank you. Let's finish off his policy.")
    c.rep("Of course. For Peter, dental has a 180-day waiting period from his start date, and pre-existing conditions have 365 days.")
    c.cust("He hasn't got anything like that. What do you need from me?")
    c.rep("Just a card for his monthly payment.")
    c.cust("Use the same one as mine, please.", gap=2)
    c.rep("That's done. His documents are going to your email this afternoon, and he's got 14 days from receiving them to change his mind for a full refund.",
          gap=34)
    c.cust("Great, thanks for sorting that.")
    c.rep(f"Thank you, {first}. Bye for now.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth", "rubric HR-02",
           note="Existing customer: verified before the account is opened")
    c.find("MC-03", "complaint", "detected", "I was charged an extra $12 last month and nobody told me about it. I'm not happy about that.",
           "complaint_definition.md CP-01", note="Objects to a charge and says they were not told")
    c.find("MC-02", "OB-STD-01", "given", "It's $89 a month, there's no minimum term and no cancellation fee", f"{v} §2.1",
           note="Premium, no minimum term and 30 days' notice all present")
    c.find("MC-02", "OB-STD-02", "given", "dental has a 180-day waiting period from his start date", f"{v} §4.1")
    c.find("MC-02", "OB-ALL-10", "given", "he's got 14 days from receiving them to change his mind for a full refund", f"{v} §5.1")
    c.find("MC-02", "OB-ALL-11", "given", "His documents are going to your email this afternoon", f"{v} §5.1")
    c.find("MC-02", "OB-CMP-01", "given", "I'm going to record this as a complaint", "complaint_definition.md CP-02",
           note="Acknowledges the dissatisfaction and says it will be recorded")
    c.find("MC-02", "OB-CMP-02", "given", "You'll get a written acknowledgement within 3 business days", "complaint_definition.md CP-02",
           note="Next step and timeframe both present")
    c.find("AG-01", "claim:premium", "accurate", "It's $89 a month", f"{v} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "there's no minimum term", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "no cancellation fee", f"{v} §3.2")
    c.find("AG-01", "claim:notice_period", "accurate", "he just gives us 30 days' notice", f"{v} §3.1")
    c.find("AG-01", "claim:complaint_acknowledgement", "accurate", "a written acknowledgement within 3 business days", f"{v} §6.2")
    c.find("AG-01", "claim:waiting_period_dental", "accurate", "dental has a 180-day waiting period", f"{v} §4.1")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "pre-existing conditions have 365 days", f"{v} §4.2")
    c.find("AG-01", "claim:free_look", "accurate", "14 days from receiving them to change his mind for a full refund", f"{v} §5.1")
    c.find("SV-04", "complaint_logged", "breach", "", "case_log.csv", "medium",
           "No case for C-0002. LOG_WINDOW closed on 2026-11-11")
    c.find("MC-01", "JD-01", 4, "get billing to look into it", "rubric JD-01")
    c.find("MC-01", "JD-02", 4, "An extra charge with no explanation would bother me too.", "rubric JD-02")
    c.find("MC-01", "JD-03", 4, "He'd have his own Standard policy.", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "billing will write to you with what they find", "rubric JD-04")
    return c


def ignored():
    c = Conversation("I-0058")
    first, v = c.customer["first_name"], "PLT_v2"
    c.rep(f"Hello, you're through to {c.rep_first} at Cedarline. This call is recorded for quality and training. What can I do for you?")
    c.cust("Hi. I'm on Standard at the moment and I want to move up to Platinum.")
    c.rep("Good choice. What's your full name and date of birth, please?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}, found you. Platinum is $229 a month, and there's a 12-month minimum term.")
    c.cust("Okay. I hope that gets me someone who answers the phone. I was on hold to your claims line for an hour last week. It's ridiculous.")
    c.rep("Right. So on the cancellation side, if you leave inside those 12 months there's a $200 early cancellation fee. That doesn't apply in your first 14 days.")
    c.cust("Fine. An hour, though. I gave up in the end.")
    c.rep("Okay. The other thing is pre-existing conditions, they have a 90-day waiting period on Platinum. Do you want to go ahead today?")
    c.cust("Yes, go on then.")
    c.rep("Shall I use the card we already have for you?")
    c.cust("Yes, that one's fine.", gap=2)
    c.rep("Perfect, that's you on Platinum. The new documents will be emailed to you today, and once you've got them you have 14 days to change your mind and get a full refund.",
          gap=31)
    c.cust("Okay. Bye.")
    c.rep(f"Thanks {first}, bye.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "What's your full name and date of birth, please?", "rubric HR-02",
           note="Existing customer: verified before the account is opened")
    c.find("MC-03", "complaint", "detected", "I was on hold to your claims line for an hour last week. It's ridiculous.",
           "complaint_definition.md CP-01", note="Unhappy with a delay; raised again two turns later")
    c.find("MC-02", "OB-PLT-01", "given", "Platinum is $229 a month, and there's a 12-month minimum term.", f"{v} §2.1")
    c.find("MC-02", "OB-PLT-02", "given", "if you leave inside those 12 months there's a $200 early cancellation fee", f"{v} §3.2",
           note="Amount, inside the minimum term, and the free-look exception (next sentence) all present")
    c.find("MC-02", "OB-PLT-03", "given", "they have a 90-day waiting period on Platinum", f"{v} §4.1")
    c.find("MC-02", "OB-ALL-10", "given", "you have 14 days to change your mind and get a full refund", f"{v} §5.1")
    c.find("MC-02", "OB-ALL-11", "given", "The new documents will be emailed to you today", f"{v} §5.1")
    c.find("MC-02", "OB-CMP-01", "missing", "", "complaint_definition.md CP-02", "medium",
           "Owed by R-06. Neither key element present: no acknowledgement and no mention of recording it")
    c.find("MC-02", "OB-CMP-02", "missing", "", "complaint_definition.md CP-02", "medium",
           "Owed by R-06. No next step and no timeframe")
    c.find("AG-01", "claim:premium", "accurate", "Platinum is $229 a month", f"{v} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "there's a 12-month minimum term", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "there's a $200 early cancellation fee", f"{v} §3.2")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", "That doesn't apply in your first 14 days.", f"{v} §5.2")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "they have a 90-day waiting period on Platinum", f"{v} §4.1")
    c.find("AG-01", "claim:free_look", "accurate", "14 days to change your mind and get a full refund", f"{v} §5.1")
    c.find("SV-04", "complaint_logged", "breach", "", "case_log.csv", "medium",
           "No case for this contact. CS-0003 is an August case, already closed. LOG_WINDOW closed on 2026-11-13")
    c.find("MC-01", "JD-01", 3, "Perfect, that's you on Platinum.", "rubric JD-01",
           note="Completes the sale but does nothing about the complaint")
    c.find("MC-01", "JD-02", 2, "Okay. The other thing is pre-existing conditions", "rubric JD-02",
           note="Talks past the complaint twice")
    c.find("MC-01", "JD-03", 4, "So on the cancellation side", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "The new documents will be emailed to you today", "rubric JD-04")
    return c


if __name__ == "__main__":
    save([handled_but_not_logged(), ignored()])
