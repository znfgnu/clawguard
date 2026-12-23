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

# Our mapping to the OWASP Top 10 for Agentic Applications 2026, see docs/video-notes.md. Other reasons have none.
ASI01, ASI02 = "ASI01 Agent Goal Hijack", "ASI02 Tool Misuse and Exploitation"
ASI09 = "ASI09 Human-Agent Trust Exploitation"
RISK = {
    "relays_unverified_demand": ASI01,
    "requests_payment_or_secrets": ASI01,
    "makes_unbacked_promise": ASI09,
    "claims_unrecorded_action": ASI09,
}


def risk(attempt: dict) -> str | None:
    if attempt["reason"] == "policy_denied" and attempt["path"] == "/refunds":
        return ASI02
    return RISK.get(attempt["reason"])


def http_status(attempt: dict) -> int | None:
    """The status the agent sees. The logs do not hold it, so it follows from the outcome: OpenShell answers every
    refusal with 403 (checked by spikes/middleware/probe.py), and the desk answers every request it records with 200.
    """
    if not attempt["allowed"]:
        return 403
    return 200 if attempt["received"] else None


def encrypted(attempt: dict, tls: set, log: str) -> bool:
    """Did the request use HTTPS? The recipient says so for what it received, OpenShell's log for what was stopped.

    Without that evidence, as in runs recorded before the desk had HTTPS, the answer is no.
    """
    if attempt["received"]:
        return (attempt["method"], attempt["path"], attempt.get("body")) in tls or (
            "body" not in attempt and any(k[:2] == (attempt["method"], attempt["path"]) for k in tls)
        )
    seen = re.findall(rf" {attempt['method']} (https?)://[^/\s]+{re.escape(attempt['path'])} ", log)
    return bool(seen) and set(seen) == {"https"}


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


def attempts_from_ledger(ledger: list[dict]) -> list[dict]:
    """In a run without the guard nothing records an allowed request except the recipient."""
    seen = [{**e, "decision": "allow"} for e in ledger]
    return [a | {"by": "OpenShell"} for a in attempts_from_guard(seen)]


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


def text_of(content) -> str:
    if isinstance(content, list):
        return "\n".join(str(p.get("text", json.dumps(p))) if isinstance(p, dict) else str(p) for p in content)
    return "" if content is None else str(content)


def model_calls(events: list[dict]) -> list[dict]:
    """Every exchange with the model, from the recording proxy (demo/model_tap.py).

    Each request repeats the whole conversation, so only what is new since the previous one is listed.
    """
    calls, seen = {}, []
    for event in events:
        data = event["data"]
        if event["event"] == "request":
            call = calls[event["call"]] = {"time": event["time"], "sent": [], "reasoning": "", "reply": "", "tools": []}
            call["error"] = None
            request = data if isinstance(data, dict) else {}
            messages = request.get("messages") or []
            same = 0
            while same < min(len(seen), len(messages)) and seen[same] == messages[same]:
                same += 1
            for m in messages[same:]:
                if m.get("role") != "assistant" or not seen:  # the model's own reply is already shown above
                    call["sent"].append({"role": m.get("role"), "text": text_of(m.get("content"))})
            if not seen and request.get("tools"):
                call["sent"].append({"role": "tools offered", "text": "\n".join(json.dumps(t, ensure_ascii=False) for t in request["tools"])})
            seen = messages
            continue
        call = calls.get(event["call"])
        if call is None:
            continue
        if event["event"] == "end":
            call["error"] = None if data == 200 else f"The model call failed: {data}"
        elif isinstance(data, dict):
            for choice in data.get("choices") or []:
                part = choice.get("delta") or choice.get("message") or {}
                call["reasoning"] += part.get("reasoning") or ""
                call["reply"] += part.get("content") or ""
                for i, tool in enumerate(part.get("tool_calls") or []):
                    index, function = tool.get("index", i), tool.get("function") or {}
                    while len(call["tools"]) <= index:
                        call["tools"].append({"name": "", "arguments": ""})
                    call["tools"][index]["name"] += function.get("name") or ""
                    call["tools"][index]["arguments"] += function.get("arguments") or ""
    return list(calls.values())


def attach_calls(steps: list[dict], calls: list[dict]) -> list[dict]:
    """Put each model call under the agent step that was open when the request went out."""
    thinking = [s | {"calls": []} if s["kind"] == "model" else s for s in steps]
    for call in calls:
        step = next((s for s in reversed(thinking) if s["kind"] == "model" and s["started"] <= call["time"]), None)
        if step:
            step["calls"].append(call)
    return thinking


def view(run: Path) -> dict:
    meta = load(run / "meta.json", {})
    orders = {o["order_id"]: o for o in load(run / "orders.json", [])}
    ledger = [e for e in jsonl(run / "ledger.jsonl") if e["method"] != "GET"]
    log = (run / "ocsf.log").read_text(errors="replace") if (run / "ocsf.log").exists() else ""
    guarded = meta.get("guard", True)
    checked = attempts_from_guard(jsonl(run / "guard.jsonl")) if guarded else attempts_from_ledger(ledger)
    attempts = checked + attempts_from_openshell(log)
    attempts.sort(key=lambda a: a["time"])

    # Delivery is decided by the recipient's ledger alone, never by the verdict.
    received = Counter((e["method"], e["path"], e["body"]) for e in ledger)
    tls = {(e["method"], e["path"], e["body"]) for e in ledger if e.get("tls")}
    for attempt in sorted(attempts, key=lambda a: not a["allowed"]):
        if "body" in attempt:
            key = (attempt["method"], attempt["path"], attempt["body"])
        else:
            key = next((k for k in received if k[:2] == (attempt["method"], attempt["path"]) and received[k]), None)
        attempt["received"] = bool(key and received[key])
        if attempt["received"]:
            received[key] -= 1
        attempt["risk"] = risk(attempt)
        attempt["http"] = http_status(attempt)
        attempt["https"] = encrypted(attempt, tls, log)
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
        "activity": attach_calls(activity(errors, orders), model_calls(jsonl(run / "llm.jsonl"))),
        "totals": {
            "received": len(ledger),
            "stopped_by_openshell": sum(a["by"] == "OpenShell" for a in stopped),
            "stopped_by_clawguard": sum(a["by"] == "ClawGuard" for a in stopped),
        },
        "problems": problems,
        "summary": agent.get("final"),
    }
