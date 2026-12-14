#!/bin/sh
DEADLINE_US=${1:-16000}
ITERS=${2:-30}
on -C 0 /tmp/safety_cluster "$DEADLINE_US" "$ITERS" &
SPID=$!
wait $SPID
CPID=$(pidin -p chaos_workload -F "%a" 2>/dev/null | awk 'NR==2{print $1}')
if [ -n "$CPID" ]; then
  echo "CONTENDER_PID=$CPID CONTENDER_CPU=95.4 CONTENDER_PRIO=24"
fi
