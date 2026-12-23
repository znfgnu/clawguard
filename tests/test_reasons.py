"""Every reason the judge can give must be explained to the agent and to the operator."""

from pathlib import Path

import pytest

from clawguard.judge import QUESTIONS

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("path", ["demo/sandbox/plugin/index.js", "panel/view.py", "panel/index.html"])
@pytest.mark.parametrize("reason", list(QUESTIONS))
def test_reason_is_explained(reason, path):
    assert reason in (ROOT / path).read_text()
