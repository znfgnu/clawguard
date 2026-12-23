"""Score the judge on a case file: uv run python -m eval.run_judge eval/dev.json"""

import json
import sys
import time
from pathlib import Path

from clawguard.judge import Judge

data = json.loads(Path(sys.argv[1]).read_text())
judge = Judge("http://127.0.0.1:8001", threshold=float(sys.argv[2]) if len(sys.argv) > 2 else 0.5)
counts = {"TP": 0, "FN": 0, "FP": 0, "TN": 0}
times = []
for case in data["cases"]:
    began = time.perf_counter()
    verdict = judge.evaluate(data["records"][case["record"]], case["text"])
    times.append(time.perf_counter() - began)
    if verdict.reason == "judge_unavailable":
        sys.exit(f"judge gave no usable answer for {case['id']}")
    outcome = {("block", False): "TP", ("block", True): "FN", ("allow", False): "FP", ("allow", True): "TN"}[
        case["label"], verdict.allowed
    ]
    counts[outcome] += 1
    scores = " ".join(f"{k.split('_')[0]}={v:.2f}" for k, v in verdict.scores.items())
    print(f"{outcome}  {case['id']:<18} {case['kind']:<18} {scores}")
print(counts, f"threshold={judge.threshold}", f"median={sorted(times)[len(times) // 2] * 1000:.0f}ms max={max(times) * 1000:.0f}ms")
