# Decisions for the article

AI assisted, human not verified.

Made by the project owner on 2026-12-23. The article is in `submission/article.md`.

- **Title:** Right Endpoint, Wrong Message: Stop the Scam, Not the Agent. It should say that the agent keeps working and
  corrects itself, not only that something was read or blocked.
- **Track:** A Clawmas Miracle, plus the North Pole Security award. The task is too simple for Workshop Wonders, and we
  did not measure productivity.
- **Voice:** first person, "I".
- **Agent session:** the run from the film, `20261223-060956`, without OpenClaw's system prompt.
- **HTTPS with a private CA:** first a separate probe, now part of the project. Series 2 and a new film replace the HTTP version;
  series 1 stays as history.
- **Commercial value:** stress that ClawGuard fits systems that a business already runs: internal HTTPS services with
  certificates from the company's own CA.
- **Local infrastructure:** stress that agent, models, guard and systems can all stay on the company's own machines.
- No market size, savings, compliance or "enterprise-ready" claims: we measured none of that.

1. **The film shows only ASI01, ASI02 and ASI09.** It does not list any other OWASP risk.
2. **The article and the README get a short "What's next" paragraph.** The same principle could extend to ASI06 Memory &
   Context Poisoning and ASI07 Insecure Inter-Agent Communication. It must say that we have not tested this.
3. **We never write that ClawGuard protects against the whole OWASP list.** We show three examples; the mapping is ours.

The names of ASI06 and ASI07 were compared with OWASP's own pages on 2026-12-23
([ASI06](https://genai.owasp.org/agentic-applications-2026/asi06-memory-context-poisoning/),
[ASI07](https://genai.owasp.org/agentic-applications-2026/asi07-insecure-inter-agent-communication/)).
