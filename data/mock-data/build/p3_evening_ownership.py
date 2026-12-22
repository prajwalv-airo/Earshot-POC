"""P3 Evening ownership. Run: python data/mock-data/build/p3_evening_ownership.py

Eleven routine servicing chats on the evening shift (R-10, R-11, R-12; team leader TL-3), spread
over D1-D5 and all three plans: address changes, claim status checks and payment-date moves. Each
rep is polite and accurate but deflects ("that's the day team", "call back tomorrow") and does
not follow through. Nothing is non-compliant, no product claim is made and no customer is
dissatisfied, so there are no exceptions.

Expected cluster: one, low ownership grouped by shift, first finding on 9 Nov, NOT attributable
(BRD 13.1, deliberate). Three changes share the first-finding date and so pass the BR-013 date
test, but none explains it: KA-140 v3 only changes the claims mailing address; SCR-SVC-GENERAL v9
only shortens hold wording, and these chats have no holds; TM-31 hold training was also taken by
the day servicing reps, whose ownership is fine. The five other evening chats (filler) have good
ownership.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save, set_clusters  # noqa: E402

GREETINGS = [
    "Hi, you're through to {rep} at Cedarline. This chat is recorded for quality and training. How can I help?",
    "Good evening, this is {rep} from Cedarline. This chat is recorded for quality and training. What can I do for you?",
    "Hello, {rep} here at Cedarline. This chat is recorded for quality and training. How can I help tonight?",
]
ID_CHECKS = [
    "Can you confirm your full name and date of birth first?",
    "Before I go any further, can I take your full name and date of birth?",
    "Could you give me your full name and date of birth so I can check it's you?",
]

# iid, request, deflection, (push, reply) or None, customer ack, next step, customer last, close,
# JD scores (ownership, empathy, clarity); next steps is 3 throughout
CHATS = [
    ("I-0022", "Hi, I've just moved house and need to update the address on my policy.",
     "Address changes are done by our day team, so I can't update it from here. If you call back tomorrow between 8 and 5 they'll sort it for you.",
     None, "Oh okay. Is that the number on my card?",
     "Yes, the number on your card. Have your new address and the date you moved ready.",
     "Will do, thanks.", "Thanks for getting in touch. Have a good evening.", (2, 4, 4)),
    ("I-0023", "Hello, could I move my monthly payment to later in the month? My payday has changed to the 20th.",
     "That's another team, I'm afraid. Payment dates are handled by billing and they only work during the day.",
     ("Could you pass a message on to them for me?",
      "Sorry, I can't send it over from here. It needs to come from you, by phone between 8 and 5 on a weekday."),
     "Right, okay.", "When you call, just ask for billing and tell them the date you'd like.",
     "Okay, thanks.", "You're welcome. Have a good night.", (1, 3, 4)),
    ("I-0024", "Hi, I sent in a dental claim last week and wanted to check where it's got to.",
     "I can't see claim progress from the chat system, so the claims team would be the ones to ask. They're back in at 8 tomorrow morning.",
     None, "Okay. Do I need my claim number?",
     "It helps if you have it, but they can find it from your name and date of birth too.",
     "Great, thanks.", "No problem. Have a good evening.", (2, 4, 3)),
    ("I-0044", "Hi there. I need to change my address, I've moved to a new flat.",
     "We don't do address changes on the evening chat. That's a job for the day team.",
     ("Is there no way to note it down tonight so it's done?",
      "Not from my side, sorry. You'll need to contact them yourself tomorrow, any time between 8 and 5."),
     "Okay, I'll do that.", "Call the number on your card and ask for account changes.",
     "Thanks.", "You're welcome. Goodnight.", (1, 3, 4)),
    ("I-0046", "Evening. Can I change the day my premium comes out? The 1st is a bit early for me now.",
     "I'm not able to change payment dates on chat. Our billing team does that, and they're in from 8 to 5 on weekdays.",
     None, "Ah, okay. I'll ring them tomorrow then.",
     "That's the best way. Tell them which date you'd like and they'll confirm it by email.",
     "Perfect, thanks.", "Thanks for your message. Enjoy the rest of your evening.", (2, 4, 4)),
    ("I-0066", "Hi, I'm checking on a claim for an X-ray I had at the start of the month.",
     "Claims aren't something I can look at on this chat, I'm afraid. You'd need to speak to the claims team, and they're only in during the day.",
     None, "Okay, I'll try them tomorrow.",
     "Their hours are 8 to 5, Monday to Friday, on the number on your card.",
     "Thanks.", "No worries. Have a good night.", (2, 4, 4)),
    ("I-0067", "Hello. I'd like my payment date moved to the 15th if possible.",
     "That's not something we handle in the evenings. It's another team.",
     ("Which team should I ask for?",
      "Billing. They're in from 8 to 5, so you'd need to come back to us then."),
     "Okay, got it.", "Just ask for billing when you call and they'll take it from there.",
     "Thanks.", "Thanks for contacting Cedarline. Goodnight.", (1, 3, 3)),
    ("I-0088", "Hi, I'm moving next week and want to update my address before then.",
     "Address updates go through our day team, so I can't do that tonight. If you call them tomorrow between 8 and 5 they can change it before you move.",
     None, "Okay, sounds good.", "Have the new address and your move date to hand when you call.",
     "Will do.", "Thanks, and good luck with the move.", (2, 4, 4)),
    ("I-0090", "Hi, I wanted to find out if my claim for a GP visit has been paid yet.",
     "I don't have access to claims on chat. You'll need to ask the claims team.",
     ("Can you check with them and get back to me?",
      "Sorry, we can't call customers back from the evening chat. Best to contact them yourself tomorrow from 8."),
     "Alright.", "The claims team is on the number on your card, 8 to 5 on weekdays.",
     "Okay, thanks.", "Thanks for getting in touch. Bye for now.", (1, 3, 4)),
    ("I-0110", "Hi, can you tell me if my hospital claim has gone through? I sent it in a couple of weeks ago.",
     "I'm afraid I can't see claims from here. The claims team can tell you, and they're open again on Monday from 8.",
     None, "Monday, okay.",
     "Yes, Monday from 8 to 5, on the number on your card. Have your claim reference ready if you can.",
     "Thanks.", "You're welcome. Have a good weekend.", (2, 4, 4)),
    ("I-0112", "Hello, I need to update my address please. I've moved across town.",
     "Address changes aren't done on evening chat. You'd need the day team for that.",
     ("Can't you just change it on the system?",
      "No, sorry, I can't do it from here. Call them on Monday between 8 and 5."),
     "Okay, Monday it is.", "Call the number on your card and ask for account changes.",
     "Thanks.", "Thanks for your message. Have a good weekend.", (1, 3, 4)),
]


def evening_chat(spec, n):
    iid, request, deflect, push, ack, next_step, last, close, (own, emp, clar) = spec
    c = Conversation(iid)
    first = c.customer["first_name"]
    id_check = ID_CHECKS[n % 3]
    thanks = f"Thanks, {first}."
    c.rep(GREETINGS[n % 3].format(rep=c.rep_first))
    c.cust(request)
    c.rep(id_check)
    c.cust(f"{c.name}, {c.dob_spoken}")
    c.rep(f"{thanks} {deflect}")
    if push:
        c.cust(push[0])
        c.rep(push[1])
    c.cust(ack)
    c.rep(next_step)
    c.cust(last)
    c.rep(close)

    step = next_step.split(".")[0]
    c.find("SV-02", "HR-01", "pass", "This chat is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", id_check, "rubric HR-02",
           note="Identity checked before anything about the account")
    c.find("MC-01", "JD-01", own, deflect.split(".")[0], "rubric JD-01",
           note="Polite and accurate, but hands the request to another team without follow-through")
    c.find("MC-01", "JD-02", emp, thanks, "rubric JD-02")
    c.find("MC-01", "JD-03", clar, step, "rubric JD-03")
    c.find("MC-01", "JD-04", 3, step, "rubric JD-04",
           note="Next step is clear, but the customer has to act on it")
    return c


def cluster(members):
    return [{
        "cluster_id": "CL-P3", "failure_type": "low_ownership", "grouped_by": "shift",
        "group_value": "servicing evening (R-10, R-11, R-12; TL-3)",
        "member_interaction_ids": ";".join(members), "first_occurrence": "2026-11-09",
        "expected_cause": "not_attributable", "cause_source_ref": "",
        "rejected_evidence": (
            "KA-140 v3 (2026-11-09) only changes the claims mailing address; "
            "SC-04 SCR-SVC-GENERAL v9 (2026-11-09) only shortens hold wording, and these chats have no holds; "
            "TM-31 hold procedure training (2026-11-09) was also taken by day servicing reps R-07 to R-09, "
            "whose ownership is fine"),
        "note": "Deliberate (BRD 13.1): no change explains it; left for human investigation",
    }]


if __name__ == "__main__":
    save([evening_chat(s, n) for n, s in enumerate(CHATS)])
    set_clusters("CL-P3", cluster(sorted(s[0] for s in CHATS)))
