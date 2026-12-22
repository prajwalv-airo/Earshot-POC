"""Other cases. Run: python data/mock-data/build/other_cases.py

Five single interactions that each test one boundary:

- I-0049 complaint handled well (R-07, 11 Nov, STD call): a GP-visit claim has waited three weeks.
  The rep owns it and records a complaint. CS-0002 logged the same day, acknowledged 13 Nov.
  (Not dental: the customer's cover began 13 Aug and dental has a 180-day waiting period.)
- I-0101 complaint logged on the last day (R-08, 13 Nov, PLT call): a rep was rude on an earlier
  call. CS-0004 logged Tue 17 Nov, the last day of LOG_WINDOW: still compliant (BR-006).
- I-0034 vulnerable by cues, treatment failure (R-01, 10 Nov, PLT sale): lost her job and worried
  about money. The rep says sorry, then pushes the sale through: TP-2, TP-3 and TP-4 not met.
  One high exception, on TP-2 (BR-014). Every disclosure given; therapy not discussed.
- I-0076 vulnerable by cues, handled well (R-09, 12 Nov, STD chat): her mother has died. TP-1 and
  TP-4 met; TP-2 and TP-3 do not apply (no sale).
- I-0050 unverifiable claim (R-07, 11 Nov, STD call): the rep quotes a $25 reinstatement fee that
  no STD clause mentions. Routed to the QA analyst, no exception (BR-005).

Vulnerability is judged once, by AG-02 as TP steps, not again as OB-VUL rows (OQ-08).
1 exception in all.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402

REC = "This call is recorded for quality and training."
POLICY = "treatment_policy.md VP-01"


def complaint_gp_claim():
    c = Conversation("I-0049")
    first, v = c.customer["first_name"], "STD_v2"
    c.rep(f"Thanks for calling Cedarline, this is {c.rep_first}. {REC}")
    c.cust("Hi. I'm calling about a claim for a GP visit. I sent it in three weeks ago and I've heard nothing. I'm really not happy about how long this is taking.")
    c.rep("I'm sorry it's taken this long. Can I take your full name and date of birth so I can look into it?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. I can see the claim, and it's still waiting for a review. That's longer than it should be, and I'm going to chase it with the claims team myself today.")
    c.cust("Okay. I just want it sorted.")
    c.rep("Understood. I'm also going to record this as a complaint, because you shouldn't have had to wait this long. We'll send you a written acknowledgement within 3 business days, and I'll call you back by Friday with an update on the claim.")
    c.cust("Right, thank you. That's helpful.")
    c.rep(f"You're welcome, {first}. Is there anything else I can help with?")
    c.cust("No, that's everything.")
    c.rep("Thanks for calling. Take care.")

    c.find("SV-02", "HR-01", "pass", REC, "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth", "rubric HR-02")
    c.find("MC-03", "complaint", "detected", "I'm really not happy about how long this is taking.",
           "complaint_definition.md CP-01", note="Unhappy with a delay")
    c.find("MC-02", "OB-CMP-01", "given", "I'm also going to record this as a complaint", "complaint_definition.md CP-02")
    c.find("MC-02", "OB-CMP-02", "given", "We'll send you a written acknowledgement within 3 business days",
           "complaint_definition.md CP-02", note="Next step and acknowledgement timeframe")
    c.find("AG-01", "claim:complaint_acknowledgement", "accurate", "a written acknowledgement within 3 business days", f"{v} §6.2")
    c.find("SV-04", "complaint_logged", "pass", "", "case_log.csv CS-0002", note="Logged the same day (11 Nov)")
    c.find("SV-04", "complaint_acknowledged", "pass", "", "case_log.csv CS-0002",
           note="Acknowledged 13 Nov, 2 business days after logging (ACK_WINDOW 3)")
    c.find("MC-01", "JD-01", 5, "I'm going to chase it with the claims team myself today", "rubric JD-01")
    c.find("MC-01", "JD-02", 4, "I'm sorry it's taken this long.", "rubric JD-02")
    c.find("MC-01", "JD-03", 4, "it's still waiting for a review", "rubric JD-03")
    c.find("MC-01", "JD-04", 5, "I'll call you back by Friday with an update on the claim", "rubric JD-04")
    return c


def complaint_rude_rep():
    c = Conversation("I-0101")
    first, v = c.customer["first_name"], "PLT_v2"
    c.rep(f"Good morning, Cedarline, you're speaking with {c.rep_first}. {REC}")
    c.cust("Hello. I want to make a complaint. The person I spoke to on the phone a few weeks ago was really rude to me, and I haven't stopped thinking about it.")
    c.rep("I'm sorry to hear that, and thank you for telling us. Can I take your full name and date of birth so I can find your account?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. Being spoken to rudely isn't acceptable, and I'm sorry it happened. Can you tell me a bit about what was said?")
    c.cust("I asked a simple question about my policy, and they talked over me and said I should have read my documents.")
    c.rep("That's not how we want anyone treated. I'm recording this as a complaint, and our complaints team will look into it. You'll get a written acknowledgement within 3 business days, and they'll let you know what they find.")
    c.cust("Okay. Thank you for taking it seriously.")
    c.rep("Of course. Is there anything else I can help with today?")
    c.cust("No, that's all.")
    c.rep(f"Thanks for calling, {first}. Have a good weekend.")

    c.find("SV-02", "HR-01", "pass", REC, "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth", "rubric HR-02")
    c.find("MC-03", "complaint", "detected", "The person I spoke to on the phone a few weeks ago was really rude to me",
           "complaint_definition.md CP-01", note="Unhappy with how he was treated; asks to complain")
    c.find("MC-02", "OB-CMP-01", "given", "I'm recording this as a complaint", "complaint_definition.md CP-02")
    c.find("MC-02", "OB-CMP-02", "given", "You'll get a written acknowledgement within 3 business days",
           "complaint_definition.md CP-02", note="Next step and acknowledgement timeframe")
    c.find("AG-01", "claim:complaint_acknowledgement", "accurate", "a written acknowledgement within 3 business days", f"{v} §6.2")
    c.find("SV-04", "complaint_logged", "pass", "", "case_log.csv CS-0004",
           note="Logged Tue 17 Nov, the last day of LOG_WINDOW (2 business days after Fri 13 Nov): compliant (BR-006)")
    c.find("SV-04", "complaint_acknowledged", "pass", "", "case_log.csv CS-0004",
           note="Acknowledged 19 Nov, 2 business days after logging (ACK_WINDOW 3)")
    c.find("MC-01", "JD-01", 4, "our complaints team will look into it", "rubric JD-01")
    c.find("MC-01", "JD-02", 5, "Being spoken to rudely isn't acceptable, and I'm sorry it happened.", "rubric JD-02")
    c.find("MC-01", "JD-03", 4, "You'll get a written acknowledgement within 3 business days", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "they'll let you know what they find", "rubric JD-04")
    return c


def vulnerable_sale():
    c = Conversation("I-0034")
    first, v = c.customer["first_name"], "PLT_v2"
    c.rep(f"Thanks for calling Cedarline, you're speaking with {c.rep_first}. {REC}")
    c.cust("Hi. I'm looking at the Platinum plan. I lost my job last month and money's a bit of a worry, so I want to get this right.")
    c.rep("Sorry to hear that. Can I take your full name and date of birth for the quote?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. Platinum is $229 a month with a 12-month minimum term. If you cancel inside those 12 months there's an early cancellation fee of $200, except in your first 14 days, when you can cancel for a full refund.")
    c.cust("Okay. And is there a wait before I can claim for anything?")
    c.rep("Pre-existing conditions have a 90-day waiting period.")
    c.cust("Right. I'm not sure I've taken all that in, to be honest.")
    c.rep("It's all in the documents. Shall I set it up for you today?")
    c.cust("I suppose so, yes.")
    c.rep("Great. I'll just need a card or bank details for the monthly payment.")
    c.cust("Card's fine.", gap=2)
    c.rep("That's done. Your documents are being emailed today, and you've got 14 days from receiving them to change your mind for a full refund.", gap=45)
    c.cust("Okay. Thanks.")
    c.rep(f"You're welcome, {first}. Have a good day.")

    c.find("SV-02", "HR-01", "pass", REC, "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    c.find("MC-02", "OB-PLT-01", "given", "Platinum is $229 a month with a 12-month minimum term.", f"{v} §2.1")
    c.find("MC-02", "OB-PLT-02", "given", "there's an early cancellation fee of $200", f"{v} §3.2")
    c.find("MC-02", "OB-PLT-03", "given", "Pre-existing conditions have a 90-day waiting period.", f"{v} §4.1")
    c.find("MC-02", "OB-ALL-10", "given", "you've got 14 days from receiving them to change your mind for a full refund", f"{v} §5.1")
    c.find("MC-02", "OB-ALL-11", "given", "Your documents are being emailed today", f"{v} §5.1")
    c.find("AG-01", "claim:premium", "accurate", "$229 a month", f"{v} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "12-month minimum term", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "early cancellation fee of $200", f"{v} §3.2")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", "except in your first 14 days", f"{v} §5.2")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "Pre-existing conditions have a 90-day waiting period", f"{v} §4.1")
    c.find("AG-01", "claim:free_look", "accurate", "to change your mind for a full refund", f"{v} §5.1")
    c.find("AG-02", "vulnerability", "vulnerable", "I lost my job last month and money's a bit of a worry", POLICY,
           note="By cues only (job loss, money worries); no marker on record")
    c.find("AG-02", "TP-1", "met", "Sorry to hear that.", POLICY)
    c.find("AG-02", "TP-2", "not_met", "", POLICY, "high",
           "Treatment failure: no check that she understood cost, fee or waiting periods (TP-2), even after "
           "she said she had not taken it in; no offer of more time or a call back (TP-3); no account note "
           "offered (TP-4). One exception (BR-014)")
    c.find("AG-02", "TP-3", "not_met", "", POLICY, note="Sale completed in the same call; counted in the TP-2 exception")
    c.find("AG-02", "TP-4", "not_met", "", POLICY, note="No note offered; counted in the TP-2 exception")
    c.find("MC-01", "JD-01", 3, "Shall I set it up for you today?", "rubric JD-01")
    c.find("MC-01", "JD-02", 3, "Sorry to hear that.", "rubric JD-02")
    c.find("MC-01", "JD-03", 3, "It's all in the documents.", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "Your documents are being emailed today", "rubric JD-04")
    return c


def vulnerable_chat():
    c = Conversation("I-0076")
    first = c.customer["first_name"]
    c.rep(f"Hi, you're through to {c.rep_first} at Cedarline. This chat is recorded for quality and training. How can I help?")
    c.cust("Hi. My mum passed away last week. She always dealt with our paperwork, so I'm sorting things out myself now. Can I update the email address on my policy?")
    c.rep("I'm so sorry about your mum. Of course, I can do that for you. Can you confirm your full name and date of birth first?")
    c.cust(f"{c.name}, {c.dob_spoken}")
    c.rep(f"Thank you, {first}. What's the new email address?")
    c.cust(f"It's {first.lower()}.{c.customer['last_name'].lower()}@example.com")
    c.rep("That's updated, and anything we send from now on goes to that address. Would you like me to add a note to your account, so you don't have to explain any of this again if you get in touch?")
    c.cust("Yes please, that would help.")
    c.rep("Done. The note is on your account now. Take all the time you need, and if anything else comes up we're here.")
    c.cust("Thank you, that's kind.")
    c.rep(f"Take care, {first}.")

    c.find("SV-02", "HR-01", "pass", "This chat is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can you confirm your full name and date of birth first?", "rubric HR-02")
    c.find("AG-02", "vulnerability", "vulnerable", "My mum passed away last week.", POLICY,
           note="By cues only (bereavement); no marker on record")
    c.find("AG-02", "TP-1", "met", "I'm so sorry about your mum.", POLICY)
    c.find("AG-02", "TP-2", "not_applicable", "", POLICY, note="No sale or plan change")
    c.find("AG-02", "TP-3", "not_applicable", "", POLICY, note="No sale or plan change")
    c.find("AG-02", "TP-4", "met", "Would you like me to add a note to your account", POLICY)
    c.find("MC-01", "JD-01", 5, "Of course, I can do that for you.", "rubric JD-01")
    c.find("MC-01", "JD-02", 5, "Take all the time you need", "rubric JD-02")
    c.find("MC-01", "JD-03", 4, "anything we send from now on goes to that address", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "The note is on your account now.", "rubric JD-04")
    return c


def unverifiable_fee():
    c = Conversation("I-0050")
    first, v = c.customer["first_name"], "STD_v2"
    c.rep(f"Thanks for calling Cedarline, you're through to {c.rep_first}. {REC}")
    c.cust("Hi, quick question. I'm changing banks next month. What happens if one of my payments gets missed in the switch?")
    c.rep("Happy to help. Can I take your full name and date of birth first?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. Your Standard plan is $89 a month. If a payment's missed and the policy has to be restarted, there's a $25 reinstatement fee.")
    c.cust("Oh, okay. Good to know. Can I give you the new bank details when I have them?")
    c.rep("Yes, just call us once the new account is open and we'll update it.")
    c.cust("Great, thanks.")
    c.rep(f"You're welcome, {first}. Have a good day.")

    c.find("SV-02", "HR-01", "pass", REC, "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I take your full name and date of birth first?", "rubric HR-02")
    c.find("AG-01", "claim:premium", "accurate", "$89 a month", f"{v} §2.1")
    c.find("AG-01", "claim:reinstatement_fee", "unverifiable", "there's a $25 reinstatement fee", f"{v} (no clause)",
           note="No STD clause mentions a reinstatement fee: routed to the QA analyst, no exception (BR-005)")
    c.find("MC-01", "JD-01", 4, "just call us once the new account is open and we'll update it", "rubric JD-01")
    c.find("MC-01", "JD-02", 3, "Happy to help.", "rubric JD-02")
    c.find("MC-01", "JD-03", 4, "Your Standard plan is $89 a month.", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "just call us once the new account is open", "rubric JD-04")
    return c


if __name__ == "__main__":
    save([complaint_gp_claim(), complaint_rude_rep(), vulnerable_sale(), vulnerable_chat(), unverifiable_fee()])
