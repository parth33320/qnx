/*
 * chaos_workload.c - Multi-Pattern QNX 8.0 Contention Generator
 * Supports 3 distinct real-world workload signatures:
 *   Mode 1 (cpu_burn):   Sustained compute saturation (Automotive AI Vision)
 *   Mode 2 (mem_stream): Large buffer cache/RAM thrashing (Medical Telemetry / Video Logging)
 *   Mode 3 (micro_burst): High-frequency wakeups & preemptions (5G Baseband / Smart Grid Packets)
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>
#include <sched.h>
#include <time.h>
#include <sys/neutrino.h>

int main(int argc, char *argv[]) {
    int priority = (argc > 1) ? atoi(argv[1]) : 24;
    int seconds  = (argc > 2) ? atoi(argv[2]) : 5;
    const char *mode = (argc > 3) ? argv[3] : "cpu_burn";

    struct sched_param param;
    param.sched_priority = priority;
    sched_setparam(0, &param);

    if (strcmp(mode, "mem_stream") == 0) {
        /* Mode 2: 8MB buffer streaming to saturate L2/L3 cache & memory bus */
        size_t buf_sz = 8 * 1024 * 1024;
        uint8_t *buf = (uint8_t *)malloc(buf_sz);
        if (buf) {
            for (int s = 0; s < seconds * 80; s++) {
                memset(buf, (uint8_t)(s & 0xFF), buf_sz);
                usleep(2500);
            }
            free(buf);
        }
    } else if (strcmp(mode, "micro_burst") == 0) {
        /* Mode 3: Rapid 400us packet-arrival bursts causing frequent kernel preemptions */
        volatile uint64_t acc = 0;
        for (int s = 0; s < seconds * 1200; s++) {
            for (int i = 0; i < 60000; i++) acc += i;
            usleep(400);
        }
    } else {
        /* Mode 1 (default cpu_burn): Sustained heavy compute loop.
         * 50 ms busy bursts (longer than the 16 ms safety deadline) cause real
         * misses on a shared core. The 1 ms rest lets a safety task start at
         * any time, so start order does not matter. Runs for `seconds`. */
        volatile uint64_t spin = 0;
        struct timespec t0, b0, now;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        for (;;) {
            clock_gettime(CLOCK_MONOTONIC, &b0);
            do {
                for (int i = 0; i < 10000; i++) spin += i;
                clock_gettime(CLOCK_MONOTONIC, &now);
            } while ((now.tv_sec - b0.tv_sec) * 1000000000LL + (now.tv_nsec - b0.tv_nsec) < 50000000LL);
            if (now.tv_sec - t0.tv_sec >= seconds) break;
            usleep(1000);
        }
    }
    return 0;
}