"""Record one live run from the panel: python -m panel.record

Writes media/RUN_ID/: run.mp4 (1920x930, real time, no cuts), stills, a copy of the run's records and
timeline.json, which holds the wall-clock time of the first frame. An event at time T in the records is
therefore at T - start in the video. The height leaves room for a caption strip in a 1080p film.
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
SIZE = {"width": 1280, "height": 620}
RING = """button => {
  const b = button.getBoundingClientRect(), ring = document.createElement("div");
  ring.id = "ring";
  ring.style.cssText = `position:fixed;left:${b.left - 7}px;top:${b.top - 7}px;width:${b.width + 14}px;
    height:${b.height + 14}px;border:4px solid #e07b00;border-radius:14px;z-index:9;pointer-events:none`;
  document.body.append(ring);
}"""


def stills(browser, run_id: str, out: Path):
    """Each decision card on its own, sharp enough to fill the frame."""
    page = browser.new_page(viewport=SIZE, device_scale_factor=3)
    page.goto(PANEL)
    page.wait_for_selector(f"#pick option[value='{run_id}']", state="attached")
    page.select_option("#pick", run_id)
    page.wait_for_function("document.querySelector('#bar').textContent.startsWith('Recorded')")
    page.wait_for_timeout(800)
    page.evaluate("document.body.classList.add('full')")  # both logs from start to end
    page.screenshot(path=out / "still-all.png", full_page=True, scale="css")
    for n, card in enumerate(page.query_selector_all(".card")):
        card.screenshot(path=out / f"card-{n}.png")
    page.close()


def record() -> dict:
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as temporary:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport=SIZE, device_scale_factor=1.5)
        page.goto(PANEL)
        page.wait_for_selector("#start:enabled")
        page.wait_for_selector("#bar strong")
        frames = []

        def film(until, limit: float):
            end = time.time() + limit
            while time.time() < end and not until():
                path = Path(temporary) / f"{len(frames):06}.png"
                moment = time.time()
                page.screenshot(path=path)
                frames.append((moment, path))
                time.sleep(max(0, 0.1 - (time.time() - moment)))

        page.eval_on_selector("#start", RING)
        film(lambda: False, 1.2)
        page.click("#start")
        page.evaluate("document.querySelector('#ring').remove()")
        page.wait_for_selector("#bar:has-text('Live')")
        run_id = page.input_value("#pick")
        film(lambda: page.text_content("#bar").startswith("Recorded"), 330)
        film(lambda: False, 3)

        out = ROOT / "media" / run_id
        out.mkdir(parents=True)
        stills(browser, run_id, out)
        with urllib.request.urlopen(f"{PANEL}/api/runs/{run_id}") as response:
            run = json.load(response)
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
        (out / "timeline.json").write_text(json.dumps({"run": run_id, "start": frames[0][0], "end": frames[-1][0]}))
        shutil.copytree(ROOT / ".cache" / "runs" / run_id, out / "records")
    return run


if __name__ == "__main__":
    done = record()
    print(json.dumps({"run": done["id"], "state": done["state"], "code": done["code"], **done["totals"]}))
    sys.exit(0)
