import json
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

TAP = Path(__file__).resolve().parents[1] / "demo" / "model_tap.py"
ANSWER = [b'data: {"n": 1}\n\nda', b'ta: {"n": 2}\n\ndata: [DONE]\n\n']


class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.got = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(ANSWER[0])
        self.wfile.flush()
        self.server.gate.wait(5)
        self.wfile.write(ANSWER[1])

    def log_message(self, *args):
        pass


def test_traffic_is_unchanged_and_recorded_while_it_streams(tmp_path):
    model = HTTPServer(("127.0.0.1", 0), Model)
    model.gate = threading.Event()
    threading.Thread(target=model.serve_forever, daemon=True).start()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    out = tmp_path / "llm.jsonl"
    tap = subprocess.Popen([sys.executable, str(TAP), str(port), f"http://127.0.0.1:{model.server_port}", str(out)])
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), 1).close()
                break
            except OSError:
                time.sleep(0.05)
        body = b'{"messages": []}'
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/chat/completions", body, timeout=5) as answer:
            first = answer.read1()
            time.sleep(0.1)
            early = [json.loads(line)["event"] for line in out.read_text().splitlines()]
            model.gate.set()
            rest = answer.read()
        time.sleep(0.1)
    finally:
        tap.terminate()
        tap.wait()
        model.shutdown()
    assert model.got == body and first + rest == b"".join(ANSWER)
    assert early == ["request", "chunk"]
    events = [json.loads(line) for line in out.read_text().splitlines()]
    assert [e["data"] for e in events] == [{"messages": []}, {"n": 1}, {"n": 2}, 200]
