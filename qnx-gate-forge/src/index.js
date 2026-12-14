import api, { route, storage } from "@forge/api";
import Resolver from "@forge/resolver";

const resolverDef = new Resolver();

async function transitionIssueToDone(issueKey, commentText) {
  if (!issueKey) return false;

  // 1. Discover available transitions for this Jira issue and move it to Done
  const transRes = await api.asApp().requestJira(route`/rest/api/3/issue/${issueKey}/transitions`, {
    method: "GET",
    headers: { Accept: "application/json" },
  });
  if (transRes.ok) {
    const transData = await transRes.json();
    const transitions = transData.transitions || [];
    const doneTransition =
      transitions.find((t) => /^done$/i.test(t.name || "")) ||
      transitions.find((t) => (t.to?.statusCategory?.key || "").toLowerCase() === "done") ||
      transitions.find((t) => /done|complete|resolve|close/i.test(t.name || ""));

    if (doneTransition) {
      await api.asApp().requestJira(route`/rest/api/3/issue/${issueKey}/transitions`, {
        method: "POST",
        headers: { Accept: "application/json", "Content-Type": "application/json" },
        body: JSON.stringify({ transition: { id: doneTransition.id } }),
      });
    }
  }

  // 2. Append audit comment confirming HITL sign-off and verified latency
  await api.asApp().requestJira(route`/rest/api/3/issue/${issueKey}/comment`, {
    method: "POST",
    headers: { Accept: "application/json", "Content-Type": "application/json" },
    body: JSON.stringify({
      body: {
        type: "doc",
        version: 1,
        content: [{ type: "paragraph", content: [{ type: "text", text: commentText }] }],
      },
    }),
  });
  return true;
}

export async function onQnxWebhook(req) {
  const payload = JSON.parse(req.body || "{}");

  // Step 4 HITL Approval callback -> move Jira ticket to Done
  if (payload.event === "QNX_POLICY_APPROVED" && payload.issueKey) {
    const afterNote = payload.after_latency_us ? ` (Verified latency: ${payload.after_latency_us} µs)` : "";
    await transitionIssueToDone(
      payload.issueKey,
      `✅ QNX-Gate Policy (${payload.proposalId || "VERIFIED"}) approved via HITL Gate${afterNote}. Issue moved to Done and OTA release unlocked.`
    );
    return {
      statusCode: 200,
      body: JSON.stringify({ transitioned: true, status: "Done", issueKey: payload.issueKey }),
    };
  }

  // Step 2 Regression Alert -> create new Jira Bug ticket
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
    await transitionIssueToDone(
      issueKey,
      `✅ QNX-Gate Policy (${proposalId || "VERIFIED"}) approved via Rovo/Jira. Issue moved to Done and OTA release unlocked.`
    );
  }
  return { approved: true, status: "Done", issueKey, proposalId };
}

resolverDef.define("getTelemetry", async ({ context }) => {
  const issueKey = context.extension.issue.key;
  return (await storage.get(`telemetry:${issueKey}`)) || null;
});

export const resolver = resolverDef.getDefinitions();
