import api, { route, storage } from "@forge/api";
import Resolver from "@forge/resolver";

const resolver = new Resolver();

/**
 * Webtrigger: Receives QNX 8.0 safety regression telemetry from qnx-gate
 * and automatically creates a high-priority Jira Bug with microsecond trace context.
 */
export async function onQnxWebhook(req) {
  const payload = JSON.parse(req.body || "{}");
  const projectKey = process.env.JIRA_PROJECT_KEY || "QNX";

  const descriptionText = [
    `Safety-Critical Process: ${payload.metrics?.safety_proc || "safety_cluster"}`,
    `Measured Latency: ${payload.metrics?.max_latency_us} µs (Hard Deadline: ${payload.metrics?.deadline_us} µs)`,
    `Business Exposure: ${payload.risk || "High Safety Risk"}`,
    `Top Contender: ${payload.culprit?.name} (PID ${payload.culprit?.pid}, CPU ${payload.culprit?.cpu_pct}%, Priority ${payload.culprit?.priority})`,
  ].join("\n");

  const res = await api.asApp().requestJira(route`/rest/api/3/issue`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({
      fields: {
        project: { key: projectKey },
        summary: payload.summary || "[QNX-Gate] Real-Time Safety Regression Detected",
        issuetype: { name: "Bug" },
        description: {
          type: "doc",
          version: 1,
          content: [{ type: "paragraph", content: [{ type: "text", text: descriptionText }] }],
        },
      },
    }),
  });

  const created = await res.json();
  if (created.key) {
    await storage.set(`telemetry:${created.key}`, payload);
  }
  return { statusCode: 200, body: JSON.stringify({ issueKey: created.key || "CREATED" }) };
}

/**
 * Rovo Action & MCP Tool: Approves a sandbox-verified QNX scheduling policy from Jira/Rovo
 * and transitions/comments on the Jira issue.
 */
export async function approveQnxPolicy({ issueKey, proposalId }) {
  const qnxHostUrl = process.env.QNX_GATE_PUBLIC_URL;
  if (qnxHostUrl && proposalId) {
    await api.fetch(`${qnxHostUrl.replace(/\/$/, "")}/api/hitl/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ proposal_id: proposalId }),
    });
  }

  if (issueKey) {
    await api.asApp().requestJira(route`/rest/api/3/issue/${issueKey}/comment`, {
      method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify({
        body: {
          type: "doc",
          version: 1,
          content: [
            {
              type: "paragraph",
              content: [
                {
                  type: "text",
                  text: `✅ QNX-Gate Policy (${proposalId || "VERIFIED"}) approved via Rovo/Jira. Real-time safety deadline restored; OTA release unlocked.`,
                },
              ],
            },
          ],
        },
      }),
    });
  }
  return { approved: true, issueKey, proposalId };
}

resolver.define("getTelemetry", async ({ context }) => {
  const issueKey = context.extension.issue.key;
  return (await storage.get(`telemetry:${issueKey}`)) || null;
});

export const handler = resolver.getDefinitions();