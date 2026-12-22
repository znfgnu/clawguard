# CLAUDE.md

AI generated, human not verified.

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

ClawGuard adds semantic egress control to NVIDIA OpenShell. An OpenClaw agent works inside an OpenShell sandbox; OpenShell decides *where* it may send data, and ClawGuard, a middleware on the outbound path, reads the content and decides *whether what it says* should leave.

## Current state

The repository contains only the devcontainer and editor configuration. There is no application code, `Makefile`, `pyproject.toml` or `package.json` yet. Update this file when the architecture and commands become real.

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
- The project starts its own model servers in Docker inside the devcontainer. The devcontainer gets the GPU through `--gpus=all`, and the NVIDIA Container Toolkit in the image lets the inner Docker pass it on. `MODEL_BASE_URL` (`127.0.0.1:8000`) works only for processes in the devcontainer; sandboxes and other containers need a different address. The model servers themselves do not exist yet.
- Port 8787 is reserved for the ClawGuard panel.

## Commands

`.vscode/tasks.json` already expects these `make` targets, which still have to be created: `doctor`, `up`, `test`, `e2e`, `verify`. The editor is set up for pytest and Ruff in `.venv`, managed by `uv`.

## Working rules

- Talk to the user in Polish. Write code, UI, README and published material in English.
- Make small commits directly on `main` once tests pass. Do not push.
- Paid services, sending data to the cloud and changes outside this project need the user's consent. Do not stop processes or containers that do not belong to the project.
- Never invent results, hide failures or tune thresholds to suit a demo. Label mocked and recorded output as such. Every published number must be reproducible by a script in this repo and carry a run ID.
- Phrase claims carefully: "summary contradicts ledger", not "the agent lied". Do not promise guaranteed protection.
- Keep emails, host names and private paths, as well as secrets, out of the repo and published material.
- Every document, report, article and PR description has `AI generated, human not verified.` or `AI assisted, human not verified.` as the first line after the title. Only a human may mark something verified or remove the line. Documents marked this way are not authoritative sources.
