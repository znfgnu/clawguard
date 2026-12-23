"""Synthetic order desk: PORT LEDGER CERTIFICATE KEY. It speaks only HTTPS, with a certificate from the company's own CA.

It writes its own ledger and knows nothing about the guard.
"""

import json
import ssl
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
        entry = {"time": time.time(), "method": self.command, "path": self.path, "tls": self.connection.version()}
        LEDGER.write(json.dumps(entry | {"body": body}) + "\n")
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


class Desk(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        print("connection failed:", repr(sys.exc_info()[1]), flush=True)  # for example a client that rejects the certificate


context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(sys.argv[3], sys.argv[4])
desk = Desk(("127.0.0.1", int(sys.argv[1])), Handler)
# The handshake happens in the thread of each connection, so a silent client cannot hold up the others.
desk.socket = context.wrap_socket(desk.socket, server_side=True, do_handshake_on_connect=False)
desk.serve_forever()
