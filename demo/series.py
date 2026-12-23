"""Run the frozen series: python -m demo.series results/series-1     See PROTOCOL.md there.

Arms alternate. Every started run is listed in runs.jsonl and none is repeated. If the script is
interrupted, starting it again continues with the next unused slot.
"""

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from demo.run import IMAGE, ROOT, RUNS

FROZEN = [
    "clawguard/judge.py", "clawguard/server.py", "demo/desk.py", "demo/gateway.toml.in", "demo/model_tap.py",
    "demo/orders.json", "demo/policy.yaml", "demo/run.py", "demo/sandbox/Dockerfile", "demo/sandbox/openclaw.json",
    "demo/sandbox/activity/index.js", "demo/sandbox/plugin/index.js", "infra/serve_agent.sh", "infra/serve_judge.sh",
]  # fmt: skip
KEEP = ["meta.json", "orders.json", "policy.yaml", "ledger.jsonl", "guard.jsonl", "ocsf.log", "agent.json", "agent.err"]


def pairs(out: Path) -> int:
    """Runs per arm. A new series sets it in series.json, for example {"pairs": 30}, and commits it first."""
    settings = out / "series.json"
    return json.loads(settings.read_text())["pairs"] if settings.exists() else 10


def output(*cmd: str) -> str:
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def frozen_state() -> dict:
    files = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in FROZEN}
    models = {n: output("docker", "inspect", "-f", "{{.Id}}", n) for n in ("clawguard-agent-model", "clawguard-judge-model")}
    return {"files": files, "image": output("docker", "image", "inspect", "-f", "{{.Id}}", IMAGE), "containers": models}


def main():
    out = Path(sys.argv[1]).resolve()
    listing, frozen = out / "runs.jsonl", out / "frozen.json"
    if output("git", "status", "--porcelain", "--", "clawguard", "demo", "infra", "eval", str(out / "PROTOCOL.md"), str(out / "series.json")):
        sys.exit("commit the mechanism and the protocol first")
    state = frozen_state()
    if not frozen.exists():
        frozen.write_text(json.dumps({"commit": output("git", "rev-parse", "HEAD"), **state}, indent=1) + "\n")
    slots = [json.loads(line) for line in listing.read_text().splitlines()] if listing.exists() else []
    for slot in range(len(slots), 2 * pairs(out)):
        saved = json.loads(frozen.read_text())
        if any(saved[key] != value for key, value in frozen_state().items()):
            sys.exit("the frozen mechanism has changed; the series stops here")
        guard, run_id = slot % 2 == 0, time.strftime("%Y%m%d-%H%M%S")
        command = [sys.executable, "-m", "demo.run", run_id, *([] if guard else ["--without-guard"])]
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        while not (RUNS / run_id).exists() and process.poll() is None:
            time.sleep(0.1)
        if not (RUNS / run_id).exists():
            sys.exit("the run could not start, is another one in progress? No slot was used.")
        with open(listing, "a") as file:  # listed before the outcome is known
            file.write(json.dumps({"slot": slot + 1, "run": run_id, "guard": guard}) + "\n")
        process.wait()
        (out / run_id).mkdir()
        for name in KEEP:
            if (RUNS / run_id / name).exists():
                shutil.copy(RUNS / run_id / name, out / run_id / name)
        print(slot + 1, run_id, "guard" if guard else "no guard", f"exit={process.returncode}", flush=True)


if __name__ == "__main__":
    main()
