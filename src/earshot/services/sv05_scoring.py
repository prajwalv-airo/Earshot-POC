"""SV-05 Scoring engine. FR-028 to FR-032, BR-001, BR-002.

Quality score and compliance result stay separate values. Any compliance failure fails the
interaction. A check that did not run makes the result 'not assessed', never 'pass'.

Not built yet. Agree the output model before writing it: the coverage screen, the clusters
and the exception log all read from it.
"""
