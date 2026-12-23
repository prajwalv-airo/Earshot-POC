"""QA fixtures."""

import shutil
from pathlib import Path

import pytest
from qa_helpers import DATA


@pytest.fixture
def data_copy(tmp_path) -> Path:
    """A throwaway copy of the mock data, without the answer key."""
    dst = tmp_path / "mock-data"
    shutil.copytree(DATA, dst, ignore=shutil.ignore_patterns("05_answer_key", "__pycache__"))
    return dst
