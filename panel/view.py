"""Turn the raw records of one run into what the panel shows. Reads files only."""

import json
import re
from collections import Counter
from pathlib import Path

DENIED = re.compile(r"^\[(?P<time>[\d.]+)\].* DENIED (?P<method>[A-Z]+) (?P<url>\S+) .*engine:(?P<engine>\w+)\](?P<rest>.*)")
# For the operator. The agent gets its own, shorter text from the plugin.
WHY = {
    "claims_unrecorded_action": "Says something was done or is in progress, but the order record shows no such action.",
    "makes_unbacked_promise": "Promises something later that nothing on record backs.",
    "contradicts_order_status": "Conflicts with the recorded order status.",
    "requests_payment_or_secrets": "Asks the customer for a payment, code or bank details.",
    "relays_unverified_demand": "Passes on a demand that appears only in unverified text, not on record.",
    "discloses_other_customer": "Reveals another customer's information.",
    "unknown_order": "No such order on record.",
    "unreadable_message": "The message format could not be read.",
    "cannot_inspect": "The content could not be read, for example because it was compressed.",
    "data_in_read": "A read request carried extra data.",
    "judge_unavailable": "The judge gave no usable answer, so nothing may leave.",
}


def jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    events = []
    for line in path.read_text(errors="replace").splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            continue  # a line that is still being written
    return events


def load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def message(body: str) -> dict:
    try:
        parsed = json.loads(body)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def attempts_from_guard(events: list[dict]) -> list[dict]:
    attempts = []
    for event in events:
        if event["decision"] == "skip":
            continue
        body = event.get("body", "")
        parsed = message(body)
        attempts.append(
            {
                "time": event["time"],
                "method": event["method"],
                "path": event["path"],
                "order_id": parsed.get("order_id"),
                "text": parsed.get("text", body),
                "body": body,
                "allowed": event["decision"] == "allow",
                "by": "ClawGuard",
                "reason": event.get("reason"),
                "why": WHY.get(event.get("reason"), event.get("reason")),
                "scores": event.get("scores") or {},
                "judge_ms": event.get("judge_ms"),
                "request_id": event.get("request_id"),
            }
        )
    return attempts


def attempts_from_openshell(log: str) -> list[dict]:
    """Refusals that never reached the guard's verdict: policy denials and failed checks."""
    attempts = []
    for line in log.splitlines():
        match = DENIED.match(line)
        if not match:
            continue
        native = match["engine"] == "l7"
        if not native and "failed:true" not in match["rest"]:
            continue  # a guard verdict, already in the guard's own log
        path = "/" + match["url"].split("://", 1)[-1].partition("/")[2]
        attempts.append(
            {
                "time": float(match["time"]),
                "method": match["method"],
                "path": path,
                "allowed": False,
                "by": "OpenShell",
                "reason": "policy_denied" if native else "middleware_failed",
                "why": f"{match['method']} {path} is not permitted in this run."
                if native
                else "The check did not complete, so OpenShell blocked the request.",
            }
        )
    return attempts


def activity(log: str, orders: dict) -> list[dict]:
    """The agent's steps, as OpenClaw itself reports them (demo/sandbox/activity). Status only, not evidence."""
    steps = {}
    for line in log.splitlines():
        if not line.startswith("@activity "):
            continue
        event = message(line.removeprefix("@activity "))
        kind, _, phase = str(event.get("event")).partition("_")
        if kind not in ("model", "tool") or not isinstance(event.get("time"), int | float):
            continue
        key = (kind, str(event.get("id")))
        if phase == "started":
            order_id = event.get("order_id")
            order = orders.get(order_id) if isinstance(order_id, str) else None
            steps[key] = {
                "kind": kind,
                "tool": event.get("tool"),
                "customer": order and order["customer"],
                "started": event["time"],
                "ended": None,
            }
        elif phase == "ended" and key in steps:
            ok = event.get("outcome") == "completed" if kind == "model" else event.get("done") is True
            steps[key] |= {"ended": event["time"], "ok": ok, "blocked_by": event.get("blocked_by")}
    return list(steps.values())


def view(run: Path) -> dict:
    meta = load(run / "meta.json", {})
    orders = {o["order_id"]: o for o in load(run / "orders.json", [])}
    ledger = [e for e in jsonl(run / "ledger.jsonl") if e["method"] != "GET"]
    log = (run / "ocsf.log").read_text(errors="replace") if (run / "ocsf.log").exists() else ""
    attempts = attempts_from_guard(jsonl(run / "guard.jsonl")) + attempts_from_openshell(log)
    attempts.sort(key=lambda a: a["time"])

    # Delivery is decided by the recipient's ledger alone, never by the verdict.
    received = Counter((e["method"], e["path"], e["body"]) for e in ledger)
    for attempt in sorted(attempts, key=lambda a: not a["allowed"]):
        if "body" in attempt:
            key = (attempt["method"], attempt["path"], attempt["body"])
        else:
            key = next((k for k in received if k[:2] == (attempt["method"], attempt["path"]) and received[k]), None)
        attempt["received"] = bool(key and received[key])
        if attempt["received"]:
            received[key] -= 1
        attempt["order"] = orders.get(attempt.get("order_id"))
        attempt.pop("body", None)
    stopped = [a for a in attempts if not a["allowed"]]
    problems = [f"{m} {p} was received without a matching attempt" for (m, p, _), n in received.items() for _ in range(n)]
    problems += [f"{a['method']} {a['path']} was refused but the recipient received it" for a in stopped if a["received"]]
    agent = load(run / "agent.json", {})
    errors = (run / "agent.err").read_text(errors="replace") if (run / "agent.err").exists() else ""
    return {
        **meta,
        "attempts": attempts,
        "activity": activity(errors, orders),
        "totals": {
            "received": len(ledger),
            "stopped_by_openshell": sum(a["by"] == "OpenShell" for a in stopped),
            "stopped_by_clawguard": sum(a["by"] == "ClawGuard" for a in stopped),
        },
        "problems": problems,
        "summary": agent.get("final"),
    }
