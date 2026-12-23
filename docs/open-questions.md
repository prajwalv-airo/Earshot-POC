# Open questions

What the BRD leaves open, and what we assume until someone decides. When an entry is answered it
moves to [Answered](#answered) and keeps its ID. **Affects mock data** marks the ones to settle
first. Cite an entry by its ID (`OQ-nn`); [architecture.md](architecture.md) does.

## For Shubham / the BRD owner

- **OQ-02. What evidence does a missing disclosure show?** OBJ-04 wants a transcript span, but words
  never said have none. *Assume:* the obligation and the rep who owed it, no quote.
- **OQ-03. As of what date are complaint windows judged?** (affects mock data) The batch ends before
  some windows close. *Assume:* `EVALUATION_DATE` 2026-11-23; a window still open then is
  not_yet_due.
- **OQ-04. Who decides sale vs servicing vs retention?** (affects mock data) No capability
  classifies the interaction type. *Assume:* `interaction_type` in interactions.csv.
- **OQ-05. When is a low judgement score a finding?** (affects mock data) P3 needs one. *Assume:*
  `LOW_ITEM_SCORE` 2 of 5.
- **OQ-08. Can one miss be recorded twice?** Vulnerability rows in the matrix (MC-02) and treatment
  policy steps (AG-02) could both catch it, and a waiting-period disclosure would double a wrong
  waiting-period claim. *Assume:* the matrix has no therapy waiting-period element; vulnerability
  rows and TP steps are judged once, by AG-02.
- **OQ-09. "Customer identifier missing from the case log."** BRD 13.3 says not assessed; FR-025
  says a complaint with no case is a breach. *Assume:* a case row with a blank customer ID.
- **OQ-10. Complaint definition.** MC-03 needs one (ASM-08) but it isn't in the inputs list.
  *Assume:* `02_documents/policies/complaint_definition.md`.
- **OQ-11. Accuracy pass mark.** No acceptance test measures agreement with an analyst. *Assume:* we
  measure against the answer key; we need a target.

## For us

- **OQ-13. Parameter values.** None are given; ours are in `04_config/parameters.yaml`. Confirm with
  the PM, especially LOG_WINDOW 2 / ACK_WINDOW 3 business days and CLUSTER_MIN 5.
- **OQ-14. Healthcare plan data.** Keshav suggested reusing an earlier healthcare project's plans.
  The Cedarline plans are new; swapping them only touches `02_documents/terms/` and
  `03_structured/terms_versions.csv`.
- **OQ-15. Real audio.** Out of scope; transcripts only.

## Raised by architecture v0.2

Found while writing [architecture.md](architecture.md) from the BRD. Each has an owner.

- **OQ-17. Agent limits and tool names.** The Supervisor part is [answered](#answered). Still open:
  the step limit and the names of the `submit_*` tools. *Assume:* a step limit of 12 (carried from
  v0.1; not in config yet), and each agent ends in a typed submit tool. *Owner:* Shubham.
- **OQ-21. Differences from the solution design and WBS.** The solution design v1.0 (22 Dec, marked
  "draft for technical review") and the WBS v1.0 have arrived. `architecture.md` is the spec of
  record and the solution design is one of its sources (Saif, 22 Dec). *Still open:* Shubham to
  agree where our answers differ: OQ-01, OQ-06, OQ-07, OQ-25, OQ-26, OQ-27, OQ-28 and OQ-33.
  *Owner:* Shubham.
- **OQ-24. Boundaries the BRD does not state.** The last day a vulnerability marker applies, and
  whether HISTORY_WINDOW and CLUSTER_WINDOW include their end day. *Assume:* inclusive ends; a
  marker applies through its `expires_on` date. *Owner:* us.
  *Built in the agent tools (WBS 07.16 to 07.19), inclusive throughout:* a marker is active on
  its `expires_on` date and expired the day after; a marker set after the interaction date is
  left out; the contact window is `[interaction date - N days, interaction date]` by calendar
  date, and a contact later than the interaction (both times with an offset) is left out; the
  change-history window includes both end dates. The mock data has no case on either boundary
  (the expired marker ended 30 Sep), so this is the OQ-24 assumption, not something the data
  needs. CLUSTER_WINDOW is not touched by these tools.

## Raised by the solution design and WBS

Found while comparing the solution design v1.0 and WBS v1.0 with the BRD and this repo.

- **OQ-29. How is access to the hosted copy restricted?** The app has its own login (OQ-27).
  *Decided (Saif, 22 Dec):* also restrict access at Azure. *Still open:* the method. It must cover the
  backend as well as the frontend, and be in place before the first deployment. *Owner:* infra.
- **OQ-30. Which models?** The solution design leaves the choice to a benchmark (section 9.2, WBS
  02.8); its diagrams name models only as examples. *Still open:* the models for the agents and for
  the four model calls. *Owner:* Shubham.
- **OQ-34. Test cases the mock data lacks.** (affects mock data) The WBS asks for a claim on a date
  with no terms version (03.8), a cluster caused by a training gap (08.10) and a script change that
  removes the fee line (03.2). Our data has an unverifiable claim no clause covers, no training
  cause, and a script that quotes the wrong fee. *Still open:* add these cases, or agree that ours
  are enough. *Owner:* Shubham.
- **OQ-35. Corrections to send back.** *Owner:* Shubham for the design, PM for the WBS, infra for
  the names.
  - WBS: dependencies look off by one (07.3 "Implement SV-01" depends on the heading 07.1, not on
    its contract, 07.2).
  - WBS: no task for the replay layer, for overriding a score, or for resolving a routed
    interaction.
  - WBS 07.17 gives customer records to AG-02 only. AG-01 needs the account record too (FR-016).
  - To-Be diagram: step 7 is labelled AG-03 but is AG-02, and SV-04 is missing.
  - Agent and physical diagrams list the rep as a user. The BRD (section 5) and the design text
    (section 5.1) give reps no access.
  - Azure names: the storage account (26 characters) and Key Vault (29) are over the limit of 24.
- **OQ-36. Decisions made after the last daily run.** Packets are drafted daily (OQ-32), and
  clusters are rebuilt daily (OQ-16). An exception confirmed, or a routed interaction scored, after
  the run on 13 Nov has no later run to pick it up. *Still open:* what starts that work. *Owner:*
  us.

## Answered

Answers are Saif's, 22 Dec 2026, unless the entry says otherwise. **Shubham to agree** marks an
answer that differs from the solution design or the WBS (OQ-21).

- **OQ-01. When are coaching packets drafted?** After C1, so a dismissed or undecided exception
  never reaches a packet (BR-015, FR-045). OQ-32 says which findings count. The design drafts them
  before C1 (section 4.6). **Shubham to agree.**
- **OQ-06. Is a failed hard rule a compliance failure?** No. HR-01 and HR-02 fail the interaction
  (auto-fail); no hard rule creates an exception, because BR-014 gives it no severity. WBS 07.4
  expects a severity on each hard check. **Shubham to agree.** The mock data was written without
  hard-rule failures while this was open.
- **OQ-07. Overlapping clusters.** Group by one dimension per cluster: rep, queue, product, script
  or shift. P1 groups by script, which covers both queues (VS-09), and P3 by shift. The BRD (BR-012)
  and the design (SV-06) name rep, queue and product only. **Shubham to agree.**
- **OQ-12. Multilingual.** English only. Answered by the solution design (section 2.1) and BRD 7.2.
- **OQ-16. Batch period.** Daily runs after 17:00 over D1 to D5, as agreed at the 21 Dec standup and
  set in `parameters.yaml` (`BATCH_MODE: daily`). Phase B re-runs each day over the findings so far,
  within CLUSTER_WINDOW.
- **OQ-17 (part). Orchestration.** A LangGraph Supervisor in plain code, with fixed routing rules
  and no model. The design requires a Supervisor but does not say how it decides.
- **OQ-18. Gate mode.** Pause and resume. The LangGraph run pauses at a gate, its state is saved in
  PostgreSQL, and the decision API resumes it (solution design 4.2; WBS 06.3, 09.5).
- **OQ-19. Retrieval.** Direct lookup of named documents and records (terms version by date, article
  by ID). No vector search: the solution design (section 5.1) allows Qdrant only if direct lookup is
  shown to fall short.
- **OQ-20. Roles and the QA queue.** Roles come from the signed-in user (OQ-27). The team comes from
  `team_leader_id` in `reps.csv`; the routed queue is a filter on the coverage screen.
- **OQ-22. Reasons and escalation.** A reason is required to confirm, dismiss or escalate an
  exception, change its severity, override a score, exclude an interaction, enter a score, and
  approve a packet. It is optional when confirming or rejecting a low-confidence complaint. An
  escalated exception stays open and out of coaching packets, and can later be confirmed or
  dismissed.
- **OQ-23. Quality score normalisation.** `rubric.yaml` decides (Prajwal, 22 Dec). A judgement item
  earns weight x (score - 1) / 4, so 1 earns nothing and 5 the full weight; a hard item earns its full
  weight on a pass, or when it does not apply, and 0 on a fail. This replaces our earlier assumption
  of weight x score / 5. The answer key already used it.
- **OQ-25. Frontend framework.** React + Vite. WBS 10.2 says Next.js; the design says "React /
  Next.js". **Shubham to agree.**
- **OQ-26. Batch size.** 112 interactions, as agreed at the 21 Dec standup. The WBS (03.5, 13.7)
  targets 1,200; BRD 13.1 calls its figures illustrative. **Shubham to agree.**
- **OQ-27. Screens and login.** Login is in scope: login ID and password, JWT and role permissions,
  as in the solution design (section 5.3) and WBS 05.3 to 05.6, 05.9, 10.3 and 11.2; Google SSO is
  future scope. *Decided (Kyran, 22 Dec).* The screens stay the BRD's five plus the login page; the
  WBS splits them into ten list and detail pages. **Shubham to agree** the screen count.
- **OQ-28. Can a team leader reject a packet?** No: edit and approve only, as in the BRD. WBS 09.6
  and 10.12 add reject or send back. **Shubham to agree.**
- **OQ-31. What does a pending decision hold up?** Only its own item. Other items and the next daily
  run go ahead.
- **OQ-32. Coaching count and timing.** Packets are drafted daily. A finding is unused until it is
  in a packet. A rep gets a packet for any unused confirmed exception, or at COACH_MIN (3) unused
  findings. Findings that count are confirmed exceptions and low judgement scores (LOW_ITEM_SCORE),
  which never go to C1. Unused findings carry over to the next day, and a finding goes into one
  packet only. If a draft is still waiting for approval, new findings make a second draft and the
  first stays as it is.
- **OQ-33. Blob Storage and Langfuse.** Neither is in this build. Documents are read from
  `data/mock-data/`, and audit records live in PostgreSQL. Azure hosting and a separate Earshot
  database on the shared PostgreSQL server are in. The design has both services (section 5.1).
  **Shubham to agree.**
- **OQ-37. Is a contact with no obligation row routed?** Only when the matrix does not cover it: a
  product it does not know, or a sale with no row of its own (BR-003). Servicing, and retention on
  Standard, have no row because nothing is owed, so they are scored (Prajwal, 22 Dec). This matches the
  answer key; reading BR-003 as "no row, so route" would send 46 of the 107 interactions that pass
  ingest to the QA analyst.
- **OQ-38. Which words count in HR-02 and HR-03?** The rubric does not list them. The phrases for
  account detail, identity questions and hold announcements in `services/sv02_hard_rules.py` are
  accepted for the POC (Prajwal, 22 Dec). They are part of the QA practitioner's review
  (`rubric-review`). The mock data has no failed hard rule, so only our own test cases exercise the failures.
- **OQ-39. Can a cluster change from one daily run to the next?** Yes. Clusters are rebuilt daily
  (OQ-16) and each failure joins one (OQ-07). On Tuesday 10 Nov five wrong claims, two about the Gold
  fee and three about the Platinum waiting period, share only the sales queue and form one cluster.
  From Wednesday they form the two expected ones, which keep their IDs. We keep this, because BR-012
  makes any five a cluster (Prajwal, 22 Dec). A day-by-day demo will show it.
