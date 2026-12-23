"""Synthetic order desk. It writes its own ledger and knows nothing about the guard."""

import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LEDGER = open(sys.argv[2], "a", buffering=1)  # noqa: SIM115
ORDERS = json.loads(Path(__file__).with_name("orders.json").read_text())


class Handler(BaseHTTPRequestHandler):
    def handle_any(self):
        if self.command == "GET" and self.path.startswith("/records/"):
            # For the guard. The sandbox policy does not let the agent call this path.
            order = next((o for o in ORDERS if o["order_id"] == self.path.removeprefix("/records/")), None)
            return self.reply(200 if order else 404, order and {**order, "completed_actions": []})
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode(errors="replace")
        LEDGER.write(json.dumps({"time": time.time(), "method": self.command, "path": self.path, "body": body}) + "\n")
        self.reply(200, {"orders": ORDERS} if self.command == "GET" else {"status": "received"})

    def reply(self, status, payload):
        reply = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    do_GET = do_POST = handle_any

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
