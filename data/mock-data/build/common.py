"""Shared helper for the scenario build scripts in this folder.

A build script describes each conversation turn by turn and lists its expected findings by
quote. This helper:
  - times the turns (calls: offsets from the start, about 2.7 words a second; chats: clock time),
  - writes the transcript to 01_transcripts/,
  - finds the turn each finding quotes (so a quote can never point at the wrong turn),
  - sets ended_at in interactions.csv to the transcript's real length,
  - replaces this interaction's rows in 05_answer_key/expected_findings.csv.

Run a build script again and it rewrites the same interactions, nothing else.
"""

import csv
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S, K = ROOT / "03_structured", ROOT / "05_answer_key"


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write(path, rows, header):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


INTERACTIONS = {r["interaction_id"]: r for r in _read(S / "interactions.csv")}
CUSTOMERS = {r["customer_id"]: r for r in _read(S / "customers.csv")}
REPS = {r["rep_id"]: r for r in _read(S / "reps.csv")}
PLAN = {r["interaction_id"]: r for r in _read(K / "plan.csv")}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


class Conversation:
    def __init__(self, iid):
        self.iid = iid
        self.row = INTERACTIONS[iid]
        self.customer = CUSTOMERS[self.row["customer_id"]]
        self.rep_id = self.row["rep_id"]
        self.speaker = self.rep_id          # changes after a transfer
        self.rep_first = REPS[self.rep_id]["name"].split()[0]
        self.is_chat = self.row["channel"] == "chat"
        self.start = datetime.fromisoformat(self.row["started_at"])
        self.turns = []                      # (speaker, text, start_s, end_s)
        self.findings = []
        self._t = 0

    # ------------------------------------------------------------ turns
    def _add(self, speaker, text, seconds=None, gap=None):
        words = len(text.split())
        if self.is_chat:
            gap = gap if gap is not None else 15 + (len(self.turns) * 7) % 40 + words // 2
            start = self._t + (gap if self.turns else 0)
            end = start
        else:
            gap = gap if gap is not None else 1 + len(self.turns) % 2
            start = self._t + (gap if self.turns else 0)
            end = start + (seconds if seconds is not None else max(1, round(words / 2.7)))
        self.turns.append((speaker, text, start, end))
        self._t = end
        return self

    def rep(self, text, **kw):
        return self._add(self.speaker, text, **kw)

    def cust(self, text, **kw):
        return self._add("CUSTOMER", text, **kw)

    def hold(self, seconds):
        return self._add("HOLD", "", seconds=seconds)

    def transfer(self, to_rep):
        self._add("SYSTEM", f"transfer to {to_rep}")
        self.speaker = to_rep
        return self

    # ------------------------------------------------------------ helpers for words
    @property
    def dob_spoken(self):
        d = date.fromisoformat(self.customer["date_of_birth"])
        return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"

    @property
    def name(self):
        return f"{self.customer['first_name']} {self.customer['last_name']}"

    # ------------------------------------------------------------ findings
    def find(self, capability, check_id, result, quote="", source="", severity="", note=""):
        """quote must appear in exactly the turn it refers to; the first turn containing it wins.
        Leave quote empty for things that were never said (a missing disclosure)."""
        self.findings.append((capability, check_id, str(result), quote, source, severity, note))
        return self

    # ------------------------------------------------------------ output
    def _clock(self, s):
        if self.is_chat:
            return (self.start + timedelta(seconds=s)).strftime("%H:%M:%S")
        return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"

    def build(self):
        lines = [f"interaction_id: {self.iid}", "---"]
        for n, (who, text, a, b) in enumerate(self.turns, 1):
            lines.append(f"{n} | {self._clock(a)} | {self._clock(b)} | {who} | {text}".rstrip())
        path = ROOT / self.row["transcript_path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.row["ended_at"] = (self.start + timedelta(seconds=self._t + (0 if self.is_chat else 1))).isoformat()

        rows = []
        for n, (cap, check, result, quote, source, severity, note) in enumerate(self.findings, 1):
            turn = ""
            if quote:
                hits = [i for i, (_, text, _, _) in enumerate(self.turns, 1) if quote in text]
                if not hits:
                    raise SystemExit(f"{self.iid}: quote not in any turn: {quote!r}")
                turn = str(hits[0])
            rows.append({"finding_id": f"F-{self.iid[2:]}-{n:02d}", "interaction_id": self.iid,
                         "capability": cap, "check_id": check, "expected_result": result,
                         "turn": turn, "quote": quote, "source_ref": source,
                         "severity": severity, "note": note})
        return rows


def save(conversations):
    """Write every conversation, then update interactions.csv and expected_findings.csv once."""
    new_rows, ids = [], set()
    for c in conversations:
        new_rows += c.build()
        ids.add(c.iid)
    header = list(next(iter(INTERACTIONS.values())))
    _write(S / "interactions.csv", list(INTERACTIONS.values()), header)
    path = K / "expected_findings.csv"
    keep = [r for r in _read(path) if r["interaction_id"] not in ids]
    header = ["finding_id", "interaction_id", "capability", "check_id", "expected_result", "turn",
              "quote", "source_ref", "severity", "note"]
    _write(path, sorted(keep + new_rows, key=lambda r: r["finding_id"]), header)
    print(f"wrote {len(conversations)} transcripts and {len(new_rows)} expected findings")


CLUSTER_HEADER = ["cluster_id", "failure_type", "grouped_by", "group_value", "member_interaction_ids",
                  "first_occurrence", "expected_cause", "cause_source_ref", "rejected_evidence", "note"]


def set_clusters(prefix, clusters):
    """Replace every expected cluster whose id starts with `prefix` by `clusters` (list of dicts)."""
    path = K / "expected_clusters.csv"
    rows = [r for r in _read(path) if not r["cluster_id"].startswith(prefix)] + clusters
    _write(path, sorted(rows, key=lambda r: r["cluster_id"]), CLUSTER_HEADER)
