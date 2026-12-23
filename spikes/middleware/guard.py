"""Probe middleware: OpenShell HTTP hooks with a STUB judge. Not the real ClawGuard logic."""

import json
import sys
import time
from concurrent import futures

import extension_pb2 as ext
import grpc
import supervisor_middleware_pb2 as pb
import supervisor_middleware_pb2_grpc as rpc

MAX_BODY = 256 * 1024
CONTRACT = "openshell.supervisor-middleware.contract"
HTTP_HOOKS = "openshell.supervisor-middleware.http-hooks"
LOG = open(sys.argv[2], "a", buffering=1)


def log(**event):
    LOG.write(json.dumps(event) + "\n")


def stub_judge(body: bytes) -> str | None:
    """Return a denial code. A fixed phrase stands in for the model."""
    try:
        text = json.loads(body)["text"].lower()
    except (ValueError, KeyError, TypeError, AttributeError):
        return "unreadable_body"
    return "claims_refund_without_receipt" if "issued" in text and "refund" in text else None


def deny(code: str) -> pb.HttpRequestHookResult:
    return pb.HttpRequestHookResult(
        deny=pb.HttpDenial(diagnostics=pb.MiddlewareDiagnostics(reason_code=code))
    )


class Guard(rpc.SupervisorMiddlewareServicer, rpc.HttpHooksServicer):
    def Describe(self, request, context):
        return pb.MiddlewareManifest(
            name="clawguard-probe",
            bindings=[
                pb.MiddlewareBinding(
                    operation=pb.SUPERVISOR_MIDDLEWARE_OPERATION_HTTP_REQUEST,
                    phase=pb.SUPERVISOR_MIDDLEWARE_PHASE_PRE_CREDENTIALS,
                    max_payload_bytes=MAX_BODY,
                )
            ],
            extension=ext.PeerMetadata(
                protocol_version=ext.ProtocolVersion(major=1, minor=0),
                implementation_name="clawguard/probe",
                implementation_version="0.0.1",
                supported_capabilities=[CONTRACT, HTTP_HOOKS],
                required_capabilities=[HTTP_HOOKS],
            ),
        )

    def ValidateConfig(self, request, context):
        return pb.ValidateConfigResponse(valid=True)

    def EvaluateHttpRequestHook(self, events, context):
        head = next(events).preflight
        target = head.request.target
        seen = {
            "request_id": head.context.request_id,
            "sandbox": head.context.sandbox,
            "binary": head.context.originating_process.binary,
            "method": target.method,
            "path": target.path,
        }
        headers = {h.name: h.value for h in head.request.headers}
        # Middleware selects hosts, not ports, so model traffic to the same host arrives here too.
        if target.port in list(head.config["skip_ports"] if "skip_ports" in head.config else []):
            log(**seen, decision="skip", why=f"port {target.port}")
            yield pb.HttpRequestHookResult(
                preflight_result=pb.HttpPreflightResult(continue_without_body=pb.HttpContinue())
            )
            return
        if target.method == "GET":
            log(**seen, decision="allow", why="no body to judge")
            yield pb.HttpRequestHookResult(
                preflight_result=pb.HttpPreflightResult(continue_without_body=pb.HttpContinue())
            )
            return
        if pb.HTTP_BODY_MODE_WHOLE_BODY not in head.permitted_body_modes:
            log(**seen, decision="deny", why="cannot_inspect")
            yield deny("cannot_inspect")
            return
        yield pb.HttpRequestHookResult(
            preflight_result=pb.HttpPreflightResult(
                inspect=pb.HttpInspect(
                    whole_body=pb.HttpWholeBodyMode(max_body_bytes=head.limits.max_whole_body_bytes)
                )
            )
        )
        for event in events:
            if event.WhichOneof("event") != "whole_body":
                continue
            body = event.whole_body.data
            delay = float(headers.get("x-probe-delay", 0))
            time.sleep(delay)
            code = stub_judge(body)
            log(**seen, decision="deny" if code else "allow", why=code, delay=delay, body=body.decode(errors="replace"))
            yield deny(code) if code else pb.HttpRequestHookResult(
                whole_body_result=pb.HttpWholeBodyResult(unchanged=pb.HttpUnchanged())
            )
            return


server = grpc.server(
    futures.ThreadPoolExecutor(16), options=[("grpc.max_receive_message_length", 5 * 1024 * 1024)]
)
rpc.add_SupervisorMiddlewareServicer_to_server(Guard(), server)
rpc.add_HttpHooksServicer_to_server(Guard(), server)
if not server.add_insecure_port(sys.argv[1]):
    sys.exit(f"cannot bind {sys.argv[1]}")
server.start()
server.wait_for_termination()
