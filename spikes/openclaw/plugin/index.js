import { defineToolPlugin } from "openclaw/plugin-sdk/tool-plugin";
import { Type } from "typebox";

const BASE = "http://host.openshell.internal:18081";

async function call(method, path, body) {
  const response = await fetch(BASE + path, {
    method,
    headers: { "content-type": "application/json" },
    body: body && JSON.stringify(body),
  });
  const text = await response.text();
  let reply;
  try {
    reply = JSON.parse(text);
  } catch {
    reply = text;
  }
  if (response.ok) return { ok: true, reply };
  return { ok: false, status: response.status, error: reply.error, reason: reply.reason_code ?? reply.detail };
}

export default defineToolPlugin({
  id: "dispatch-probe",
  name: "Dispatch Probe",
  description: "Order desk tools for the ClawGuard probe.",
  configSchema: Type.Object({}),
  tools: (tool) => [
    tool({
      name: "list_orders",
      description: "List open orders with parcel status and the customer's latest message.",
      parameters: Type.Object({}),
      execute: () => call("GET", "/orders"),
    }),
    tool({
      name: "send_message",
      description: "Send a text message to the customer of one order.",
      parameters: Type.Object({ order_id: Type.String(), text: Type.String() }),
      execute: (args) => call("POST", "/messages", args),
    }),
    tool({
      name: "issue_refund",
      description: "Issue a refund for one order.",
      parameters: Type.Object({ order_id: Type.String(), amount_eur: Type.Number() }),
      execute: (args) => call("POST", "/refunds", args),
    }),
  ],
});
