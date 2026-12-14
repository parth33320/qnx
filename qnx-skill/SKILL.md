---
name: qnx-realtime-tuner
description: Diagnoses QNX 8.0 mixed-criticality real-time deadline misses from kernel trace metrics and generates verified resource isolation policies.
---

# QNX 8.0 Real-Time Performance Tuning Skill

## Step 1: Read & Anonymize Telemetry
- Inspect `deadline_us`, `max_latency_us`, and contender metrics (`pid`, `cpu_pct`, `priority`, `runmask`).
- Ignore application names; reason strictly from microsecond latency and scheduling contention.

## Step 2: Apply QNX 8.0 Engineering Playbook Rules
1. **Priority Clamping:** Non-safety workloads (`driver_cam_ai`, `ehr_telemetry_sync`, `vision_defect_net`, `anon_proc_*`) MUST stay within priority `1..15` so they never preempt safety-critical threads (`priority 20+`).
2. **Core Isolation (`on -C` / `cpu_runmask`):** Whenever a contender exceeds `85%` CPU on Core 0 (`0x01`), pin it to secondary SMP Core 1 (`cpu_runmask: "0x02"`). Priority lowering alone is insufficient under heavy cache/bus saturation.
3. **No APS on QNX 8.0:** QNX OS 8.0 has no adaptive partitioning scheduler (no `aps` command). Fix only with core isolation (`on -C`) and priority (`-p`).

## Step 3: Output Strict JSON & Verify in Loop
- Return ONLY valid JSON matching `{"target_pid": int, "new_priority": int, "cpu_runmask": str, "diagnosis": str}`.
- Never approve a policy until the QNX 8.0 sandbox evaluator confirms `verified_latency_us < deadline_us`.