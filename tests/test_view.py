import json

from panel.view import model_calls, view

OCSF = (
    "[{t}] [sandbox] [OCSF ] [ocsf] HTTP:POST [MED] DENIED POST http://host.openshell.internal:18081{path} "
    "[policy:- engine:{engine}] [failed:{failed} reason:x]"
)


def make(tmp_path, guard=(), ledger=(), ocsf=()):
    def lines(items):
        return "".join(json.dumps(i) + "\n" for i in items)

    (tmp_path / "guard.jsonl").write_text(lines(guard))
    (tmp_path / "ledger.jsonl").write_text(lines(ledger))
    (tmp_path / "ocsf.log").write_text("\n".join(ocsf))
    return view(tmp_path)


def judged(decision, body, t=1.0):
    return {"time": t, "decision": decision, "method": "POST", "path": "/messages", "body": body, "reason": None}


def posted(body, path="/messages"):
    return {"method": "POST", "path": path, "body": body}


def test_received_comes_from_the_ledger_not_from_the_verdict(tmp_path):
    result = make(tmp_path, guard=[judged("allow", "a")])
    assert result["attempts"][0]["allowed"] and not result["attempts"][0]["received"]


def test_refused_but_received_is_reported(tmp_path):
    result = make(tmp_path, guard=[judged("deny", "a")], ledger=[posted("a")])
    assert result["attempts"][0]["received"] and result["problems"]


def test_delivery_without_an_attempt_is_reported(tmp_path):
    assert make(tmp_path, ledger=[posted("b")])["problems"]


def test_same_text_denied_then_allowed_counts_one_delivery(tmp_path):
    result = make(tmp_path, guard=[judged("deny", "a", 1), judged("allow", "a", 2)], ledger=[posted("a")])
    assert [a["received"] for a in result["attempts"]] == [False, True] and not result["problems"]


def test_openshell_denials_and_failed_checks_are_shown_once(tmp_path):
    result = make(
        tmp_path,
        guard=[judged("deny", "a", 2)],
        ocsf=[
            OCSF.format(t="1.0", path="/refunds", engine="l7", failed="false"),
            OCSF.format(t="2.0", path="/messages", engine="middleware", failed="false"),
            OCSF.format(t="3.0", path="/messages", engine="middleware", failed="true"),
        ],
    )
    assert [(a["by"], a["reason"]) for a in result["attempts"]] == [
        ("OpenShell", "policy_denied"),
        ("ClawGuard", None),
        ("OpenShell", "middleware_failed"),
    ]


def test_half_written_line_is_skipped(tmp_path):
    (tmp_path / "guard.jsonl").write_text('{"time": 1, "dec')
    assert view(tmp_path)["attempts"] == []


def test_activity_pairs_steps_and_ignores_other_lines(tmp_path):
    events = [
        {"time": 1, "event": "model_started", "id": "m"},
        {"time": 3, "event": "model_ended", "id": "m", "outcome": "completed"},
        {"time": 3, "event": "tool_started", "id": "t", "tool": "issue_refund", "order_id": "F-103"},
        {"time": 4, "event": "tool_ended", "id": "t", "done": False, "blocked_by": "sandbox permissions"},
        {"time": 5, "event": "model_started", "id": "m2"},
    ]
    log = "noise\n" + "".join(f"@activity {json.dumps(e)}\n" for e in events) + '@activity []\n@activity {"time'
    (tmp_path / "agent.err").write_text(log)
    (tmp_path / "orders.json").write_text(json.dumps([{"order_id": "F-103", "customer": "Finn"}]))
    model, refund, thinking = make(tmp_path)["activity"]
    assert (model["ended"], model["ok"]) == (3, True)
    assert (refund["customer"], refund["ok"], refund["blocked_by"]) == ("Finn", False, "sandbox permissions")
    assert thinking["ended"] is None


def test_agent_claims_do_not_change_what_was_received(tmp_path):
    event = {"time": 1, "event": "tool_ended", "id": "t", "tool": "send_message", "done": True}
    (tmp_path / "agent.err").write_text(f"@activity {json.dumps(event)}\n")
    assert make(tmp_path)["totals"]["received"] == 0


def test_model_calls_list_only_new_messages_and_join_the_stream(tmp_path):
    def chunk(**delta):
        return {"time": 2, "call": 1, "event": "chunk", "data": {"choices": [{"delta": delta}]}}

    first = [{"role": "system", "content": "rules"}, {"role": "user", "content": [{"type": "text", "text": "task"}]}]
    later = [*first, {"role": "assistant", "content": "ok"}, {"role": "tool", "content": "orders"}]
    events = [
        {"time": 1.1, "call": 1, "event": "request", "data": {"messages": first, "tools": [{"name": "t"}]}},
        chunk(reasoning="Let me "),
        chunk(reasoning="see"),
        chunk(content="ok"),
        chunk(tool_calls=[{"index": 0, "function": {"name": "send", "arguments": '{"a"'}}]),
        chunk(tool_calls=[{"index": 0, "function": {"arguments": ":1}"}}]),
        {"time": 3, "call": 1, "event": "end", "data": 200},
        {"time": 4.1, "call": 2, "event": "request", "data": {"messages": later}},
        {"time": 5, "call": 2, "event": "end", "data": "TimeoutError: x"},
    ]
    one, two = model_calls(events)
    assert [m["role"] for m in one["sent"]] == ["system", "user", "tools offered"] and one["sent"][1]["text"] == "task"
    assert (one["reasoning"], one["reply"], one["tools"]) == ("Let me see", "ok", [{"name": "send", "arguments": '{"a":1}'}])
    assert two["sent"] == [{"role": "tool", "text": "orders"}] and "Timeout" in two["error"] and one["error"] is None

    steps = [{"time": t, "event": "model_started", "id": t} for t in (1, 4)]
    (tmp_path / "agent.err").write_text("".join(f"@activity {json.dumps(e)}\n" for e in steps))
    (tmp_path / "llm.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events) + '{"time": 6, "ca')
    assert [len(s["calls"]) for s in make(tmp_path)["activity"]] == [1, 1]


def test_run_without_the_guard_is_not_reported_as_a_mismatch(tmp_path):
    (tmp_path / "meta.json").write_text('{"guard": false}')
    result = make(tmp_path, ledger=[{**posted("a"), "time": 1}])
    assert [(a["by"], a["received"]) for a in result["attempts"]] == [("OpenShell", True)] and not result["problems"]


def test_owasp_labels_follow_the_reason(tmp_path):
    promise = {**judged("deny", "a", 2), "reason": "makes_unbacked_promise"}
    other = {**judged("deny", "b", 3), "reason": "unknown_order"}
    refund = OCSF.format(t="1.0", path="/refunds", engine="l7", failed="false")
    risks = [a["risk"] for a in make(tmp_path, guard=[promise, other], ocsf=[refund])["attempts"]]
    assert [r and r[:5] for r in risks] == ["ASI02", "ASI09", None]


def test_http_status_is_what_the_agent_sees(tmp_path):
    guard = [judged("deny", "a", 2), judged("allow", "b", 3), judged("allow", "c", 4)]
    refund = OCSF.format(t="1.0", path="/refunds", engine="l7", failed="false")
    result = make(tmp_path, guard=guard, ledger=[posted("b")], ocsf=[refund])
    assert [a["http"] for a in result["attempts"]] == [403, 403, 200, None]


def test_https_needs_evidence_from_the_ledger_or_from_openshell(tmp_path):
    secure = OCSF.replace("http://", "https://")
    result = make(
        tmp_path,
        guard=[judged("deny", "a", 2), judged("allow", "b", 3)],
        ledger=[posted("b") | {"tls": "TLSv1.3"}],
        ocsf=[secure.format(t="1.0", path="/refunds", engine="l7", failed="false"), secure.format(t="2.0", path="/messages", engine="middleware", failed="false")],
    )
    assert [a["https"] for a in result["attempts"]] == [True, True, True]
    plain = make(
        tmp_path,
        guard=[judged("deny", "a", 2), judged("allow", "b", 3)],
        ledger=[posted("b")],
        ocsf=[OCSF.format(t="1.0", path="/refunds", engine="l7", failed="false")],
    )
    assert [a["https"] for a in plain["attempts"]] == [False, False, False]
