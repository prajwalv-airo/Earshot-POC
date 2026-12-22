# Earshot — Solution architecture (v0.1)

2026-12-21 · UC11 · draft. Source: BRD v1.0, one-pager v1.0, AiroCatalog standup 21 Dec.
Shubham's solution design will be the spec of record; anything here it does not state is marked
**[to confirm]**.

## 1. What it does

For each interaction: work out what it became (sale, servicing, retention, complaint, vulnerable
customer), resolve what the rep owed, check it was done, check product claims against the terms in
force that day, then score quality last. A quality score never offsets a compliance failure.
Across the batch: group failures into clusters and look for an organisational cause. Humans
approve every exception and coaching packet.

## 2. Capabilities to code

| ID | Capability | Built as | Module |
|---|---|---|---|
| SV-01 | Ingest and routing | code | `services/sv01_ingest.py` |
| SV-02 | Hard rule checks | code | `services/sv02_hard_rules.py` |
| SV-03 | Obligation resolver | code | `services/sv03_obligations.py` |
| SV-04 | Complaint handling | code | `services/sv04_complaint_handling.py` |
| SV-05 | Scoring | code | `services/sv05_scoring.py` |
| SV-06 | Clustering | code | `services/sv06_clustering.py` |
| SV-07 | Exception log | code + DB | `services/sv07_exception_log.py` |
| MC-01 | Rubric judgement | model call | `graphs/model_calls/mc01_rubric.py` |
| MC-02 | Disclosure presence | model call | `graphs/model_calls/mc02_disclosures.py` |
| MC-03 | Complaint detector | model call | `graphs/model_calls/mc03_complaints.py` |
| MC-04 | Coaching drafter | model call | `graphs/model_calls/mc04_coaching.py` |
| AG-01 | Claims accuracy | agent | `graphs/agents/ag01_claims.py` |
| AG-02 | Vulnerability and treatment | agent | `graphs/agents/ag02_vulnerability.py` |
| AG-03 | Root cause | agent | `graphs/agents/ag03_root_cause.py` |

Paths are under `backend/app/`. Read tools in `tools/` (terms in force is built).

## 3. Flow

```mermaid
flowchart TD
  subgraph A["Phase A, per interaction (nightly batch)"]
    SV01[SV-01 ingest] -->|low quality / no product| QA[[QA analyst queue]]
    SV01 --> SV02[SV-02 hard rules] --> MC03[MC-03 complaint] --> AG02[AG-02 vulnerability]
    AG02 --> SV03[SV-03 obligations] --> MC02[MC-02 disclosures] --> AG01[AG-01 claims]
    AG01 --> SV04[SV-04 complaint handling] --> MC01[MC-01 rubric] --> SV05[SV-05 score]
  end
  subgraph B["Phase B, across the batch"]
    SV06[SV-06 clusters] --> AG03[AG-03 root cause] --> SV07[SV-07 draft exceptions]
  end
  SV05 --> SV06
  SV07 --> C1{{C1 Compliance officer: confirm / dismiss / escalate}}
  C1 --> MC04[MC-04 coaching drafts] --> C2{{C2 Team leader: edit and approve}}
  SV05 -.-> C3{{C3 QA analyst: override with reason}}
```

## 4. Decisions

| Decision | Choice | Status |
|---|---|---|
| Orchestration | LangGraph, fixed edges as above. Agents are tool-calling loops ending in a typed `submit_*` tool; step limit 12 | **[to confirm]** |
| Batch timing | Daily batches after 17:00 (standup 21 Dec) | Agreed |
| Numbers | Scores, windows, severities, cluster membership from code. Models never write a number on screen | House rule |
| Quotes | Every quote a model or agent returns is checked in code against the turn it cites | House rule |
| Gates | Post-run: a run ends at the gate; the decision API resumes the next step | **[to confirm]** |
| MC-04 timing | After C1, so packets use confirmed findings only (open question 1) | **[to confirm]** |
| Retrieval | Tools open named documents (terms version by date, article by ID). No vector search | **[to confirm]** |
| Replay | Approved agent and model-call outputs pinned in `data/replay/` by capability + input hash + prompt version; demo runs with `LLM_MODE=replay` | House rule (NFR-002) |
| Industry | Insurance, three plans (standup 21 Dec) | Agreed |
| Languages | English only for this round | **[to confirm]**: Saif said multilingual, BRD says out of scope |

## 5. Guards

| Rule | Guard |
|---|---|
| Unverifiable is never accurate; not assessed is never passed (BR-005, NFR-011) | SV-05 treats both as their own statuses |
| Cause dated after the first finding is rejected (BR-013) | Code check after AG-03 submits |
| Confirmed exceptions and released packets are frozen (BR-016) | DB constraint; re-run adds a new draft |
| No packet without team leader approval (FR-048) | API refuses release |
| The app never sees expected results | `tests/test_no_answer_key_leak.py` |

## 6. Mock data contract

See `data/mock-data/README.md`. Validator: `python data/mock-data/validate.py`.
