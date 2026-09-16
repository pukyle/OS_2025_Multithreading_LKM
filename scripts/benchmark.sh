#!/usr/bin/env bash
# Time the single-threaded and two-threaded matrix multiplications in 2/.
#   ./scripts/benchmark.sh [runs]
# Both programs are compiled and run unmodified; only the wall-clock time of
# the process is measured. Reproduces the table in docs/results.md.
set -eu
RUNS="${1:-5}"
cd "$(dirname "$0")/../2"
gcc -O2 -pthread -o /tmp/osl3_1 2_1.c 2>/dev/null
gcc -O2 -pthread -o /tmp/osl3_2 2_2.c 2>/dev/null
python3 - "$RUNS" <<'PY'
import os, statistics, subprocess, sys, time
runs = int(sys.argv[1])
def bench(exe):
    ts = []
    for _ in range(runs):
        if os.path.exists("2.txt"):
            os.remove("2.txt")
        t = time.perf_counter()
        subprocess.run([exe], check=True)
        ts.append((time.perf_counter() - t) * 1000)
    return ts
print(f"{'version':34s} {'mean ms':>9s} {'min ms':>9s}")
for name, exe in [("2_1  single thread", "/tmp/osl3_1"),
                  ("2_2  two threads + spinlock", "/tmp/osl3_2")]:
    ts = bench(exe)
    print(f"{name:34s} {statistics.mean(ts):9.1f} {min(ts):9.1f}   {[round(t,1) for t in ts]}")
PY
rm -f 2.txt /tmp/osl3_1 /tmp/osl3_2
