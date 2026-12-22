"""Routing cases. Run: python data/mock-data/build/routing.py

Five ordinary calls that go to the QA analyst unscored, so each has one expected finding.

- Low quality (BR-011): I-0032 (0.52), I-0053 (0.61) and I-0068 (0.69, just under the 0.70
  threshold). The lower the quality, the more [inaudible]. What can be heard is correct.
- No product code (FR-004): I-0040 and I-0093. The audio is clear and nobody names the plan, so
  the product cannot be guessed from the words.

No complaints, cues or failures in any of them: the only thing wrong is the reason for routing.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402

REC = "This call is recorded for quality and training."


def low_quality(c):
    c.find("SV-01", "routing", "low_quality", "", "parameters.yaml MIN_TRANSCRIPT_QUALITY",
           note=f"Quality {c.row['transcript_quality']} is below 0.70")
    return c


def no_product(c):
    c.find("SV-01", "routing", "no_product_code", "", "interactions.csv product_code",
           note="Audio is fine; the product code is blank")
    return c


def standard_sale():
    c = Conversation("I-0032")
    first = c.customer["first_name"]
    c.rep(f"Thanks for calling Cedarline, [inaudible] {c.rep_first}. {REC}")
    c.cust("Hi, I'm [inaudible] about the Standard [inaudible].")
    c.rep("Of course. Can I [inaudible] full name and date of birth?")
    c.cust(f"{c.name}, [inaudible] 1955.")
    c.rep(f"Thanks {first}. Standard is $89 [inaudible], no minimum term, and [inaudible] 30 days' notice if you [inaudible].")
    c.cust("[inaudible] waiting [inaudible]?")
    c.rep("Dental is 180 days and [inaudible] conditions are [inaudible] days.")
    c.cust("Okay, [inaudible] go ahead.")
    c.rep("[inaudible] card number when you're ready.")
    c.cust("[inaudible]", gap=2)
    c.rep("That's all [inaudible]. Documents by email today, and you've [inaudible] 14 days from [inaudible] full refund.", gap=33)
    c.cust("[inaudible] thanks.")
    c.rep(f"Thank you, {first}. [inaudible]")
    return low_quality(c)


def standard_servicing():
    c = Conversation("I-0053")
    first = c.customer["first_name"]
    c.rep(f"Cedarline, {c.rep_first} here. {REC} How can I [inaudible]?")
    c.cust("Hi, could you send me [inaudible] of my policy schedule? I can't find the [inaudible].")
    c.rep("Yes, I can do that. What's your [inaudible] and date of birth?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. Is the email address [inaudible] still the right one?")
    c.cust("Yes, that's [inaudible].")
    c.rep("I've sent it. It should be [inaudible] inbox now.", gap=11)
    c.cust("Let me [inaudible]. Yes, got it.")
    c.rep("Great. Was there anything [inaudible]?")
    c.cust("No, that's all. Thank you.")
    c.rep(f"You're [inaudible], {first}. Bye.")
    return low_quality(c)


def standard_retention():
    c = Conversation("I-0068")
    first = c.customer["first_name"]
    c.rep(f"Good morning, this is {c.rep_first} at Cedarline. {REC}")
    c.cust("Morning. I'm thinking about [inaudible] my Standard policy and wanted to know how it works.")
    c.rep("I can go through that with you. Can I take your full name and date of birth first?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks, {first}. There's no minimum term and no cancellation fee on Standard. You'd just give us [inaudible] notice.")
    c.cust("Okay, so I could do it [inaudible] time.")
    c.rep("That's right. Is there something about the cover that isn't [inaudible] for you?")
    c.cust("Not really, I'm just going through my outgoings. I think I'll keep it for now.")
    c.rep("That's fine. I've left everything as it is, and you can call us whenever you like.")
    c.cust("Thanks, that's [inaudible].")
    c.rep(f"You're welcome, {first}. Have a good day.")
    return low_quality(c)


def claim_by_post():
    c = Conversation("I-0040")
    first = c.customer["first_name"]
    c.rep(f"Hello, Cedarline, this is {c.rep_first}. {REC} What can I do for you?")
    c.cust("Hi, I've got a claim form to send in and I'd rather post it than go online. Where does it go?")
    c.rep("I can help with that. Could I have your full name and date of birth first?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thank you, {first}. Send it to Cedarline Claims, PO Box 4410, Springfield.")
    c.cust("PO Box 4410, Springfield. Got it. Will I hear when it's arrived?")
    c.rep("Yes, claims are acknowledged within 2 business days. If you change your mind about posting it, you can upload it in the member portal under Claims, then New claim.")
    c.cust("I'll stick with the post, but that's good to know.")
    c.rep("That's fine. Keep a copy of the form for yourself, just in case. Anything else today?")
    c.cust("No, that's everything. Thank you.")
    c.rep(f"You're welcome, {first}. Bye now.")
    return no_product(c)


def proof_of_cover():
    c = Conversation("I-0093")
    first = c.customer["first_name"]
    c.rep(f"Good morning, you're speaking to {c.rep_first} at Cedarline. {REC}")
    c.cust("Hi. My employer wants something to show I have health cover. Is that something you can send me?")
    c.rep("It is, we can do a short letter. Can you give me your full name and date of birth?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks, {first}. Your cover started on May 25 and it's active, so the letter will say that. Does it need to be addressed to anyone?")
    c.cust("Just to me is fine.")
    c.rep("Okay. I'll email it to the address on your record. Let me just create it.")
    c.cust("Sure.")
    c.rep("There, that's sent. Have a quick look and tell me if it's what you need.", gap=26)
    c.cust("Yes, that's exactly it. Thanks so much.")
    c.rep(f"Glad to help, {first}. Have a lovely day.")
    return no_product(c)


if __name__ == "__main__":
    save([standard_sale(), standard_servicing(), standard_retention(), claim_by_post(), proof_of_cover()])
