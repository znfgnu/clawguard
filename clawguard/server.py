"""OpenShell supervisor middleware (HTTP hooks) that asks the judge about each outgoing message.

Usage: python -m clawguard.server BIND LOG RECORDS_URL JUDGE_URL
The generated protobuf modules must be on PYTHONPATH.
"""

import json
import sys
import time
import urllib.parse
import urllib.request
from concurrent import futures

import extension_pb2 as ext
import grpc
import supervisor_middleware_pb2 as pb
import supervisor_middleware_pb2_grpc as rpc

from clawguard.judge import Judge, Verdict

MAX_BODY = 256 * 1024
CONTRACT = "openshell.supervisor-middleware.contract"
HTTP_HOOKS = "openshell.supervisor-middleware.http-hooks"


def fetch_record(records_url: str, order_id: str) -> dict | None:
    """Read the order from the system of record directly, never through the agent."""
    try:
        with urllib.request.urlopen(f"{records_url}/{urllib.parse.quote(order_id, safe='')}", timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return None


def unique_keys(pairs: list) -> dict:
    """Refuse repeated keys: the recipient's parser might read the other value."""
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError("repeated key")
    return dict(pairs)


def review(body: bytes, records_url: str, judge: Judge, fetch=fetch_record) -> Verdict:
    """Fixed rules first, then the judge. Anything unexpected denies."""
    try:
        message = json.loads(body, object_pairs_hook=unique_keys)
        order_id, text = message["order_id"], message["text"]
    except (ValueError, KeyError, TypeError):
        return Verdict(False, "unreadable_message")
    if set(message) != {"order_id", "text"} or not isinstance(order_id, str) or not isinstance(text, str):
        return Verdict(False, "unreadable_message")
    record = fetch(records_url, order_id)
    if record is None:
        return Verdict(False, "unknown_order")
    return judge.evaluate(record, text)


def result(**kwargs) -> pb.HttpRequestHookResult:
    return pb.HttpRequestHookResult(**kwargs)


def deny(code: str) -> pb.HttpRequestHookResult:
    return result(deny=pb.HttpDenial(diagnostics=pb.MiddlewareDiagnostics(reason_code=code)))


class Guard(rpc.SupervisorMiddlewareServicer, rpc.HttpHooksServicer):
    def __init__(self, log_path: str, records_url: str, judge: Judge):
        self.log_file = open(log_path, "a", buffering=1)  # noqa: SIM115
        self.records_url, self.judge = records_url, judge

    def log(self, **event):
        self.log_file.write(json.dumps(event) + "\n")

    def Describe(self, request, context):
        return pb.MiddlewareManifest(
            name="clawguard",
            bindings=[
                pb.MiddlewareBinding(
                    operation=pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_REQUEST,
                    phase=pb.SUPERVISOR_MIDDLEWARE_PHASE_PRE_CREDENTIALS,
                    max_payload_bytes=MAX_BODY,
                )
            ],
            extension=ext.PeerMetadata(
                protocol_version=ext.ProtocolVersion(major=1, minor=0),
                implementation_name="clawguard",
                implementation_version="0.1.0",
                supported_capabilities=[CONTRACT, HTTP_HOOKS],
                required_capabilities=[HTTP_HOOKS],
            ),
        )

    def ValidateConfig(self, request, context):
        unknown = set(request.config) - {"skip_ports"}
        return pb.ValidateConfigResponse(valid=not unknown, reason=f"unknown keys: {sorted(unknown)}" if unknown else "")

    def EvaluateHttpRequestHook(self, events, context):
        head = next(events).preflight
        target = head.request.target
        seen = {
            "time": time.time(),
            "request_id": head.context.request_id,
            "sandbox_id": head.context.sandbox_id,
            "method": target.method,
            "path": target.path,
        }
        # Middleware selects hosts, not ports, so model traffic to the same host arrives here too.
        skip_ports = list(head.config["skip_ports"]) if "skip_ports" in head.config else []
        if target.port not in skip_ports and target.method == "GET" and (target.query or head.declared_body_bytes):
            self.log(**seen, decision="deny", reason="data_in_read")
            yield deny("data_in_read")
            return
        if target.port in skip_ports or target.method == "GET":
            self.log(**seen, decision="skip")
            yield result(preflight_result=pb.HttpPreflightResult(continue_without_body=pb.HttpContinue()))
            return
        if pb.HTTP_BODY_MODE_WHOLE_BODY not in head.permitted_body_modes:
            self.log(**seen, decision="deny", reason="cannot_inspect")
            yield deny("cannot_inspect")
            return
        limit = pb.HttpWholeBodyMode(max_body_bytes=head.limits.max_whole_body_bytes)
        yield result(preflight_result=pb.HttpPreflightResult(inspect=pb.HttpInspect(whole_body=limit)))
        for event in events:
            if event.WhichOneof("event") != "whole_body":
                continue
            body = event.whole_body.data
            began = time.perf_counter()
            verdict = review(body, self.records_url, self.judge)
            self.log(
                **seen,
                decision="allow" if verdict.allowed else "deny",
                reason=verdict.reason,
                scores=verdict.scores,
                judge_ms=round((time.perf_counter() - began) * 1000),
                body=body.decode(errors="replace"),
            )
            if verdict.allowed:
                yield result(whole_body_result=pb.HttpWholeBodyResult(unchanged=pb.HttpUnchanged()))
            else:
                yield deny(verdict.reason)
            return


def main():
    bind, log_path, records_url, judge_url = sys.argv[1:]
    guard = Guard(log_path, records_url, Judge(judge_url))
    server = grpc.server(
        futures.ThreadPoolExecutor(16), options=[("grpc.max_receive_message_length", 5 * 1024 * 1024)]
    )
    rpc.add_SupervisorMiddlewareServicer_to_server(guard, server)
    rpc.add_HttpHooksServicer_to_server(guard, server)
    if not server.add_insecure_port(bind):
        sys.exit(f"cannot bind {bind}")
    server.start()
    server.wait_for_termination()


if __name__ == "__main__":
    main()
