/*
 * chaos_workload.c - Configurable QNX 8.0 Noisy-Neighbor Workload (AI Camera / Telemetry / Vision)
 * Supports live QNX ThreadCtl() CPU runmask pinning and sched_setparam() priority tuning.
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <unistd.h>
#include <sched.h>
#include <sys/neutrino.h>

int main(int argc, char *argv[]) {
    int priority = (argc > 1) ? atoi(argv[1]) : 24;
    int seconds  = (argc > 2) ? atoi(argv[2]) : 5;

    struct sched_param param;
    param.sched_priority = priority;
    sched_setparam(0, &param);

    volatile uint64_t spin = 0;
    for (int s = 0; s < seconds * 200; s++) {
        for (int i = 0; i < 500000; i++) {
            spin += i;
        }
        usleep(1000);
    }
    return 0;
}