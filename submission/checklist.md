# Submission checklist

AI generated, human not verified.

**Deadline: 24 December 2026, 08:59 CET** (23 December, 11:59 PM Pacific). By then the post must be published, not only saved
as a draft, and the OpenShell survey must be sent. Only the first entry counts.

## 1. Confirm (only you can)

- [ ] You are 18 or older and live in a listed country (Poland is listed).
- [ ] The project was started after 16 December, and you take part in no other entry.
- [ ] The entry does not break your employer's policies. The official rules exclude such entries.
- [x] The film was watched with sound and accepted.
- [ ] Read [article.md](article.md). It speaks as "I", so each sentence must be true for you. Check most carefully:
  - the feedback on OpenShell, and "I would prefer the strict default",
  - "Claude Code wrote most of the code, the tests, the film and this article under my direction",
  - "I started an earlier version during the contest, on 18 December",
  - paid services: ElevenLabs, plus your Claude Code plan if you want to name it.

## 2. Upload the film to YouTube

- [x] `media/film/clawguard.mp4`, visibility "Unlisted", embedding allowed. Start early, because HD takes time to process.
- [x] English subtitles from `media/film/clawguard.srt`, thumbnail from `media/film/thumbnail.png`.
- [x] Replace `VIDEO_EMBED` in the article with `{% embed LINK %}`, and the comment at the top of `README.md` with the link.

## 3. Upload the agent session to DEV

- [x] Open https://dev.to/agent_sessions/new, choose the tool "Pi" and upload [agent-session.jsonl](agent-session.jsonl).
- [x] Keep all 15 messages selected, save, then press "Make public".
- [x] Replace `SESSION_EMBED` in the article with `{% agent_session SLUG %}`. SLUG is the last part of the session's address.

If DEV refuses the file, link to `submission/agent-session.md` in the repository instead. The section is optional.

## 4. Prepare the draft on DEV

- [x] Cover: `submission/cover.png`.
- [x] Upload `docs/same-endpoint.png` in the editor and replace `IMAGE_SAME_ENDPOINT` in the article with its address.

## 5. Publish the repository

- [x] Licence: Apache 2.0.
- [x] Push `main` to https://github.com/znfgnu/clawguard, make it public and open it in a private window.

## 6. Send the survey and publish the post

- [x] Send the [OpenShell survey](https://dev.to/survey/openshell-feedback-survey-9c7dbf60) with the text from
  [survey.md](survey.md). Without it the entry cannot win the North Pole Security award.
- [x] Title in DEV's title field, without the `#` line in the text. The line about AI authorship was removed at publication; the post carries DEV's label "Fully Autonomous".
- [x] Tags: `openclawchallenge` (required), `security`, `ai`, `agents`.
- [x] Publish [the post](https://dev.to/znfgnu/right-endpoint-wrong-message-stop-the-scam-not-the-agent-32kp), then open it without logging in: film, session, picture, tag and links.
- [ ] Optional: share the post, because positive reactions decide ties.
