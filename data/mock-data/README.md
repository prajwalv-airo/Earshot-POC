# Earshot mock data

Fictional insurer **Cedarline Health Insurance**, three plans, one batch week **Mon 9 – Fri 13 Nov
2026** (D1–D5), run as daily batches after 17:00 Central. English only. Scope follows the 21 Dec
standup: three pattern scenarios with more data, one to four interactions per variant, and clean
filler around them, about 112 interactions in total (`05_answer_key/targets.yaml`).

```
python data/mock-data/plan.py                # already run; only re-run before transcripts exist
python data/mock-data/scoring.py             # fills in expected quality scores after transcripts change
python data/mock-data/validate.py            # 0 errors before every commit
python data/mock-data/validate.py --strict   # also fails on any shortfall against the targets
```

## Layout

| Folder | What it holds | Read by |
|---|---|---|
| `01_transcripts/` | `calls/I-xxxx.txt`, `chats/I-xxxx.txt` | SV-01, model calls, agents |
| `02_documents/` | Terms versions (numbered clauses), knowledge articles, scripts, complaint definition, treatment policy | AG-01, AG-02, AG-03, MC-02, MC-03 |
| `03_structured/` | Reference tables (reps, products, terms versions, change logs, training) and batch tables (interactions, customers, vulnerability markers, contact history, case log) | Tools and services |
| `04_config/` | `parameters.yaml`, `rubric.yaml`, `obligation_matrix.csv`, `severity_table.csv` | Services |
| `05_answer_key/` | `targets.yaml`, `expected_status.csv`, `expected_findings.csv`, `expected_clusters.csv` | **Never loaded by the app, never shown to a model** |

## The plans (`03_structured/terms_versions.csv`, `02_documents/terms/`)

| Plan | Premium | Minimum term | Early cancellation fee | Waiting periods | Versions |
|---|---|---|---|---|---|
| STD Standard | $89, **$94 from 12 Nov (D4)** | none | none | dental 180 d, pre-existing 365 d | v2, v3 |
| GLD Gold | $149 | 12 months | **$100, $150 from 1 Oct** | dental 90 d, pre-existing 180 d | v2, v3 |
| PLT Platinum | $229 | 12 months | $200 | pre-existing 90 d, **outpatient therapy 30 d from 19 Oct** (new policies only) | v1, v2 |

All plans: 14-day free-look; complaints acknowledged in writing within 3 business days. Cite
clauses as `GLD_v3 §3.2`.

## Change timeline (what AG-03 can find)

| Date | Change | Role |
|---|---|---|
| 4 Aug | KA-212 v4 (Platinum benefits) says therapy is covered from day one | Stale article behind P2 |
| 1 Oct | GLD v3 fee $150; KA-130 v7 and SCR-GLD-SALES v5 updated correctly | Background |
| 19 Oct | PLT v2 adds the 30-day therapy waiting period; KA-212 is **not** updated | Cause of P2 |
| 9 Nov (D1) | KA-140 v3 claims address; SCR-SVC-GENERAL v9 hold wording; TM-31 hold training | Examined and rejected |
| 10 Nov (D2) | **SCR-GLD-SALES v6** rebuilt from an old template quotes **$100**; used by sales **and** retention | Cause of P1 (and VS-09) |
| 10 Nov (D2) | TM-30 objection-handling training (sales) | Examined and rejected |
| 12 Nov (D4) | STD v3 premium $94; SCR-STD-SALES v3 and KA-101 v5 updated the same day | VS-05, nothing wrong |

Nothing in any history explains weak ownership on the evening servicing shift (R-10, R-11,
R-12, TL-3). That is deliberate: P3 must come out **not attributable**. Do not fix it.

## Scenarios

| ID | What happens | Count |
|---|---|---|
| P1 Wrong fee | GLD fee quoted as $100 on D2–D5 (sales and retention). Each gives a partial disclosure (low) and an inaccurate claim (high). Plus 3 correct D1 controls. I-0054 is the worked example and the VS-03 showcase | 18 + 3 |
| P2 Waiting period | "Therapy has no waiting period" on PLT. 10 inaccurate; 2 true for grandfathered customers (cover start before 19 Oct), which AG-01 can only tell from the account record | 12 |
| P3 Evening ownership | Servicing chats with ownership scored 2 or less, nothing non-compliant | 11 |
| VS-01 | Sale becomes a complaint; no case logged | 2 |
| VS-02 | Disclosure paraphrased with every key element | 2 |
| VS-04 | Active marker, no cues; plus one expired marker that must not apply | 2 |
| VS-05 | STD premium quoted $89 on D1–D3 and $94 on D4–D5, all accurate | 4 |
| VS-06 | Declined sale: no free-look or documents obligation | 1 |
| VS-07 | Chat transfer; the missed disclosure belongs to the first rep | 1 |
| VS-08 | Complaint refunded on the call; logged, no acknowledgement needed | 1 |
| VS-03, VS-09 | Inside P1 | – |
| Other | 2 complaints handled well (one logged on the window's last day), 2 vulnerable by cues (one treatment failure), 3 low-quality calls, 2 with no product code, 1 unverifiable claim, 45 clean filler | 55 |

## Formats

**Transcript** (calls and chats alike; chats use clock time and start = end):

```
interaction_id: I-0054
---
1 | 00:00:00 | 00:00:07 | R-04 | Thanks for calling Cedarline, my name is David. This call is recorded for quality and training.
2 | 00:00:08 | 00:00:12 | CUSTOMER | Hi, I'm looking at the Gold plan, I saw it online.
7 | 00:00:32 | 00:01:14 | HOLD |
```

Turn number, start, end, speaker, words. Speakers: a rep ID, `CUSTOMER`, `HOLD` (no words) or
`SYSTEM`. Silence is the gap between one turn's end and the next turn's start. A chat transfer
is a `SYSTEM | transfer to R-09` turn, and `transfer_rep_ids` lists the new rep. Poor call audio
is `[inaudible]` in the words and `transcript_quality` below 0.70.

**Answer key**: one `expected_status.csv` row per interaction (with its scenario tags), and one
`expected_findings.csv` row per check result. `turn` + `quote` must match the transcript word for
word (the validator checks). A missing disclosure has no quote.

`expected_result` values beyond the disclosure, claim and rubric ones: `complaint` is `detected`;
`complaint_logged` and `complaint_acknowledged` are `pass`, `breach` or `not_applicable`;
`vulnerability` is `vulnerable` or `not_vulnerable`; `TP-n` is `met`, `not_met` or
`not_applicable`; `routing` repeats the `routed_reason`.

**IDs**: `I-0042`, `C-0042`, `CS-0042`, `VM-0042`, `CH-0042`, findings `F-0042-01`.

## How the batch is built

1. **The plan (done).** `plan.py` decided all 112 interactions from a fixed seed: ID, rep, customer,
   time, product, what goes wrong. It wrote the batch tables in `03_structured/`,
   `05_answer_key/expected_status.csv`, and `05_answer_key/plan.csv`, which holds one brief per
   interaction: the terms in force, what the transcript must contain, and the expected findings.
   It refuses to run again once a transcript exists, because IDs would move.
2. **Split by scenario.** Fill in the `owner` column of `plan.csv` (e.g. sort by `scenario_id`).
   Everyone writes into the same folders; IDs never clash because the plan assigned them.
3. **Per interaction:** read the brief, write the `expected_findings.csv` rows, write the
   transcript, set `ended_at` in `interactions.csv` to match the transcript's length, run the
   validator. I-0054 is the model to copy.

   | Scenario | Script | Status |
   |---|---|---|
   | P1 Wrong fee (+VS-03, VS-09) | `build/p1_wrong_fee.py` | Done: 21 interactions, 36 exceptions, 2 clusters |
   | P2 Waiting period | `build/p2_waiting_period.py` | Done: 12 interactions, 10 exceptions, 1 cluster |
   | P3 Evening ownership | `build/p3_evening_ownership.py` | Done: 11 chats, 0 exceptions, 1 cluster (not attributable) |
   | VS-05 Terms change mid-batch | `build/vs05_terms_change.py` | Done: 4 interactions, all accurate against their own version |
   | VS-02 Paraphrased disclosure | `build/vs02_paraphrase.py` | Done: 2 interactions, every disclosure given in the rep's own words |
   | VS-01 Sale becomes complaint | `build/vs01_sale_to_complaint.py` | Done: 2 interactions, 4 exceptions |
   | VS-04 Vulnerability marker | `build/vs04_vulnerability_marker.py` | Done: 2 interactions, one active and one expired marker |
   | VS-06 Declined sale | `build/vs06_declined_sale.py` | Done: 1 interaction, post-sale obligations not applicable |
   | VS-07 Chat transfer | `build/vs07_chat_transfer.py` | Done: 1 interaction, 1 exception, owed by the first rep |
   | VS-08 Resolved on contact | `build/vs08_resolved_on_contact.py` | Done: 1 interaction, logged and exempt from acknowledgement |
   | Routing cases | `build/routing.py` | Done: 5 interactions, 3 low quality and 2 with no product code |
   | Other cases (2 complaints, 2 vulnerable by cues, 1 unverifiable) | `build/other_cases.py` | Done: 5 interactions, 1 exception |
   | Clean filler | `build/filler.py` | Done: 45 interactions, 0 exceptions (I-0078 at quality 0.70 is scored) |
   Or describe the conversations in a script under `build/` (see `build/p1_wrong_fee.py`):
   `build/common.py` times the turns, writes the transcript, finds each finding's turn from its
   quote and updates `ended_at` and `expected_findings.csv`. Re-running rewrites only those
   interactions.
4. **Hand-write ~20 first** (one or two per scenario), check them, then generate the rest with a
   model from the briefs, with the validator in the loop.
5. **Done** when `validate.py --strict` passes and someone has read a sample.

## Rules for writing data

1. **Answer first.** Decide what goes wrong (usually nothing), write the answer-key rows, then
   write a transcript that matches.
2. **Label every claim**, the true ones too.
3. **Inputs stay neutral.** No file name, column or line in `01`–`04` may hint at an answer
   ("trap", "decoy", scenario IDs). The validator scans for these. Scenario tags live only in
   `05_answer_key/`.
4. **Nothing extra may fail.** Filler gives every disclosure in full and makes only true claims.
   After 10 Nov a Gold rep who mentions the fee says $150 unless they are in P1.
5. **Exact wording only where a hard rule looks for it** ("call is recorded", "chat is recorded").
   Vary everything else: reps paraphrase, mix "$150" and "a hundred and fifty dollars".
6. **P3 needs no cause.** Keep other low ownership scores rare and scattered.
7. **Unverifiable means no clause addresses it.** Have the rep quote a charge no clause mentions.
   Never leave a gap in a live product's terms: every claim about it that day would become
   unverifiable.
8. **Use reference IDs as they are.** Reps from `reps.csv` (queue and shift must match), products
   STD/GLD/PLT, obligations from `obligation_matrix.csv`.
9. **Don't save CSVs from Excel.** It rewrites dates. Use a text editor or a script.
10. **Generate with a different model from the one that grades**, where possible. A model finds
    its own writing easy to read.
