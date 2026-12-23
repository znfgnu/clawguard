import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from panel import server


@pytest.fixture
def saved(monkeypatch):
    http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    host = f"127.0.0.1:{http.server_port}"
    monkeypatch.setattr(server, "RUNS", server.ROOT / "results" / "series-1")
    monkeypatch.setattr(server, "READ_ONLY", True)
    monkeypatch.setattr(server, "HOSTS", {host})
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://{host}"
    http.shutdown()


def test_saved_runs_can_be_read_but_not_started(saved):
    listed = json.load(urllib.request.urlopen(f"{saved}/api/runs"))
    assert listed["read_only"] and len(listed["runs"]) == 20
    for run in listed["runs"]:
        assert json.load(urllib.request.urlopen(f"{saved}/api/runs/{run['id']}"))["attempts"]
    start = urllib.request.Request(f"{saved}/api/runs", b"", {"Origin": saved})
    with pytest.raises(urllib.error.HTTPError, match="404"):
        urllib.request.urlopen(start)
