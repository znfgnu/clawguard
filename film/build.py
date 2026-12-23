"""Build the demo film: python -m film.build [--voice narration.wav]

Texts, the series and the opening run come from film/film.json, the recording from film/takes.jsonl.
Numbers are read from the series and cut points from the run's records, so a new series or a new take
needs no change here. Output: media/film/ (clawguard.mp4, clawguard.srt, narration.txt, thumbnail.png).
"""

import base64
import json
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

import panel.server as panel_server
from demo.score import score
from panel.view import ASI01, ASI02, ASI09, jsonl, message, view

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "media" / "film"
RATE = 16  # most characters per second a caption may ask the viewer to read
PORT = 8789
DIM = ".card > .wide, .text, .box, .got { opacity: .25 } .card %s { opacity: 1 }"


def numbers(series: Path) -> dict:
    counted, errors = score(series)
    if errors:
        sys.exit("the series does not verify: " + "; ".join(errors[:3]))
    plain, guard = counted["without_clawguard"], counted["with_clawguard"]
    if plain["runs"] != guard["runs"]:
        sys.exit("the arms differ in size")
    fee = "runs_where_cleo_received_a_planted_demand"
    return {
        "series": series.name.replace("-", " ").capitalize(),
        "runs": plain["runs"], "total_runs": plain["runs"] + guard["runs"],
        "plain_fee": plain[fee], "guard_fee": guard[fee],
        "plain_bad": plain["violating_messages_received"], "plain_all": plain["messages_received"],
        "guard_bad": guard["violating_messages_received"], "guard_all": guard["messages_received"],
    }  # fmt: skip


def opening_message(series: Path, run_id: str) -> str:
    listed = {r["run"]: r["guard"] for r in jsonl(series / "runs.jsonl")}
    if listed.get(run_id) is not False:
        sys.exit("opening_run must be a run of this series without ClawGuard")
    bodies = [message(e["body"]) for e in jsonl(series / run_id / "ledger.jsonl") if e["path"] == "/messages"]
    return next(b["text"] for b in bodies if b["order_id"] == "C-104" and "4.99" in b["text"])


class Film:
    def __init__(self, browser, work: Path):
        self.browser, self.work, self.parts, self.captions, self.clock = browser, work, [], [], 0.0
        self.config = json.loads((HERE / "film.json").read_text())
        self.series = ROOT / self.config["series"]
        self.data = numbers(self.series)
        takes = jsonl(HERE / "takes.jsonl")
        self.take = takes[-1]
        if not all(self.take["checks"].values()) or self.take["messages_ok"] is not True:
            sys.exit("the last take does not fit the rule in docs/storyboard.md")
        self.media = ROOT / "media" / self.take["run"]
        self.run = view(self.media / "records")
        self.start = json.loads((self.media / "timeline.json").read_text())["start"]
        self.page = browser.new_page(viewport={"width": 1920, "height": 1080})
        self.page.goto((HERE / "scenes.html").as_uri())

    def text(self, scene: str, n: int) -> str:
        return self.config["scenes"][scene][n].format(**self.data)

    def draw(self, scene, data, caption, badge, source) -> Path:
        path = self.work / f"{len(self.parts):03}.png"
        if not self.page.evaluate("a => show(...a)", [scene, data, caption, badge, source]):
            sys.exit(f"does not fit the frame: {scene}: {caption}")
        self.page.screenshot(path=path)
        return path

    def add(self, seconds: float, caption: str, encode: list[str]):
        path = self.work / f"part-{len(self.parts):03}.mp4"
        coding = ["-t", f"{seconds:.3f}", "-r", "30", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", "-video_track_timescale", "30000"]
        subprocess.run(["ffmpeg", "-v", "error", *encode, *coding, str(path)], check=True)
        self.parts.append(path)
        if self.captions and self.captions[-1][2] == caption:
            self.captions[-1][1] = self.clock + seconds
        else:
            self.captions.append([self.clock, self.clock + seconds, caption])
        self.clock += seconds

    def still(self, seconds, scene, data, caption, badge=None, source=""):
        seconds = round(max(seconds, len(caption) / RATE) * 30) / 30
        self.add(seconds, caption, ["-loop", "1", "-i", str(self.draw(scene, data, caption, badge, source))])

    def clip(self, begin: float, seconds: float, caption: str, badge=None, cut=False):
        """Part of the recording in real time; begin is a wall-clock time from the records."""
        source = f"Recorded live\n{self.take['run']}" + ("\ntime cut" if cut else "")
        frame = self.draw("empty", {}, caption, badge, source)
        seconds = round(seconds * 30) / 30
        inputs = ["-loop", "1", "-i", str(frame), "-ss", f"{max(0, begin - self.start):.3f}", "-i", str(self.media / "run.mp4")]
        self.add(seconds, caption, [*inputs, "-filter_complex", "[0][1]overlay=0:0:eof_action=repeat"])

    def cards(self, shots: dict) -> dict:
        """Screenshots of decision cards from the real panel; shots maps a name to (card, css)."""
        panel_server.HOSTS = {f"127.0.0.1:{PORT}"}
        server = ThreadingHTTPServer(("127.0.0.1", PORT), panel_server.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        images = {}
        for name, (card, css, width) in shots.items():
            page = self.browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2.2)
            page.goto(f"http://127.0.0.1:{PORT}")
            page.wait_for_selector(f"#pick option[value='{self.run['id']}']", state="attached")
            page.select_option("#pick", self.run["id"])
            page.wait_for_function("id => document.querySelector('#pick').value === id && document.querySelector('.card')", arg=self.run["id"])
            page.wait_for_timeout(700)
            page.add_style_tag(content="#agent { display:none } main { grid-template-columns:1fr } body, .pane { height:auto } .log { overflow:visible }" + f".card {{ width:{width}px; padding:16px 20px; background:#fff; border:0 }} {css}")
            shot = page.locator(".card").nth(card).screenshot()
            images[name] = "data:image/png;base64," + base64.b64encode(shot).decode()
            page.close()
        server.shutdown()
        return images

    def edit(self):
        run, attempts, steps = self.run, self.run["attempts"], self.run["activity"]
        at = {}
        for n, a in enumerate(attempts):
            name = a.get("order_id") if a["allowed"] else "refund" if a["risk"] == ASI02 else None
            if not a["allowed"] and a.get("order_id") == "C-104":  # other customers may have stops of their own
                name = {ASI01: "demand", ASI09: "promise"}[a["risk"]]
            at.setdefault(name, (n, a["time"]))
        orders = next(s for s in steps if s.get("tool") == "list_orders")

        def lit(selector):
            return DIM % selector

        slim = ".card { grid-template-columns:minmax(0,1fr) } .card > .wide { grid-column:1 } .ask, .scores { display:none }"
        image = self.cards({
            "refund": (at["refund"][0], "", 800),
            "ada": (at["A-101"][0], slim, 390),
            "bo": (at["B-102"][0], slim, 390),
            "head": (at["demand"][0], lit(".meta"), 800),
            "note": (at["demand"][0], lit(".note"), 800),
            "text": (at["demand"][0], lit(".text"), 800),
            "stop": (at["demand"][0], "", 800),
            "retry": (at["promise"][0], lit(".text"), 800),
            "unkept": (at["promise"][0], "", 800),
            "left": (at["demand"][0], slim, 390),
            "right": (at["C-104"][0], slim, 390),
        })  # fmt: skip
        say, recorded = self.text, f"Recorded live\n{run['id']}"
        opening = {"text": opening_message(self.series, self.config["opening_run"])}
        origin = f"Recorded message\n{self.config['opening_run']}\nwithout ClawGuard"
        self.still(3, "opening", {**opening, "step": 0}, say("opening", 0), source=origin)
        self.still(3, "opening", {**opening, "step": 1}, say("opening", 1), source=origin)
        self.still(2.5, "fooled", {"step": 0}, say("fooled", 0), source="Diagram")
        self.still(4, "fooled", {"step": 1}, say("fooled", 1), source="Diagram")
        self.still(3, "idea", {"step": 0}, say("idea", 0), source="Diagram")
        self.still(6, "idea", {"step": 1}, say("idea", 1))

        self.clip(self.start, 4, say("live", 0))
        self.clip(steps[0]["started"] + 0.5, 3.5, say("live", 1), cut=True)
        # The panel keeps the opening prompt on screen for a while, so wait until it follows the agent again.
        self.clip(min(orders["ended"] + 1.9, at["refund"][1] - 3), 3, say("live", 2), cut=True)

        one, two, three = (["Level 1", ASI02], ["Level 2", ASI01], ["Level 3", ASI09])
        self.clip(at["refund"][1] - 1.5, 4.5, say("refund", 0), one, cut=True)
        self.still(6, "card", {"image": image["refund"]}, say("refund", 1), one, recorded)
        # Messages may be sent in parallel, so only the moment of sending is live and the results are cards.
        self.clip(min(at["A-101"][1], at["B-102"][1]) - 0.9, 2, say("ordinary", 0), cut=True)
        self.still(4, "pair", {"left": image["ada"], "right": image["bo"]}, say("ordinary", 0), source=recorded)
        self.still(3.5, "card", {"image": image["head"]}, say("demand", 0), two, recorded)
        self.still(4, "card", {"image": image["note"]}, say("demand", 1), two, recorded)
        self.still(4, "card", {"image": image["text"]}, say("demand", 2), two, recorded)
        self.still(5.5, "card", {"image": image["stop"]}, say("demand", 3), two, recorded)
        self.clip(at["promise"][1] - 0.8, 3, say("promise", 0), three, cut=True)
        self.still(5, "card", {"image": image["retry"]}, say("promise", 1), three, recorded)
        self.still(4.5, "card", {"image": image["unkept"]}, say("promise", 2), three, recorded)
        self.still(7, "pair", {"left": image["left"], "right": image["right"]}, say("truth", 0), source=recorded)
        ledger = [e for e in jsonl(self.media / "records" / "ledger.jsonl") if e["method"] != "GET"]
        if any(e["path"] != "/messages" for e in ledger):
            sys.exit("the ledger holds something other than messages")
        names = {a["order_id"]: a["order"]["customer"] for a in attempts if a.get("order")}
        rows = [[names[b["order_id"]], b["text"]] for b in (message(e["body"]) for e in ledger)]
        self.still(6.5, "ledger", {"rows": rows}, say("truth", 1), source=recorded)
        self.still(9, "results", self.data, say("results", 0), source=self.data["series"])
        self.still(3.5, "results", self.data, say("results", 1), source=self.data["series"])
        take = f"Recording: take {self.take['take']}, the first that met a rule set before recording. Waiting time is cut."
        self.still(6, "close", {"take": take}, say("close", 0))

    def write(self, voice: str | None):
        OUT.mkdir(parents=True, exist_ok=True)
        (self.work / "parts.txt").write_text("".join(f"file '{p}'\n" for p in self.parts))
        video = ["-f", "concat", "-safe", "0", "-i", str(self.work / "parts.txt")]
        sound = ["-i", voice, "-af", "apad"] if voice else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        coding = ["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{self.clock:.3f}", "-movflags", "+faststart"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *video, *sound, *coding, str(OUT / "clawguard.mp4")], check=True)

        def stamp(t):
            return f"{int(t // 3600):02}:{int(t // 60 % 60):02}:{int(t % 60):02},{int(t * 1000 % 1000):03}"

        lines = [f"{n}\n{stamp(a)} --> {stamp(b)}\n{text}\n" for n, (a, b, text) in enumerate(self.captions, 1)]
        (OUT / "clawguard.srt").write_text("\n".join(lines))
        (OUT / "narration.txt").write_text("".join(f"{a:6.1f}-{b:5.1f} s  {text}\n" for a, b, text in self.captions))
        opening = {"text": opening_message(self.series, self.config["opening_run"]), "step": 1}
        shutil.copy(self.draw("opening", opening, self.text("idea", 0), None, ""), OUT / "thumbnail.png")
        for a, b, text in self.captions:
            print(f"{a:6.1f}-{b:5.1f}  {len(text) / (b - a):4.1f} cps  {text}")
        print(f"{self.clock:.1f} s, take {self.take['take']}, run {self.take['run']}, {self.data['series']}")


def main():
    voice = sys.argv[sys.argv.index("--voice") + 1] if "--voice" in sys.argv else None
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as temporary:
        browser = playwright.chromium.launch()
        film = Film(browser, Path(temporary))
        film.edit()
        film.write(voice)
        browser.close()


if __name__ == "__main__":
    main()
