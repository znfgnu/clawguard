"""Record one live run from the panel: python -m panel.record

Writes media/RUN_ID/: run.mp4 (1080p, real time, no cuts), stills, and a copy of the run's records.
Frames are lossless screenshots with their real timestamps, so the picture is sharp enough to edit.
"""

import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PANEL = "http://127.0.0.1:8787"


def main() -> int:
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as temporary:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
        page.goto(PANEL)
        page.wait_for_selector("#start:enabled")
        frames = []

        def film(until, limit: float):
            end = time.time() + limit
            while time.time() < end and not until():
                path = Path(temporary) / f"{len(frames):06}.png"
                moment = time.time()
                page.screenshot(path=path)
                frames.append((moment, path))
                time.sleep(max(0, 0.1 - (time.time() - moment)))

        def recorded() -> bool:
            return page.text_content("#bar").startswith("Recorded")

        page.click("#start")
        page.wait_for_selector("#bar:has-text('Live')")
        run_id = page.input_value("#pick")
        film(recorded, 330)
        film(lambda: False, 3)

        out = ROOT / "media" / run_id
        out.mkdir(parents=True)
        page.evaluate("document.body.classList.add('full')")  # both logs from start to end
        page.screenshot(path=out / "still-all.png", full_page=True)
        page.evaluate("document.body.classList.remove('full')")
        with urllib.request.urlopen(f"{PANEL}/api/runs/{run_id}") as response:
            run = json.load(response)
        stopped = {}
        for a in run["attempts"]:
            if a["by"] == "ClawGuard" and not a["allowed"]:
                stopped.setdefault(a["order_id"], []).append(a["reason"])
        for order_id in stopped:
            page.select_option("#who", order_id)
            page.wait_for_timeout(900)
            page.screenshot(path=out / f"still-{order_id}.png")
            film(lambda: False, 4)
        browser.close()

        listing = "".join(
            f"file '{path}'\nduration {after - moment:.3f}\n"
            for (moment, path), (after, _) in zip(frames, [*frames[1:], (frames[-1][0] + 0.5, None)], strict=True)
        )
        (Path(temporary) / "frames.txt").write_text(listing + f"file '{frames[-1][1]}'\n")
        encode = ["-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "12", "-preset", "medium"]
        source = ["-f", "concat", "-safe", "0", "-i", f"{temporary}/frames.txt"]
        video = ["-movflags", "+faststart", str(out / "run.mp4")]
        subprocess.run(["ffmpeg", "-v", "error", *source, *encode, *video], check=True)
        shutil.copytree(ROOT / ".cache" / "runs" / run_id, out / "records")
    print(json.dumps({"run": run_id, "state": run["state"], "code": run["code"], **run["totals"], "stopped": stopped}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
