# Earshot — Solution architecture (v0.4, services built)

2026-12-22 · UC13 · spec of record. Supersedes v0.3 (2026-12-22). Derived from BRD v1.0, one-pager
v1.0, solution design v1.0 and WBS v1.0.

**What changed:** v0.4 records SV-01 to SV-07 as built and tested, and the four answers that came
out of building them: scoring follows `rubric.yaml` (OQ-23), a contact that owes no disclosure is
scored rather than routed (OQ-37), the hard-rule wording is accepted (OQ-38), and clusters may
regroup from one daily run to the next (OQ-39). See §4, §5, §7 and §10.

v0.3 took in the solution design and the WBS, and recorded the decisions made on
22 Dec. This doc is the spec of record, and the solution design (itself a "draft for technical
review") is one of its sources (OQ-21). It added a plain-code LangGraph Supervisor and gates that pause
and resume (§2, §3, §6), daily coaching packets (§7), one error format and the WBS page mapping (§8),
Azure hosting (§2), and WBS IDs with a list of dropped tasks (§10). Where we differ from the design
or the WBS, the row says so and Shubham has still to agree it (OQ-21). Answers and open items are in
[open-questions.md](open-questions.md); OQ-37 to OQ-39 are new. Where the code differs from this
doc, that is a gap listed in §11, not spec.

## 1. BRD flow (source of truth)

From BRD 6.2 (proposed state), in the BRD's order. The sources hold no stakeholder walkthrough, so
the BRD is the top source, followed by the one-pager and the solution design. The To-Be diagram
(solution design, Figure 4) shows the same flow, apart from the errors in OQ-35. Steps done by an
agent or a person are in bold. Phase A (A1 to A11) runs per interaction, phase B (B1 to B4) across
the batch, and phase C (C1 to C3) holds the human decisions.

1. A1 SV-01 ingests the batch and attaches rep, queue, product, channel, customer, disposition and times.
2. A2 SV-02 runs the hard rubric checks.
3. A3 MC-03 flags any complaint, with its transcript span.
4. **A4 AG-02** establishes vulnerability, fetches the marker and recent contacts, and judges treatment.
5. A5 SV-03 resolves the obligation list from product, channel, type, complaint flag and vulnerability status.
6. A6 MC-02 marks each obligation given, partial or missing.
7. **A7 AG-01** extracts each product claim and verifies it against the terms in force that day.
8. A8 SV-04 checks each complaint against the case log.
9. A9 MC-01 scores the judgement items.
10. A10 SV-05 calculates the score and applies the auto-fail rules.
11. **A11 QA analyst** reviews routed interactions: enters a score, or excludes with a reason.
12. B1 SV-06 forms clusters.
13. **B2 AG-03** investigates each cluster for a cause, or says it cannot.
14. B3 SV-07 compiles draft exceptions with severity and evidence.
15. B4 MC-04 drafts a coaching packet per qualifying rep.
16. **C1 compliance officer** confirms, dismisses or escalates each exception.
17. **C2 team leader** edits and approves each packet for their team.
18. **C3 QA analyst** overrides rubric scores where calibration disagrees.

Conflicts between sources:

- B4 and the solution design (4.6) draft packets before C1 confirms anything, but BR-015 and FR-045
  need locked findings: OQ-01.
- The governing principle says classify first, but no capability classifies: OQ-04.
- BRD 13.3 says a missing customer ID in the case log is "not assessed"; FR-025 says a complaint
  with no case is a breach: OQ-09.
- BRD 7.1 and 13.1 describe one batch week; the 21 Dec standup runs daily after 17:00: OQ-16.
- BRD 7.2 and the solution design are English only; the standup said multilingual: OQ-12.
- BR-014 gives a failed hard rule no severity; WBS 07.4 expects one: OQ-06.
- BR-012 clusters by rep, queue or product; P1 and P3 need script and shift: OQ-07.
- FR-042 requires a reason only for a dismissal; WBS 09.5 requires one for every exception
  decision: OQ-22.
- BRD 7.1 has five screens; the WBS has ten pages with a login: OQ-27.
- The WBS builds the frontend in Next.js; the repo uses Vite: OQ-25.
- The WBS targets 1,200 interactions; the standup agreed about 112: OQ-26.
- WBS 09.6 lets a team leader reject a packet; the BRD has edit and approve only: OQ-28.
- The WBS asks for test cases the mock data does not hold: OQ-34.
- The To-Be diagram labels step 7 AG-03 (it is AG-02) and leaves out SV-04, and WBS 07.17 gives
  customer records to AG-02 only, though FR-016 needs them for AG-01: OQ-35.

## 2. Decisions at a glance

| Decision | Choice | Basis | Status |
|---|---|---|---|
| Agents | **3 agents, 4 model calls, 7 deterministic services.** Agents choose what to fetch. Model calls get everything up front and answer once. Services are code, so a reviewer can recompute any score or breach. | BRD 6.4, one-pager | BRD |
| Numbers | **Every number, status and verdict on screen comes from code** or from a model output that code has checked against its evidence. A model never writes a figure. Calculated values look different from generated text. | NFR-001, NFR-004 | House rule |
| Classification | **`interaction_type` comes from `interactions.csv`.** SV-03 adds complaint and vulnerability rows on top, whatever the original type. | BRD 2, FR-008, FR-009 | **[to confirm]** OQ-04 |
| Orchestration | **A LangGraph Supervisor in plain code.** It routes with fixed rules, holds the shared state, and handles retries, agent switches and gates. It never calls a model to choose the next step. Agents are bounded tool loops, step limit 12, ending in a typed `submit_*` tool. | Solution design 2.3, 4.2; WBS 09.2 to 09.8 | Supervisor: Decided (OQ-17). Step limit and tool names: **[to confirm]** OQ-17 |
| Human in the loop | **Four human gates:** A11 QA analyst, C1 compliance officer, C2 team leader, C3 QA analyst. Nothing takes effect without a named approval. | OBJ-06, BRD 5, BRD 6.2 | BRD |
| Gate mode | **Pause and resume.** The run pauses at a gate, its state is saved in PostgreSQL, and the decision API resumes it. A pending decision holds only its own item: other items and the next daily run go ahead. | Solution design 4.2; WBS 06.3, 09.5 | Decided (OQ-18, OQ-31) |
| Coaching timing | **MC-04 runs daily, after C1,** so packets use confirmed exceptions and low judgement scores, never a dismissed or undecided exception. | BR-015, FR-045; BRD B4 and the design differ | Decided (OQ-01, OQ-32); Shubham to agree OQ-01 |
| Retrieval | **Tools open named documents and records** (terms version by date, article by ID). No vector search. | BRD 6.4; solution design 5.1 | Decided (OQ-19) |
| Verification | **Every quote a model or agent returns is checked in code** against the turn it cites, before it is accepted. A missing disclosure has no quote. | NFR-003, FR-011, OQ-02 | House rule |
| Replay | **Recorded model replies for tests, not for the demo.** `app/core/replay.py` records each model call in `data/replay/`, keyed by capability, prompt version and a hash of the messages and tool schemas sent; tools run for real, so a replayed agent run repeats its tool calls. Tests and CI run with `LLM_MODE=replay`; the app and the demo run live (`LLM_MODE=live`, the default). | NFR-002, ASM-10; decided 22 Dec | Demo live: Decided (22 Dec). Differs from NFR-002 and ASM-10, which replay the demo: Shubham to agree |
| Agent failure | **A capability that cannot finish marks its output "not assessed", never passed.** Each agent can be switched off alone. The BRD defines no manual-entry run for a failed agent. | NFR-011, NFR-006, BRD 13.3 | BRD (differs from the house manual fallback by design) |
| Batch timing | **Daily runs after 17:00 Central over 9 to 13 Nov 2026.** The BRD describes one batch week. | Standup 21 Dec (via `parameters.yaml`), BRD 7.1, BRD 13.1 | Decided (OQ-16). Work left after the last run: **[to confirm]** OQ-36 |
| Screens and roles | **The BRD's five screens plus a login page.** Login ID and password, JWT and role permissions (solution design 5.3); Google SSO is future scope. A team leader sees only their own team's interactions, clusters and packets. The contact centre head sees coverage and clusters only. | BRD 5, BRD 7.1; solution design 5.3; WBS 05.3 to 05.6, 05.9, 10.3, 11.2 | Login: Decided (OQ-27, 22 Dec). Five screens rather than ten pages: Shubham to agree |
| Industry and scale | **Insurance, three plans (Cedarline, fictional), 112 interactions.** The BRD's 1,200-interaction figures are illustrative. Industry content stays in the matrix, rubric, terms and mock data. | NFR-012, BRD 13.1, mock-data README; WBS 03.5 differs | Decided (OQ-26); Shubham to agree |
| Languages | **English only.** | BRD 7.2, BRD 15, solution design 2.1 | Decided (OQ-12) |
| Hosting | **Frontend on Azure Static Web Apps, backend on Azure Container Apps,** with a separate Earshot database on the shared PostgreSQL server. Local Docker for development. The app has its own login (OQ-27); access is also restricted at Azure. | Solution design 5.1, 5.4 | Decided (OQ-29, OQ-33). How access is restricted: **[to confirm]** OQ-29 |
| Files and traces | **Documents are read from `data/mock-data/` and audit records live in PostgreSQL.** No Blob Storage and no Langfuse. | The design has both (5.1) | Decided (OQ-33); Shubham to agree |
| Models | **Azure OpenAI through Microsoft Foundry.** The models are chosen by benchmark. | Solution design 9.2, WBS 02.8 | **[to confirm]** OQ-30 |
| Stack | **React 18 + Vite + Tailwind 4** frontend; **FastAPI** (Python 3.13) backend; **PostgreSQL** with plain SQL migrations; **Azure OpenAI**, built lazily. | README, `backend/pyproject.toml`; WBS 10.2 says Next.js | House rule. Vite: Decided (OQ-25); Shubham to agree |

## 3. Flow

Phase A per interaction, phase B across the batch, phase C the human decisions (BRD 6.2). Each phase
starts from a pre-loaded state (NFR-009). The Supervisor is code: it runs every edge below, saves the
state and handles the gates. At A11, C1 and C2 the run pauses for that item only and resumes on the
decision (OQ-18, OQ-31). Routed interactions wait in one queue for the QA analyst. Phases A and B and
the coaching step run daily (OQ-16, OQ-32). The dotted edge is C3, which pauses nothing: it can
override a score at any time after SV-05.

```mermaid
flowchart TD
  BATCH[/"Daily batch: transcripts and interaction metadata"/] --> SUP["Supervisor, plain code: routes, saves state, pauses and resumes"]
  SUP --> SV01["SV-01 ingest"]
  SV01 --> RT{"Call quality 0.70 or more, and a product code?"}
  RT -->|no| QA[["QA analyst queue"]]
  RT -->|yes| SV02["SV-02 hard rules"]
  SV02 --> MC03["MC-03 complaint detector"]
  MC03 --> CF{"Confidence 0.75 or more?"}
  CF -->|"below: a person confirms first"| QA
  subgraph AG02["AG-02 vulnerability and treatment · interaction review"]
    direction LR
    V1["marker in force"]
    V2["contacts in HISTORY_WINDOW"]
    V3["treatment steps TP-1 to TP-4"]
    V4["submit verdict"]
  end
  CF -->|"stands, or no complaint"| AG02
  AG02 --> SV03["SV-03 obligations"]
  SV03 --> MX{"Covered by the obligation matrix?"}
  MX -->|no| QA
  MX -->|yes| MC02["MC-02 disclosures"]
  subgraph AG01["AG-01 claims accuracy · interaction review"]
    direction LR
    K1["terms in force on the date"]
    K2["open clause"]
    K3["account record, for eligibility"]
    K4["submit verdicts"]
  end
  MC02 --> AG01
  AG01 -->|"claim unverifiable"| QA
  AG01 --> SV04["SV-04 complaint handling"]
  SV04 --> MC01["MC-01 rubric judgement"]
  MC01 --> SV05["SV-05 score and compliance result"]
  QA --> A11{{"A11 QA analyst: enter a score or exclude, with a reason"}}
  A11 -->|score entered| SV05
  SV05 --> SV06["SV-06 clusters"]
  subgraph AG03["AG-03 root cause · clusters"]
    direction LR
    R1["article, script, terms, training histories"]
    R2["test each change against the first finding"]
    R3["submit cause, or not attributable"]
  end
  SV06 --> AG03
  AG03 --> SV07["SV-07 draft exceptions"]
  SV07 -->|pause per exception| C1{{"C1 compliance officer: confirm, dismiss or escalate, with a reason"}}
  C1 -->|escalated| ESC[["Escalated: stays open, out of coaching"]]
  ESC -->|later decision| C1
  C1 -->|confirmed| CT{"Daily, per rep: an unused confirmed exception, or 3 unused findings?"}
  SV05 -->|low judgement scores| CT
  CT -->|no| CARRY[["Unused findings carry over to the next day"]]
  CARRY --> CT
  CT -->|yes| MC04["MC-04 coaching draft"]
  MC04 -->|pause per packet| C2{{"C2 team leader: edit text, approve with a reason"}}
  SV05 -.-> C3{{"C3 QA analyst: override a score with a reason"}}
```

## 4. Agents and model calls

Three agents decide what to fetch and loop until they can answer. Each ends with a typed `submit_*`
call (names **[to confirm]** OQ-17). The Supervisor that runs them is code, not a fourth agent.

| | AG-01 Claims accuracy | AG-02 Vulnerability and treatment | AG-03 Root cause |
|---|---|---|---|
| BRD step | A7 | A4 | B2 |
| Screen | Interaction review (FR-051) | Interaction review (FR-051) | Clusters (FR-052) |
| Read tools | Open a clause of the version in force; the customer's account record for eligibility claims (FR-016). WBS 07.16, 07.17 | The vulnerability marker on the customer record (FR-020); contacts within HISTORY_WINDOW (FR-021); treatment policy steps TP-1 to TP-4. WBS 07.17, 07.18 | Knowledge article versions; script change log; terms change log; training records (FR-035). WBS 07.19 |
| Calculate tools | `terms_in_force` (BR-004; built; the date is filled in by code, so the model never picks a version) | Marker in force on the interaction date (BR-010); the contact-history cut-off | Is the change dated on or before the first finding in the cluster (BR-013) |
| Write tools | Typed result: a verdict per claim with clause and version (FR-015). Server re-check: a claim no clause addresses is unverifiable (FR-017) | Typed result: cues with spans (FR-019) and each treatment step met, not met or not applicable (FR-022) | Typed result: cause with evidence, or not attributable. Server re-check: a cause dated after the first finding is rejected (BR-013) |
| Output | Accurate, inaccurate or unverifiable per claim, with the clause cited and the retrievals made (FR-013 to FR-018) | Vulnerability status and treatment verdict, with the retrievals made (FR-023) | Attributed cause with evidence, or not attributable, and every evidence item examined, rejected ones too (FR-037, FR-038) |
| HITL triggers | An unverifiable claim goes to the QA analyst and creates no exception (BR-005). An inaccurate claim becomes a high-severity draft for C1 (BR-014) | A treatment failure becomes a high-severity draft for C1 (BR-014) | Not attributable is a valid answer, left for a person to investigate (BRD 13.1) |

**Model calls.** MC-01 to MC-04 get everything up front and answer once. They retrieve nothing. For
every quote a model returns, code checks that the words appear in the cited turn.

**Tool access.** Tools are native Python and LangGraph tools; there is no MCP server (solution design
5.4). Each agent is given only its own tools (WBS 07.20). WBS 07.17 names AG-02 as the only reader of
customer records, but AG-01 needs the account record as well (FR-016, OQ-35).

**Deterministic services.** SV-01 to SV-07 are code: the same input gives the same answer, with no
clock and no model. SV-04 judges windows as of `EVALUATION_DATE`, never today.

**Agent switches.** Each agent can be disabled alone, and its findings then show "not assessed"
(NFR-006).

| ID | Kind | Does | Input | Output | Called at |
|---|---|---|---|---|---|
| SV-01 | Code | Loads transcripts and metadata; routes an unscorable interaction (FR-003, FR-004) | Transcript files, `interactions.csv` | Normalised interaction records, or a routed interaction | A1 |
| SV-02 | Code | Recording notice, identity check, hold announced, hold limit, silence limit | Transcript turns, `rubric.yaml` | Rule results per interaction | A2 |
| SV-03 | Code | Looks up the obligations for product, channel, type, complaint flag and vulnerability status (BR-003) | Interaction record, flags, `obligation_matrix.csv` | Obligation list; nothing owed; or routed when the matrix does not cover the contact (OQ-37) | A5 |
| SV-04 | Code | Matches each complaint to the case log; tests the logging and acknowledgement windows | Complaint flags, `case_log.csv`, `holidays.csv`, parameters | Complaint handling result per complaint | A8 |
| SV-05 | Code | Applies rubric weights and auto-fail; keeps quality and compliance apart; keeps the original of every override | Rule results, obligation results, claim verdicts, complaint results, MC-01 scores | Quality score, compliance result, status | A10 |
| SV-06 | Code | Groups findings and applies the cluster threshold | Findings with rep, queue, product, script, shift and date | Cluster list | B1 |
| SV-07 | Code | Builds and versions exception entries, records approvals, freezes confirmed entries | Failures, clusters, `severity_table.csv` | Draft exception log | B3, and C1 decisions |
| MC-01 | Model call | Scores judgement items JD-01 to JD-04 from 1 to 5, each with a quote | Transcript, rubric guide | Item scores with spans | A9 |
| MC-02 | Model call | Decides whether each obligation was given, partial or missing, even if paraphrased | Transcript, obligation list with key elements | Status per obligation, with span (FR-010, FR-011) | A6 |
| MC-03 | Model call | Decides whether the customer made a complaint as the client defines it | Transcript, complaint definition | Complaint flag, span, confidence | A3 |
| MC-04 | Model call | Writes coaching notes around locked findings and cannot change them | Locked findings, evidence, cluster causes | Draft packet text, up to three practice points | B4, run daily after C1 (OQ-01) |

Code is in `backend/app/services/`, `backend/app/graphs/model_calls/`, `backend/app/graphs/agents/`
and `backend/app/tools/`. The seven services are built and match the answer key for all 112
interactions, with the model-call and agent answers taken from the key until those exist. Model calls
and agents are docstrings only, and the built tool is `terms_in_force`. Config and documents are read
through `tools/readers.py`, which stops with an error on config it cannot read.

### Why agents pass the bar

Each agent chooses what to read next from what it has already read. The mock data holds a trap for
each one.

- **AG-01** decides which clause answers each claim, and whether the claim is about the customer's
  own eligibility. Traps: "therapy has no waiting period" is true for a customer whose cover began
  before 19 Oct and false for others, and only the account record tells which (P2); the Gold fee
  changed from $100 to $150 on 1 Oct (P1, VS-03); the Standard premium changes on 12 Nov, so claims
  before and after are judged against different versions (VS-05); a charge no clause mentions must
  come out unverifiable.
- **AG-02** decides whether to look beyond the call. Traps: an active marker with no cues in the
  call still brings the treatment steps (VS-04), and an expired marker must not.
- **AG-03** decides which histories to open and which change comes first. Traps: script
  SCR-GLD-SALES v6 (10 Nov) caused P1; the stale KA-212 caused P2; the changes of 9 and 10 Nov
  (KA-140 v3, SCR-SVC-GENERAL v9, TM-31, TM-30) must be examined and rejected; the evening-shift
  servicing cluster (P3) has no cause and must come out not attributable.

MC-01 to MC-04 and SV-01 to SV-07 never choose what to read, so they are not agents (BRD 6.4).

## 5. Guards ("shall never")

| Rule | Guard | Test |
|---|---|---|
| A compliance failure never passes: any failure, partial disclosures included, fails the interaction whatever the quality score (BR-001, BR-002, FR-029, FR-030) | SV-05 computes the compliance result apart from the quality score (`services/sv05_scoring.py`) | `backend/tests/test_services.py` (acceptance check: BRD 16, a failed interaction with a high score) |
| An interaction the obligation matrix does not cover is never passed (BR-003, OQ-37) | SV-03 returns `no_row` for a product the matrix does not know, or a sale with no row of its own, and SV-05 refuses to score it (`services/sv03_obligations.py`) | `backend/tests/test_services.py` |
| A model never picks the terms version (BR-004) | `terms_in_force` takes the interaction date, filled in by code; a new version applies from the start of its effective day (`tools/terms.py`) | `backend/tests/test_terms.py` |
| Unverifiable is never accurate and creates no exception (BR-005, FR-017) | Server re-check on AG-01's submit: no clause cited means unverifiable; SV-05 sends it for review and SV-07 skips it | `backend/tests/test_services_answer_key.py` for SV-05 and SV-07; none yet for AG-01 |
| Not assessed is never passed: a capability or agent that fails, or hits its step limit, marks its findings not assessed (NFR-011, NFR-006) | Step limit and failure path around each agent; SV-05 keeps "not assessed" as its own status | `backend/tests/test_services.py` for SV-05; none yet for the agents (acceptance check: BRD 16, disable each agent) |
| Numbers never come from a model (NFR-001) | Code computes scores, windows, severities and cluster membership; MC-04 writes prose around locked findings | none yet |
| Every finding traces to a transcript span or source clause, and every quote appears in the turn it cites (NFR-003, FR-011, FR-015) | Code checks each quote against the cited turn before accepting an output (`graphs/model_calls/__init__.py`), and SV-07 checks again before drafting an exception | `backend/tests/test_services.py` for SV-07; none yet for model outputs |
| An agent cites only what its own tools fetched in that run, and every retrieval is logged in order (NFR-005, FR-018, FR-023) | Framework check of citations against the run's retrieval log | none yet |
| A low-confidence complaint records no breach before a person reviews it (BR-009, FR-006) | SV-04 holds detections below COMPLAINT_CONFIDENCE until the QA analyst confirms | `backend/tests/test_services.py` |
| No exception is confirmed, dismissed or escalated without the compliance officer and a reason (OBJ-06, FR-041, FR-042, OQ-22) | SV-07 refuses a decision without the role and a reason; the decision endpoint re-checks both on the server | `backend/tests/test_services.py` for SV-07; none yet for the endpoint (acceptance check: BRD 16, exception log gate) |
| No packet is released without team leader approval and a reason (FR-048, OQ-22) | The release endpoint refuses an unapproved packet | none yet (acceptance check: BRD 16, coaching gate) |
| Findings, spans and sources in a packet cannot be edited, only the draft text (FR-045, FR-047) | The edit endpoint accepts the text field only | none yet (acceptance check: BRD 16, coaching gate) |
| Confirmed exceptions and released packets are frozen; a re-run adds a new draft beside them (BR-016, FR-043) | Database constraint, and SV-07 never updates a confirmed row | `backend/tests/test_services.py` for exceptions in SV-07; none yet for the database or packets (acceptance check: BRD 16, re-run phase A) |
| An override never replaces the original score or changes the compliance result (FR-031, FR-032, BR-001) | SV-05 stores the original, the new value and the reason, and computes compliance apart from the score | `backend/tests/test_services.py` (acceptance check: BRD 16, QA override) |
| A cause dated after the first finding is rejected (BR-013, FR-036) | Code check after AG-03 submits | none yet |
| An approval is never bypassed through the API, a tool or the graph, or made in the wrong role (OBJ-06) | The decision endpoint checks the signed-in user's role from the JWT, and it is the only way to resume a paused item (OQ-27) | none yet (WBS 11.6) |
| Text in a transcript or document is never followed as an instruction | Transcripts and documents are passed as untrusted evidence, tool inputs are validated, and each agent has only its own tools | none yet (WBS 11.4) |
| No password, key or other secret enters graph state, prompts or logs | Secrets stay in settings; the graph state schema has no field for them | none yet (WBS 11.7) |
| The app and any model never see the answer key | `tools/data.py` reads folders 01 to 04 only; `.dockerignore` keeps the key out of container images | `backend/tests/test_no_answer_key_leak.py` scans the app source for the folder name; none yet for tool outputs and prompts |

## 6. Gates

A11, C1 and C2 pause the run and save its state in PostgreSQL; the decision API resumes it (OQ-18).
Only the item waiting is held up (OQ-31). C3 pauses nothing. Every decision records the user, time and reason (NFR-007). Which
decisions need a reason is settled in OQ-22.

| Gate | When | Checker | Reason required |
|---|---|---|---|
| A11 routed interaction | Transcript quality below 0.70 (FR-003), no product code (FR-004), not covered by the obligation matrix (BR-003, OQ-37), or an unverifiable claim (BR-005) | QA analyst | Always: to enter a score, or to exclude the interaction (BRD 6.2 A11) |
| A11 low-confidence complaint | MC-03 confidence below COMPLAINT_CONFIDENCE (FR-006, BR-009) | QA analyst | Optional |
| C1 exception | SV-07 has drafted the exception | Compliance officer | Always: confirm, dismiss (FR-042) or escalate. An escalated exception stays open, out of coaching packets, and can later be confirmed or dismissed |
| C1 severity | Any exception whose severity the officer disputes | Compliance officer | Always (BRD 5) |
| C2 coaching packet | MC-04 has drafted a packet from locked findings (OQ-01) | The rep's own team leader (OQ-20) | Always, to approve. Only draft text is editable. There is no reject or send back (OQ-28) |
| C3 score override | Calibration disagrees with a rubric item score | QA analyst | Always; the original score is kept (FR-031, FR-032) |

## 7. Calculations

| Calculation | Formula | Source |
|---|---|---|
| Quality score | Weighted sum of item scores, normalised to 0 to 100. Hard items carry 40 points and judgement items 60. Pass mark 70. A hard item earns its full weight on a pass and 0 on a fail; a judgement item earns weight × (score − 1) / 4, so 1 earns nothing and 5 earns the full weight. A check that does not apply earns its full weight. No score is given unless every item was assessed | FR-028, `rubric.yaml`, OQ-23 |
| Hard rules (SV-02) | HR-01 recording notice in the first 30 s of a call, or the first rep message of a chat. HR-02 identity check before account detail. HR-03 each hold announced within 15 s before it. HR-04 no hold over 120 s. HR-05 no gap over 45 s between turns outside a hold (calls only). A value at the limit passes. The phrases that count as account detail or a hold announcement are in `services/sv02_hard_rules.py` | `rubric.yaml`, OQ-38 |
| Auto-fail | HR-01 and HR-02 fail the interaction. No failed hard rule creates an exception | `rubric.yaml`, BR-014, OQ-06 |
| Compliance result | Fail if any compliance failure exists (missing or partial disclosure, inaccurate claim, treatment failure, complaint breach). Not assessed if a check did not run. Otherwise pass. Shown beside the quality score, never merged | BR-001, BR-002, FR-029, FR-030, NFR-011 |
| Routing | A call with quality below 0.70 is unscorable; exactly 0.70 is scored. A blank product code is routed, and so is a product the obligation matrix does not know or a sale with no row of its own. A contact the matrix covers but asks nothing of, such as servicing, is scored | BR-011, BR-003, FR-003, FR-004, `parameters.yaml`, OQ-37 |
| Complaint detection | At or above 0.75 the detection stands. Below it, a person reviews before any breach | BR-009, `parameters.yaml` |
| Complaint windows | Logged within LOG_WINDOW (2 business days from the contact); acknowledged within ACK_WINDOW (3 business days from logging). Business days use `holidays.csv` and America/Chicago. The last day of a window is compliant; one day later is a breach. Judged as of EVALUATION_DATE (2026-11-23): a window still open then is not_yet_due. With FIRST_CONTACT_EXEMPT on, a complaint resolved on the contact needs a case entry but no acknowledgement | BR-006, BR-007, BR-008, FR-025, FR-026, `parameters.yaml`; **[to confirm]** OQ-03 |
| Terms in force | The version whose effective start is on or before the interaction date and whose end is on or after it (no end means open). None in force means every claim on that product is unverifiable | BR-004, BRD 13.3, `tools/terms.py` |
| Marker in force | An active marker applies even with no cues. An expired marker does not; cues in the call still count | BR-010; **[to confirm]** OQ-24 |
| Contact history | Contacts in the 90 days before the interaction (HISTORY_WINDOW) | FR-021, `parameters.yaml`; **[to confirm]** OQ-24 |
| Clusters | Findings of one failure type, grouped by rep, queue, product, script or shift, within CLUSTER_WINDOW (5 calendar days). A group of CLUSTER_MIN (5) or more interactions is a cluster; exactly 5 forms one. Interactions are counted, not findings, so one bad call is not a pattern. A failure joins one cluster only: the grouping least likely to hold that many failures by chance (hypergeometric tail) is taken first, its members are removed, and the rest are tried again. Rebuilt daily, so an early cluster can regroup as data arrives | BR-012, FR-033, FR-034, `parameters.yaml`, OQ-07, OQ-39 |
| Cause attribution | A change dated on or before the day of the first finding may be attributed; a later change may not | BR-013, FR-036 |
| Coaching trigger | Checked daily. A finding is unused until it is in a packet. A rep gets a packet for any unused confirmed exception, or for COACH_MIN (3) or more unused findings; exactly 3 triggers one. Confirmed exceptions and low judgement scores count. In practice the 3 matters only for a rep with no confirmed exception. Unused findings carry over to the next day, and a finding goes into one packet only. A draft still waiting for approval is left alone and new findings make a second one | BR-015, `parameters.yaml`, OQ-32 |
| Low judgement score | A judgement item scored 2 or less (of 5) is a finding | LOW_ITEM_SCORE in `parameters.yaml`; **[to confirm]** OQ-05 |
| Severity | By failure type, from `severity_table.csv`: high for an inaccurate claim or a vulnerability treatment failure; medium for a missing disclosure, a complaint not logged or not acknowledged; low for a partial disclosure. Each failure on an interaction is its own exception | BR-014, FR-040 |

The parameter values are ours, not the client's: **[to confirm]** OQ-13. The rubric items and weights
need a QA practitioner's review (BRD 15): **[to confirm]** `rubric-review`.

## 8. Data model and API

**Entities**

- **Interaction:** rep, queue, product, channel, customer, disposition, times, transcript quality (FR-002).
- **Finding:** one check result, with its transcript span or source clause (NFR-003).
- **Exception:** draft, then confirmed, dismissed or escalated, with a status history; frozen once confirmed (FR-039 to FR-043). An escalated one stays open (OQ-22).
- **Cluster:** failure type, grouping, member findings, first and last occurrence, evidence examined with accept or reject reasons, and the cause or not attributable (BRD 11).
- **Coaching packet:** rep, period, findings by type, a cluster note, up to three practice points; only the draft text is editable; frozen on approval (BRD 11).
- **Override:** original value, new value, reason, user, time (FR-032, NFR-007).
- **Retrieval trail:** every retrieval an agent made, in order (NFR-005, FR-018, FR-023).
- **Audit event:** every approval, dismissal and override, with user, time and reason (NFR-007).
- **Saved run state:** the LangGraph checkpoint of each paused item, so a decision can resume it (WBS 06.3).

**Persistence.** Inputs are read-only files under `data/mock-data/`. Run state lives in PostgreSQL
(local Docker, `docker-compose.postgres.yml`) through plain SQL migrations; `backend/app/db/migrations/`
is empty today. Until the database exists SV-07 keeps the exception log in memory, so a restart
loses it. The hosted copy uses a separate Earshot database on the
shared PostgreSQL server (OQ-33). LangGraph's checkpoints are kept in the same database, and a reset
(NFR-008) clears them too. Pinned agent and model-call outputs are files in
`data/replay/`. Exceptions, packets, overrides, retrieval trails and audit events must persist (BR-016,
NFR-007); whether findings and clusters are stored or recomputed on each run is **[to confirm]**
`db-schema`. The SV-05 result model is agreed first, because the coverage, cluster and exception
screens all read from it (`backend/app/schemas/__init__.py`).

**API by screen**

The WBS splits these five screens into list and detail pages. Each screen covers the WBS tasks shown
(OQ-27), plus the login page (10.3).

| Screen | WBS tasks | Method and path | Purpose | State |
|---|---|---|---|---|
| 1 Coverage | 10.4, 10.5 | GET `/api/coverage` | Every interaction with its status (FR-049) | Stub, returns 501 |
| 2 Interaction review | 10.6 | GET `/api/interactions/{interaction_id}` | Transcript, findings linked to spans, agent retrieval trails (FR-050, FR-051) | Stub, returns 501 |
| 3 Exception log | 10.9, 10.10 | GET `/api/exceptions` | Draft and confirmed exceptions, filtered by severity, failure type, queue and status (FR-053) | Stub, returns 501 |
| 4 Clusters | 10.7, 10.8 | GET `/api/clusters` | Clusters with cause or not attributable, and the evidence examined (FR-052) | Stub, returns 501 |
| 5 Coaching packets | 10.11, 10.12 | GET `/api/coaching-packets` | Draft packets for the team leader | Stub, returns 501 |
| All | 05.2 | GET `/api/health` | Liveness | Built |

Needed and not built (paths and payloads **[to confirm]** `api-contract`; contracts go in `contracts/`):

- Exceptions: confirm, dismiss, escalate or change severity, each with a reason (C1).
- Coaching packets: edit draft text; approve and release with a reason (C2).
- Coverage queue: enter a score or exclude, each with a reason; confirm or reject a low-confidence complaint (A11).
- Interaction review: override an item score with a reason (C3).
- Runs: start a run and read its status (WBS 05.13).
- Demo control: run a phase from its pre-loaded state (NFR-009), reset (NFR-008), switch an agent off or on (NFR-006).

**Error envelope.** Every endpoint returns errors in one format (WBS 05.2). Today the code raises
FastAPI's `HTTPException`, so errors come back as `{"detail": ...}` (`api/routes.py`). The format
itself is **[to confirm]** `error-envelope`.

## 9. Mock data contract

The full contract is in the [mock-data README](../data/mock-data/README.md). The batch is 112
interactions (OQ-26), and the app reads the files from the repo, not from Blob Storage (OQ-33). In
short:

```
data/mock-data/
  01_transcripts/   calls/ and chats/, one file per interaction
  02_documents/     terms versions, knowledge articles, scripts, policies
  03_structured/    reference tables, change logs and batch tables (CSV)
  04_config/        parameters, rubric, obligation matrix, severity table
  05_answer_key/    expected results; never loaded by the app, never shown to a model
  build/            scenario scripts that write transcripts and expected findings
  plan.py           the fixed plan of all interactions
  validate.py       the validator
```

- **Answer key.** `05_answer_key/` holds the expected results. The app and any model never load
  it: `tools/data.py` reads folders 01 to 04 only, `.dockerignore` keeps it out of container
  images, and `backend/tests/test_no_answer_key_leak.py` scans the app source for the folder name.
  A test over tool outputs and prompts is missing (§11).
- **Neutral inputs.** Nothing in folders 01 to 04 hints at an answer (no scenario IDs, "trap" or
  "decoy"). The validator scans for this. Scenario tags live only in the answer key.
- **Validator.** `python data/mock-data/validate.py` must show 0 errors before every commit;
  `--strict` also fails on any shortfall against the targets. CI runs it
  (`.github/workflows/ci.yml`) and so does `backend/tests/test_mock_data.py`.
- **Deliberate traps.** P1 wrong Gold fee (script v6 is the cause); P2 therapy waiting period
  (true for grandfathered customers); P3 evening ownership (no cause, left unexplained on purpose,
  BRD 13.1); VS-05 terms change mid-week; VS-04 active and expired markers; VS-07 chat transfer;
  VS-08 complaint resolved on the contact; one unverifiable claim; five routed interactions.
- **Cases the WBS asks for that the data lacks:** **[to confirm]** OQ-34.
- **Build status.** See the table in the mock-data README. The data is done when
  `validate.py --strict` passes.
- **Review.** The mock obligation matrix and treatment policy need a reviewer with conduct risk
  experience (BRD 15): **[to confirm]** `matrix-review`.

## 10. Scope and estimates

**In scope (BRD 7.1).**

- Batch scoring of one pre-loaded week of mock call transcripts and chat logs, in daily runs.
- Classification, obligation resolution, disclosure checks (paraphrase included), claim checks
  against versioned terms, vulnerability and treatment, complaint detection and handling.
- Rubric scoring, clustering and root-cause investigation.
- The exception log with compliance officer approval; coaching packets with team leader approval.
- The QA analyst routing queue and score override.
- Login ID and password with JWT and role permissions (OQ-27); Google SSO is future scope.
- Five screens: coverage, interaction review, exception log, clusters, coaching packets.
- Azure hosting of the frontend and backend (OQ-29, OQ-33).

**Out of scope (BRD 7.2).** Speech-to-text; real-time assist; sending anything outside the demo;
automatic action against a rep; live telephony, CRM or case integration; languages other than
English (OQ-12); customer outreach or redress; ROI modelling.

**Out of scope by our decision (22 Dec).** Blob Storage and
Langfuse (OQ-33); rejecting or sending back a packet (OQ-28).

| Work | Covers | WBS | State today |
|---|---|---|---|
| Setup and design | Repo, local setup, shared resources, conventions, detailed specifications | 01.2 to 01.5, 02.2 to 02.8 | Partly done: repo, CI and this doc |
| Mock data | The batch, the answer key, the validator | 03.2 to 03.14 | `validate.py --strict` passes; not loaded into PostgreSQL (03.14) |
| Backend shell | FastAPI app, settings, lazy model client, health route, CI | 05.2 | Partly built: no readiness check, structured logs or error envelope |
| Schemas and contract | Typed models for API and agent results | 05.7 | Result models built (`backend/app/schemas/`); API contract not |
| Replay layer | Recorded model replies, keys, live, record and replay modes, for tests | None (OQ-35) | Built: `core/replay.py`, `core/llm.py` |
| Database | Migrations, exception log, audit events, checkpoints, frozen records (BR-016, NFR-007) | 05.8, 06.2 to 06.5 | Not built |
| Services | SV-01 to SV-07 | 07.2 to 07.15 | Built and tested, code review pending. The exception log is in memory, and audit records wait for the database |
| Agent tools | Terms, customer context, policy and history tools; one tool set per agent | 07.16 to 07.20 | Built: `dated_terms`, `customer_context`, `policy`, `change_history` and `registry.py` (AG-01: terms and customer context; AG-02: customer context and policy; AG-03: change history), on `terms_in_force` |
| Agents | AG-01 to AG-03, retrieval trails, disable switch (NFR-005, NFR-006) | 08.2 to 08.10 | Docstrings only |
| Model calls | MC-01 to MC-04 | 08.11 to 08.14 | Docstrings only |
| Workflow | Supervisor, phases A to C, pause and resume, standalone phase starts, reset (NFR-008, NFR-009) | 09.2 to 09.9 | Docstring only |
| API | Five screens' endpoints, gate actions, role checks on the selected role | 05.6, 05.10 to 05.13; none for score overrides or routed interactions (OQ-35) | Five stubs return 501 |
| Frontend | Five screens (FR-049 to FR-053); calculated values look different from generated text (NFR-004) | 10.2, 10.4 to 10.13 | Placeholders |
| Controls | Role, prompt, output, gate and data protection checks (§5) | 11.3 to 11.7 | Not built |
| Audit and monitoring | Business audit records; health, error and cost monitoring | 12.3, 12.4 | Not built |
| Testing | Unit, tool, agent, graph, end-to-end and acceptance tests | 13.2 to 13.10 | Services, result models, `terms_in_force`, agent tools (unit and QA), replay, health, mock data and answer-key tests only |
| Azure and deployment | Resources, database, model deployments, hosting, pipeline, Dockerfile, runbook | 04.2, 04.3, 04.5 to 04.8, 04.10, 04.11, 14.2, 14.3 | Not built |
| Demo and sign-off | Demo data, script, walkthrough, feedback | 14.4, 14.5, 15.2 to 15.4, 16.2 to 16.5 | Not started |

**WBS tasks dropped:** 04.4 (Blob Storage); 04.9 and
12.2 (Langfuse).

**WBS tasks changed:** 03.5 and 13.7 (112 interactions); 10.2 (Vite); 02.7, 10.4 to 10.12 and 13.10
(five screens); 09.6 and 10.12 (no reject or send back); 03.10, 03.14, 07.16, 07.18 and 07.19 (files from
the repo, not Blob); 07.4 (no severity on a hard check); 07.6 (severity is set by failure type in SV-07, not
on the obligation); 07.17 (AG-01 reads the account record too).

The WBS gives no estimates, unit, owners or dates, so no total against capacity can be given:
**[to confirm]** `WBS`.

## 11. Open decisions

- [ ] OQ-21: agree where we differ from the solution design and WBS (OQ-01, OQ-06, OQ-07, OQ-25, OQ-26, OQ-27, OQ-28, OQ-33) — Shubham
- [ ] OQ-03: the date complaint windows are judged as of (2026-11-23) — Shubham
- [ ] OQ-04: who classifies sale, servicing or retention — Shubham
- [ ] OQ-05: when a low judgement score is a finding (2 of 5) — Shubham
- [ ] OQ-09: a complaint whose case row has a blank customer ID — Shubham
- [ ] OQ-17: step limit 12 and the `submit_*` tool names — Shubham
- [ ] OQ-30: which models, by benchmark — Shubham
- [ ] OQ-34: whether to add the WBS test cases the mock data lacks — Shubham
- [ ] OQ-35: corrections to the design, WBS and Azure names — Shubham, PM, infra
- [ ] OQ-29: how access to the hosted frontend and backend is restricted — infra
- [ ] OQ-36: what picks up decisions made after the last daily run — dev team
- [ ] OQ-13: parameter values, mainly LOG_WINDOW, ACK_WINDOW and CLUSTER_MIN — PM
- [ ] `WBS`: estimates, unit, owners, dates and capacity — PM
- [ ] `rubric-review`: rubric items, weights and the hard-rule phrases (OQ-38) reviewed by a QA practitioner — QA practitioner
- [ ] `matrix-review`: obligation matrix and treatment policy reviewed for conduct risk — conduct risk reviewer
- [ ] OQ-24: the marker expiry day and the ends of HISTORY_WINDOW and CLUSTER_WINDOW — dev team
- [ ] `api-contract`: paths and payloads of the gate and demo-control endpoints — dev team
- [ ] `error-envelope`: the shape of the one error format — dev team
- [ ] `db-schema`: which entities persist, and the table design — dev team
- [ ] Gap: the repository is public; move it to the private organisation repository — dev team
- [ ] Gap: PostgreSQL store for the exception log, replacing the in-memory one in `services/sv07_exception_log.py` — dev team
- [ ] Gap: migrations with `audit_events`, checkpoints and frozen-record constraints (BR-016) — dev team
- [ ] Gap: `graphs/workflow.py` still describes post-run gates in its docstring (OQ-18) — dev team
- [ ] Gap: decision endpoints with server re-checks and reasons (A11, C1, C2, C3) — dev team
- [ ] Gap: tests for every guard marked "none yet" in §5 — dev team
- [ ] Gap: an answer-key test over tool outputs and prompts, not only the source — dev team
- [ ] Gap: NFR-004, NFR-006, NFR-008, NFR-009 and FR-053 have no code yet — dev team
- [ ] Gap: Dockerfile and a seed or reset script — dev team

Smaller items are in the appendix and in [open-questions.md](open-questions.md).

## Appendix: smaller open questions (defaults in use)

Full text in [open-questions.md](open-questions.md).

| ID | Question | Default |
|---|---|---|
| OQ-02 | What evidence does a missing disclosure show? | The obligation and the rep who owed it, no quote |
| OQ-08 | Can one miss be recorded twice? | Judged once: vulnerability rows and treatment steps by AG-02; the matrix has no therapy waiting-period element |
| OQ-10 | Where is the complaint definition? | `02_documents/policies/complaint_definition.md` |
| OQ-11 | What accuracy pass mark applies? | Measured against the answer key; a target is needed |
| OQ-14 | Which plan data is used? | The new Cedarline plans; swapping them touches the terms files only |
| OQ-15 | Real audio? | Out of scope; transcripts only |
