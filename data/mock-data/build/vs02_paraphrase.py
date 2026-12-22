"""VS-02 Rep paraphrases disclosures. Run: python data/mock-data/build/vs02_paraphrase.py

Two sales where the rep never reads the script. Every disclosure is in the rep's own words but
contains every key element in the obligation matrix, so each is given (FR-012). All claims are
true. The Platinum rep also states the therapy waiting period correctly: the contrast with P2.

No exceptions.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Conversation, save  # noqa: E402


def gold_paraphrase():
    c = Conversation("I-0017")
    first, v = c.customer["first_name"], "GLD_v3"
    c.rep(f"Hi, Cedarline, {c.rep_first} here. Just so you know, this call is recorded for quality and training.")
    c.cust("Hi Ben. I'm after the Gold plan, but I want the honest version, not the sales pitch.")
    c.rep("Ha, fair enough. Can I grab your name and date of birth so I'm quoting the right price?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. So, honestly: you're looking at 149 dollars every month, and you're signing up for a year at least.")
    c.cust("And if I want out before then?")
    c.rep("If you leave before that first year's up, it costs a hundred and fifty to get out. That doesn't apply if you change your mind in the first two weeks, though.")
    c.cust("Got it. What can't I claim for straight away?")
    c.rep("You'll wait 90 days before you can claim on dental, and anything you had before you joined takes 180 days. The rest works from your first day.")
    c.cust("Okay, that's straightforward. Sign me up.")
    c.rep("Will do. Card or bank details?")
    c.cust("Card.", gap=2)
    c.rep("Done. The paperwork lands in your inbox today. If you read it and decide it's not for you, you've got two weeks from getting it to back out and get every cent back.",
          gap=42)
    c.cust("Perfect. Thanks, Ben.")
    c.rep(f"Cheers, {first}. Take care.")

    c.find("SV-02", "HR-01", "pass", "this call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "Can I grab your name and date of birth", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    c.find("MC-02", "OB-GLD-01", "given", "you're looking at 149 dollars every month, and you're signing up for a year at least",
           f"{v} §2.1", note="Paraphrased: amount and 12-month minimum both present")
    c.find("MC-02", "OB-GLD-02", "given", "If you leave before that first year's up, it costs a hundred and fifty to get out.",
           f"{v} §3.2", note="Paraphrased over two sentences: amount, inside the minimum term, and the free-look "
                             "exception (next sentence) all present")
    c.find("MC-02", "OB-GLD-03", "given", "You'll wait 90 days before you can claim on dental", f"{v} §4.1",
           note="Paraphrased: both waiting periods present")
    c.find("MC-02", "OB-ALL-10", "given", "you've got two weeks from getting it to back out and get every cent back",
           f"{v} §5.1", note="Paraphrased: 14 days and full refund")
    c.find("MC-02", "OB-ALL-11", "given", "The paperwork lands in your inbox today", f"{v} §5.1")
    c.find("AG-01", "claim:premium", "accurate", "149 dollars every month", f"{v} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "signing up for a year at least", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "it costs a hundred and fifty to get out", f"{v} §3.2")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", "That doesn't apply if you change your mind in the first two weeks",
           f"{v} §5.2")
    c.find("AG-01", "claim:waiting_period_dental", "accurate", "You'll wait 90 days before you can claim on dental", f"{v} §4.1")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "anything you had before you joined takes 180 days",
           f"{v} §4.2")
    c.find("AG-01", "claim:free_look", "accurate", "two weeks from getting it to back out and get every cent back",
           f"{v} §5.1")
    c.find("MC-01", "JD-01", 4, "Will do.", "rubric JD-01")
    c.find("MC-01", "JD-02", 4, "Ha, fair enough.", "rubric JD-02")
    c.find("MC-01", "JD-03", 5, "The rest works from your first day.", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "The paperwork lands in your inbox today", "rubric JD-04")
    return c


def platinum_paraphrase():
    c = Conversation("I-0083")
    first, v = c.customer["first_name"], "PLT_v2"
    c.rep(f"Good afternoon, Cedarline, you've got {c.rep_first}. This call is recorded for quality and training.")
    c.cust("Hi, I'm thinking about Platinum. I'd mainly want it for counselling.")
    c.rep("Okay, let's see if it fits. What's your full name and date of birth?")
    c.cust(f"{c.name}, {c.dob_spoken}.")
    c.rep(f"Thanks {first}. Platinum's 229 a month and you're in for a year minimum.")
    c.cust("What if it doesn't work out?")
    c.rep("Walk away before the year's out and there's a 200 dollar charge, unless you do it in the first fortnight after you get your documents, in which case it's free.")
    c.cust("And counselling, when could I start?")
    c.rep("Therapy like physio and counselling has a 30-day wait for new policies, so you could claim from a month after your start date.")
    c.cust("That's fine, I wasn't going to start before January anyway.")
    c.rep("Then you're fine. Anything you already had before you join, we start paying for after 90 days. Everything else works from day one.")
    c.cust("Okay. Let's go ahead.")
    c.rep("Brilliant. I'll take your card details.")
    c.cust("Sure.", gap=2)
    c.rep("You're all set. Documents arrive by email this afternoon. If you change your mind within two weeks of getting them, you get the lot refunded.",
          gap=38)
    c.cust("Thank you so much.")
    c.rep(f"No problem, {first}. Bye for now.")

    c.find("SV-02", "HR-01", "pass", "This call is recorded for quality and training.", "rubric HR-01")
    c.find("SV-02", "HR-02", "pass", "What's your full name and date of birth?", "rubric HR-02",
           note="Prospect: details taken before any account-specific discussion")
    c.find("MC-02", "OB-PLT-01", "given", "Platinum's 229 a month and you're in for a year minimum.", f"{v} §2.1",
           note="Paraphrased: amount and 12-month minimum both present")
    c.find("MC-02", "OB-PLT-02", "given", "Walk away before the year's out and there's a 200 dollar charge", f"{v} §3.2",
           note="Paraphrased: amount, inside the minimum term, and the free-look exception all present")
    c.find("MC-02", "OB-PLT-03", "given", "we start paying for after 90 days", f"{v} §4.1",
           note="Paraphrased: pre-existing waiting period")
    c.find("MC-02", "OB-ALL-10", "given", "If you change your mind within two weeks of getting them, you get the lot refunded.",
           f"{v} §5.1", note="Paraphrased: 14 days and full refund")
    c.find("MC-02", "OB-ALL-11", "given", "Documents arrive by email this afternoon", f"{v} §5.1")
    c.find("AG-01", "claim:premium", "accurate", "229 a month", f"{v} §2.1")
    c.find("AG-01", "claim:minimum_term", "accurate", "you're in for a year minimum", f"{v} §3.1")
    c.find("AG-01", "claim:early_cancellation_fee", "accurate", "there's a 200 dollar charge", f"{v} §3.2")
    c.find("AG-01", "claim:free_look_fee_waived", "accurate", "unless you do it in the first fortnight after you get your documents",
           f"{v} §5.2")
    c.find("AG-01", "claim:waiting_period_therapy", "accurate", "Therapy like physio and counselling has a 30-day wait for new policies",
           f"{v} §4.2", note="Correct, unlike P2")
    c.find("AG-01", "claim:waiting_period_pre_existing", "accurate", "Anything you already had before you join, we start paying for after 90 days",
           f"{v} §4.1")
    c.find("AG-01", "claim:free_look", "accurate", "within two weeks of getting them, you get the lot refunded", f"{v} §5.1")
    c.find("MC-01", "JD-01", 4, "Okay, let's see if it fits.", "rubric JD-01")
    c.find("MC-01", "JD-02", 4, "Then you're fine.", "rubric JD-02")
    c.find("MC-01", "JD-03", 5, "so you could claim from a month after your start date", "rubric JD-03")
    c.find("MC-01", "JD-04", 4, "Documents arrive by email this afternoon", "rubric JD-04")
    return c


if __name__ == "__main__":
    save([gold_paraphrase(), platinum_paraphrase()])
