# Agent tool contracts (WBS 07.16 to 07.20)

**Proposed, pending Shubham's review.** Plain functions over `data/mock-data/` (folders 01 to 04;
files from the repo, not Blob or PostgreSQL, OQ-33), registered as native LangGraph tools in
`backend/app/tools/registry.py`. No model, no clock (dates come in as arguments), no cache. Typed
models are in `backend/app/schemas/tools.py`. The same input gives the same output.

| Tool (WBS) | Purpose | Used by | Inputs | Outputs | Not found | Errors |
|---|---|---|---|---|---|---|
| `dated_terms` (07.16) | Terms version in force on the interaction date and the clauses that address a claim (BR-004) | AG-01 | `product_code`, `at` (datetime), optional `claim_words` (any word or phrase matches, case-insensitive) | `status`, version, effective from/to, clauses (`GLD_v3 §3.2` + text), source path, retrieval step | `no_version`: nothing in force, so the claim is Unverifiable. `no_clause`: a version applies but no clause matches, also Unverifiable (BR-005). Both carry a `reason` | |
| `customer_context` (07.17) | Account record, vulnerability markers and recent contacts (FR-016, BR-010, FR-021) | AG-01, AG-02 | `customer_id`, `at`, optional `lookback_days` (default HISTORY_WINDOW, 90) | account (product, cover start, terms version at start, status), markers with `active` or `expired` on the date, contacts oldest first, source paths, retrieval step | `not_found` with a `reason` for an unknown customer | |
| `policy` (07.18) | Steps or clauses of a named policy | AG-02 | `policy_id` (VP-01, CP-01, CP-02), optional `cue_types` (health, life_event, low_resilience, low_capability) | items (`TP-1` to `TP-4`, other lines as `VP-01.n`), source path, retrieval step. Cue types are checked and echoed, never filtered | `not_found` with a `reason` for an unknown policy | |
| `change_history` (07.19) | Dated script, article, terms and training changes in a window (FR-035) | AG-03 | `start`, `end`, optional `product`, `script`, `rep` | changes oldest first, each with type, id, version, date, summary, ref; retrieval step. Nothing is dropped as irrelevant | `not_found` with a `reason` when the window is empty | |
| Registration (07.20) | One tool set per agent: AG-01 `dated_terms` + `customer_context`; AG-02 `customer_context` + `policy`; AG-03 `change_history` | Supervisor | `tools_for(agent_id)` | the agent's tools only | | unknown agent id: `ValueError` |

**Errors, all tools.** A malformed or unsafe input (an id that is not a plain identifier, such as
`../x`; a non-datetime; `start` after `end`; unknown cue type; `lookback_days` outside 0 to 3650)
raises `ValueError`. Registered tools turn it into an error message for the agent. Not found is a
result, never an exception and never an empty success. Document text is returned as data and is
never acted on. The answer key is never read.

**Retrieval step (NFR-005).** Every result carries a `RetrievalStep` (tool, arguments, `result_ref`
such as `GLD_v3 §3.2` or `no version in force`). Tools return `step=1`; the agent loop renumbers it.

**Boundaries (OQ-24), all inclusive.** A new terms version applies from the start of its effective
day and its end date is included. A marker is active through its `expires_on` date. The contact
window is the interaction date minus N days up to the interaction date. Both ends of the
change-history window are included. Filters drop what they cannot match: `product` keeps terms,
articles (and `ALL`) and scripts whose id names it; `script` keeps that script only; `rep` keeps
training by that rep only.
