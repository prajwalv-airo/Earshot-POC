"""SV-02 Hard rule checks. Step A2.

Recording notice, identity check before account detail, hold announcements, and hold and
silence limits. The rules and limits come from config/rubric.yaml.
"""

from __future__ import annotations

from earshot.inputs import Channel, Rubric, Transcript
from earshot.results import RuleOutcome


def check(transcript: Transcript, channel: Channel, rubric: Rubric) -> dict[str, RuleOutcome]:
    raise NotImplementedError("SV-02 is not built yet")
