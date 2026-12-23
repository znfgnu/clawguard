"""The voice-over: python -m film.voice prints the text to record, one file per scene.

Save each recording as media/voice/<scene>.mp3 and then run python -m film.voice --accept, which checks that every
file splits into its lines and notes in film/voice.json what was recorded. The build refuses a recording whose text
has changed since, for example because a new series has other numbers.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = HERE.parent / "media" / "voice"
RECORDED = HERE / "voice.json"
BREAK = ' <break time="1.0s" /> '  # between two lines of a scene, so that they can be cut apart
ALOUD = {"4.99 euros": "four euros and ninety-nine cents"}  # written one way in the caption, read another way
RATE = 48000  # mono, 16 bit


def scripts(config: dict, data: dict) -> dict:
    return {scene: [line.format(**data) for line in lines] for scene, lines in config["scenes"].items()}


def split(path: Path, texts: list[str]) -> list[tuple[float, float]]:
    """Begin and end of every line: the longest silences are the breaks between lines.

    The service sometimes fills a break with a stray sound. That cannot be cut out cleanly, so it stops the build.
    """
    lines = len(texts)
    command = ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "silencedetect=n=-38dB:d=0.1", "-f", "null", "-"]
    log = subprocess.run(command, capture_output=True, text=True, check=True).stderr
    clock = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    length = int(clock[1]) * 3600 + int(clock[2]) * 60 + float(clock[3])
    begins = [float(t) for t in re.findall(r"silence_start: (-?[\d.]+)", log)]
    ends = [float(t) for t in re.findall(r"silence_end: ([\d.]+)", log)]
    silences = list(zip(begins, [*ends, length], strict=False))
    first = next((e for b, e in silences if b <= 0.05), 0.0)
    last = next((b for b, e in silences if e >= length - 0.05), length)
    inner = sorted(((b, e) for b, e in silences if b > 0.05 and e < length - 0.05), key=lambda s: s[0] - s[1])
    breaks, rest = sorted(inner[: lines - 1]), inner[lines - 1 :]
    if len(breaks) < lines - 1 or (breaks and rest and min(e - b for b, e in breaks) < 1.15 * (rest[0][1] - rest[0][0])):
        sys.exit(f"{path.name}: cannot tell its {lines} lines apart, record it again")
    edges = [first, *(t for pause in breaks for t in pause), last]
    parts = [(max(0, edges[i] - 0.04), min(length, edges[i + 1] + 0.12)) for i in range(0, len(edges), 2)]
    for (begin, end), text in zip(parts, texts, strict=True):
        if not 8 < len(text) / (end - begin) < 24:  # characters per second; outside this a cut is in the wrong place
            sys.exit(f"{path.name}: {end - begin:.1f} s cannot be the line: {text}, record it again")
    return parts


def cut(path: Path, begin: float, end: float) -> bytes:
    """One line as raw sound, with short fades so that the cuts do not click."""
    fades = f"afade=t=in:d=0.02,afade=t=out:st={end - begin - 0.06:.3f}:d=0.06"
    command = ["ffmpeg", "-v", "error", "-ss", f"{begin:.3f}", "-t", f"{end - begin:.3f}", "-i", str(path), "-af", fades]
    return subprocess.run([*command, "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-"], capture_output=True, check=True).stdout


def load(config: dict, data: dict) -> dict:
    """The sound of every line, by scene and number."""
    wanted, recorded = scripts(config, data), json.loads(RECORDED.read_text())["lines"]
    changed = [scene for scene in wanted if wanted[scene] != recorded.get(scene)]
    if changed:
        sys.exit(f"record these scenes again: {', '.join(changed)} (see film/voice.py)")
    sounds = {}
    for scene, lines in wanted.items():
        path = FILES / f"{scene}.mp3"
        for n, (begin, end) in enumerate(split(path, lines)):
            sounds[scene, n] = cut(path, begin, end)
    return sounds


def main():
    from film.build import facts

    config = json.loads((HERE / "film.json").read_text())
    wanted = scripts(config, facts(config))
    if "--accept" not in sys.argv:
        for scene, lines in wanted.items():
            script = BREAK.join(lines)
            for written, spoken in ALOUD.items():
                script = script.replace(written, spoken)
            print(f"{scene}: {script}\n")
        return
    for scene, lines in wanted.items():
        for (begin, end), text in zip(split(FILES / f"{scene}.mp3", lines), lines, strict=True):
            print(f"{scene:9} {end - begin:5.1f} s  {len(text) / (end - begin):4.1f} characters/s  {text}")
    note = {**json.loads(RECORDED.read_text()), "lines": wanted}
    RECORDED.write_text(json.dumps(note, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
