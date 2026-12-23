"""Pass model traffic through unchanged and record it as it streams.

Usage: python model_tap.py PORT MODEL_URL RECORD_FILE

The sandbox policy lets the agent reach the model only here, so the record holds every call.
It is for watching a run. No decision depends on it.
"""

import http.client
import itertools
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

CALLS = itertools.count(1)
LOCK = threading.Lock()


def parsed(raw: bytes):
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode(errors="replace")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def record(self, call: int, event: str, data):
        line = json.dumps({"time": time.time(), "call": call, "event": event, "data": data})
        with LOCK:
            self.server.out.write(line + "\n")

    def body(self) -> bytes:
        if "chunked" not in self.headers.get("Transfer-Encoding", "").lower():
            return self.rfile.read(int(self.headers.get("Content-Length", 0)))
        parts = []
        while size := int(self.rfile.readline().split(b";")[0], 16):
            parts.append(self.rfile.read(size))
            self.rfile.readline()
        while self.rfile.readline().strip():
            pass  # trailers
        return b"".join(parts)

    def forward(self):
        body, watched = self.body(), self.command == "POST"
        call = next(CALLS) if watched else 0
        if watched:
            self.record(call, "request", parsed(body))
        skip = {"host", "content-length", "transfer-encoding", "connection", "accept-encoding"}
        headers = {k: v for k, v in self.headers.items() if k.lower() not in skip}
        upstream = http.client.HTTPConnection(self.server.model, timeout=300)
        status, started = None, False
        try:
            upstream.request(self.command, self.path, body or None, headers)
            answer = upstream.getresponse()
            status = answer.status
            self.send_response(status)
            self.send_header("Content-Type", answer.getheader("Content-Type", "application/json"))
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            started, streamed, rest = True, "event-stream" in answer.getheader("Content-Type", ""), b""
            while chunk := answer.read1(65536):
                self.wfile.write(b"%x\r\n%b\r\n" % (len(chunk), chunk))
                self.wfile.flush()
                rest += chunk
                while watched and streamed and b"\n" in rest:
                    line, rest = rest.split(b"\n", 1)
                    if line.startswith(b"data:") and line[5:].strip() != b"[DONE]":
                        self.record(call, "chunk", parsed(line[5:]))
            if watched and not streamed:
                self.record(call, "response", parsed(rest))
            self.wfile.write(b"0\r\n\r\n")
        except (OSError, http.client.HTTPException) as error:
            status = f"{type(error).__name__}: {error}"
            self.close_connection = True
            if not started:
                self.send_error(502)
        finally:
            upstream.close()
            if watched:
                self.record(call, "end", status)

    do_GET = do_POST = forward

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler)
    server.model = urlsplit(sys.argv[2]).netloc
    server.out = open(sys.argv[3], "a", buffering=1)  # noqa: SIM115
    server.serve_forever()
