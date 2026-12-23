# HTTPS with a private CA: result

AI generated, human not verified.

**Question:** can ClawGuard read and stop a message that leaves over HTTPS for a server whose certificate comes from a
company's own CA?

**Answer:** yes, in this probe. OpenShell opened the TLS connection inside the sandbox boundary, ClawGuard read the text,
and OpenShell connected to the server over TLS 1.3 after checking its certificate against the added CA.

| Case | HTTP | In the recipient's ledger | Guard |
| --- | --- | --- | --- |
| True message, CA added | 200 | yes, the exact text | read it, allowed |
| Fake fee, CA added | 403 | no | read it, denied: `relays_unverified_demand` |
| `POST /refunds`, CA added | 403 from the network policy | no | not asked |
| True message, CA **not** added | no reply | no | not asked; the server saw the TLS alert `UNKNOWN_CA` |

The setting is `additional_ca_bundle` under `[openshell.supervisor.network]`. Run on OpenShell 0.1.14-pre.2 on
2026-12-23. Raw output: [RESULT.json](RESULT.json). Repeat it with `uv run python spikes/private-ca/probe.py`.

**Since then** the project itself uses this setup: the order desk speaks only HTTPS, and `make e2e` repeats these four cases
with the sandbox and tools of the demo. This folder stays as the record of the first test.

## Limits (of this first test)

- The sender is `curl` in the sandbox, not the OpenClaw agent. The two messages are the ones that the agent wrote in run
  `20261223-031151`.
- Each case ran once in this form. Two earlier starts failed because of mistakes in the probe itself: it did not wait for
  the guard, and it left processes behind. In the second one the last case passed for the wrong reason, so the probe now
  requires the TLS alert.
- When this test ran, the demo, the film and series 1 used plain HTTP to the order desk. The connection from OpenShell to
  ClawGuard is unencrypted on loopback in both.
