# Open questions

What the BRD leaves open, and what we assume until someone decides. Update an entry when it is
answered. **Affects mock data** marks the ones to settle first.

## For Shubham / the BRD owner

1. **When are coaching packets drafted?** Step B4 drafts them before C1 confirms anything, but
   BR-015 and FR-045 need confirmed, locked findings. *Assume:* after C1.
2. **What evidence does a missing disclosure show?** OBJ-04 wants a transcript span, but words
   never said have none. *Assume:* the obligation and the rep who owed it, no quote.
3. **As of what date are complaint windows judged?** (affects mock data) The batch ends before
   some windows close. *Assume:* `EVALUATION_DATE` 2026-11-23; a window still open then is
   not_yet_due.
4. **Who decides sale vs servicing vs retention?** (affects mock data) No capability classifies
   the interaction type. *Assume:* `interaction_type` in interactions.csv.
5. **When is a low judgement score a finding?** (affects mock data) P3 needs one. *Assume:*
   `LOW_ITEM_SCORE` 2 of 5.
6. **Is a failed hard rule a compliance failure?** BR-014 gives it no severity. *Assume:* it
   fails the interaction (auto-fail) but creates no exception. Keep hard-rule failures out of the
   mock data until settled.
7. **Overlapping clusters.** One finding can fit a rep, queue, product and script group.
   *Assume:* group by one dimension per cluster; P1 groups by script, which covers both queues
   (VS-09).
8. **Can one miss be recorded twice?** Vulnerability rows in the matrix (MC-02) and treatment
   policy steps (AG-02) could both catch it, and a waiting-period disclosure would double a wrong
   waiting-period claim. *Assume:* the matrix has no therapy waiting-period element; vulnerability
   rows and TP steps are judged once, by AG-02.
9. **"Customer identifier missing from the case log."** BRD 13.3 says not assessed; FR-025 says a
   complaint with no case is a breach. *Assume:* a case row with a blank customer ID.
10. **Complaint definition.** MC-03 needs one (ASM-08) but it isn't in the inputs list.
    *Assume:* `02_documents/policies/complaint_definition.md`.
11. **Accuracy pass mark.** No acceptance test measures agreement with an analyst. *Assume:* we
    measure against the answer key; we need a target.
12. **Multilingual.** Saif said yes at the standup; BRD 7.2 says out of scope. *Assume:* English
    only for this round.

## For us

13. **Parameter values.** None are given; ours are in `04_config/parameters.yaml`. Confirm with
    the PM, especially LOG_WINDOW 2 / ACK_WINDOW 3 business days and CLUSTER_MIN 5.
14. **Healthcare plan data.** Keshav suggested reusing an earlier healthcare project's plans. The
    Cedarline plans are new; swapping them only touches `02_documents/terms/` and
    `03_structured/terms_versions.csv`.
15. **Real audio.** Out of scope; transcripts only.
