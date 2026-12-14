# 🛡️ QNX-Gate: Real-Time Mixed-Criticality Safety Gatekeeper & AI Kernel Optimizer

[![License: MIT](https://shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platform: QNX SDP 8.0](https://shields.io/badge/Platform-QNX%20SDP%208.0-blue.svg)](https://qnx.com)
[![Target: QEMU x86_64 / aarch64](https://shields.io/badge/Target-QEMU%20x86_64%20%2F%20aarch64-green.svg)](https://qemu.org)

## ⚡ Judge Quick-Test Guide (30-Second Zero-Hassle Verification)

### For QNX Global Hackathon Judges (Works on Windows, macOS & Linux)
No target hardware or cloud API keys are required to test the full Detect → AI Evaluator-Optimizer → HITL Approval workflow:
* **Windows (1-Click):** Right-click `start-local.ps1` → **Run with PowerShell** (or run `.\start-local.ps1`).
* **macOS / Linux (1-Command):** Run `bash start-local.sh`.
* **What happens automatically:** Installs lightweight Python dependencies, runs the `pytest` verification suite, and opens `http://127.0.0.1:8000`. Click **Deploy Buggy OTA Update** (or select **Blind Stress Test (Randomized)** in the top menu) → **AI Tune & Verify** → **Approve QNX Policy & Unlock Release**.
* *(Optional Live QNX 8.0 QEMU Mode)*: Set `QNX_HOST=127.0.0.1` and `QNX_PORT=2222` to stream real `ClockCycles()` and `tracelogger` measurements from QNX SDP 8.0 QEMU (see [`codelab/TUTORIAL.md`](codelab/TUTORIAL.md)).

### For Codegeist 2026 Judges (Atlassian Forge + Rovo + MCP)
1. **Install in 2 Clicks:** Open our shared Atlassian Forge Installation Link *(listed on our Codegeist Devpost page)* and install **QNX-Gate** onto your test Jira Cloud site.
2. **Trigger a Live QNX Regression into Jira:** Send a sample regression payload to your Forge webtrigger URL (or set `JIRA_WEBHOOK_URL` in QNX-Gate and click **Deploy Buggy OTA Update**):
   ```bash
   curl -X POST "<YOUR_FORGE_WEBTRIGGER_URL>" -H "Content-Type: application/json" \
      -d '"'"'{"event":"QNX_SAFETY_REGRESSION","profile":"automotive","summary":"[QNX-Gate] Automotive SDV Deadline Missed: 23200us > 16000us","risk":"$650M Recall Exposure","metrics":{"safety_proc":"safety_cluster","deadline_us":16000,"max_latency_us":23200},"culprit":{"pid":204,"name":"driver_cam_ai","cpu_pct":95.4,"priority":24,"runmask":"0x01"}}'"'"'
   ```
3. **Verify in Jira & Rovo:** Open the newly created Jira Bug issue, view the **QNX-Gate Real-Time Telemetry** panel, and open **Rovo Chat** → select **QNX-Gate Safety Engineer** → ask *"Analyze the QNX deadline regression on this Jira ticket"* and *"Approve the QNX scheduling fix"*.

---

**QNX-Gate** is an automated pre-deployment safety gatekeeper and closed-loop AI performance optimizer for **QNX SDP 8.0**. It prevents costly over-the-air (OTA) software regressions—such as a new AI driver-monitoring workload starving a safety-critical instrument cluster—by measuring sub-microsecond kernel latency on QNX 8.0, diagnosing contention from native QNX kernel traces, verifying resource-isolation fixes in a QEMU sandbox, and gating production release on **Human-in-the-Loop (HITL)** engineer approval.

> **🎓 Hands-On Developer Codelab:** New to QNX 8.0 real-time profiling? Follow our step-by-step tutorial in [`codelab/TUTORIAL.md`](codelab/TUTORIAL.md) to build and profile your first QNX 8.0 real-time workload on QEMU from scratch.

---

## 🎯 The Problem & Business Impact

Modern Software-Defined Vehicles (SDVs), medical devices, and industrial robots consolidate mixed-criticality workloads onto a single System-on-Chip (SoC) running QNX 8.0. When an over-the-air update to a non-critical AI or telemetry service saturates shared CPU cores or memory bandwidth, high-priority safety loops can miss hard real-time deadlines—triggering multi-million-vehicle recalls ($500M–$1B+ industry exposure) or unplanned factory downtime ($22,000+/minute).

**QNX-Gate solves this in three automated stages:**
1. **Sub-Microsecond Detection (`qnx-target/`):** Uses native QNX `ClockCycles()`, `SYSPAGE_ENTRY(qtime)->cycles_per_sec`, and `tracelogger` / `traceprinter` to catch deadline misses down to the microsecond.
2. **Closed-Loop AI Resource Tuning (`host_dashboard/server/optimizer.py`):** Anonymizes process telemetry so the AI generalizes across blind industry profiles (**Automotive SDV**, **ICU Ventilator**, **Factory Robot E-Stop**, **Avionics**, **Smart Grid**), outputting strict schema-validated JSON policies (`new_priority`, `cpu_runmask`, `aps_budget_pct`)—never fragile raw C rewrites.
3. **Sandbox Verification + Human-in-the-Loop Gate:** Applies native QNX CPU affinity (`on -C`) and scheduling priority (`-p`) on QEMU, verifies latency drops back below the hard deadline, and requires human sign-off before unlocking the release gate.

---


## ⚙️ Environment Configuration (.env.example)

Copy .env.example to .env if you want to connect live QNX 8.0 QEMU, Google Gemini (model set by GEMINI_MODEL, default gemini-3.5-flash-lite), or Atlassian Forge (all optional; defaults to zero-hardware deterministic twin mode):

```dotenv
DEMO_MODE=1
QNX_HOST=127.0.0.1
QNX_PORT=2222
QNX_USER=root
GEMINI_API_KEY=your_gemini_api_key_here
JIRA_WEBHOOK_URL=https://atlassian-dev.net...
```

---

## 🏗️ Repository Architecture

```text
qnx-gate/
├── LICENSE                             # MIT Open-Source License
├── README.md                           # Architecture, QNX 8.0 build & run guide
├── codelab/
│   └── TUTORIAL.md                     # Step-by-step beginner Codelab for QNX 8.0 + QEMU
├── qnx-target/                         # Native C programs compiled with QNX SDP 8.0 (qcc)
│   ├── Makefile                        # Cross-compiles for x86_64 or aarch64le QEMU
│   ├── safety_cluster.c                # Hard real-time loop using <sys/neutrino.h> & ClockCycles()
│   ├── chaos_workload.c                # Multi-mode contention: cpu_burn / mem_stream / micro_burst
│   └── trace_collector.sh              # Runs tracelogger + traceprinter & collects pidin metrics
├── host_dashboard/                     # Windows / Host Control Plane & Web UI
│   ├── server/
│   │   ├── app.py                      # FastAPI control plane & HITL release state machine
│   │   ├── optimizer.py                # Kernel trace analyzer & guardrailed AI JSON tuner
│   │   ├── qnx_bridge.py               # OpenSSH/SCP bridge to live QNX 8.0 QEMU target
│   │   ├── forge_bridge.py             # Optional Atlassian Jira/Rovo webhook integration
│   │   └── audit_store.py              # SQLite audit trace persistence (Layer 13)
│   └── client/
│       └── index.html                  # Real-time microsecond telemetry & HITL dashboard
├── qnx-gate-forge/                     # Optional Atlassian Forge + Rovo Agent + MCP integration
├── qnx-skill/                          # Agent skill playbook + continual learning (lessons_learned.json)
│   ├── SKILL.md
│   └── lessons_learned.json
└── tests/                              # Red-Green TDD unit, API, and Playwright E2E test suites
```

---

## ⚡ Quickstart (Windows PowerShell)

### 1. Run the Host Dashboard & Automated Test Suite (Zero Hardware Required)
```powershell
git clone https://github.com/parth33320/qnx.git
cd qnx

pip install fastapi uvicorn httpx pytest playwright
python -m playwright install chromium

# Run full unit, integration, and Playwright E2E test suite
$env:PYTHONPATH = "."
$env:DEMO_MODE = "1"
pytest -v

# Start the QNX-Gate Control Plane at http://127.0.0.1:8000
python -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Compile & Deploy to a Live QNX SDP 8.0 QEMU Target
1. Install **QNX SDP 8.0** and the **QNX SDP 8.0 Quick Start Target Image for QEMU** via QNX Software Center ([QNX Everywhere](https://qnx.com)).
2. Boot your QNX 8.0 QEMU VM with host port `2222` forwarded to guest port `22`.
3. Cross-compile the native QNX C binaries and deploy them to QEMU:

```powershell
# Load QNX SDP 8.0 compiler environment
& "$env:USERPROFILE\qnx800\qnxsdp-env.bat"

# Build safety_cluster and chaos_workload with qcc
cd qnx-target
make
cd ..

# Connect host dashboard to live QNX 8.0 QEMU target
$env:DEMO_MODE = "0"
$env:QNX_HOST = "127.0.0.1"
$env:QNX_PORT = "2222"
$env:QNX_USER = "root"

python -c "from host_dashboard.server.qnx_bridge import deploy_qnx_artifacts; print('Deployed:', deploy_qnx_artifacts())"
python -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000
```

---

## 🖥️ Run with Real QNX on Windows (One Command)

`start-local.ps1` does everything: it finds or boots the QNX 8.0 QEMU VM, boots a second **sandbox** VM for testing fixes, copies the QNX programs over, runs the tests and opens the dashboard.

```powershell
powershell -ExecutionPolicy Bypass -File .\start-local.ps1            # live QNX (prod VM on 2222 + sandbox VM on 2223)
powershell -ExecutionPolicy Bypass -File .\start-local.ps1 -SkipTests # same, but faster
powershell -ExecutionPolicy Bypass -File .\start-local.ps1 -Demo      # no QNX needed (digital twin)
```

Options: `-QnxImage <ifs.bin>`, `-DiskImage <disk.vmdk>` (default: `%USERPROFILE%\qnx-vm\output\`), `-NoSandbox` (one VM only).

**What is real in live mode**

| Dashboard number | Live QNX source |
|---|---|
| Reaction Latency, Deadline Misses | `safety_cluster` on Core 0 (30 real wake-ups) |
| Timing Wobble | slowest wake-up − fastest wake-up |
| Process CPU / Prio / Mask | `pidin times`, `pidin`, `pidin rmasks` for `chaos_workload` |
| AI fix check | the fix runs on the sandbox VM (port 2223) before you approve |
| Approve | the same fix runs on the main VM (port 2222) |
| CPU budget (APS-style) | QNX 8.0 has no APS, so the fix enforces the budget with sporadic scheduling: `on -C 1 -p 10s:5:4:20:5` (priority 10 for 5 ms of every 20 ms, then priority 5). `pidin` shows the priority as `10s` |
| CPU reserve, Prio Inversions | not measured on live QNX: shown as "—" |

To see on QNX itself exactly what the dashboard got, open an SSH window and run
`while :; do clear; cat /tmp/latest_probe.txt; sleep 1; done` (each dashboard check saves its result there).
Running `/tmp/trace_collector.sh` by hand starts a separate test, so its numbers differ slightly.

Only the **Automotive** scenario runs on real QNX. The other industries and the Blind Stress Test are marked *demo mode only*.

**Gotchas on Windows**

- Windows OpenSSH needs `-c aes128-ctr -m hmac-sha2-256` to talk to QNX (otherwise: `Corrupted MAC`). The start script adds these flags.
- Windows refuses an SSH key that other users can read (`Bad permissions`). Fix: `icacls $HOME\.ssh\qnx_vm_ed25519 /inheritance:r /grant:r "$($env:USERNAME):F"`
- QEMU runs without hardware acceleration, so times jump around a bit (a few ms) when the PC is busy.
- Keys go in `.env` (never committed): `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-3.5-flash-lite`), `JIRA_WEBHOOK_URL` (from `forge webtrigger create` on your own Forge install). Without them the app uses the offline playbook and skips Jira.

## 🧪 Multi-Industry Blind Test Modes

QNX-Gate strips application-specific names before AI analysis so the same trace-optimization engine works across blind safety-critical profiles:

| Profile | Safety-Critical Loop | Contender Workload | Hard Deadline | Workload Mode |
| :--- | :--- | :--- | :--- | :--- |
| **Automotive SDV** | `safety_cluster` (ADAS / Cluster Alert) | `driver_cam_ai` (OTA Vision Update) | `16,000 µs` (16 ms) | `cpu_burn` |
| **Medical Device** | `vent_pressure_ctl` (ICU Ventilator) | `ehr_telemetry_sync` (Hospital Upload) | `5,000 µs` (5 ms) | `mem_stream` |
| **Industrial Robotics** | `joint_estop_guard` (Robot Collision Stop) | `vision_defect_net` (Part Inspection) | `2,000 µs` (2 ms) | `micro_burst` |
| **Aerospace** | `fly_by_wire_loop` (Flight Control) | `cabin_satcom_sync` (Satcom) | `4,000 µs` (4 ms) | `micro_burst` |
| **Energy** | `grid_fault_trip` (Substation Breaker) | `scada_analytics_ml` (ML Analytics) | `3,000 µs` (3 ms) | `micro_burst` |

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.


