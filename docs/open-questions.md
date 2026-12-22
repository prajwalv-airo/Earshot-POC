# Open questions

What the BRD leaves open, and what we assume until someone decides. Update an entry when it is
answered. **Affects mock data** marks the ones to settle first. Cite an entry by its ID
(`OQ-nn`); [architecture.md](architecture.md) does.

## For Shubham / the BRD owner

- **OQ-01. When are coaching packets drafted?** Step B4 drafts them before C1 confirms anything, but
  BR-015 and FR-045 need confirmed, locked findings. *Assume:* after C1.
- **OQ-02. What evidence does a missing disclosure show?** OBJ-04 wants a transcript span, but words
  never said have none. *Assume:* the obligation and the rep who owed it, no quote.
- **OQ-03. As of what date are complaint windows judged?** (affects mock data) The batch ends before
  some windows close. *Assume:* `EVALUATION_DATE` 2026-11-23; a window still open then is
  not_yet_due.
- **OQ-04. Who decides sale vs servicing vs retention?** (affects mock data) No capability classifies
  the interaction type. *Assume:* `interaction_type` in interactions.csv.
- **OQ-05. When is a low judgement score a finding?** (affects mock data) P3 needs one. *Assume:*
  `LOW_ITEM_SCORE` 2 of 5.
- **OQ-06. Is a failed hard rule a compliance failure?** BR-014 gives it no severity. *Assume:* it
  fails the interaction (auto-fail) but creates no exception. Keep hard-rule failures out of the
  mock data until settled.
- **OQ-07. Overlapping clusters.** One finding can fit a rep, queue, product and script group.
  *Assume:* group by one dimension per cluster; P1 groups by script, which covers both queues
  (VS-09).
- **OQ-08. Can one miss be recorded twice?** Vulnerability rows in the matrix (MC-02) and treatment
  policy steps (AG-02) could both catch it, and a waiting-period disclosure would double a wrong
  waiting-period claim. *Assume:* the matrix has no therapy waiting-period element; vulnerability
  rows and TP steps are judged once, by AG-02.
- **OQ-09. "Customer identifier missing from the case log."** BRD 13.3 says not assessed; FR-025 says
  a complaint with no case is a breach. *Assume:* a case row with a blank customer ID.
- **OQ-10. Complaint definition.** MC-03 needs one (ASM-08) but it isn't in the inputs list.
  *Assume:* `02_documents/policies/complaint_definition.md`.
- **OQ-11. Accuracy pass mark.** No acceptance test measures agreement with an analyst. *Assume:* we
  measure against the answer key; we need a target.
- **OQ-12. Multilingual.** Saif said yes at the standup; BRD 7.2 says out of scope. *Assume:* English
  only for this round.

## For us

- **OQ-13. Parameter values.** None are given; ours are in `04_config/parameters.yaml`. Confirm with
  the PM, especially LOG_WINDOW 2 / ACK_WINDOW 3 business days and CLUSTER_MIN 5.
- **OQ-14. Healthcare plan data.** Keshav suggested reusing an earlier healthcare project's plans. The
  Cedarline plans are new; swapping them only touches `02_documents/terms/` and
  `03_structured/terms_versions.csv`.
- **OQ-15. Real audio.** Out of scope; transcripts only.

## Raised by architecture v0.2

Found while writing [architecture.md](architecture.md) from the BRD. Each has an owner.

- **OQ-16. Batch period.** BRD 7.1 and 13.1 describe one batch week; the 21 Dec standup and
  `parameters.yaml` (`BATCH_MODE: daily`) run daily after 17:00. *Assume:* daily runs over D1 to D5;
  phase B re-runs each day over the findings so far, within CLUSTER_WINDOW. *Owner:* Shubham.
- **OQ-17. Orchestration and agent design.** BRD 7.3 leaves them to the development team.
  *Assume:* LangGraph with fixed edges; agents are bounded tool loops with a step limit of 12
  (carried from v0.1; not in config yet), ending in a typed submit tool. *Owner:* Shubham.
- **OQ-18. Gate mode.** *Assume:* post-run. A run ends at the gate, and the decision API resumes the
  next step. *Owner:* Shubham.
- **OQ-19. Retrieval.** *Assume:* tools open named documents and records (terms version by date,
  article by ID). No vector search. *Owner:* Shubham.
- **OQ-20. Roles and the QA queue.** A team leader sees only their own team (BRD 5), and the routed
  queue (BRD 7.1) is not one of the five screens. *Assume:* no login, a role switcher; the team
  comes from `team_leader_id` in `reps.csv`; the queue is a filter on the coverage screen.
  *Owner:* Shubham.
- **OQ-21. Shubham's solution design** has not been received. *Assume:* this draft guides the build
  until it arrives, then the two are reconciled. *Owner:* Shubham.
- **OQ-22. Reasons and escalation.** FR-042 requires a reason only for a dismissal; NFR-007 and the
  BRD 16 acceptance table record a reason for every action. The BRD does not say what escalate leads
  to. *Assume:* a reason is mandatory for dismiss, escalate, a severity override, a score override
  and an exclusion, and optional for confirm and packet approval; an escalated exception stays
  unlocked and out of coaching packets. *Owner:* Shubham.
- **OQ-23. Quality score normalisation.** The rubric says "weighted sum of item scores normalised to
  0-100" but not how a 1 to 5 score becomes a share of a weight. *Assume:* a hard item earns its
  full weight on a pass and 0 on a fail; a judgement item earns weight x score / 5. *Owner:* us.
- **OQ-24. Boundaries the BRD does not state.** The last day a vulnerability marker applies, and
  whether HISTORY_WINDOW and CLUSTER_WINDOW include their end day. *Assume:* inclusive ends; a
  marker applies through its `expires_on` date. *Owner:* us.
