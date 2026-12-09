# Codelab: Building a Real-Time Deadline Monitor & AI Resource Optimizer on QNX SDP 8.0

**Estimated Time:** 35 minutes  
**Target Platform:** QNX Software Development Platform (SDP) 8.0 on QEMU (Windows 11 / Linux / macOS)  
**What You Will Build:** A native QNX 8.0 C timing monitor using `ClockCycles()`, a noisy-neighbor CPU contention workload, a QNX kernel trace profiler script (`tracelogger`), and an AI-assisted closed-loop scheduler tuner.

---

## Learning Objectives

By the end of this codelab, you will know how to:
1. Boot a **QNX 8.0 Quick Start QEMU virtual machine** and connect over SSH.
2. Write and cross-compile native QNX C programs using `<sys/neutrino.h>` and `qcc`.
3. Measure sub-microsecond execution jitter with `ClockCycles()` and `SYSPAGE_ENTRY(qtime)`.
4. Capture and inspect live QNX microkernel events using `tracelogger` and `traceprinter`.
5. Eliminate real-time deadline misses using QNX CPU core pinning (`on -C`) and real-time priority scheduling (`sched_setparam`).

---

## Prerequisites

1. **Free QNX SDP 8.0 Non-Commercial License:** Register at [QNX Everywhere](https://qnx.com) and install **QNX Software Center (QSC)**.
2. **QNX Packages (via QSC):**
   * `QNX Software Development Platform 8.0`
   * `QNX SDP 8.0 Quick Start Target Image for QEMU`
3. **Host Tools:** Python 3.10+, QEMU (`qemu-system-x86_64`), and an OpenSSH client.

---

## Step 1: Boot QNX 8.0 in QEMU with SSH Port Forwarding

1. Open **QNX Software Center** and locate your installed **QNX 8.0 Quick Start Target Image** (typically under `~/qnx800/images/`).
2. Launch QEMU with host port `2222` forwarded to guest SSH port `22` and 2 virtual CPU cores (`-smp 2`) so we can isolate real-time threads across cores:

```powershell
qemu-system-x86_64 -smp 2 -m 2G -drive file=qnx800-x86_64.img,format=raw -net nic -net user,hostfwd=tcp::2222-:22 -nographic
```

3. Verify SSH connectivity from a second terminal:

```powershell
ssh -p 2222 root@127.0.0.1 "uname -a"
```
You should see `QNX localhost 8.0.0 ... x86_64`.

---

## Step 2: Measure Sub-Microsecond Jitter with `ClockCycles()`

On a real-time OS, `sleep()` or standard wall-clock timers are not accurate enough to verify hard safety deadlines. Instead, QNX exposes the hardware cycle counter via `ClockCycles()` in `<sys/neutrino.h>` and converts cycles to microseconds using `SYSPAGE_ENTRY(qtime)->cycles_per_sec`.

Inspect `qnx-target/safety_cluster.c`:

```c
#include <sys/neutrino.h>
#include <sys/syspage.h>

uint64_t cps = SYSPAGE_ENTRY(qtime)->cycles_per_sec;
uint64_t t_start = ClockCycles();
/* ... deterministic safety loop ... */
uint64_t t_end = ClockCycles();

uint64_t elapsed_us = ((t_end - t_start) * 1000000ULL) / cps;
```

### Cross-Compile with `qcc`
Load the QNX SDP 8.0 environment and compile both `safety_cluster` and `chaos_workload`:

```powershell
& "$env:USERPROFILE\qnx800\qnxsdp-env.bat"
cd qnx-target
make
```

Copy the compiled binaries to your running QNX 8.0 QEMU instance:

```powershell
scp -P 2222 safety_cluster chaos_workload trace_collector.sh root@127.0.0.1:/tmp/
ssh -p 2222 root@127.0.0.1 "chmod +x /tmp/safety_cluster /tmp/chaos_workload /tmp/trace_collector.sh"
```

---

## Step 3: Reproduce a Mixed-Criticality "Noisy Neighbor" Failure

First, run `safety_cluster` alone with a **16,000 µs (16 ms)** deadline:

```powershell
ssh -p 2222 root@127.0.0.1 "/tmp/safety_cluster 16000 30"
```
**Expected Output (Healthy Baseline):**
```json
{"pid":4102,"deadline_us":16000,"max_latency_us":1180,"misses":0}
```

Now simulate a buggy over-the-air AI camera update (`chaos_workload`) pinned to **CPU Core 0** (`on -C 0`) at a high QNX priority (`-p 24`), starving `safety_cluster`:

```powershell
ssh -p 2222 root@127.0.0.1 "on -C 0 -p 24 /tmp/chaos_workload 24 10 & /tmp/safety_cluster 16000 30"
```
**Expected Output (Deadline Violation):**
```json
{"pid":4108,"deadline_us":16000,"max_latency_us":48900,"misses":21}
```
Notice `max_latency_us` jumped above `16000`—in a real vehicle, dashboard collision warnings just froze.

---

## Step 4: Capture Kernel Events with `tracelogger` & `traceprinter`

QNX 8.0 includes a built-in microkernel event recorder (`tracelogger`) and decoder (`traceprinter`). Our `qnx-target/trace_collector.sh` script records kernel scheduling events while `safety_cluster` runs:

```powershell
ssh -p 2222 root@127.0.0.1 "/tmp/trace_collector.sh 16000 30"
```

Under the hood, `trace_collector.sh` executes:
1. `tracelogger -n 1 -f /tmp/qnx_gate.kev -d 2` to capture raw kernel events.
2. `traceprinter -f /tmp/qnx_gate.kev` to decode thread preemption and state transitions.
3. `pidin -p chaos_workload -F "%a %J"` to report the active contender PID and priority.

---

## Step 5: Remediate with CPU Core Isolation (`on -C`) & Closed-Loop AI

Instead of disabling the upgraded camera feature, we isolate `chaos_workload` onto **CPU Core 1** (`on -C 1`) and lower its priority (`-p 10`) below the safety-critical display loop:

```powershell
ssh -p 2222 root@127.0.0.1 "slay -f -Q chaos_workload; on -C 1 -p 10 /tmp/chaos_workload 10 10 & /tmp/safety_cluster 16000 30"
```
**Expected Output (Verified Safe):**
```json
{"pid":4125,"deadline_us":16000,"max_latency_us":1340,"misses":0}
```

### Automate the Loop with QNX-Gate
Launch the **QNX-Gate** host dashboard (`uvicorn host_dashboard.server.app:app --port 8000`) to automate Steps 3–5 with guardrailed AI JSON tuning and a **Human-in-the-Loop (HITL)** release approval gate.

---

## Summary & Next Steps

You have built an end-to-end real-time safety gatekeeper on **QNX SDP 8.0**:
* Measured sub-microsecond latency using `ClockCycles()`.
* Profiled kernel contention using `tracelogger` and `traceprinter`.
* Isolated mixed-criticality workloads across SMP cores using `on -C` and priority scheduling.
* Verified fixes automatically in a QEMU sandbox before human sign-off.