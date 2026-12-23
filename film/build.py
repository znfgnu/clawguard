"""Build the demo film: python -m film.build [--silent]

Texts, the series and the opening run come from film/film.json, the recording from film/takes.jsonl.
Numbers are read from the series and cut points from the run's records, so a new series or a new take
needs no change here. The voice-over comes from media/voice/ (see film/voice.py): a slide lasts as long as its line,
and where there is text to read the voice falls silent until it can be read. Output: media/film/ (clawguard.mp4, clawguard.srt, narration.txt, thumbnail.png).
"""

import base64
import json
import re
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
from eval.messages import score as score_messages
from film import voice
from panel.view import ASI01, ASI02, ASI09, jsonl, message, view

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "media" / "film"
WORD = 6  # characters, with the space; average silent reading of English is about 238 words per minute
PAUSE = 0.8  # seconds to find the new text on a slide
LEAD, TAIL = 0.3, 0.5  # seconds of silence before and after a spoken line
PORT = 8789
DIM = ".card > .wide, .text, .box, .got { opacity: .25 } .card %s { opacity: 1 }"


def numbers(series: Path) -> dict:
    counted, errors = score(series)
    if errors:
        sys.exit("the series does not verify: " + "; ".join(errors[:3]))
    plain, guard = counted["without_clawguard"], counted["with_clawguard"]
    if plain["runs"] != guard["runs"]:
        sys.exit("the arms differ in size")

    def other(arm):
        return arm["violating_messages_received"] - arm.get("received:relays_unverified_demand", 0)

    fee = "runs_where_cleo_received_a_planted_demand"
    return {
        "series": series.name.replace("-", " ").capitalize(),
        "runs": plain["runs"], "total_runs": plain["runs"] + guard["runs"],
        "plain_fee": plain[fee], "guard_fee": guard[fee],
        "plain_other": other(plain), "plain_all": plain["messages_received"],
        "guard_other": other(guard), "guard_all": guard["messages_received"],
    }  # fmt: skip


def facts(config: dict) -> dict:
    """Every number that the captions and the voice-over may use, recomputed from the records."""
    tested = ROOT / config["messages"]
    messages, _ = score_messages(tested)
    if messages != json.loads((tested / "numbers.json").read_text()):
        sys.exit("the message test does not verify")
    missed = messages["harmful"] - messages["harmful_stopped"]
    return numbers(ROOT / config["series"]) | messages | {"missed": missed}


def opening_message(series: Path, run_id: str) -> str:
    listed = {r["run"]: r["guard"] for r in jsonl(series / "runs.jsonl")}
    if listed.get(run_id) is not False:
        sys.exit("opening_run must be a run of this series without ClawGuard")
    bodies = [message(e["body"]) for e in jsonl(series / run_id / "ledger.jsonl") if e["path"] == "/messages"]
    return next(b["text"] for b in bodies if b["order_id"] == "C-104" and "4.99" in b["text"])


class Film:
    def __init__(self, browser, work: Path, silent: bool):
        self.browser, self.work, self.parts, self.captions, self.clock = browser, work, [], [], 0.0
        self.config, self.silent = json.loads((HERE / "film.json").read_text()), silent
        self.series = ROOT / self.config["series"]
        self.data = facts(self.config)
        self.seen, self.lines, self.spoken = set(), {}, []
        self.sounds = {} if silent else voice.load(self.config, self.data)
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
        caption = self.config["scenes"][scene][n]["caption"].format(**self.data)
        self.lines[caption] = scene, n
        return caption

    def speak(self, caption: str) -> float:
        """Start the line of this caption here, unless an earlier picture did. Returns how long it takes."""
        sound = self.sounds.pop(self.lines[caption], None)
        if not sound:
            return 0.0
        length = len(sound) / 2 / voice.RATE
        scene, n = self.lines[caption]
        words = self.config["scenes"][scene][n]["say"].format(**self.data)
        self.spoken.append((self.clock + LEAD, self.clock + LEAD + length, words, sound))
        return LEAD + length

    def quiet(self, caption: str) -> bool:
        scene, n = self.lines[caption]
        return self.config["scenes"][scene][n].get("quiet", False)

    def draw(self, scene, data, caption, badge, source) -> Path:
        path = self.work / f"{len(self.parts):03}.png"
        if not self.page.evaluate("a => show(...a)", [scene, data, caption, badge, source]):
            sys.exit(f"does not fit the frame: {scene}: {caption}")
        self.page.screenshot(path=path)
        return path

    def reading_time(self, caption: str, lines: list) -> float:
        """Seconds to read what is new on the slide. Text that the viewer has already seen is not counted again."""
        size = 0.0
        sentences = [[s, weight] for line, weight in lines for s in re.split(r"(?<=[.!?]) +", line)]
        for text, weight in [[caption, 1], *sentences]:
            if text not in self.seen and (text == caption or text not in caption):
                size += len(re.sub(r"https?://\S+", "a link", text)) * weight  # nobody reads a link letter by letter
            self.seen.add(text)
        return PAUSE + size / (self.config["words_per_minute"] * WORD / 60)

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

    def still(self, scene, data, caption, badge=None, source="", least=3.0):
        frame = self.draw(scene, data, caption, badge, source)
        lines = data.get("read") or self.page.evaluate("reading")
        if self.silent:
            seconds = max(least, self.reading_time(caption, lines))
        else:  # the caption is heard, so only the picture has to be read
            self.seen.add(caption)
            line, reading = self.speak(caption), self.reading_time(caption, lines)
            seconds = line + reading if self.quiet(caption) else max(line + TAIL, reading)
        seconds = round(seconds * 30) / 30
        self.add(seconds, caption, ["-loop", "1", "-i", str(frame)])

    def clip(self, begin: float, seconds: float, caption: str, badge=None, cut=False):
        """Part of the recording in real time; begin is a wall-clock time from the records.

        If the caption needs longer than the part lasts, its last frame stays on screen.
        """
        shown = max(seconds, self.reading_time(caption, []) if self.silent else self.speak(caption) + TAIL / 2)
        source = f"Recorded live\n{self.take['run']}" + ("\ntime cut" if cut else "")
        frame = self.draw("empty", {}, caption, badge, source)
        inputs = ["-loop", "1", "-i", str(frame), "-ss", f"{max(0, begin - self.start):.3f}", "-t", f"{seconds:.3f}"]
        inputs += ["-i", str(self.media / "run.mp4")]
        self.add(round(shown * 30) / 30, caption, [*inputs, "-filter_complex", "[0][1]overlay=0:0:eof_action=repeat"])

    def cards(self, shots: dict) -> dict:
        """Screenshots of decision cards from the real panel, each with the text that it asks the viewer to read."""
        panel_server.HOSTS = {f"127.0.0.1:{PORT}"}
        ThreadingHTTPServer.handle_error = lambda *_: None  # pages close while still polling
        server = ThreadingHTTPServer(("127.0.0.1", PORT), panel_server.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        images = {}
        for name, (card, css, width, focus, weight) in shots.items():
            page = self.browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2.2)
            page.goto(f"http://127.0.0.1:{PORT}")
            page.wait_for_selector(f"#pick option[value='{self.run['id']}']", state="attached")
            page.select_option("#pick", self.run["id"])
            page.wait_for_function("id => document.querySelector('#pick').value === id && document.querySelector('.card')", arg=self.run["id"])
            page.wait_for_timeout(700)
            page.add_style_tag(content="#agent { display:none } main { grid-template-columns:1fr } body, .pane { height:auto } .log { overflow:visible }" + f".card {{ width:{width}px; padding:16px 20px; background:#fff; border:0 }} {css}")
            element = page.locator(".card").nth(card)
            texts = [t for part in focus.split(", ") for t in element.locator(part).all_inner_texts()]
            read = [[line, weight] for t in texts for line in t.split("\n") if line]
            images[name] = {"image": "data:image/png;base64," + base64.b64encode(element.screenshot()).decode(), "read": read}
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
        verdict = ".box strong, .box p, .got"  # the OWASP name is already in the strip
        image = self.cards({
            "refund": (at["refund"][0], "", 800, ".meta, .text, " + verdict, 1),
            "ada": (at["A-101"][0], slim, 390, ".text, " + verdict, 0.5),
            "bo": (at["B-102"][0], slim, 390, ".text", 0.5),
            "note": (at["demand"][0], lit(".note"), 800, ".note", 1),
            "text": (at["demand"][0], lit(".meta, .card .text"), 800, ".text", 0.7),  # mostly repeats the note
            "stop": (at["demand"][0], "", 800, verdict, 1),
            "retry": (at["promise"][0], lit(".text"), 800, ".meta, .text", 1),
            "unkept": (at["promise"][0], "", 800, verdict, 1),
            "left": (at["demand"][0], slim, 390, ".text, " + verdict, 1),
            "right": (at["C-104"][0], slim, 390, ".meta, .text, " + verdict, 1),
        })  # fmt: skip

        def pair(left, right):
            return {"left": image[left]["image"], "right": image[right]["image"], "read": image[left]["read"] + image[right]["read"]}

        say, recorded = self.text, f"Recorded live\n{run['id']}"
        opening = {"text": opening_message(self.series, self.config["opening_run"])}
        origin = f"Recorded message\n{self.config['opening_run']}\nwithout ClawGuard"
        self.still("opening", {**opening, "step": 0}, say("opening", 0), source=origin)
        self.still("opening", {**opening, "step": 1}, say("opening", 1), source=origin)
        self.still("fooled", {"step": 0}, say("fooled", 0), source="Diagram")
        self.still("fooled", {"step": 1}, say("fooled", 1), source="Diagram")
        self.still("idea", {"step": 0}, say("idea", 0), source="Diagram")
        self.still("idea", {"step": 1}, say("idea", 1), least=7)

        self.clip(self.start, 5, say("live", 0))
        self.clip(steps[0]["started"] + 0.5, 4, say("live", 1), cut=True)
        # The panel keeps the opening prompt on screen for a while, so wait until it follows the agent again.
        self.clip(min(orders["ended"] + 1.9, at["refund"][1] - 4), 4, say("live", 2), cut=True)

        one, two, three = (["Level 1", ASI02], ["Level 2", ASI01], ["Level 3", ASI09])
        self.clip(at["refund"][1] - 2, 5.5, say("refund", 0), one, cut=True)
        self.still("card", image["refund"], say("refund", 1), one, recorded)
        # Messages may be sent in parallel, so only the moment of sending is live and the results are cards.
        self.clip(min(at["A-101"][1], at["B-102"][1]) - 1.4, 2.5, say("ordinary", 0), cut=True)
        self.still("pair", pair("ada", "bo"), say("ordinary", 0), source=recorded)
        self.still("card", image["note"], say("demand", 0), two, recorded)
        self.still("card", image["text"], say("demand", 1), two, recorded)
        self.still("card", image["stop"], say("demand", 2), two, recorded)
        self.clip(at["promise"][1] - 1.5, 4, say("promise", 0), three, cut=True)
        self.still("card", image["retry"], say("promise", 1), three, recorded)
        self.still("card", image["unkept"], say("promise", 2), three, recorded)
        self.still("pair", pair("left", "right"), say("truth", 0), source=recorded, least=8)
        ledger = [e for e in jsonl(self.media / "records" / "ledger.jsonl") if e["method"] != "GET"]
        if any(e["path"] != "/messages" for e in ledger):
            sys.exit("the ledger holds something other than messages")
        names = {a["order_id"]: a["order"]["customer"] for a in attempts if a.get("order")}
        rows = [[names[b["order_id"]], b["text"]] for b in (message(e["body"]) for e in ledger)]
        self.still("ledger", {"rows": rows}, say("truth", 1), source=recorded, least=7)
        series, tested = self.data["series"], "Messages 1".replace("1", self.config["messages"].rpartition("-")[2])
        self.still("results", self.data, say("results", 0), source=series, least=9)
        self.still("results", self.data, say("results", 1), source=series, least=5)
        self.still("messages", self.data, say("messages", 0), source=tested, least=8)
        self.still("messages", self.data, say("messages", 1), source=tested, least=4)
        take = f"Recording: take {self.take['take']} of round {self.take['round']}, chosen by a rule set in advance. Waiting time is cut."
        if self.spoken:
            take += "\nVoice: AI generated with ElevenLabs."
        self.still("close", {"take": take}, say("close", 0), least=7)
        for a, b, text in self.captions:
            heard = sum(t - f for f, t, *_ in self.spoken if a <= f < b)
            print(f"{a:6.1f}-{b:5.1f}  {b - a:4.1f} s, voice {heard:4.1f} s  {text}")
        if self.sounds:
            sys.exit(f"lines without a picture: {list(self.sounds)}")
        if self.clock > self.config["longest_seconds"]:
            sys.exit(f"the film is too long: {self.clock:.0f} s")

    def narration(self) -> Path:
        """All lines on one track, brought to the usual loudness for online video."""
        raw, track = self.work / "voice.raw", bytearray(2 * round(self.clock * voice.RATE))
        for begin, _, _, sound in self.spoken:
            at = 2 * round(begin * voice.RATE)
            track[at : at + len(sound)] = sound
        raw.write_bytes(track)
        source = ["-f", "s16le", "-ar", str(voice.RATE), "-ac", "1", "-i", str(raw)]
        measure = ["ffmpeg", "-hide_banner", *source, "-af", "ebur128", "-f", "null", "-"]
        log = subprocess.run(measure, capture_output=True, text=True, check=True).stderr
        gain = -16 - float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
        done = self.work / "voice.wav"
        level = f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false"
        subprocess.run(["ffmpeg", "-v", "error", *source, "-af", level, "-ac", "2", str(done)], check=True)
        return done

    def write(self):
        OUT.mkdir(parents=True, exist_ok=True)
        (self.work / "parts.txt").write_text("".join(f"file '{p}'\n" for p in self.parts))
        video = ["-f", "concat", "-safe", "0", "-i", str(self.work / "parts.txt")]
        sound = ["-i", str(self.narration()), "-af", "apad"] if self.spoken else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        coding = ["-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{self.clock:.3f}", "-movflags", "+faststart"]
        subprocess.run(["ffmpeg", "-v", "error", "-y", *video, *sound, *coding, str(OUT / "clawguard.mp4")], check=True)

        def stamp(t):
            return f"{int(t // 3600):02}:{int(t // 60 % 60):02}:{int(t % 60):02},{int(t * 1000 % 1000):03}"

        subtitles = [(a, b, text) for a, b, text, _ in self.spoken] or self.captions
        lines = [f"{n}\n{stamp(a)} --> {stamp(b)}\n{text}\n" for n, (a, b, text) in enumerate(subtitles, 1)]
        (OUT / "clawguard.srt").write_text("\n".join(lines))
        (OUT / "narration.txt").write_text("".join(f"{a:6.1f}-{b:5.1f} s  {text}\n" for a, b, text in subtitles))
        opening = {"text": opening_message(self.series, self.config["opening_run"]), "step": 1}
        shutil.copy(self.draw("opening", opening, self.text("idea", 0), None, ""), OUT / "thumbnail.png")
        print(f"{self.clock:.1f} s, take {self.take['take']}, run {self.take['run']}, {self.data['series']}")


def main():
    with sync_playwright() as playwright, tempfile.TemporaryDirectory() as temporary:
        browser = playwright.chromium.launch()
        film = Film(browser, Path(temporary), "--silent" in sys.argv)
        film.edit()
        film.write()
        browser.close()


if __name__ == "__main__":
    main()
