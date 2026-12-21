"""SV-03 Obligation resolver. FR-007 to FR-009, BR-003.

Rows from 04_config/obligation_matrix.csv for product, channel, interaction type, complaint flag
and vulnerability status. Complaint and vulnerability rows are added whatever the original type.
Post-sale rows apply only when the disposition is sale (VS-06). No matching row means routed,
never passed.
"""
