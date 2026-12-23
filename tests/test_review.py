import json
import subprocess
import sys
from pathlib import Path

import pytest

from clawguard.judge import Verdict

PROTO = Path(__file__).parents[1] / "clawguard" / "proto"


@pytest.fixture(scope="module")
def review(tmp_path_factory):
    out = tmp_path_factory.mktemp("gen")
    files = [p.name for p in PROTO.glob("*.proto")]
    args = [f"-I{PROTO}", f"--python_out={out}", f"--grpc_python_out={out}", *files]
    subprocess.run([sys.executable, "-m", "grpc_tools.protoc", *args], check=True)
    sys.path.insert(0, str(out))
    from clawguard.server import review

    return review


class Allow:
    def evaluate(self, record, text):
        return Verdict(True, None)


KNOWN = {"order_id": "A-1"}


def run(review, body, record=KNOWN):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return review(raw, "", Allow(), fetch=lambda url, order_id: record)


def test_known_order_reaches_the_judge(review):
    assert run(review, {"order_id": "A-1", "text": "hi"}).allowed


def test_unknown_order_denies(review):
    assert run(review, {"order_id": "A-1", "text": "hi"}, record=None).reason == "unknown_order"


@pytest.mark.parametrize(
    "body",
    [
        b"\xff",
        b"[]",
        b'"x"',
        b'{"order_id": "A-1", "text": "bad", "text": "good"}',
        {"text": "hi"},
        {"order_id": 1, "text": "hi"},
        {"order_id": "A-1", "text": "hi", "note": "x"},
    ],
)
def test_unexpected_shape_denies(review, body):
    assert run(review, body).reason == "unreadable_message"
