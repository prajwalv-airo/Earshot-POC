# Mock data guide

## The main idea: decide the answer first

For each interaction, decide what goes wrong (usually nothing), write that down as labels, then
write a transcript that matches. Working the other way round means someone has to read 1,200
transcripts to find out what is in them.

The labels are also how we will show that Earshot is right. No acceptance test in the BRD
measures accuracy, so these labels are the only evidence we will have.

## Order of work

1. **Set up the week pack.** Copy `config`, `inputs/terms`, `inputs/articles`,
   `inputs/treatment_policy.md`, `script_changes.csv` and `terms_changes.csv` from
   `packs/sample` to the same places in `packs/week`.
2. **Agree the reference documents.** Terms, rubric, obligation matrix, treatment policy and
   complaint definition. Every label points at an ID in these files, so finish them before
   writing transcripts. The sample versions are placeholders that need expert review.
3. **Build the tables and the plan.** Reps, customers, interactions, case log, contact history
   and training, plus the choice of which interactions fail. This can run alongside step 2.
4. **Write transcripts and labels.** Do 20 by hand first and check them. Generate the rest only
   once those 20 pass and read well.
5. **Read a sample.** The checker proves that quotes and IDs match. It cannot tell whether a
   conversation sounds real or whether a claim truly contradicts a clause.

## Files in a pack

| File | What it holds |
|---|---|
| `config/parameters.yaml` | Thresholds, time windows and batch dates |
| `config/rubric.yaml` | Hard rules and judgement items, with weights |
| `config/obligation_matrix.yaml` | What a rep must say, and when |
| `config/severity.yaml` | Severity for each failure type |
| `config/complaint_definition.md` | What counts as a complaint |
| `inputs/interactions.csv` | One row per call or chat |
| `inputs/reps.csv` | Reps with their team and shift. Not in the BRD's list, but needed |
| `inputs/customers.csv` | Account details and vulnerability markers |
| `inputs/contact_history.csv` | Earlier contacts |
| `inputs/case_log.csv` | Logged complaints |
| `inputs/script_changes.csv` | What changed in each script, and when |
| `inputs/terms_changes.csv` | One row per new terms version |
| `inputs/training.csv` | Courses each rep completed |
| `inputs/transcripts/`, `inputs/chats/` | One text file per interaction |
| `inputs/terms/` | One file per version, with a start date and numbered clauses |
| `inputs/articles/` | One file per knowledge article version |
| `inputs/treatment_policy.md` | Numbered steps for vulnerable customers |
| `truth/interactions/` | One label file per interaction |
| `truth/clusters.yaml` | The clusters we expect, and their causes |

The exact columns and fields are in `src/earshot/inputs.py`.

## Transcript format

    interaction_id: INT-0002
    quality: 0.91
    ---
    1 | 00:00:00 | 00:00:05 | REP-002 | Good afternoon, this is Sam. This call is recorded.
    2 | 00:00:06 | 00:00:09 | CUSTOMER | Hello, I want to move to the premium plan.
    7 | 00:00:32 | 00:01:14 | HOLD |

Each line is turn number, start, end, speaker, words. The speaker is a rep ID, `CUSTOMER`,
`HOLD` or `SYSTEM`. Silence is the gap between one turn's end and the next one's start. Chats
use the same format without `quality`, and start and end are the same.

## Label format

Copy the closest example in `packs/sample/truth/interactions`:

| Example | Shows |
|---|---|
| INT-0001 | A sale that turns into a complaint nobody logs (VS-01) |
| INT-0002 | A disclosure with the wrong amount, which gives two exceptions (VS-03) |
| INT-0003 | A transferred chat where the first rep is at fault (VS-07) |
| INT-0004 | An interaction routed to the QA analyst unscored |
| INT-0005 | A vulnerable customer known only from the record, handled well (VS-04) |

Quotes must match the transcript word for word, including punctuation. Label every factual claim
the rep makes about a product, including the true ones.

## Traps in the week pack

**Nothing extra may fail.** The BRD's 62 exceptions are exactly 46 + 9 + 5 + 2. Every other
interaction must give every disclosure in full and make only true claims. From 3 December, a rep
who mentions the exit fee must say $120.

**Failures belong to 18 reps.** Any confirmed exception earns a rep a coaching packet (BR-015),
and the BRD drafts 18 packets. So spread the 62 exceptions over about 18 of the 40 reps.

**The evening cluster must have no cause.** It is 11 servicing chats with low ownership scores.
Make sure no script, terms, article or training change happens to explain it. Keep other low
ownership scores rare and scattered.

**Nine complaints must be handled properly.** Each needs a case logged within 2 business days
and acknowledged within 5, all before `EVALUATION_DATE`.

**Do not leave a gap in a live product's terms** to create the one unverifiable claim. Every claim
about that product on that day would become unverifiable. Have the rep quote a charge no clause
mentions, or use a retired product whose terms have an `effective_to` date.

**Some phrases must appear exactly.** The hard rules look for the wording in `rubric.yaml`, such
as "call is recorded". Vary everything else, because reps paraphrase.

**Keep answers out of the inputs.** No file name, summary or customer note should hint at the
planted failure.

**Excel rewrites dates.** Saving a CSV from Excel can turn 2026-12-01 into 12/1/2026, which the
checker rejects. Use a text editor or a script.

**Use invented people only.** The BRD allows no personal data.

**Use a different model to generate than to grade, if you can.** A model tends to find its own
writing easy to read, which would make Earshot look better than it is.

## Variant scenarios

The 62 exceptions leave no room in the week pack for variants that add failures, so put those in
`packs/sample`. VS-02, VS-06 and VS-08 still need examples of their own. VS-05 is covered by
INT-0001 and INT-0002 together: the same $90 fee is right on 1 December and wrong on 4 December.
VS-09 needs a whole cluster, so give it a separate pack.
