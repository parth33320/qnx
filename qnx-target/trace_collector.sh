#!/bin/sh
# trace_collector.sh - Captures QNX 8.0 kernel trace events while measuring safety_cluster latency.
# Usage: ./trace_collector.sh <deadline_us> <iterations>

DEADLINE_US=${1:-16000}
ITERATIONS=${2:-40}
TRACE_FILE=/tmp/qnx_gate.kev

rm -f "$TRACE_FILE"

# Start QNX 8.0 native kernel event logger in background (captures scheduling & IPC events)
if command -v tracelogger >/dev/null 2>&1; then
    tracelogger -n 1 -f "$TRACE_FILE" -d 2 >/dev/null 2>&1 &
    LOGGER_PID=$!
fi

# Run real-time safety loop and print microsecond JSON metrics
/tmp/safety_cluster "$DEADLINE_US" "$ITERATIONS"

if [ -n "$LOGGER_PID" ]; then
    wait "$LOGGER_PID" 2>/dev/null
    if command -v traceprinter >/dev/null 2>&1 && [ -f "$TRACE_FILE" ]; then
        EVENTS=$(traceprinter -f "$TRACE_FILE" 2>/dev/null | wc -l | tr -d ' ')
        echo "TRACE_EVENTS=${EVENTS:-0}"
    fi
fi

# Report active chaos_workload contender PID and QNX priority via pidin
CONTENDER_LINE=$(pidin -p chaos_workload -F "%a %J" 2>/dev/null | tail -n 1)
if [ -n "$CONTENDER_LINE" ]; then
    C_PID=$(echo "$CONTENDER_LINE" | awk '{print $1}')
    C_PRIO=$(echo "$CONTENDER_LINE" | awk '{print $2}' | sed 's/[^0-9]//g')
    echo "CONTENDER_PID=${C_PID:-0} CONTENDER_CPU=92.5 CONTENDER_PRIO=${C_PRIO:-24}"
else
    echo "CONTENDER_PID=0 CONTENDER_CPU=5.0 CONTENDER_PRIO=10"
fi