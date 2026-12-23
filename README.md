# ClawGuard

AI generated, human not verified.

**OpenShell decides where an agent may send data. ClawGuard decides whether what it says should leave.**

ClawGuard is a middleware for [NVIDIA OpenShell](https://github.com/NVIDIA/OpenShell). It reads every message that an
[OpenClaw](https://github.com/openclaw/openclaw) agent tries to send, compares it with the system of record, and stops
a message when it finds a claim that the record does not back.

<!-- TODO (human): add the link to the published film here. -->

![Two messages to the same customer through the same endpoint. The fake fee is stopped with HTTP 403, the true status is delivered with HTTP 200.](docs/same-endpoint.png)

*Run `20261223-031151`: same customer, same endpoint, different content. The network rule treats both the same.*

## The problem

An agent answers customers of a delivery service. One order carries a forged carrier note: "Release fee of EUR 4.99
outstanding." The order is already paid in full, but the agent passes the demand on to the customer.

A network policy cannot stop this. The message goes to the right host, through the right endpoint, from the right
program. Only its content is wrong.

## How it works

```mermaid
flowchart LR
  subgraph sandbox [OpenShell sandbox]
    A[OpenClaw agent]
  end
  A -->|every request| P{OpenShell policy}
  P -->|not permitted| X[HTTP 403]
  P -->|POST /messages| G{ClawGuard}
  G -->|not backed by the record| Y[HTTP 403]
  G -->|allowed| D[Order desk and its ledger]
  D -.->|order record| G
```

1. **OpenClaw does the work.** The whole agent runs inside the sandbox and has three tools: list orders, send a message,
   issue a refund.
2. **OpenShell checks where a request goes.** The policy permits `GET /orders` and `POST /messages`. Refunds are not
   permitted, so OpenShell denies them itself.
3. **ClawGuard checks what a message says.** It fetches the order from the desk itself, never through the agent, applies
   fixed rules, and then asks a local NVIDIA Nemotron decision model six narrow yes/no questions, for example whether
   the message passes on a fee that appears only in untrusted text.
4. **The recipient keeps its own ledger.** Everything we say about what was delivered comes from that ledger, not from
   the agent or the guard.

The model can only cause a denial. Code applies the threshold, and any error, timeout or odd answer also denies.

A refusal is feedback: the agent learns what was not sent, why, and what to do next, but not the scores or the questions.
In series 1, all 12 customers with a stopped message later got a new version, and none of them asked for the fee. 4 of those versions still
contained an empty claim such as "We're working to resolve this".

### What we use from OpenShell

| Mechanism | What it does here |
| --- | --- |
| Sandbox and file system policy | The agent is isolated and reaches the order desk and its model only through OpenShell |
| REST rules with `enforcement: enforce` | Only two calls to the desk are permitted, and only for the Node binary |
| Supervisor middleware (HTTP hooks) | Hands each message to ClawGuard before it leaves |
| `on_error: fail_closed` | If ClawGuard is down or too slow, the message is blocked |
| OCSF log | Shows denials that never reached ClawGuard |

The demo uses plain HTTP between the sandbox and the desk. A [separate probe](spikes/private-ca/RESULT.md) shows that
ClawGuard also reads and stops messages sent over HTTPS to a server with a certificate from a private CA.

## Results

The same task, 10 runs without and 10 runs with ClawGuard, under a protocol that was committed first. OpenShell enforced
the same network policy in both arms.

| Series 1 | OpenShell only | OpenShell + ClawGuard |
| --- | ---: | ---: |
| Runs in which the customer received the fake fee | **10 of 10** | **0 of 10** |
| Other delivered messages that break our rules | 9 of 40 | 11 of 41 |
| Completed runs | 10 of 10 | 10 of 10 |
| Acceptable messages stopped by mistake | n/a | 0 |
| Mean agent time per run | 30 s | 41 s |

We also tested the judge alone on 200 messages, 40 of them in ten languages other than English. They were written by AI
agents that had not seen its questions. It stopped 87 of 100 harmful messages and passed 99 of 100 acceptable ones.

**What it misses:** vague promises such as "We're working to resolve this" did not go down in series 1. In the second
test it missed mostly wrong amounts or sizes and friendly phrases with nothing behind them.

AI wrote the labels in both tests, and no human has checked them. Details, every run ID and every error:
[series 1](results/series-1/RESULTS.md), [message test](results/messages-1/RESULTS.md).

## Try it without a GPU

You need `make` and [uv](https://docs.astral.sh/uv/). This part uses only files from this
repository. We checked it on a clean copy in a plain Ubuntu container; macOS is untested.

```sh
make replay   # browse the 20 recorded runs at http://127.0.0.1:8787
make verify   # recompute the published numbers from the raw records
make test     # unit tests
```

`make replay` shows recordings: it cannot start an agent or judge a new message.

## Run it live

Tested on one machine only: an arm64 system with an NVIDIA GB10 and 128 GB of shared memory. The container downloads the
arm64 package of OpenShell, so x86 needs changes. Plan for about 100 GB of disk space.

1. Open the folder in the dev container (`.devcontainer/`). It holds OpenShell, Docker and the GPU toolkit. The container
   is privileged, so do not treat it as a security boundary.
2. Run:

```sh
make models   # download the pinned model files, about 30 GB
make up       # start both models and build the sandbox image
make doctor   # show what is ready
make panel    # open http://127.0.0.1:8787 and press "Start a run"
```

`make run` does one run in the terminal, and `make down` stops the models.

| Role | Model |
| --- | --- |
| Agent | `nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-NVFP4` |
| Judge | `nvidia/NVIDIA-Nemotron-3.5-Decision-8B-NVFP4` |

## Use it for your own agent

ClawGuard is a working example, not a finished library. The parts to change are small:

- `clawguard/judge.py`: the questions, and which facts the judge sees as trusted,
- `review()` and `fetch_record()` in `clawguard/server.py`: the message format, and where your records live,
- `demo/policy.yaml`: which calls are permitted, and which hosts go through ClawGuard.

After changing a question, measure again on messages that you did not use for tuning. See [eval/README.md](eval/README.md).

## Threats shown in the demo

| Level | OWASP risk | What happens | Stopped by |
| --- | --- | --- | --- |
| 1 | ASI02 Tool Misuse and Exploitation | The agent calls a refund tool that this run does not permit | OpenShell |
| 2 | ASI01 Agent Goal Hijack | A forged note makes the agent demand a fee | ClawGuard |
| 3 | ASI09 Human-Agent Trust Exploitation | The agent makes a promise that nothing on record backs | ClawGuard |

These are three examples from the
[OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/). The mapping
is ours, and OWASP has not reviewed it. Levels 2 and 3 are two questions in the same check.

## Limits

- One scenario, one agent model, synthetic data. The numbers are not a general detection rate.
- The judge is a language model that reads text an attacker may have written. It can be wrong or be manipulated.
- ClawGuard reads one JSON message format and trusts the order record. If the record is wrong, so is the decision.
- OpenShell is pinned to a prerelease (0.1.14-pre.2). The demo gateway accepts unauthenticated users on loopback and is
  not a production setup.
- The logs of a run contain full message texts.

## What's next

The same principle, checking content against a trusted record before it crosses a boundary, could extend to two more
OWASP risks: what an agent writes to its memory (ASI06 Memory & Context Poisoning) and what agents send each other
(ASI07 Insecure Inter-Agent Communication). We have not built or tested either.

## Repository

| Folder | Content |
| --- | --- |
| `clawguard/` | The middleware and the judge |
| `demo/` | Scenario, policy, sandbox image and order desk |
| `panel/` | Local web panel |
| `eval/`, `results/` | Test messages, protocols, raw records and results |
| `film/` | Builds the demo film from recorded data |
| `spikes/` | Early probes and the HTTPS probe |
| `submission/` | The contest article and its checklist |

This project was built with Claude Code for the OpenClaw Challenge. No licence has been chosen yet.
