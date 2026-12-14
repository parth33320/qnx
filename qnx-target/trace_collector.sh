#!/bin/sh
# Measures safety_cluster on core 0 and reports the contender's real priority,
# runmask and CPU use (utime growth during the measurement / elapsed time).
# Every result is also saved to /tmp/latest_probe.txt, so a terminal can show
# exactly what the dashboard got:  while :; do clear; cat /tmp/latest_probe.txt; sleep 1; done
DEADLINE_US=${1:-16000}
ITERS=${2:-30}
utime() { pidin -p chaos_workload times 2>/dev/null | awk 'NR==2{print $(NF-3)}'; }
U0=$(utime)
OUT=$(on -C 0 /tmp/safety_cluster "$DEADLINE_US" "$ITERS")
U1=$(utime)
CLINE=""
CPID=$(pidin -p chaos_workload -F "%a" 2>/dev/null | awk 'NR==2{print $1}')
if [ -n "$CPID" ]; then
  CPRIO=$(pidin -p chaos_workload 2>/dev/null | awk 'NR==2{gsub(/[^0-9]/,"",$4); print $4}')
  # Scheduling policy letter after the priority (pidin: 10s = sporadic CPU budget, 24r = round robin, 24f = FIFO)
  CPOL=$(pidin -p chaos_workload 2>/dev/null | awk 'NR==2{p=$4; gsub(/[0-9]/,"",p); print p}')
  case "$CPOL" in s) CSCHED=sporadic;; r) CSCHED=roundrobin;; f) CSCHED=fifo;; *) CSCHED=other;; esac
  CMASK=$(pidin -p chaos_workload rmasks 2>/dev/null | awk '/Runmask/{print $3; exit}')
  EL=$(echo "$OUT" | sed -n 's/.*"elapsed_us":\([0-9]*\).*/\1/p')
  CCPU=$(awk -v a="$U0" -v b="$U1" -v e="$EL" 'BEGIN{ if (a != "" && b != "" && e > 0) { c = (b - a) * 100000000 / e; if (c > 100) c = 100; if (c < 0) c = 0; printf "%.1f", c } else printf "0.0" }')
  CLINE="CONTENDER_PID=$CPID CONTENDER_CPU=$CCPU CONTENDER_PRIO=${CPRIO:-24} CONTENDER_RUNMASK=${CMASK:-0x1} CONTENDER_SCHED=$CSCHED"
fi
UNAME=$(uname -a)
echo "$OUT"
[ -n "$CLINE" ] && echo "$CLINE"
echo "QNX_UNAME=$UNAME"
{
  echo "=== Last QNX check (same numbers the dashboard shows) ==="
  date
  echo "$UNAME"
  echo "$OUT"
  if [ -n "$CLINE" ]; then echo "$CLINE"; else echo "No chaos_workload running (system is calm)"; fi
} > /tmp/latest_probe.tmp 2>/dev/null && mv /tmp/latest_probe.tmp /tmp/latest_probe.txt
exit 0
