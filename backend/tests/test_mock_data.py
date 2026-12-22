"""The mock data must always pass its own validator."""

import subprocess
import sys
from pathlib import Path

VALIDATE = Path(__file__).resolve().parents[2] / "data" / "mock-data" / "validate.py"


def test_mock_data_has_no_errors():
    run = subprocess.run([sys.executable, str(VALIDATE)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout[-2000:]
