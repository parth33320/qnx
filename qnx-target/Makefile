CC = qcc
CFLAGS = -Vgcc_ntox86_64 -O2 -Wall
LDFLAGS = -lm

all: safety_cluster chaos_workload

safety_cluster: safety_cluster.c
	$(CC) $(CFLAGS) -o safety_cluster safety_cluster.c $(LDFLAGS)

chaos_workload: chaos_workload.c
	$(CC) $(CFLAGS) -o chaos_workload chaos_workload.c $(LDFLAGS)

clean:
	rm -f safety_cluster chaos_workload