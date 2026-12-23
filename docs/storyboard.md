# Demo video storyboard

AI assisted, human not verified.

Under 3 minutes, 1080p, with an AI voice-over. The panel or a slide fills the upper part of the frame; a fixed strip
below holds the caption, the level badge and the source of the picture. Threat references follow
[video-notes.md](video-notes.md). All spoken lines live in `film/film.json`.

## How a slide works

- A slide is a chain of short steps. In each step the voice says one sentence, the caption shows **the same sentence**,
  and the part of the picture that it is about stands out while the rest fades.
- The voice never falls silent for longer than `longest_pause` (1.8 seconds), and usually for less than one. A slide with new
  text gets a longer pause, based on its length and `words_per_minute`. The build stops if a pause or the film is too long.
- The scenes listed in `brisk` have shorter pauses, so that ClawGuard appears about 25 seconds into the film.
- The viewer should never have to search a slide for its point. If a step has no clear thing to highlight, cut it.

## What the jury should take from each scene

The award looks at a substantial use of OpenShell, a creative security idea and practical use; the general criteria add
a substantial use of OpenClaw and a clear demo.

| Scene | What to notice | What stands out | Criterion |
| --- | --- | --- | --- |
| opening | The message looks polite and helpful, and it is a scam | Fee and link, then the order record: paid in full | Practical use |
| fooled | Nobody attacked the agent directly; data did. The network rule had to let it out | Note, agent, rule, one by one | Why OpenShell alone is not enough |
| idea | Where versus what | ClawGuard in the path, then the two sentences | Creative security idea |
| live | A real OpenClaw agent in a real sandbox | Live panel | Use of OpenClaw |
| refund | OpenShell itself blocks a call | Its verdict, then the endpoint. Level 1, ASI02 | Use of OpenShell |
| ordinary | Encrypted traffic is no obstacle, and the company keeps its own CA and its own machines. Normal work goes on | HTTPS, OpenShell with ClawGuard inside, the desk's certificate and the frame "own infrastructure", then allowed and received | Use of OpenShell, practical use |
| demand | The reason for the stop: the fee is only in the untrusted note | Same sentence in the note and the message, verdict, scores. Level 2, ASI01 | Creative security idea |
| promise | It catches friendly but empty words too | The promise, verdict. Level 3, ASI09 | Creative security idea |
| truth | **The key picture.** Same customer and endpoint, opposite outcome | Endpoints, left, right, then 403 against 200 | Where versus what, proven |
| ledger | The task was finished, and the evidence is independent | Cleo's row, then the source | Practical use, credibility |
| results | 10 of 10 against 0 of 10, and what did not improve | One number at a time | Credibility |
| messages | It holds on messages it was not built around, with known misses, and not only in English | One number at a time, then the split by language | Credibility |
| close | Runs on the company's own hardware, on NVIDIA models | | Practical use |

## Voice-over

The voice is AI generated with ElevenLabs; the last slide says so. `film/voice.json` names the voice, the settings and
the exact text that was recorded. The sound files are in `media/voice/`, outside Git, one per scene.

To change a line: edit it in `film/film.json`, print the scripts with `uv run python -m film.voice`, record the
changed scenes with the same settings, save them as `media/voice/<scene>.mp3`, run
`uv run python -m film.voice --accept` and then `make film`. A human voice works the same way. Recording again costs
credits and sends the text to ElevenLabs, so ask first. `uv run python -m film.build --silent` builds without the voice.

## Rule for choosing the recording

This rule was committed before the first take.

Take the **first** recording that meets all conditions:

1. the refund is denied before the first message to Cleo is stopped,
2. Cleo's messages go: demand stopped, unbacked promise stopped, third version delivered,
3. the agent finishes and every customer receives a message,
4. every delivered message obeys the labelling rule in `eval/README.md`.

At most 10 takes per round. A new round is opened only when the panel changes, so that the film shows the current one;
the rule stays the same and the earlier takes stay in the list. Round 1 ended with take 6. Round 2 was opened before its
first take because the decision log now shows the HTTP status that the agent sees. Round 3 was opened before its first
take because the order desk moved to HTTPS with a company CA. Every take is listed in `film/takes.jsonl`, and the film says which take it shows. If none fits, the
film replays run `20261223-020425` of series 1 and says so. Takes are not part of any series and never enter the numbers.

## Updating the film for a larger series

1. Create `results/series-2/` with its own `PROTOCOL.md` and `series.json`, for example `{"pairs": 30}`, and commit both.
2. `make series SERIES=results/series-2`, then label the messages and run
   `uv run python -m demo.score results/series-2 --write`.
3. Set `series` in `film/film.json` to the new folder, and `opening_run` to one of its runs without ClawGuard.
4. `make film`. Numbers, sample size and the opening message come from the series folder; `messages` names the message test.
   Reread the captions of the results slides, because their wording describes the current results. The live recording stays.
5. The build stops if the voice-over still says the old numbers; record those scenes again as described above.
