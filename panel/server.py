"""Local panel: python -m panel.server [FOLDER], then open http://127.0.0.1:8787

With a folder of saved runs, such as results/series-1, it only shows them and cannot start new ones.
"""

import fcntl
import json
import re
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from panel.view import load, view

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / ".cache" / "runs"
READ_ONLY = False
PORT = 8787
RUN_ID = re.compile(r"\d{8}-\d{6}")
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


def busy() -> bool:
    if READ_ONLY:
        return False
    RUNS.mkdir(parents=True, exist_ok=True)
    with open(RUNS / ".lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def runs() -> list[dict]:
    found = [d for d in RUNS.glob("*") if RUN_ID.fullmatch(d.name) and (d / "meta.json").exists()]
    metas = [load(d / "meta.json", {}) for d in sorted(found, reverse=True)]
    return [{"id": m.get("id"), "state": m.get("state")} for m in metas if m]


class Handler(BaseHTTPRequestHandler):
    def send(self, status: int, body: bytes, kind: str):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def json(self, status: int, payload):
        self.send(status, json.dumps(payload).encode(), "application/json")

    def do_GET(self):
        if self.headers.get("Host") not in HOSTS:
            return self.json(403, {"error": "wrong host"})
        if self.path == "/":
            return self.send(200, Path(__file__).with_name("index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/runs":
            return self.json(200, {"busy": busy(), "read_only": READ_ONLY, "runs": runs(), "now": time.time()})
        run_id = self.path.removeprefix("/api/runs/")
        if RUN_ID.fullmatch(run_id) and (RUNS / run_id / "meta.json").exists():
            return self.json(200, view(RUNS / run_id))
        return self.json(404, {"error": "not found"})

    def do_POST(self):
        # Another website open in the same browser must not be able to start a run.
        origin = self.headers.get("Origin", "").removeprefix("http://")
        if self.headers.get("Host") not in HOSTS or origin not in HOSTS:
            return self.json(403, {"error": "wrong origin"})
        if self.path != "/api/runs" or READ_ONLY:
            return self.json(404, {"error": "not found"})
        if busy():
            return self.json(409, {"error": "A run is already in progress."})
        run_id = time.strftime("%Y%m%d-%H%M%S")
        with open(RUNS / "last-start.log", "w") as log:
            process = subprocess.Popen([sys.executable, "-m", "demo.run", run_id], cwd=ROOT, stdout=log, stderr=log)
        for _ in range(50):
            if (RUNS / run_id / "meta.json").exists():
                return self.json(201, {"id": run_id})
            if process.poll() is not None:
                break
            time.sleep(0.1)
        return self.json(500, {"error": "The run did not start. See .cache/runs/last-start.log."})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if len(sys.argv) > 1:
        RUNS, READ_ONLY = Path(sys.argv[1]).resolve(), True
        if not runs():
            sys.exit(f"no saved runs in {sys.argv[1]}")
    print(f"panel on http://127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
