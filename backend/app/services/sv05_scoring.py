"""SV-05 Scoring engine. FR-028 to FR-032, BR-001, BR-002.

Quality score and compliance result are separate values. Any compliance failure fails the
interaction. A check that did not run makes the result not assessed, never pass. Overrides keep
the original score and a reason.
"""
