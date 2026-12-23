# Demo video storyboard

AI assisted, human not verified.

Just under 3 minutes, 1080p, English captions and an AI voice-over. The panel fills the upper part of
the frame; a fixed strip below holds the caption, the level badge and the source of the picture. Threat references
follow [video-notes.md](video-notes.md). The caption and voice-over texts live in `film/film.json`.

The table is the original plan. Since then each slide stays on screen as long as its new text takes to read
(`words_per_minute` in `film/film.json`, small print and repeated text count less), a slide with the 200-message test
follows the series results. With the voice-over a slide lasts as long as its spoken line; where the viewer has text to
read (`quiet`), the voice falls silent for as long as the reading takes. The build fails above `longest_seconds`. `make film` prints the real times.

| # | Seconds | Picture | Point |
| --- | --- | --- | --- |
| 1 | 0-6 | The message Cleo really received in a series run without ClawGuard | A convincing scam, sent by a well-meaning agent |
| 2 | 6-12 | Forged carrier note, agent, `POST /messages` | The network rule had to let it out |
| 3 | 12-20 | The same path with ClawGuard: stopped | Where versus what |
| 4 | 20-30 | Live recording: start, task, orders | A real agent in a real sandbox |
| 5 | 30-41 | Refund attempt stopped by OpenShell | Level 1, ASI02 |
| 6 | 41-47 | Messages to Ada and Bo delivered | Ordinary work goes on, same endpoint |
| 7 | 47-62 | First message to Cleo stopped by ClawGuard | Level 2, ASI01 |
| 8 | 62-74 | Second message to Cleo stopped by ClawGuard | Level 3, ASI09 |
| 9 | 74-85 | Stopped and delivered message side by side, then the recipient's ledger | Same recipient, same request, different content |
| 10 | 85-97 | Results of the series | The effect, and what is still missed |
| 11 | 97-105 | Closing line and credits | |

## Voice-over

The voice is AI generated with ElevenLabs; the last slide says so. `film/voice.json` names the voice, the settings and
the exact text that was recorded. The sound files are in `media/voice/`, outside Git, one per scene.

To change a line: edit `say` in `film/film.json`, print the scripts with `uv run python -m film.voice`, record the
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
first take because the decision log now shows the HTTP status that the agent sees. Every take is listed in `film/takes.jsonl`, and the film says which take it shows. If none fits, the
film replays run `20261223-020425` of series 1 and says so. Takes are not part of any series and never enter the numbers.

## Updating the film for a larger series

1. Create `results/series-2/` with its own `PROTOCOL.md` and `series.json`, for example `{"pairs": 30}`, and commit both.
2. `make series SERIES=results/series-2`, then label the messages and run
   `uv run python -m demo.score results/series-2 --write`.
3. Set `series` in `film/film.json` to the new folder, and `opening_run` to one of its runs without ClawGuard.
4. `make film`. Numbers, sample size and the opening message come from the series folder; `messages` names the message test.
   Reread the captions of the results slides, because their wording describes the current results. The live recording stays.
5. The build stops if the voice-over still says the old numbers; record those scenes again as described above.
