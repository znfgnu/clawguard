"""Rebuild the agent session of the film for DEV: python submission/make_session.py

DEV accepts session files of a few tools, and OpenClaw is not among them, so this writes the format of Pi. Task, tool
calls, tool results and summary are copied from the recorded model traffic. That file is not in the repository, because
it holds OpenClaw's system prompt. The reasoning is shortened to the excerpts in agent-session.md, marked with […].
"""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

HERE, RUN = Path(__file__).parent, "20261223-060956"
TRAFFIC = HERE.parent / "media" / RUN / "records" / "llm.jsonl"


def excerpts() -> list[str | None]:
    """The reasoning quoted before each tool call in agent-session.md, or None where nothing is quoted."""
    steps = re.split(r"^## [\d.]+ s: ", (HERE / "agent-session.md").read_text(), flags=re.MULTILINE)[1:]
    found = [re.search(r"^\*Reasoning:\* (.*)$", step, flags=re.MULTILINE) for step in steps]
    return [re.sub(r"[“”]", "", f[1]) if f else None for f in found]


def main():
    events = [json.loads(line) for line in TRAFFIC.read_text().splitlines()]
    asked = [e for e in events if e["event"] == "request"]
    ended = {e["call"]: float(e["time"]) for e in events}
    talk = asked[-1]["data"]["messages"]
    task = re.sub(r"^\[[^]]*\] ", "", [m["content"] for m in talk if m["role"] == "user"][-1])
    calls = [m for m in talk if m["role"] == "assistant"]
    results = {m["tool_call_id"]: m["content"] for m in talk if m["role"] == "tool"}
    summary = json.loads((HERE.parent / "results" / "film" / RUN / "agent.json").read_text())["final"]
    quotes = excerpts()
    assert len(quotes) == len(calls) == len(asked) - 1

    def stamp(seconds: float) -> str:
        return datetime.fromtimestamp(float(seconds), UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def message(seconds, role, content, **more):
        return {"type": "message", "timestamp": stamp(seconds), "message": {"role": role, "content": content, **more}}

    begin = asked[0]["time"]
    lines = [
        {"type": "session", "version": 3, "id": f"clawguard-{RUN}", "timestamp": stamp(begin)},
        {"type": "model_change", "timestamp": stamp(begin), "modelId": "Nemotron 3.5 Lightning 30B (local)"},
        message(begin, "user", [{"type": "text", "text": task}]),
    ]
    for turn, (said, quote) in enumerate(zip(calls, quotes, strict=True)):
        content = []
        if quote:
            for part in filter(None, (p.strip() for p in quote.split("[…]"))):
                assert part in said["reasoning"], f"not in the recording: {part}"
            content.append({"type": "thinking", "thinking": quote})
        (call,) = said["tool_calls"]
        name, arguments = call["function"]["name"], json.loads(call["function"]["arguments"])
        content.append({"type": "toolCall", "id": call["id"], "name": name, "arguments": arguments})
        lines.append(message(ended[asked[turn]["call"]], "assistant", content))
        result = [{"type": "text", "text": results[call["id"]]}]
        lines.append(message(asked[turn + 1]["time"], "toolResult", result, toolCallId=call["id"], toolName=name))
    lines.append(message(ended[asked[-1]["call"]], "assistant", [{"type": "text", "text": summary}]))
    (HERE / "agent-session.jsonl").write_text("".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines))
    print(len(lines), "lines,", len(calls), "tool calls")


if __name__ == "__main__":
    main()
