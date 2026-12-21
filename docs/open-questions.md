# Open questions

Each entry says what the BRD leaves open and what this repo assumes until someone decides. Update
the entry when you get an answer. The ones marked **affects mock data** are worth settling first.

## For the BRD author

### 1. When are coaching packets drafted?
Step B4 drafts them before the compliance officer confirms anything in C1. But BR-015 triggers a
packet on a confirmed exception, and FR-045 allows only locked findings.
**For now:** draft after C1. Nothing is built.

### 2. What evidence does a missing disclosure show?
OBJ-04 wants every exception to open at an exact transcript span, but words never said have none.
This covers 46 of the 62 exceptions in the main scenario.
**For now:** the label names the obligation and the rep who owed it, with no quote.

### 3. As of what date are complaint windows judged? (affects mock data)
Windows are in business days and the batch is one week, so some would still be open when it ends.
**For now:** `EVALUATION_DATE` is 18 December 2026, and a window still open then is
`not_yet_due`.

### 4. Who decides whether an interaction is a sale or servicing? (affects mock data)
The obligation lookup needs it, but no capability is given the job.
**For now:** SV-01 reads it from the outcome code, so a wrongly coded sale would be checked
against the wrong obligations. The outcome codes themselves are placeholders too.

### 5. When is a low score a finding? (affects mock data)
The evening-shift cluster is built from low ownership scores, but no threshold is given. The
inputs also have no rep list with teams and shifts.
**For now:** a score of 2 or less out of 5 (`LOW_ITEM_SCORE`), and a new `reps.csv`.

### 6. Is a failed hard rule a compliance failure?
A missed identity check or recording notice has no severity in BR-014.
**For now:** labels record it, but it creates no exception. Keep hard rule failures out of the
week pack until this is settled.

### 7. What happens when clusters overlap? (affects mock data)
One finding can fit a rep, a queue and a product group at once. The two documents also differ: the
one-pager blames the script change for all 46 missing fee disclosures, while the BRD places 31 of
them in the sales queue and does not explain the other 15.
**For now:** the script is shared by sales and retention, so the other 15 can sit in retention and
one cluster of 46 has one cause. This is a suggestion, not something the BRD says.

### 8. Can one fault be recorded twice? (affects mock data)
FR-009 adds vulnerability obligations for MC-02 to check, while AG-02 checks the treatment policy
steps. If both list the same duty, one miss makes two exceptions.
**For now:** the matrix holds what must be said, the policy holds how to behave, and they do not
overlap.

### 9. What does "customer identifier missing from the case log" mean?
BRD 13.3 calls it not assessed, but FR-025 calls a complaint with no case entry a breach. If the
customer simply is not in the log, both apply.
**For now:** we read it as a case row with a blank customer ID.

### 10. Who supplies the complaint definition? (affects mock data)
MC-03 needs one (ASM-08), but it is not in the list of inputs in section 12.
**For now:** a placeholder in `config/complaint_definition.md`.

### 11. Where do the variant scenarios live? (affects mock data)
The 62 exceptions are fully used by the main scenario, which includes no partial disclosures. VS-03
alone would add two exceptions.
**For now:** variants go in `packs/sample`, not the week pack.

### 12. How accurate is accurate enough?
The BRD compares Earshot with an experienced analyst, but no acceptance test measures agreement.
**For now:** every pack carries labels so we can measure it. We need a pass mark.

## For us

### 13. Which model provider and cloud can we use?
This decides how the transcripts are generated as well as how they are scored.
**For now:** the repo has no provider code.

### 14. Does anyone expect real audio in the demo?
The BRD puts speech-to-text out of scope.
**For now:** transcripts only.
