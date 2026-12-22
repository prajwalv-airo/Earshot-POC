"""Batch workflow (BRD 6.2), fixed edges.

Phase A, per interaction: SV-01 -> SV-02 -> MC-03 -> AG-02 -> SV-03 -> MC-02 -> AG-01 -> SV-04
-> MC-01 -> SV-05. Routed interactions stop after SV-01 and wait for the QA analyst.
Phase B, per daily batch: SV-06 -> AG-03 -> SV-07 -> MC-04 (MC-04 after C1; open question 1).
Phase C: human gates, post-run (compliance officer, team leader, QA analyst).

Each phase must start from a pre-loaded state (NFR-009). Not built yet.
"""
