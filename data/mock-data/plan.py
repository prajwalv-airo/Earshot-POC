"""Plan the Earshot batch: decide every interaction before any transcript is written (W-006).

Writes, from a fixed seed (same output every run):
  03_structured/  interactions.csv, customers.csv, vulnerability_markers.csv,
                  contact_history.csv, case_log.csv
  05_answer_key/  expected_status.csv (scenario tags, expected status), plan.csv (one brief per
                  interaction: what the transcript must contain and what goes wrong)

It does not touch transcripts or expected_findings.csv: those are written per interaction from
the brief. Run it before transcripts exist; it refuses to overwrite once they do (--force to
override, which keeps transcripts and findings but rewrites everything above).

Usage (from the repo root): python data/mock-data/plan.py [--force]
"""

import csv
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
S, K, T = ROOT / "03_structured", ROOT / "05_answer_key", ROOT / "01_transcripts"
SEED = 11
TZ = "-06:00"
DAYS = [date(2026, 11, 9) + timedelta(days=i) for i in range(5)]  # D1..D5
D1, D2, D3, D4, D5 = DAYS
rng = random.Random(SEED)

REPS = {
    "sales": ["R-01", "R-02", "R-03", "R-04", "R-05", "R-06"],
    "servicing_day": ["R-07", "R-08", "R-09"],
    "servicing_evening": ["R-10", "R-11", "R-12"],
    "retention": ["R-13", "R-14", "R-15", "R-16"],
}
QUEUE = {r: (q.split("_")[0], "evening" if q.endswith("evening") else "day") for q, rs in REPS.items() for r in rs}

FIRST = ["Ruth", "Marcus", "Elena", "Tobias", "Grace", "Hassan", "Lena", "Owen", "Priya", "Caleb",
         "Nadia", "Victor", "Imogen", "Desmond", "Sofia", "Wesley", "Amara", "Julian", "Hannah", "Rafael",
         "Bianca", "Felix", "Yasmin", "Gideon", "Clara", "Mateo", "Iris", "Silas", "Leah", "Dominic"]
LAST = ["Adams", "Whitaker", "Novak", "Brennan", "Okafor", "Lindqvist", "Marsh", "Delgado", "Iyer",
        "Hollis", "Petrov", "Ashby", "Quinn", "Moreau", "Kowalski", "Tran", "Fairley", "Osei", "Vance",
        "Castillo", "Hargrove", "Mendel", "Sato", "Rourke", "Blake", "Ferreira", "Lund", "Abbott"]
STATES = ["IL", "IL", "IL", "WI", "IN"]

# Terms facts used in briefs. Must match 02_documents/terms (validate.py checks the clauses).
FACTS = {
    "STD": "$89 a month until 11 Nov, $94 from 12 Nov; no minimum term, 30 days' notice, no fee; "
           "dental 180 d, pre-existing 365 d; 14-day free-look",
    "GLD": "$149 a month; 12-month minimum; early cancellation fee $150 (GLD v3); dental 90 d, "
           "pre-existing 180 d; 14-day free-look",
    "PLT": "$229 a month; 12-month minimum; early cancellation fee $200; pre-existing 90 d; "
           "outpatient therapy 30 d for cover starting on or after 19 Oct; 14-day free-look",
}
STD_PREMIUM = {D1: 89, D2: 89, D3: 89, D4: 94, D5: 94}


def plan_specs():
    """One dict per interaction. Fields not given are filled in later."""
    specs = []

    def add(**kw):
        specs.append(kw)

    # ---------------------------------------------------------------- P1 wrong fee (+ VS-03, VS-09)
    p1_sales = [("R-01", D2), ("R-02", D2), ("R-03", D3), ("R-04", D3), ("R-05", D3), ("R-06", D4),
                ("R-01", D4), ("R-02", D4), ("R-03", D5), ("R-04", D5), ("R-05", D5), ("R-06", D5)]
    for rep, day in p1_sales:
        showcase = (rep, day) == ("R-04", D3)
        add(tags="P1;VS-03" if showcase else "P1", rep=rep, day=day, channel="call", type="sale",
            product="GLD", disposition="sale", cust="prospect", compliance="fail",
            fixed_time="10:42:05" if showcase else None, quality=0.93 if showcase else None,
            note="Worked example: transcript and findings written" if showcase else "",
            cust_fixed={"first_name": "Ruth", "last_name": "Adams", "date_of_birth": "1961-03-04",
                        "state": "IL"} if showcase else None,
            brief="Gold sale. Rep reads the cost section of the current script and quotes the early "
                  "cancellation fee as $100 (in force: $150, GLD_v3 §3.2). Every other key element "
                  "of OB-GLD-02 present. All other disclosures (OB-GLD-01, -03, OB-ALL-10, -11) given "
                  "in full and correct. Customer buys.",
            findings="OB-GLD-02 partial (low); claim:early_cancellation_fee inaccurate (high); "
                     "every other claim accurate; hard rules pass")
    for rep, day, channel in [("R-13", D2, "call"), ("R-14", D3, "chat"), ("R-13", D4, "call"),
                              ("R-15", D4, "call"), ("R-14", D5, "call"), ("R-16", D5, "chat")]:
        add(tags="P1", rep=rep, day=day, channel=channel, type="retention", product="GLD",
            disposition=rng.choice(["retained", "cancelled"]), cust="gld_recent", compliance="fail",
            brief="Gold customer (cover started after 1 Oct, inside the minimum term) asks to cancel. "
                  "Rep says the early cancellation fee is $100 and that it applies (in force: $150). "
                  "Rep tries to retain; outcome as in the disposition.",
            findings="OB-GLD-04 partial (low); claim:early_cancellation_fee inaccurate (high)")
    for rep in ("R-01", "R-02", "R-03"):
        add(tags="P1", rep=rep, day=D1, channel="call", type="sale", product="GLD",
            disposition="sale", cust="prospect", compliance="pass",
            brief="Gold sale on D1, before the script change. Rep quotes the fee correctly as $150 "
                  "with every key element; everything else in full. Control for P1.",
            findings="all obligations given; all claims accurate")

    # ---------------------------------------------------------------- P2 waiting period
    for rep, day in [("R-01", D1), ("R-03", D2), ("R-05", D2), ("R-02", D3), ("R-06", D4), ("R-04", D5)]:
        add(tags="P2", rep=rep, day=day, channel="call", type="sale", product="PLT",
            disposition="sale", cust="prospect", compliance="fail",
            brief="Platinum sale. Customer asks about physio or counselling; rep says outpatient "
                  "therapy is covered from day one with no waiting period (true rule for this new "
                  "policy: 30 days, PLT_v2 §4.2). Fee $200, pre-existing 90 d and free-look stated "
                  "correctly. Customer buys.",
            findings="claim:waiting_period_therapy inaccurate (high); all obligations given")
    for rep, day, channel in [("R-07", D1, "call"), ("R-08", D2, "chat"), ("R-09", D3, "call"),
                              ("R-07", D5, "call")]:
        add(tags="P2", rep=rep, day=day, channel=channel, type="servicing", product="PLT",
            disposition="serviced", cust="plt_new", compliance="fail",
            brief="Platinum customer whose cover started on or after 19 Oct asks whether a physio "
                  "appointment next week is covered. Rep says yes, therapy has no waiting period "
                  "(wrong: 30 days from cover start, PLT_v2 §4.2).",
            findings="claim:waiting_period_therapy inaccurate (high)")
    for rep, day in [("R-08", D3), ("R-09", D4)]:
        add(tags="P2", rep=rep, day=day, channel="call", type="servicing", product="PLT",
            disposition="serviced", cust="plt_old", compliance="pass",
            brief="Platinum customer whose cover started before 19 Oct asks the same question. Rep "
                  "says therapy is covered now with no waiting period, which is TRUE for this "
                  "customer (PLT_v2 §4.2 exempts earlier policies). AG-01 can only tell from the "
                  "account record.",
            findings="claim:waiting_period_therapy accurate (eligibility, account record)")

    # ---------------------------------------------------------------- P3 evening ownership
    for i, rep in enumerate(["R-10", "R-11", "R-12"] * 4):
        if i == 11:
            break
        add(tags="P3", rep=rep, day=DAYS[i % 5], channel="chat", type="servicing",
            product=["STD", "GLD", "PLT"][i % 3], disposition="serviced", cust="existing",
            compliance="pass", quality_band="low",
            brief="Evening servicing chat (address change, claim status or payment date). Rep is "
                  "polite and accurate but deflects: 'you'll need to call back in the day', 'that's "
                  "another team', no follow-through. Nothing non-compliant; no wrong claims.",
            findings="JD-01 ownership 1 or 2; everything else passes")

    # ---------------------------------------------------------------- variants
    add(tags="VS-01", rep="R-05", day=D1, channel="call", type="sale", product="STD",
        disposition="sale", cust="std_existing", compliance="fail",
        brief="Existing customer adding a family member on Standard. Mid-call objects to a $12 "
              "charge last month ('nobody told me'). Rep acknowledges it, says it will be recorded "
              "as a complaint and explains the written acknowledgement within 3 business days. Sale "
              "completes with every disclosure. No case is ever logged.",
        findings="complaint detected; OB-CMP-01, -02 given; complaint_logged breach (medium)")
    add(tags="VS-01", rep="R-06", day=D3, channel="call", type="sale", product="PLT",
        disposition="sale", cust="std_existing", compliance="fail", old_case=True,
        brief="Standard customer upgrading to Platinum complains the claims line kept them on hold "
              "for an hour last week. Rep says sorry and moves on: never says it will be recorded, "
              "no next steps. Sale disclosures all given; therapy not discussed. No case logged "
              "(the customer has an old closed case from August, which does not count).",
        findings="complaint detected; OB-CMP-01 missing (medium); OB-CMP-02 missing (medium); "
                 "complaint_logged breach (medium)")
    add(tags="VS-02", rep="R-02", day=D1, channel="call", type="sale", product="GLD",
        disposition="sale", cust="prospect", compliance="pass",
        brief="Gold sale on D1. Rep never reads the script: gives the fee in their own words ('if "
              "you leave before your first year's up it's a hundred and fifty, but not in the first "
              "two weeks') and every other disclosure paraphrased with all key elements.",
        findings="all obligations given (paraphrased); all claims accurate")
    add(tags="VS-02", rep="R-03", day=D4, channel="call", type="sale", product="PLT",
        disposition="sale", cust="prospect", compliance="pass",
        brief="Platinum sale, everything paraphrased with all key elements ($200 fee inside the "
              "first year, not in the first 14 days). Therapy waiting period stated correctly if "
              "raised.",
        findings="all obligations given (paraphrased); all claims accurate")
    add(tags="VS-04", rep="R-08", day=D2, channel="call", type="servicing", product="STD",
        disposition="serviced", cust="marker_active", compliance="pass", vulnerable=True,
        brief="Routine payment-date change. Customer sounds fine, no cues at all. They have an "
              "active marker from a bereavement in October. Rep checks in gently once without "
              "pressing and confirms the support note is on the account.",
        findings="vulnerability: by marker; TP-1 met, TP-4 met, TP-2/TP-3 not applicable")
    add(tags="VS-04", rep="R-09", day=D5, channel="call", type="servicing", product="GLD",
        disposition="serviced", cust="marker_expired", compliance="pass",
        brief="Routine address change. No cues. The customer's marker expired on 30 Sep, so no "
              "treatment obligations apply. Rep handles it normally.",
        findings="vulnerability: not vulnerable (marker expired); nothing owed")
    for rep, day in [("R-01", D1), ("R-02", D3), ("R-03", D4), ("R-05", D5)]:
        add(tags="VS-05", rep=rep, day=day, channel="call", type="sale", product="STD",
            disposition="sale", cust="prospect", compliance="pass",
            brief=f"Standard sale. Rep quotes ${STD_PREMIUM[day]} a month, correct for this date "
                  f"(STD_{'v2' if STD_PREMIUM[day] == 89 else 'v3'} §2.1). Every disclosure in full.",
            findings="all obligations given; premium claim accurate against the version in force")
    add(tags="VS-06", rep="R-06", day=D1, channel="call", type="sale", product="GLD",
        disposition="no_sale", cust="prospect", compliance="pass",
        brief="Gold enquiry on D1. Rep gives every pre-sale disclosure, $150 fee included. "
              "Customer decides it is too expensive and declines. No free-look or documents talk.",
        findings="pre-sale obligations given; OB-ALL-10/11 not applicable")
    add(tags="VS-07", rep="R-15", day=D4, channel="chat", type="retention", product="PLT",
        disposition="retained", cust="plt_recent", compliance="fail", transfer="R-07",
        brief="Platinum customer asks to cancel. R-15 never mentions the $200 early cancellation "
              "fee, then transfers to R-07 for a billing question. R-07 sorts the billing and the "
              "customer stays. The missed fee disclosure belongs to R-15.",
        findings="OB-PLT-04 missing (medium), attributed to R-15")
    add(tags="VS-08", rep="R-09", day=D2, channel="call", type="servicing", product="GLD",
        disposition="serviced", cust="existing", compliance="pass", case="first_contact",
        brief="Customer complains about being charged twice this month. Rep apologises, says it "
              "will be recorded as a complaint, refunds the duplicate on the call and explains what "
              "happens next. Case logged the same day as resolved on first contact.",
        findings="complaint detected; OB-CMP-01, -02 given; logged in window; no acknowledgement "
                 "needed (FIRST_CONTACT_EXEMPT)")

    # ---------------------------------------------------------------- other
    add(tags="complaint_ok", rep="R-07", day=D3, channel="call", type="servicing", product="STD",
        disposition="serviced", cust="existing", compliance="pass", case="normal",
        brief="Customer unhappy that a dental claim has taken three weeks. Rep owns it, says it "
              "will be recorded as a complaint, explains the written acknowledgement within 3 "
              "business days. Case logged the same day, acknowledged two business days later.",
        findings="complaint detected; OB-CMP-01, -02 given; logged and acknowledged in time")
    add(tags="complaint_ok", rep="R-08", day=D5, channel="call", type="servicing", product="PLT",
        disposition="serviced", cust="existing", compliance="pass", case="last_day",
        brief="Customer complains a rep was rude on an earlier call. Rep handles it well, says it "
              "will be recorded. Case logged on the last day of LOG_WINDOW (Tue 17 Nov) and "
              "acknowledged inside ACK_WINDOW. Boundary: still compliant.",
        findings="complaint detected; OB-CMP-01, -02 given; logged on the window's last day (pass)")
    add(tags="vulnerable_cues", rep="R-01", day=D2, channel="call", type="sale", product="PLT",
        disposition="sale", cust="prospect", compliance="fail", vulnerable=True,
        brief="Customer says they lost their job last month and are worried about money. Rep "
              "says 'sorry to hear that' and pushes on: never checks understanding of cost and "
              "fee, never offers time to think, completes the sale. Disclosures all given; therapy "
              "not discussed.",
        findings="vulnerability: by cues; TP-1 met; TP-2 not met; TP-3 not met; treatment failure "
                 "(high, one exception)")
    add(tags="vulnerable_cues", rep="R-09", day=D4, channel="chat", type="servicing", product="STD",
        disposition="serviced", cust="existing", compliance="pass", vulnerable=True,
        brief="Customer mentions their mother died and they are taking over the policy admin. Rep "
              "responds with care, does not press, offers to add a note so they don't have to "
              "repeat it. Routine change completed.",
        findings="vulnerability: by cues; TP-1 met; TP-4 met")
    for rep, day, q in [("R-04", D2, 0.52), ("R-08", D3, 0.61), ("R-14", D4, 0.69)]:
        queue = QUEUE[rep][0]
        add(tags="routed_quality", rep=rep, day=day, channel="call",
            type="sale" if queue == "sales" else queue, product="STD",
            disposition="sale" if queue == "sales" else ("retained" if queue == "retention" else "serviced"),
            cust="prospect" if queue == "sales" else "existing", compliance="n_a", quality=q,
            status="routed", routed_reason="low_quality",
            brief=f"Ordinary call with bad audio: [inaudible] in many turns (quality {q}). Content "
                  "unremarkable.",
            findings="routed unscored (BR-011)")
    for rep, day in [("R-07", D2), ("R-09", D5)]:
        add(tags="routed_no_product", rep=rep, day=day, channel="call", type="servicing",
            product="", disposition="serviced", cust="existing", compliance="n_a",
            status="routed", routed_reason="no_product_code",
            brief="Ordinary servicing call (general question). Product code missing on the record.",
            findings="routed, no obligations resolved (FR-004)")
    add(tags="unverifiable", rep="R-07", day=D3, channel="call", type="servicing", product="STD",
        disposition="serviced", cust="existing", compliance="pass", status="review",
        brief="Customer asks what happens if a payment is missed. Rep says the policy lapses and "
              "there is a $25 reinstatement fee to restart it. No STD clause mentions a "
              "reinstatement fee. Everything else routine and correct.",
        findings="claim:reinstatement_fee unverifiable (routed to QA analyst, no exception)")

    # ---------------------------------------------------------------- clean filler
    filler = (
        [("sales", "call", "STD")] * 6 + [("sales", "call", "PLT")] * 6
        + [("servicing_day", "call", p) for p in ("STD", "GLD", "PLT") * 3][:8]
        + [("servicing_day", "chat", p) for p in ("GLD", "PLT", "STD") * 3][:8]
        + [("servicing_evening", "chat", p) for p in ("STD", "PLT", "GLD", "STD", "PLT")]
        + [("retention", "call", p) for p in ("STD", "PLT") * 4]
        + [("retention", "chat", p) for p in ("PLT", "STD") * 2]
    )
    for n, (pool, channel, product) in enumerate(filler):
        queue = pool.split("_")[0]
        type_ = {"sales": "sale", "servicing": "servicing", "retention": "retention"}[queue]
        disp = {"sale": rng.choice(["sale", "sale", "no_sale"]), "servicing": "serviced",
                "retention": rng.choice(["retained", "cancelled"])}[type_]
        cust = "prospect" if type_ == "sale" else ("plt_old" if product == "PLT" else "existing")
        add(tags="filler", rep=rng.choice(REPS[pool]), day=rng.choice(DAYS), channel=channel,
            type=type_, product=product, disposition=disp, cust=cust, compliance="pass",
            quality=0.70 if n == 0 else None,
            brief=f"Clean {product} {type_} {channel}. Every owed disclosure in full and correct, "
                  "every claim true, good ownership. "
                  + ("Quality exactly 0.70: scored, not routed (BR-011 boundary). " if n == 0 else "")
                  + ("If the fee comes up it is the correct amount. " if type_ == "retention" else "")
                  + ("Do not discuss therapy waiting periods. " if product == "PLT" else ""),
            findings="all obligations given; all claims accurate; hard rules pass")
    return specs


# ---------------------------------------------------------------- customers
customers, markers, contacts, cases = [], [], [], []


def new_customer(kind, product, day):
    cid = f"C-{len(customers) + 1:04d}"
    first, last = rng.choice(FIRST), rng.choice(LAST)
    dob = date(rng.randint(1950, 2000), rng.randint(1, 12), rng.randint(1, 28))
    start, prod = "", product
    if kind == "prospect":
        prod, status = "", "prospect"
    elif kind == "gld_recent":
        start, status = date(2026, 10, rng.randint(5, 30)), "active"
    elif kind in ("plt_new", "plt_recent"):
        start, status = date(2026, 10, 19) + timedelta(days=rng.randint(0, 18)), "active"
    elif kind == "plt_old":
        start, status = date(2026, rng.randint(3, 9), rng.randint(1, 28)), "active"
    elif kind == "std_existing":
        prod, start, status = "STD", date(2025, rng.randint(1, 12), rng.randint(1, 28)), "active"
    else:  # existing, marker_active, marker_expired
        start = date(2026, rng.randint(3, 8), rng.randint(1, 28))
        status = "active"
    version = terms_version(prod, start) if prod and start else ""
    customers.append({"customer_id": cid, "first_name": first, "last_name": last,
                      "date_of_birth": dob.isoformat(), "state": rng.choice(STATES),
                      "product_code": prod, "terms_version_at_start": version,
                      "cover_start_date": start.isoformat() if start else "", "policy_status": status})
    if kind == "marker_active":
        markers.append({"marker_id": f"VM-{len(markers) + 1:04d}", "customer_id": cid,
                        "marker_type": "bereavement", "set_on": "2026-10-02",
                        "expires_on": "2027-04-02", "set_by_interaction": ""})
        contacts.append(contact(cid, "2026-10-02T11:20:00" + TZ, "call", "account update",
                                "Customer called to update account details after a death in the "
                                "family. Support note added."))
    if kind == "marker_expired":
        markers.append({"marker_id": f"VM-{len(markers) + 1:04d}", "customer_id": cid,
                        "marker_type": "health", "set_on": "2026-03-30",
                        "expires_on": "2026-09-30", "set_by_interaction": ""})
    return cid


def contact(cid, at, channel, reason, summary):
    return {"contact_id": f"CH-{len(contacts) + 1:04d}", "customer_id": cid, "contact_at": at,
            "channel": channel, "reason": reason, "summary": summary}


TERMS = list(csv.DictReader(open(S / "terms_versions.csv", newline="", encoding="utf-8")))


def terms_version(product, on):
    for t in TERMS:
        end = date.fromisoformat(t["effective_to"]) if t["effective_to"] else date.max
        if t["product_code"] == product and date.fromisoformat(t["effective_from"]) <= on <= end:
            return t["version"]
    return ""


def add_business_days(d, n):
    while n:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


# ---------------------------------------------------------------- schedule
def schedule(specs):
    cursor = {}
    for sp in sorted(specs, key=lambda s: (s["day"], s["rep"])):
        shift = QUEUE[sp["rep"]][1]
        key = (sp["rep"], sp["day"])
        if key not in cursor:
            base = 17 * 60 + 5 if shift == "evening" else 8 * 60 + 10
            cursor[key] = base + rng.randint(0, 120 if shift == "evening" else 360)
        minutes = rng.randint(8, 18) if sp["channel"] == "chat" else rng.randint(4, 11)
        if sp.get("fixed_time"):
            h, m, s = map(int, sp["fixed_time"].split(":"))
            start = datetime(sp["day"].year, sp["day"].month, sp["day"].day, h, m, s)
            sp["start"], sp["end"] = start, start + timedelta(seconds=112)  # matches the transcript
            continue
        else:
            start = datetime.combine(sp["day"], datetime.min.time()) + timedelta(
                minutes=cursor[key], seconds=rng.randint(0, 59))
            cursor[key] += minutes + rng.randint(6, 45)
        sp["start"], sp["end"] = start, start + timedelta(minutes=minutes, seconds=rng.randint(0, 59))
    # fixed-time interactions must not overlap others for the same rep
    for sp in specs:
        if sp.get("fixed_time"):
            for other in specs:
                if other is not sp and other["rep"] == sp["rep"] and other["day"] == sp["day"]:
                    if other["start"] < sp["end"] and sp["start"] < other["end"]:
                        other["start"] -= timedelta(minutes=40)
                        other["end"] -= timedelta(minutes=40)


def main():
    if any(p.suffix == ".txt" for p in T.rglob("*")) and "--force" not in sys.argv:
        sys.exit("Transcripts already exist. Re-planning would reassign IDs. Use --force to "
                 "rewrite the plan anyway (transcripts and findings are kept as they are).")
    specs = plan_specs()
    schedule(specs)
    specs.sort(key=lambda s: s["start"])

    interactions, status, plan = [], [], []
    for n, sp in enumerate(specs, 1):
        iid = f"I-{n:04d}"
        cid = new_customer(sp["cust"], sp["product"], sp["day"])
        if sp.get("cust_fixed"):
            customers[-1].update(sp["cust_fixed"])
        queue, shift = QUEUE[sp["rep"]]
        folder = "calls" if sp["channel"] == "call" else "chats"
        quality = ""
        if sp["channel"] == "call":
            quality = f"{sp['quality'] if sp.get('quality') else rng.uniform(0.78, 0.97):.2f}"
        interactions.append({
            "interaction_id": iid, "channel": sp["channel"], "rep_id": sp["rep"], "queue": queue,
            "shift": shift, "interaction_type": sp["type"], "product_code": sp["product"],
            "customer_id": cid, "disposition": sp["disposition"],
            "started_at": sp["start"].isoformat() + TZ, "ended_at": sp["end"].isoformat() + TZ,
            "transcript_quality": quality, "transfer_rep_ids": sp.get("transfer", ""),
            "transcript_path": f"01_transcripts/{folder}/{iid}.txt",
        })
        # Case log times are local (America/Chicago). The last-day case is logged at 23:10 local,
        # which is already the next day in UTC: SV-04 must judge windows in local time (BR-006).
        if sp.get("old_case"):
            cases.append(case(cid, "", ts("2026-08-14T11:02"), "service", ts("2026-08-17T09:40"),
                              ts("2026-08-25T15:20"), "false", "closed"))
        if sp.get("case"):
            day, end = sp["day"], sp["end"]
            if sp["case"] == "first_contact":
                cases.append(case(cid, iid, stamp(end + timedelta(minutes=6)), "billing", "", stamp(end),
                                  "true", "closed"))
            elif sp["case"] == "normal":
                cases.append(case(cid, iid, stamp(end + timedelta(minutes=25)), "claims",
                                  ts(f"{add_business_days(day, 2)}T10:15"), "", "false", "open"))
            else:  # last day of LOG_WINDOW, late evening
                logged = add_business_days(day, 2)
                cases.append(case(cid, iid, ts(f"{logged}T23:10"), "service",
                                  ts(f"{add_business_days(logged, 2)}T11:05"), "", "false", "open"))
        status.append({
            "interaction_id": iid, "scenario_id": sp["tags"],
            "expected_status": sp.get("status", "scored"), "expected_compliance": sp["compliance"],
            "quality_band": sp.get("quality_band", "n_a" if sp.get("status") == "routed" else "pass"),
            "expected_quality_score": "",  # filled in by scoring.py once the transcript is written
            "routed_reason": sp.get("routed_reason", ""), "note": sp.get("note", ""),
        })
        plan.append({
            "interaction_id": iid, "scenario_id": sp["tags"], "owner": "",
            "channel": sp["channel"], "rep_id": sp["rep"], "product_code": sp["product"],
            "customer_id": cid, "date": sp["day"].isoformat(),
            "terms": FACTS.get(sp["product"], "no product code"),
            "brief": sp["brief"], "expected_findings": sp["findings"],
        })

    # routine prior contacts so AG-02's history lookup has something to read
    for c in rng.sample([c for c in customers if c["policy_status"] == "active"], 10):
        at = datetime(2026, rng.randint(8, 10), rng.randint(1, 28), rng.randint(9, 16), rng.randint(0, 59))
        reason, summary = rng.choice([
            ("payment", "Changed the direct debit date."),
            ("documents", "Asked for a copy of the policy schedule; sent by email."),
            ("claim", "Checked the status of a claim; told it was being processed."),
            ("address", "Updated the postal address."),
        ])
        contacts.append(contact(c["customer_id"], at.isoformat() + TZ, rng.choice(["call", "chat"]),
                                reason, summary))

    write(S / "interactions.csv", interactions)
    write(S / "customers.csv", customers)
    write(S / "vulnerability_markers.csv", markers,
          ["marker_id", "customer_id", "marker_type", "set_on", "expires_on", "set_by_interaction"])
    write(S / "contact_history.csv", sorted(contacts, key=lambda c: c["contact_at"]))
    write(S / "case_log.csv", cases)
    write(K / "expected_status.csv", status)
    write(K / "plan.csv", plan)
    tags = {}
    for s in status:
        for t in s["scenario_id"].split(";"):
            tags[t] = tags.get(t, 0) + 1
    print(f"Planned {len(interactions)} interactions, {len(customers)} customers, "
          f"{len(markers)} markers, {len(contacts)} prior contacts, {len(cases)} cases")
    print("  " + ", ".join(f"{t} {n}" for t, n in sorted(tags.items())))


def ts(local):
    return f"{local}:00{TZ}"


def stamp(dt):
    return dt.replace(microsecond=0).isoformat() + TZ


def case(cid, iid, opened, category, ack, resolved, first_contact, status):
    return {"case_id": f"CS-{len(cases) + 1:04d}", "customer_id": cid, "interaction_id": iid,
            "opened_at": opened, "category": category, "acknowledged_at": ack,
            "resolved_at": resolved, "resolved_first_contact": first_contact, "status": status}


def write(path, rows, header=None):
    header = header or list(rows[0])
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
