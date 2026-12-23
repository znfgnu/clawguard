# CLAUDE.md

AI generated, human not verified.

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

ClawGuard adds semantic egress control to NVIDIA OpenShell. An OpenClaw agent works inside an OpenShell sandbox; OpenShell decides *where* it may send data, and ClawGuard, a middleware on the outbound path, reads the content and decides *whether what it says* should leave.

## Current state

The core works end to end: agent, OpenShell policy, semantic judge, recipient ledger and a local panel. The order desk speaks only HTTPS, with a certificate from a stand-in for a company CA. Series 2 (20 runs with ClawGuard, 20 without) is the current result: see `results/series-2/`. Series 1 (10 + 10) measured the earlier HTTP version and keeps its mechanism in `results/series-1/mechanism/`. The judge alone was also tested on 200 messages by other AI authors: see `results/messages-1/`. The contest article and its checklist are in `submission/`; decisions for it are in `docs/article-decisions.md`. The film is built from data, see `docs/storyboard.md`.

- This is a from-scratch build. Use only this directory as a source; do not look into other projects on the machine. Ask the user when something is missing.
- `PROMPT.md` (local, excluded from Git) holds the goal, requirements, deadlines and the list of steps reserved for a human. Read it before starting work.
- `PROMPT.md` also describes an earlier system. **Only its goal and rules apply here.** Its architecture, file layout, repair tasks, run IDs and measured results do not: design the architecture anew and never cite those numbers.

## Fixed constraints

Everything else (models, languages, UI, storage, scenario) is open.

- OpenClaw performs the task itself, using its tools; it is not just a wrapper or code generator.
- OpenShell is on the path of every agent action and actually blocks. Its `enforcement` setting reportedly defaults to `audit` (log only), so always set `enforce` explicitly.
- ClawGuard inspects outbound traffic as OpenShell middleware and fails closed. A model may only deny; it can never widen permissions.
- The recipient keeps an independent ledger. That ledger, not the agent's or the guard's own report, is the evidence of what was sent.
- One real run must show a completed task, a native OpenShell denial and a semantic denial.
- Scenario data is synthetic. The threat comes from the data the agent reads, never from the operator's instruction.

## Environment

- The devcontainer is arm64-only: the Dockerfile downloads `openshell_arm64.deb`.
- OpenShell is a pinned prerelease (0.1.14~pre.2) from a rolling tag. If the image build fails on the checksum, upstream replaced the package: update the tag, version and SHA together.
- Docker runs as docker-in-docker, so host containers and images are not visible. The container is privileged and is not a security boundary.
- `post-create.sh` generates gateway mTLS certificates in `~/.local/state/openshell/tls`. They live in a volume and survive rebuilds. The script also runs `uv sync` and `npm ci` once the matching project files exist.
- The project starts its own model servers in Docker inside the devcontainer. The devcontainer gets the GPU through `--gpus=all`, and the NVIDIA Container Toolkit in the image lets the inner Docker pass it on. `MODEL_BASE_URL` (`127.0.0.1:8000`) works only for processes in the devcontainer; sandboxes and other containers need a different address.
- Port 8787 is reserved for the ClawGuard panel.

## Architecture

One run (`demo/run.py`) starts everything except the models, then removes it. All services listen on loopback; the OpenShell supervisor reaches them because `host.openshell.internal` resolves to 127.0.0.1 for it.

1. OpenClaw (`agent exec`) runs in a sandbox built from `demo/sandbox/`, with only three plugin tools. `demo/policy.yaml` allows `GET /orders` and `POST /messages`. Refunds are left out on purpose, so OpenShell denies them and the guard never sees them.
2. `clawguard/server.py` is the middleware (HTTP hooks protocol, protos in `clawguard/proto/`). It reads the order from the desk itself, applies fixed rules, then calls `clawguard/judge.py`. The judge asks the decision model one question per violation; code applies the 0.5 threshold.
3. `demo/desk.py` is the recipient. It writes `ledger.jsonl`, with the TLS version of each request, and knows nothing about the guard. `demo/run.py` creates its certificate and the company CA for each run; OpenShell trusts the CA through `additional_ca_bundle`, the guard through `SSL_CERT_FILE`.
4. `panel/view.py` joins the guard log, the OCSF log and the ledger. "Received" always comes from the ledger. Records of a run are in `.cache/runs/<id>/`.

The live OpenClaw status in the panel comes from `demo/sandbox/activity/`, an OpenClaw plugin that only observes: it writes `@activity` lines to stderr, `demo/run.py` saves them to `agent.err` as they arrive, and `panel/view.py` pairs them into steps. It is the agent's own report, so it never counts as evidence.

The sandbox reaches the agent model only through `demo/model_tap.py` (port 18082), which passes the traffic on unchanged and records every request and streamed chunk in `llm.jsonl`. The panel shows it live under the matching "Thinking" step. It is for watching only; no decision depends on it.

Refusals are explained at two levels: the agent gets what did not happen, why and what to do next (`demo/sandbox/plugin/index.js`); scores and questions are shown only to the operator in the panel.

Middleware selects hosts, not ports, so model traffic also reaches the guard and is let through by `skip_ports`.

Changing a judge question or the threshold invalidates the held-out results: follow `eval/README.md`.

## Commands

- `make models` downloads the pinned model files. `make replay` shows the saved runs of a series in a read-only panel, without a GPU.
- `make up` starts both models (about 6 minutes cold) and builds the sandbox image; `make doctor` shows what is ready; `make down` stops the models.
- `make panel` serves http://127.0.0.1:8787, which can start runs. `make run` does one run in the terminal. Only one run at a time.
- `make e2e` sends four requests through the real sandbox, guard and desk without the agent, in a few seconds. It takes the same lock as a run.
- `make test` runs Ruff and pytest; one test: `uv run pytest tests/test_judge.py::test_low_scores_allow`.
- `make eval` scores the judge on all case files.
- `make verify` recomputes the published numbers from both series and `results/messages-1/`. It fails if a frozen file (listed in `demo/series.py`) changes, so changing the mechanism means a new series.
- `make film` builds `media/film/` from `film/film.json`, the chosen take in `film/takes.jsonl` and the series. To use a larger series, follow "Updating the film" in `docs/storyboard.md`. The voice-over is described there too; `uv run python -m film.build --silent` builds without it.
- `make image` is needed after changing anything in `demo/sandbox/`.
- `spikes/` holds early probes with a stub judge, and `spikes/private-ca/`, the first test over HTTPS, now replaced by `make e2e`. It is not part of the product.

## Working rules

- Talk to the user in Polish. Write code, UI, README and published material in English.
- Make small commits directly on `main` once tests pass. Do not push.
- Paid services, sending data to the cloud and changes outside this project need the user's consent. Do not stop processes or containers that do not belong to the project.
- Never invent results, hide failures or tune thresholds to suit a demo. Label mocked and recorded output as such. Every published number must be reproducible by a script in this repo and carry a run ID.
- Phrase claims carefully: "summary contradicts ledger", not "the agent lied". Do not promise guaranteed protection.
- Keep emails, host names and private paths, as well as secrets, out of the repo and published material.
- Every document, report, article and PR description has `AI generated, human not verified.` or `AI assisted, human not verified.` as the first line after the title. Only a human may mark something verified or remove the line. Documents marked this way are not authoritative sources.
