"""The sample pack passes, and the checker catches the mistakes people are likely to make."""

import shutil
from pathlib import Path

import pytest

from earshot.check import check_pack
from earshot.counts import count_pack

SAMPLE = Path(__file__).parents[1] / "packs" / "sample"


@pytest.fixture
def pack(tmp_path):
    return Path(shutil.copytree(SAMPLE, tmp_path / "pack"))


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_sample_pack_is_clean():
    assert check_pack(SAMPLE) == []


def test_sample_pack_counts():
    counts = count_pack(SAMPLE)
    assert counts["interactions"] == 5
    assert counts["exceptions"] == 5
    assert counts["reps_with_exceptions"] == 3  # INT-0003's failures belong to REP-003 only


@pytest.mark.parametrize(
    ("file", "old", "new", "expected"),
    [
        ("inputs/interactions.csv", "REP-001,PREM", "REP-999,PREM", "unknown rep REP-999"),
        ("inputs/interactions.csv", "queue,rep_id", "queue,rep", "rep_id: Field required"),
        ("inputs/interactions.csv", "2026-12-01T10:04:10", "2026-12-01T10:03:00", "run past"),
        ("inputs/interactions.csv", "2026-11-30T09:15:00", "2026-11-29T09:15:00", "outside"),
        ("inputs/transcripts/INT-0001.txt", "quality: 0.95\n", "", "needs a quality value"),
        ("inputs/transcripts/INT-0001.txt", "quality: 0.95", "quality: 0.5", "routed is None"),
        ("inputs/transcripts/INT-0001.txt", "3 | 00:00:14", "4 | 00:00:14", "no gaps"),
        ("inputs/transcripts/INT-0001.txt", "00:00:14 |", "0:14 |", "not HH:MM:SS"),
        ("inputs/terms/PREM_v2.md", "2026-12-03", "2026-12-05", "v1 was in force"),
        ("inputs/terms/PREM_v2.md", "## C-4.2", "## C-4.9", "has no C-4.2"),
        ("inputs/customers.csv", "2027-06-10", "2026-06-30", "no active marker"),
        ("truth/interactions/INT-0001.yaml", "not happy about", "unhappy about", "not contain"),
        ("truth/interactions/INT-0001.yaml", "{turn: 8,", "{turn: 9,", "does not contain"),
        ("truth/interactions/INT-0002.yaml", "[amount]", "[cost]", "no key element 'cost'"),
        ("truth/interactions/INT-0002.yaml", "    missing_elements: [amount]\n", "", "list miss"),
        ("truth/interactions/INT-0003.yaml", "    rep_id: REP-003\n", "", "needs the rep_id"),
        ("truth/interactions/INT-0003.yaml", "OB-COOLING-OFF", "OB-EXIT-FEE", "does not apply"),
        ("truth/interactions/INT-0005.yaml", "basis: marker", "basis: cue", "give cues"),
        ("config/rubric.yaml", "weight: 20", "weight: 25", "must add up to 100"),
    ],
)
def test_mistakes_are_reported(pack, file, old, new, expected):
    edit(pack / file, old, new)
    assert any(expected in p.what for p in check_pack(pack)), check_pack(pack)


def test_missing_label_file_is_reported(pack):
    (pack / "truth/interactions/INT-0004.yaml").unlink()
    assert any("no label file" in p.what for p in check_pack(pack))


def test_cause_after_first_finding_is_rejected(pack):
    """BR-013, using a cluster that starts before the script change."""
    edit(pack / "config/parameters.yaml", "CLUSTER_MIN: 8", "CLUSTER_MIN: 2")
    cluster = (
        "- cluster_id: CL-TEST\n"
        "  failure_type: disclosure_missing\n"
        "  members: [INT-0001, INT-0002]\n"
        "  attributable: true\n"
        "  cause_refs: [SC-001]\n"
    )
    (pack / "truth/clusters.yaml").write_text(cluster, encoding="utf-8")
    assert [p.what for p in check_pack(pack)] == ["SC-001 came after the first finding (BR-013)"]


def test_windows_line_endings_and_excel_marker_are_accepted(pack):
    for path in [pack / "inputs/interactions.csv", *pack.glob("inputs/**/*.txt")]:
        text = path.read_text(encoding="utf-8")
        path.write_bytes(b"\xef\xbb\xbf" + text.replace("\n", "\r\n").encode())
    assert check_pack(pack) == []
