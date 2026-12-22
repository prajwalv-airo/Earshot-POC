"""Expected quality scores for the answer key (WBS 03.6: verify expected score calculations).

Applies the scoring rules in 04_config/rubric.yaml to the expected findings, so every scored
interaction has the quality score SV-05 should produce. Compliance is not part of this score
(BR-001): it is reported separately.

  judgement item  weight x (score - 1) / 4      (1 -> 0, 3 -> half, 5 -> full)
  hard item       weight if pass or not applicable, 0 if fail
  quality score   sum of points, 0-100, one decimal
  quality band    pass if score >= pass_quality_score and no auto_fail item failed; fail
                  otherwise; n_a for routed interactions

Hard items come from expected_findings.csv where labelled. HR-04 (hold limit) and HR-05
(silence limit) are measured from the transcript when not labelled. HR-03 (hold announced)
needs a label whenever a call has a hold: it is a judgement about words, not timings.

Usage (from the repo root):
  python data/mock-data/scoring.py     writes expected_quality_score and quality_band
                                       into 05_answer_key/expected_status.csv
validate.py imports expected_scores() and fails if the stored values differ.
"""

import csv
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
K = ROOT / "05_answer_key"
HEADER = ["interaction_id", "scenario_id", "expected_status", "expected_compliance", "quality_band",
          "expected_quality_score", "routed_reason", "note"]


def _secs(hms):
    h, m, s = map(int, hms.split(":"))
    return h * 3600 + m * 60 + s


def _turns(path):
    out = []
    for line in path.read_text(encoding="utf-8").splitlines()[2:]:
        num, start, end, who, *_ = [x.strip() for x in line.split("|")]
        out.append((who, _secs(start), _secs(end)))
    return out


def _measured(item, channel, turns, rubric_item):
    """HR-04 / HR-05 from timings. Returns pass, fail or not_applicable."""
    holds = [(a, b) for who, a, b in turns if who == "HOLD"]
    if item == "HR-04":
        if not holds:
            return "not_applicable"
        return "fail" if any(b - a > 120 for a, b in holds) else "pass"
    if item == "HR-05":
        if channel != "call":
            return "not_applicable"
        gaps = [nxt[1] - cur[2] for cur, nxt in zip(turns, turns[1:])
                if cur[0] != "HOLD" and nxt[0] != "HOLD"]
        return "fail" if any(g > 45 for g in gaps) else "pass"
    raise ValueError(item)


def expected_scores():
    """{interaction_id: (score or None, band, problem or None)} for every interaction."""
    rubric = yaml.safe_load((ROOT / "04_config" / "rubric.yaml").read_text())
    pass_mark = rubric["pass_quality_score"]
    hard = {i["id"]: i for i in rubric["hard_items"]}
    judgement = {i["id"]: i for i in rubric["judgement_items"]}
    inter = {r["interaction_id"]: r for r in csv.DictReader(open(ROOT / "03_structured" / "interactions.csv"))}
    status = {r["interaction_id"]: r for r in csv.DictReader(open(K / "expected_status.csv"))}
    labels = {}
    for f in csv.DictReader(open(K / "expected_findings.csv")):
        if f["check_id"] in hard or f["check_id"] in judgement:
            labels.setdefault(f["interaction_id"], {})[f["check_id"]] = f["expected_result"]

    out = {}
    for iid, s in status.items():
        if s["expected_status"] == "routed":
            out[iid] = (None, "n_a", None)
            continue
        path = ROOT / inter[iid]["transcript_path"]
        mine = labels.get(iid, {})
        if not path.exists() or not mine:
            out[iid] = (None, s["quality_band"], "not written yet")
            continue
        missing = [j for j in judgement if j not in mine]
        if missing:
            out[iid] = (None, s["quality_band"], f"no expected score for {', '.join(missing)}")
            continue
        turns = _turns(path)
        points, auto_failed, problem = 0.0, False, None
        for hid, h in hard.items():
            result = mine.get(hid)
            if result is None:
                if hid in ("HR-04", "HR-05"):
                    result = _measured(hid, inter[iid]["channel"], turns, h)
                elif hid == "HR-03" and any(who == "HOLD" for who, _, _ in turns):
                    problem = "call has a hold but no HR-03 label"
                    result = "not_applicable"
                elif hid == "HR-03":
                    result = "not_applicable"
                else:
                    problem = f"no {hid} label"
                    result = "not_applicable"
            if result == "fail":
                auto_failed |= bool(h.get("auto_fail"))
            else:
                points += h["weight"]
        for jid, j in judgement.items():
            points += j["weight"] * (int(mine[jid]) - 1) / 4
        score = round(points, 1)
        band = "pass" if score >= pass_mark and not auto_failed else "fail"
        out[iid] = (score, band, problem)
    return out


def main():
    scores = expected_scores()
    rows = list(csv.DictReader(open(K / "expected_status.csv")))
    for r in rows:
        score, band, _ = scores[r["interaction_id"]]
        r["expected_quality_score"] = "" if score is None else f"{score:.1f}"
        r["quality_band"] = band
    with open(K / "expected_status.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER, lineterminator="\n")
        w.writeheader()
        w.writerows({k: r.get(k, "") for k in HEADER} for r in rows)
    done = [v for v in scores.values() if v[0] is not None]
    print(f"scored {len(done)} interactions: {sum(v[1] == 'pass' for v in done)} pass, "
          f"{sum(v[1] == 'fail' for v in done)} fail")
    for iid, (_, _, problem) in sorted(scores.items()):
        if problem and problem != "not written yet":
            print(f"  {iid}: {problem}")


if __name__ == "__main__":
    main()
