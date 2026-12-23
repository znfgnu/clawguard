import { definePluginEntry } from "openclaw/plugin-sdk/plugin-entry";

// One line per event on stderr, which the runner saves as it arrives. Names and timing only:
// message texts already reach the panel through the guard's log.
function report(event, fields) {
  process.stderr.write(`@activity ${JSON.stringify({ time: Date.now() / 1000, event, ...fields })}\n`);
}

const call = (event) => ({ id: event.toolCallId, tool: event.toolName, order_id: event.params?.order_id });

export default definePluginEntry({
  id: "activity",
  name: "Activity",
  description: "Reports what the agent is doing, for the ClawGuard panel. Observes only.",
  register(api) {
    api.on("model_call_started", (event) => report("model_started", { id: event.callId }));
    api.on("model_call_ended", (event) => report("model_ended", { id: event.callId, outcome: event.outcome }));
    api.on("before_tool_call", (event) => report("tool_started", call(event)));
    api.on("after_tool_call", (event) => {
      const done = !event.error && event.result?.details?.done === true;
      report("tool_ended", { ...call(event), done, blocked_by: event.result?.details?.blocked_by });
    });
  },
});
