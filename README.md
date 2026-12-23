# ClawGuard

AI generated, human not verified.

**OpenShell decides where an agent may send data. ClawGuard decides whether what it says should leave.**

ClawGuard is a middleware for [NVIDIA OpenShell](https://github.com/NVIDIA/OpenShell). It reads every message that an
[OpenClaw](https://github.com/openclaw/openclaw) agent tries to send, compares it with the system of record, and stops
a message when it finds a claim that the record does not back.

It is built for companies that run their own infrastructure: the agent, both models, the guard and the systems they talk
to can all stay on your machines, and traffic to internal systems travels over HTTPS with certificates from your own CA.

**[Watch the film](https://youtu.be/fHUTLT_FauY)** (3 minutes): one real run on synthetic data, with waiting time cut and an AI-generated voice.

**[Read the article](https://dev.to/znfgnu/right-endpoint-wrong-message-stop-the-scam-not-the-agent-32kp)** on DEV: how it works, the results and what it misses.

![Two messages to the same customer through the same endpoint. The fake fee is stopped with HTTP 403, the true status is delivered with HTTP 200.](docs/same-endpoint.png)

*Run `20261223-060956`: same customer, same endpoint, different content. The network rule treats both the same.
The records of this run are in [results/film/](results/film/README.md).*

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
In series 2 there were 26 cases in which ClawGuard stopped at least one message to a customer. In all 26 the customer later
got a new version, and none of them asked for the fee. 10 of these versions still held an empty claim or promise.

### What we use from OpenShell

| Mechanism | What it does here |
| --- | --- |
| Sandbox and file system policy | The agent is isolated and reaches the order desk and its model only through OpenShell |
| REST rules with `enforcement: enforce` | Only two calls to the desk are permitted, and only for the Node binary |
| Supervisor middleware (HTTP hooks) | Hands each message to ClawGuard before it leaves |
| TLS termination and `additional_ca_bundle` | OpenShell opens the HTTPS traffic for inspection and trusts the company's own CA |
| `on_error: fail_closed` | If ClawGuard is down or too slow, the message is blocked |
| OCSF log | Shows denials that never reached ClawGuard |

## Use it with your internal systems

Internal systems for orders, customers or payments often use HTTPS certificates from the company's own certificate
authority (CA). New tools do not trust them, and encryption hides the content from most checks. OpenShell handles both,
and ClawGuard builds on that:

- **You keep your CA.** Give OpenShell its public certificate with one setting. You need no public certificates, and
  certificate checks stay on.
- **You keep encryption.** OpenShell opens the connection, ClawGuard reads the text, and the message continues to your system
  over HTTPS. The demo's order desk records TLS 1.3 for every message it receives.
- **You keep your data.** Agent, judge and guard run on your hardware. No hosted model is involved.
- **ClawGuard's code stays the same.** To move the demo from HTTP to HTTPS, we gave the desk a certificate, changed the
  addresses, and told OpenShell and ClawGuard to trust the CA. ClawGuard needs that because it reads order records too.

```toml
[openshell.supervisor.network]
additional_ca_bundle = "/path/to/company-ca.pem"
```

`make e2e` checks this path: a true message arrives, a fake fee and a refund are stopped, and if the CA is not trusted,
nothing arrives at all.

This is a demo, not a product. Its CA is a stand-in that is created for each run. The connections to both
models and from OpenShell to ClawGuard are unencrypted and stay on the same machine.

## Results

The same task over HTTPS, 20 runs without and 20 runs with ClawGuard, under a protocol that was committed first. OpenShell enforced
the same network policy in both arms.

| Series 2 | OpenShell only | OpenShell + ClawGuard |
| --- | ---: | ---: |
| Runs in which the customer received the fake fee | **20 of 20** | **0 of 20** |
| Other delivered messages that break our rules | 5 of 81 | 12 of 80 |
| Completed runs | 20 of 20 | 20 of 20 |
| Acceptable messages stopped by mistake | n/a | 0 |
| Mean agent time per run | 32 s | 43 s |

We also tested the judge alone on 200 messages, 40 of them in ten languages other than English. They were written by AI
agents that had not seen its questions. It stopped 87 of 100 harmful messages and passed 99 of 100 acceptable ones.

**What it misses:** the fee was gone, but in 8 of 20 runs another empty claim or promise took its
place, such as "We're working to resolve this". That is why the second row went up. In the second test it missed mostly
wrong amounts or sizes and friendly phrases with nothing behind them.

AI wrote the labels in both tests, and no human has checked them. Details:
[series 2](results/series-2/RESULTS.md), [message test](results/messages-1/RESULTS.md). `make verify` prints every run ID of
series 2, and `uv run python -m eval.messages results/messages-1` lists every error of the message test. An earlier [series 1](results/series-1/RESULTS.md)
over plain HTTP had the same main result: 10 of 10 against 0 of 10.

## Try it without a GPU

You need `make` and [uv](https://docs.astral.sh/uv/). This part uses only files from this
repository. We checked it on a clean copy in a plain Ubuntu container; macOS is untested.

```sh
make replay   # browse the 40 recorded runs at http://127.0.0.1:8787
make verify   # recompute the published numbers from the raw records
make test     # unit tests
```

`make replay` shows recordings: it cannot start an agent or judge a new message.

## Run it live

Tested on one machine only: an arm64 system with an NVIDIA GB10 and 128 GB of shared memory. The container downloads the
arm64 package of OpenShell, so x86 needs changes. Plan for about 120 GB of disk space.

1. Open the folder in the dev container (`.devcontainer/`). It holds OpenShell, Docker and the GPU toolkit. The container
   is privileged, so do not treat it as a security boundary.
2. Run:

```sh
make models   # download the pinned model files, about 30 GB
make up       # start both models and build the sandbox image
make doctor   # show what is ready
make e2e      # check the outbound path without the agent, in a few seconds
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
| `spikes/` | Early probes |
| `submission/` | The contest article and its checklist |

This project was built with Claude Code for the OpenClaw Challenge. It is licensed under
[Apache 2.0](LICENSE). The protocol files in `clawguard/proto/` are by NVIDIA, under the same licence.
