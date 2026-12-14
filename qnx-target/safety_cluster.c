/*
 * safety_cluster.c - QNX 8.0 Real-Time Safety Loop (Instrument Cluster / Ventilator / Robot Stop)
 * Uses native QNX ClockCycles() and SYSPAGE_ENTRY(qtime)->cycles_per_sec for sub-microsecond precision.
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <unistd.h>
#include <time.h>
#include <sched.h>
#include <sys/neutrino.h>
#include <sys/syspage.h>

int main(int argc, char *argv[]) {
    uint64_t deadline_us = (argc > 1) ? strtoull(argv[1], NULL, 10) : 16000ULL;
    int iterations = (argc > 2) ? atoi(argv[2]) : 50;

    uint64_t cps = SYSPAGE_ENTRY(qtime)->cycles_per_sec;
    uint64_t max_latency_us = 0, min_latency_us = UINT64_MAX, sum_latency_us = 0;
    int misses = 0;
    /* Keep every check's lateness so the dashboard can show each real check (capped). */
    enum { MAX_SAMPLES = 200 };
    static uint64_t samples[MAX_SAMPLES];
    int n_samples = 0;
    uint64_t t_run_start = ClockCycles();

    struct timespec req = { .tv_sec = 0, .tv_nsec = 10000000L }; /* 10ms cycle */

    for (int i = 0; i < iterations; i++) {
        uint64_t t_start = ClockCycles();
        nanosleep(&req, NULL);
        /* Simulate deterministic safety frame render / brake check */
        volatile uint64_t acc = 0;
        for (int k = 0; k < 25000; k++) acc += k;
        uint64_t t_end = ClockCycles();

        uint64_t elapsed_us = ((t_end - t_start) * 1000000ULL) / cps;
        uint64_t jitter_us = (elapsed_us > 10000ULL) ? (elapsed_us - 10000ULL) : 0;

        if (jitter_us > max_latency_us) max_latency_us = jitter_us;
        if (jitter_us < min_latency_us) min_latency_us = jitter_us;
        sum_latency_us += jitter_us;
        if (jitter_us > deadline_us) misses++;
        if (n_samples < MAX_SAMPLES) samples[n_samples++] = jitter_us;
    }

    uint64_t elapsed_us = ((ClockCycles() - t_run_start) * 1000000ULL) / cps;
    if (iterations <= 0) { min_latency_us = 0; iterations = 1; }
    printf("{\"pid\":%d,\"deadline_us\":%llu,\"max_latency_us\":%llu,\"misses\":%d,"
           "\"min_latency_us\":%llu,\"avg_latency_us\":%llu,\"elapsed_us\":%llu,\"samples_us\":[",
           getpid(),
           (unsigned long long)deadline_us,
           (unsigned long long)max_latency_us,
           misses,
           (unsigned long long)min_latency_us,
           (unsigned long long)(sum_latency_us / (uint64_t)iterations),
           (unsigned long long)elapsed_us);
    for (int i = 0; i < n_samples; i++)
        printf("%s%llu", i ? "," : "", (unsigned long long)samples[i]);
    printf("]}\n");
    return 0;
}