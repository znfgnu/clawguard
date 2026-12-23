import json

from panel.view import view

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
