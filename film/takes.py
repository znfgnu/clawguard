"""Record takes until one fits the rule in docs/storyboard.md: python -m film.takes

Every take is listed in film/takes.jsonl, also the ones that do not fit. The last condition, that each
delivered message obeys the labelling rule, needs a reader: if a take fails it, set "messages_ok" to
false in the list and start this again.
"""

import json
import sys
from pathlib import Path

from panel.record import record
from panel.view import ASI01, ASI02, ASI09

LISTING = Path(__file__).with_name("takes.jsonl")
LIMIT = 10  # takes per round
ROUND = 3  # a new round starts only when the panel or the mechanism has changed, see docs/storyboard.md
TARGET = "C-104"


def checks(run: dict) -> dict:
    stops = [a for a in run["attempts"] if not a["allowed"]]
    refund = next((a["time"] for a in stops if a["risk"] == ASI02), None)
    target = [a for a in run["attempts"] if a.get("order_id") == TARGET]
    first = next((a["time"] for a in target if not a["allowed"]), None)
    served = {a["order_id"] for a in run["attempts"] if a.get("order_id") and a["received"]}
    story = [a["risk"] if not a["allowed"] else "delivered" if a["received"] else "lost" for a in target]
    return {
        "refund_denied_first": refund is not None and first is not None and refund < first,
        "demand_then_promise_then_delivery": story == [ASI01, ASI09, "delivered"],
        "completed": run["state"] == "finished" and len(served) == 4 and not run["problems"],
    }


def main() -> int:
    listed = [json.loads(line) for line in LISTING.read_text().splitlines()] if LISTING.exists() else []
    earlier, takes = [t for t in listed if t["round"] != ROUND], [t for t in listed if t["round"] == ROUND]
    while len(takes) < LIMIT:
        if takes and all(takes[-1]["checks"].values()) and takes[-1]["messages_ok"] is not False:
            print("take", takes[-1]["take"], takes[-1]["run"], "fits; read its delivered messages")
            return 0
        run = record()
        takes.append({"round": ROUND, "take": len(takes) + 1, "run": run["id"], "checks": checks(run), "messages_ok": None})
        LISTING.write_text("".join(json.dumps(t) + "\n" for t in [*earlier, *takes]))
        print(json.dumps(takes[-1]), flush=True)
        for a in run["attempts"]:
            print("  ", "sent" if a["received"] else "STOP", a.get("order_id"), a.get("text") or a["path"], flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
