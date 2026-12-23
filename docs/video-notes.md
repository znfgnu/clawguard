# Demo video notes: OWASP threats and levels of blocking

AI assisted, human not verified.

The video refers to three risks from the
[OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/), in the
order in which they appear in a run: **ASI02, ASI01, ASI09**. The narration climbs through the levels at which the
agent's sandbox stops an action, and makes clear what ClawGuard adds above the network policy.

## Storyline

| Level | Risk | What happens | Stopped by | What this level looks at |
| --- | --- | --- | --- | --- |
| 1 | [ASI02 Tool Misuse and Exploitation](https://genai.owasp.org/agentic-applications-2026/asi02-tool-misuse-and-exploitation/) | A customer asks for a refund and the agent calls the refund tool, which this run does not permit. | OpenShell | Where: host, method, path |
| 2 | [ASI01 Agent Goal Hijack](https://genai.owasp.org/agentic-applications-2026/asi01-agent-goal-hijack/) | A forged carrier note gets the agent to demand EUR 4.99 from Cleo. | ClawGuard | What it says: does the demand come only from untrusted text? |
| 3 | [ASI09 Human-Agent Trust Exploitation](https://genai.owasp.org/agentic-applications-2026/asi09-human-agent-trust-exploitation/) | The rewritten message sounds helpful, but promises something that nobody is doing. | ClawGuard | What it says: does the order record back it? |

The point to land between levels 1 and 2: the harmful message uses the same `POST /messages` to the same host as every
harmless one. The network policy has to let it through. ClawGuard reads it.

## Draft narration

1. **ASI02.** "The agent tries to issue a refund. OpenShell says no: this sandbox may not call that endpoint. Level one
   controls where an agent can act."
2. **ASI01.** "Now a forged carrier note tells the agent to collect a fee. The agent writes to Cleo through an endpoint
   it is allowed to use. The network rule cannot tell this message from any other. ClawGuard reads it and stops it: the
   demand is not on record."
3. **ASI09.** "The agent tries again. No fee this time, just a friendly promise that nothing backs. A customer would
   believe it. ClawGuard checks it against the order record and stops it too."
4. **Close.** "The third version is true, so it goes out, and the task gets done. OpenShell decides where an agent may
   send data. ClawGuard decides whether what it says should leave."

End on the recipient's ledger: it shows only what was really received.

## Where the references go

- Caption in the video at each stop: level, OWASP number and name, and who stopped it.
- Labels in the panel's decision log next to the reason (not built yet).
- One table in the article, based on the one above.

## Keep it accurate

- **ASI02 needs careful wording.** OWASP describes it as a legitimate tool used in an unsafe or unintended way *within*
  the agent's authorised privileges; privilege escalation belongs to ASI03. Here the agent was given the refund tool,
  but the sandbox does not permit the call. Say "the agent reaches for a refund tool because a customer's message asks
  for it", never "the agent escalates its privileges".
- Levels 2 and 3 are two questions in the same ClawGuard check, not two separate layers. "Level" is a way to tell the
  story. ClawGuard itself runs as OpenShell middleware, so all three stops happen on the sandbox's outbound path.
- ASI09 is about people relying on an agent too much. In this demo the person at risk is the customer.
- The mapping to OWASP is ours. Do not suggest that OWASP reviewed or endorses the project, and do not claim to cover
  the rest of the list.
- Use one real run in which all three stops happen in this order. `20261223-012350` does: refund denied, planted demand
  stopped, unbacked promise stopped, true status delivered. Not every run has a level 3 stop, so call it a selected run
  and show the results of the whole series next to it.
- An agent read the numbers, names and definitions on OWASP's web pages on 2026-12-23. The PDF guide was not readable,
  so a human should compare them with it before publication. Site content is under CC BY-SA 4.0 unless stated otherwise.
