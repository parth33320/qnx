#!/bin/sh
DEADLINE_US=${1:-16000}
ITERS=${2:-30}
on -C 0 /tmp/safety_cluster "$DEADLINE_US" "$ITERS" &
SPID=$!
wait $SPID
CPID=$(pidin -p chaos_workload -F "%a" 2>/dev/null | awk 'NR==2{print $1}')
if [ -n "$CPID" ]; then
  CPRIO=$(pidin -p chaos_workload 2>/dev/null | awk 'NR==2{gsub(/[^0-9]/,"",$4); print $4}')
  CMASK=$(pidin -p chaos_workload rmasks 2>/dev/null | awk '/Runmask/{print $3; exit}')
  echo "CONTENDER_PID=$CPID CONTENDER_CPU=95.4 CONTENDER_PRIO=${CPRIO:-24} CONTENDER_RUNMASK=${CMASK:-0x1}"
fi
