"""Check the Earshot mock data (W-006).

Checks that every file holds together: references between tables, the transcript format, and
that every answer-key quote appears word for word in the turn it cites. Then compares the
answer key with 05_answer_key/targets.yaml.

It cannot tell whether a conversation sounds real or whether a claim truly contradicts a
clause. Someone still reads a sample.

Usage (from the repo root): python data/mock-data/validate.py
Exit code 0 when there are no errors. Shortfalls against the targets are warnings until the
batch is complete; pass --strict to make them errors.
"""
import csv
import re
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
S, C, D, K, T = (ROOT / p for p in ("03_structured", "04_config", "02_documents", "05_answer_key", "01_transcripts"))
STRICT = "--strict" in sys.argv
errors, warnings = [], []


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


HEADERS = {
    S / "interactions.csv": "interaction_id,channel,rep_id,queue,shift,interaction_type,product_code,customer_id,disposition,started_at,ended_at,transcript_quality,transfer_rep_ids,transcript_path",
    S / "customers.csv": "customer_id,first_name,last_name,date_of_birth,state,product_code,terms_version_at_start,cover_start_date,policy_status",
    S / "vulnerability_markers.csv": "marker_id,customer_id,marker_type,set_on,expires_on,set_by_interaction",
    S / "contact_history.csv": "contact_id,customer_id,contact_at,channel,reason,summary",
    S / "case_log.csv": "case_id,customer_id,interaction_id,opened_at,category,acknowledged_at,resolved_at,resolved_first_contact,status",
    K / "expected_status.csv": "interaction_id,scenario_id,expected_status,expected_compliance,quality_band,expected_quality_score,routed_reason,note",
    K / "expected_findings.csv": "finding_id,interaction_id,capability,check_id,expected_result,turn,quote,source_ref,severity,note",
    K / "expected_clusters.csv": "cluster_id,failure_type,grouped_by,group_value,member_interaction_ids,first_occurrence,expected_cause,cause_source_ref,rejected_evidence,note",
}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    want = HEADERS.get(path)
    if want:
        with open(path, newline="", encoding="utf-8") as f:
            got = ",".join(next(csv.reader(f)))
        if got != want:
            err(f"{path.relative_to(ROOT)}: header changed\n    want {want}\n    got  {got}")
    for i, r in enumerate(rows, 2):
        if None in r or None in r.values():
            err(f"{path.relative_to(ROOT)} line {i}: wrong number of columns (quote cells that contain commas)")
    return rows


def unique(rows, key, where):
    out = {}
    for r in rows:
        if r[key] in out:
            err(f"{where}: duplicate {key} {r[key]}")
        out[r[key]] = r
    return out


def d(s):
    return date.fromisoformat(s)


# ---------------------------------------------------------------- reference data
P = yaml.safe_load((C / "parameters.yaml").read_text())
rubric = yaml.safe_load((C / "rubric.yaml").read_text())
B0, B1 = P["BATCH_START"], P["BATCH_END"]
reps = unique(read(S / "reps.csv"), "rep_id", "reps.csv")
products = unique(read(S / "products.csv"), "product_code", "products.csv")
terms = read(S / "terms_versions.csv")
obligations = unique(read(C / "obligation_matrix.csv"), "obligation_id", "obligation_matrix.csv")
# config versions (WBS 03.6, 03.7): every row carries one, in force before the batch starts
for name, rows in [("obligation_matrix.csv", list(obligations.values())),
                   ("severity_table.csv", read(C / "severity_table.csv"))]:
    for r in rows:
        if not r.get("version") or not r.get("effective_from"):
            err(f"{name}: every row needs version and effective_from")
            break
        if d(r["effective_from"]) > B0:
            err(f"{name}: {r['version']} takes effect after the batch starts")
            break
if not rubric.get("version") or d(str(rubric.get("effective_from"))) > B0:
    err("rubric.yaml: needs version and an effective_from on or before the batch start")
for t in terms:
    if not (ROOT / t["document"]).exists():
        err(f"terms_versions.csv: missing {t['document']}")
for t in read(S / "training_records.csv"):
    if t.get("status") not in ("completed", "in_progress", "assigned", "overdue"):
        err(f"training_records.csv {t['record_id']}: status must be completed, in_progress, assigned or overdue")
    elif t["status"] == "completed" and not t["completed_on"]:
        err(f"training_records.csv {t['record_id']}: completed but no completed_on date")
for a in read(S / "knowledge_article_index.csv"):
    if a["document"] and not (ROOT / a["document"]).exists():
        err(f"knowledge_article_index.csv: missing {a['document']}")


def terms_in_force(product, on):
    """BR-004: a version applies from the start of its effective date."""
    for t in terms:
        end = d(t["effective_to"]) if t["effective_to"] else date.max
        if t["product_code"] == product and d(t["effective_from"]) <= on <= end:
            return t
    return None


# ---------------------------------------------------------------- batch data
inter = unique(read(S / "interactions.csv"), "interaction_id", "interactions.csv")
cust = unique(read(S / "customers.csv"), "customer_id", "customers.csv")
markers = read(S / "vulnerability_markers.csv")
contacts = read(S / "contact_history.csv")
cases = read(S / "case_log.csv")
status = unique(read(K / "expected_status.csv"), "interaction_id", "expected_status.csv")
findings = read(K / "expected_findings.csv")
unique(findings, "finding_id", "expected_findings.csv")
clusters = read(K / "expected_clusters.csv")
targets = yaml.safe_load((K / "targets.yaml").read_text())

ID = {"interaction_id": r"I-\d{4}", "customer_id": r"C-\d{4}", "case_id": r"CS-\d{4}",
      "marker_id": r"VM-\d{4}", "contact_id": r"CH-\d{4}", "finding_id": r"F-\d{4}-\d{2}"}
for name, rows in [("interactions", inter.values()), ("customers", cust.values()), ("case_log", cases),
                   ("vulnerability_markers", markers), ("contact_history", contacts), ("findings", findings)]:
    for r in rows:
        key = next(iter(r))
        if key in ID and not re.fullmatch(ID[key], r[key]):
            err(f"{name}: id {r[key]} should look like {ID[key]}")

# ---------------------------------------------------------------- transcripts
TURN = re.compile(r"^(\d+) \| (\d{2}:\d{2}:\d{2}) \| (\d{2}:\d{2}:\d{2}) \| (R-\d{2}|CUSTOMER|HOLD|SYSTEM) \|(.*)$")
turns = {}


def secs(hms):
    h, m, s = map(int, hms.split(":"))
    return h * 3600 + m * 60 + s


def load_transcript(iid, row):
    path = ROOT / row["transcript_path"]
    if not path.exists():
        (err if STRICT else warn)(f"{iid}: transcript not written yet ({row['transcript_path']})")
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) < 3 or lines[0] != f"interaction_id: {iid}" or lines[1] != "---":
        err(f"{row['transcript_path']}: must start with 'interaction_id: {iid}' then '---'")
        return
    allowed = {row["rep_id"], *filter(None, row["transfer_rep_ids"].split(";"))}
    out, prev_end, inaudible, transferred = {}, -1, False, False
    for n, line in enumerate(lines[2:], 1):
        m = TURN.match(line)
        if not m:
            err(f"{row['transcript_path']} turn {n}: bad line: {line[:70]}")
            continue
        num, start, end, who, text = int(m[1]), secs(m[2]), secs(m[3]), m[4], m[5].strip()
        if num != n:
            err(f"{row['transcript_path']}: turn {num} out of sequence (expected {n})")
        if end < start or start < prev_end:
            err(f"{row['transcript_path']} turn {num}: times overlap or run backwards")
        if who.startswith("R-") and who not in allowed:
            err(f"{row['transcript_path']} turn {num}: {who} is not rep_id or a transfer rep")
        if who == "HOLD" and text:
            err(f"{row['transcript_path']} turn {num}: HOLD turns carry no words")
        if who == "SYSTEM" and text.startswith("transfer to"):
            transferred = True
        inaudible |= "[inaudible]" in text
        prev_end = end
        out[num] = text
    if row["transfer_rep_ids"] and not transferred:
        err(f"{iid}: transfer_rep_ids set but no 'SYSTEM | transfer to R-xx' turn")
    if row["channel"] == "call" and row["transcript_quality"]:
        if inaudible and float(row["transcript_quality"]) >= P["MIN_TRANSCRIPT_QUALITY"]:
            warn(f"{iid}: has [inaudible] but quality {row['transcript_quality']} would still be scored")
    turns[iid] = out


for iid, r in inter.items():
    rep = reps.get(r["rep_id"])
    if not rep:
        err(f"{iid}: unknown rep {r['rep_id']}")
    elif (rep["queue"], rep["shift"]) != (r["queue"], r["shift"]):
        err(f"{iid}: {r['rep_id']} works {rep['queue']}/{rep['shift']}, row says {r['queue']}/{r['shift']}")
    for t in filter(None, r["transfer_rep_ids"].split(";")):
        if t not in reps:
            err(f"{iid}: unknown transfer rep {t}")
    if r["channel"] not in ("call", "chat"):
        err(f"{iid}: channel must be call or chat")
    if r["disposition"] not in ("sale", "no_sale", "serviced", "retained", "cancelled"):
        err(f"{iid}: disposition must be sale, no_sale, serviced, retained or cancelled")
    if r["interaction_type"] not in ("sale", "servicing", "retention"):
        err(f"{iid}: interaction_type must be sale, servicing or retention")
    if r["customer_id"] not in cust:
        err(f"{iid}: customer {r['customer_id']} not in customers.csv")
    if r["channel"] == "call" and not r["transcript_quality"]:
        err(f"{iid}: calls need transcript_quality")
    if r["channel"] == "chat" and r["transcript_quality"]:
        err(f"{iid}: chats leave transcript_quality blank")
    try:
        st, en = datetime.fromisoformat(r["started_at"]), datetime.fromisoformat(r["ended_at"])
        if en <= st:
            err(f"{iid}: ended_at is not after started_at")
        if not B0 <= st.date() <= B1:
            err(f"{iid}: {st.date()} is outside the batch {B0}..{B1}")
        if r["product_code"] and r["product_code"] not in products:
            err(f"{iid}: unknown product {r['product_code']}")
    except ValueError as e:
        err(f"{iid}: bad timestamp ({e})")
    load_transcript(iid, r)

for c in cust.values():
    if c["product_code"] and c["cover_start_date"]:
        t = terms_in_force(c["product_code"], d(c["cover_start_date"]))
        if t and c["terms_version_at_start"] != t["version"]:
            err(f"{c['customer_id']}: cover started {c['cover_start_date']} under {t['version']}, row says {c['terms_version_at_start']}")
for name, rows in [("vulnerability_markers", markers), ("contact_history", contacts), ("case_log", cases)]:
    for r in rows:
        if r["customer_id"] and r["customer_id"] not in cust:
            err(f"{name}: customer {r['customer_id']} not in customers.csv")
for r in cases:
    if r["interaction_id"] and r["interaction_id"] not in inter:
        err(f"case_log {r['case_id']}: unknown interaction {r['interaction_id']}")
    try:
        stamps = {k: datetime.fromisoformat(r[k]) for k in ("opened_at", "acknowledged_at", "resolved_at") if r[k]}
        if any(t.tzinfo is None for t in stamps.values()):
            err(f"case_log {r['case_id']}: timestamps need a UTC offset (e.g. -06:00)")
        elif "acknowledged_at" in stamps and stamps["acknowledged_at"] < stamps["opened_at"]:
            err(f"case_log {r['case_id']}: acknowledged before it was opened")
    except (ValueError, KeyError) as e:
        err(f"case_log {r['case_id']}: bad or missing timestamp ({e})")
for r in markers:
    if r["expires_on"] and r["expires_on"] < r["set_on"]:
        err(f"vulnerability_markers {r['marker_id']}: expires before it was set")

# ---------------------------------------------------------------- answer key
OTHER = re.compile(r"^(claim:[a-z_]+|complaint|complaint_logged|complaint_acknowledged|vulnerability|TP-\d|routing|low_ownership)$")
rubric_ids = {i["id"] for i in rubric["hard_items"] + rubric["judgement_items"]}
CLAUSE = re.compile(r"^([A-Z]{3}_v\d) §(\d+\.\d+)$")
for f in findings:
    fid, iid = f["finding_id"], f["interaction_id"]
    if iid not in inter:
        err(f"{fid}: unknown interaction {iid}")
        continue
    if f["check_id"] not in obligations and f["check_id"] not in rubric_ids and not OTHER.match(f["check_id"]):
        err(f"{fid}: unknown check_id {f['check_id']}")
    if f["quote"]:
        text = turns.get(iid, {}).get(int(f["turn"] or 0))
        if text is None:
            err(f"{fid}: turn {f['turn']} not in the transcript")
        elif f["quote"] not in text:
            err(f"{fid}: quote not found word for word in turn {f['turn']}")
    m = CLAUSE.match(f["source_ref"])
    if m:
        doc = D / "terms" / f"{m[1]}.md"
        if not doc.exists() or f"{m[2]} " not in doc.read_text(encoding="utf-8"):
            err(f"{fid}: {f['source_ref']} does not exist")
missing = set(inter) - set(status)
if missing:
    err(f"{len(missing)} interactions have no expected_status row: {sorted(missing)[:5]}")
for iid in set(status) - set(inter):
    err(f"expected_status.csv: unknown interaction {iid}")

# ---------------------------------------------------------------- expected quality scores
sys.path.insert(0, str(ROOT))
from scoring import expected_scores  # noqa: E402

for iid, (score, band, problem) in expected_scores().items():
    row = status.get(iid)
    if not row:
        continue
    if problem and problem != "not written yet":
        err(f"{iid}: cannot score: {problem}")
    stored = row["expected_quality_score"]
    want = "" if score is None else f"{score:.1f}"
    if (score is not None or problem is None) and (stored != want or row["quality_band"] != band):
        err(f"{iid}: expected_quality_score/quality_band are {stored or '-'}/{row['quality_band']}, rules give "
            f"{want or '-'}/{band}: run python data/mock-data/scoring.py")

# ---------------------------------------------------------------- answers must not leak
LEAK = re.compile(r"\b(VS-\d{2}|P[123]_|scenario|answer key|trap|decoy)\b", re.I)
for folder in (T, D, S, C):
    for path in folder.rglob("*"):
        if path.is_file() and (LEAK.search(path.name) or LEAK.search(path.read_text(encoding="utf-8", errors="ignore"))):
            err(f"{path.relative_to(ROOT)}: mentions a scenario or answer; inputs must stay neutral")

# ---------------------------------------------------------------- against the targets
tags = Counter(tag for r in status.values() for tag in r["scenario_id"].split(";") if tag)
have = {
    "interactions": len(inter),
    **{p: tags[p.split("_")[0]] for p in targets["patterns"]},
    **{v: tags[v] for v in targets["variants"]},
    "complaints": sum(1 for f in findings if f["check_id"] == "complaint" and f["expected_result"] == "detected"),
    "routed": sum(1 for r in status.values() if r["expected_status"] == "routed"),
    "exceptions": sum(1 for f in findings if f["severity"]),
}
want = {
    "interactions": targets["interactions"],
    **{p: v["interactions"] + v.get("controls", 0) for p, v in targets["patterns"].items()},
    **{v: n for v, n in targets["variants"].items() if n},
    "complaints": targets["totals"]["complaints"],
    "routed": targets["totals"]["routed"],
    "exceptions": targets["totals"]["exceptions"],
}

print(f"Earshot mock data: {len(inter)} interactions, {len(findings)} expected findings, {len(clusters)} clusters")
print(f"  {'figure':28s} {'have':>5s} {'target':>7s}")
for k, w in want.items():
    mark = "" if have.get(k, 0) == w else "  <"
    print(f"  {k:28s} {have.get(k, 0):5d} {w:7d}{mark}")
    if have.get(k, 0) != w:
        (err if STRICT else warn)(f"{k}: {have.get(k, 0)} of {w}")
pending = [w for w in warnings if "not written yet" in w]
if pending:
    print(f"  transcripts still to write: {len(pending)}")
for w in warnings:
    if "not written yet" not in w:
        print("WARN ", w)
for e in errors:
    print("ERROR", e)
print(f"{len(errors)} errors, {len(warnings)} warnings")
sys.exit(1 if errors else 0)
