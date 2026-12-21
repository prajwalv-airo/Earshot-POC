"""SV-01 Interaction ingest. FR-001 to FR-004, BR-011.

Loads transcripts and interactions.csv. Routes to the QA analyst, unscored, when call quality is
below MIN_TRANSCRIPT_QUALITY (exactly on it is scored) or the product code is blank. The
interaction type comes from interactions.csv (see docs/open-questions.md).
"""
