"""MC-03 Complaint detector. FR-005, FR-006, BR-009.

Classifies against config/complaint_definition.md. Below COMPLAINT_CONFIDENCE a person
decides; exactly on it, the detection stands. Not built yet.

A model's own confidence number is often poorly calibrated. Test it against the labelled
packs before relying on the threshold.
"""
