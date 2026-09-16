# Measured results

## Assignment 2 — single thread versus two threads

Produced by [`scripts/benchmark.sh`](../scripts/benchmark.sh), which compiles
and runs `2/2_1.c` and `2/2_2.c` unmodified and times the whole process.

**Workload.** `m1.txt` is 1234 × 250, `m2.txt` is 250 × 4, so the product is
1234 × 4 with 250 multiply-adds per output element — 1,234,000 inner-loop
iterations in total.

| Version | mean | min |
| --- | ---: | ---: |
| `2_1.c` — single thread | 27.5 ms | 27.2 ms |
| `2_2.c` — two threads, spinlock in the inner loop | **123.0 ms** | 114.3 ms |

Individual runs (ms):

```
2_1  single thread                  27.3  27.7  27.2  28.3  27.2
2_2  two threads + spinlock        124.8 114.3 126.7 122.5 126.7
```

**Two threads are 4.5× slower than one.** Both produce the correct matrix —
`2.txt` matches `2_2_ans.txt` — so this is purely the cost of synchronisation.

### Why

`2_2.c` splits the **k** axis, the axis being summed over. Both threads
therefore accumulate into the same `z[i][j]`, and every one of the 1,234,000
inner-loop iterations takes and releases the spinlock:

```c
for (int k = 0; k < matrix_row_y / 2; k++) {
    pthread_spin_lock(&lock);
    z[i][j] += x[i][k] * y[k][j];      /* one multiply-add */
    pthread_spin_unlock(&lock);
}
```

The critical section is a single multiply-add, so essentially the entire
computation is serialised — and the two threads additionally burn CPU spinning
on a lock held by the other, and bounce the cache line holding `z[i][j]` between
cores on every iteration. That last effect is why the result is not merely equal
to the single-threaded time but several times worse.

`3/3_1.c` shows the alternative: it splits the **i** axis, so each thread owns a
disjoint set of rows of `z`, no two threads ever touch the same element, and the
code contains no lock at all.

## Environment

| | |
| --- | --- |
| Kernel | Linux 6.18 x86-64 |
| CPUs | 2 |
| Compiler | gcc 13.3.0, `-O2 -pthread` |
| Runs | 5 per version |

Assignment 1 (`1/1_1`, `1/1_2`) and Assignment 3 are not benchmarked: the locks
are validated for correctness by the provided `judge.out`, and the kernel module
needs a machine where `insmod` is permitted.
