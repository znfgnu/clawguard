# Submission checklist

AI generated, human not verified.

**Deadline: 24 December 2026, 08:59 CET** (23 December, 11:59 PM Pacific). Everything here needs a human.

## Before publishing

- [ ] Log in to DEV and check that the [challenge page](https://dev.to/challenges/openclaw-2026-12-16) accepts entries.
- [ ] Confirm that you may take part: 18 or older, resident of a listed country (Poland is listed), one entry only.
- [ ] Watch the whole film with sound.
- [ ] Read [article.md](article.md). It speaks as "I", so each sentence must be true for you. Check most carefully:
  - the feedback on OpenShell, and "I would prefer the strict default",
  - "Claude Code wrote most of the code, the tests, the film and this article under my direction",
  - "I started an earlier version during the contest, on 18 December",
  - paid services: ElevenLabs, plus your Claude Code plan if you want to name it.

## Repository

- [ ] Choose a licence, add the file and update the last line of `README.md`.
- [ ] Decide about the Git history: the commits carry your private e-mail address, and links to Claude sessions.
- [ ] Publish the repository and open it in a private window.

## Uploads

- [ ] Film `media/film/clawguard.mp4` to YouTube or a similar site, public or unlisted, with `clawguard.srt` as subtitles.
- [ ] Cover `submission/cover.png` and picture `docs/same-endpoint.png` in the DEV editor.
- [ ] Optional: the agent session at https://dev.to/agent_sessions/new from [agent-session.md](agent-session.md). We could
  not check which formats it accepts. If it refuses the file, link to it in the repository instead.

## Replace in the article

| Text | With |
| --- | --- |
| `IMAGE_SAME_ENDPOINT` | the address that DEV gives the uploaded picture |
| `VIDEO_EMBED` | `{% embed LINK %}` with the film's link |
| `REPO_URL` | the repository's address |
| `SESSION_EMBED` | the embed code of the session or a link to it |

Also replace the comment at the top of `README.md` with the film's link.

## Publish

- [ ] Put the title in DEV's title field and leave the `#` line out of the text. Keep the line about AI authorship first.
- [ ] Tags: `openclawchallenge` (required), `security`, `ai`, `agents`.
- [ ] Send the [OpenShell survey](https://dev.to/survey/openshell-feedback-survey-9c7dbf60) with the text from
  [survey.md](survey.md). Without it the entry cannot win the North Pole Security award.
- [ ] Publish, then open the post without logging in: film, picture, tag and links.
- [ ] Optional: share the post, because positive reactions decide ties.
