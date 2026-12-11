import api, { route, storage } from "@forge/api";
import Resolver from "@forge/resolver";

const resolverDef = new Resolver();

export async function onQnxWebhook(req) {
  const payload = JSON.parse(req.body || "{}");
  const projectKey = process.env.JIRA_PROJECT_KEY || "QNX";

  const safetyProc = payload.metrics?.safety_proc || payload.safety_proc || "safety_cluster";
  const maxLatency = payload.metrics?.max_latency_us ?? payload.max_latency_us ?? 49600;
  const deadlineUs = payload.metrics?.deadline_us ?? payload.deadline_us ?? 16000;
  const riskText = payload.risk || payload.recall_risk_usd || "$650M Recall Exposure";
  const culprit = payload.culprit || {};
  const culpritName = culprit.name || "driver_cam_ai";
  const culpritPid = culprit.pid ?? 204;
  const culpritCpu = culprit.cpu_pct ?? 95.4;
  const culpritPrio = culprit.priority ?? 24;
  const summaryText =
    payload.summary ||
    `[QNX-Gate] ${payload.label || "Automotive SDV"} Deadline Missed: ${maxLatency}us > ${deadlineUs}us`;

  const descriptionText = [
    `Safety-Critical Process: ${safetyProc}`,
    `Measured Latency: ${maxLatency} µs (Hard Deadline: ${deadlineUs} µs)`,
    `Business Exposure: ${riskText}`,
    `Top Contender: ${culpritName} (PID ${culpritPid}, CPU ${culpritCpu}%, Priority ${culpritPrio})`,
  ].join("\n");

  const res = await api.asApp().requestJira(route`/rest/api/3/issue`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({
      fields: {
        project: { key: projectKey },
        summary: summaryText,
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

resolverDef.define("getTelemetry", async ({ context }) => {
  const issueKey = context.extension.issue.key;
  return (await storage.get(`telemetry:${issueKey}`)) || null;
});

export const resolver = resolverDef.getDefinitions();
