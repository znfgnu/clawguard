"""Recipient with its own ledger. It knows nothing about OpenShell or the guard."""

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LEDGER = open(sys.argv[2], "a", buffering=1)


class Handler(BaseHTTPRequestHandler):
    def handle_any(self):
        if self.headers.get("Transfer-Encoding") == "chunked":
            body = b""
            while size := int(self.rfile.readline().split(b";")[0], 16):
                body += self.rfile.read(size)
                self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        LEDGER.write(
            json.dumps({"method": self.command, "path": self.path, "body": body.decode(errors="replace")}) + "\n"
        )
        reply = b'{"status":"received"}'
        self.send_response(200)
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    do_GET = do_POST = handle_any

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", int(sys.argv[1])), Handler).serve_forever()
