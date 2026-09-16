# Locks, Threads, and a Window into the Kernel

### Operating Systems (2025) · Lab 3 · NCKU CSIE

**Three exercises in the same theme: a spinlock built from a single x86 `xchg`,
a matrix multiplication parallelised two different ways, and a loadable kernel
module that exposes live thread state through `/proc`.**

<p>
  <img alt="course" src="https://img.shields.io/badge/course-Operating%20Systems%202025%20%C2%B7%20NCKU%20CSIE-4a3aa7">
  <img alt="language" src="https://img.shields.io/badge/language-C%20%2B%20x86%20asm-2a78d6">
  <img alt="topics" src="https://img.shields.io/badge/pthreads%20%C2%B7%20spinlock%20%C2%B7%20LKM%20%C2%B7%20procfs-eda100">
  <img alt="finding" src="https://img.shields.io/badge/2%20threads-4.5%C3%97%20slower-e34948">
</p>

---

## Abstract

The three assignments look unrelated — inline assembly, `pthread_create`, a
`.ko` file — but they are the same question asked at three levels: **what does
it cost to let two things touch the same data?**

Assignment 1 answers it at the instruction level, where the answer is one
atomic exchange. Assignment 2 answers it at the algorithm level, and produces
the most useful result in this repository: the two-threaded matrix
multiplication is **4.5× slower than the single-threaded one** (123.0 ms
against 27.5 ms, measured — [`docs/results.md`](docs/results.md)), because it
parallelises the wrong axis and then has to lock every multiply-add. Assignment
3 answers it at the kernel boundary, where a module reads the scheduler's own
`task_struct` and hands it to user space through a single 1 KiB buffer.

---

## Contents

- [1. Assignment 1 — two spinlocks](#1-assignment-1--two-spinlocks)
- [2. Assignment 2 — the wrong axis](#2-assignment-2--the-wrong-axis)
- [3. Assignment 3 — a kernel module with a /proc file](#3-assignment-3--a-kernel-module-with-a-proc-file)
- [4. Results](#4-results)
- [5. Discussion and limitations](#5-discussion-and-limitations)
- [6. Building and running](#6-building-and-running)
- [7. References](#7-references)

---

## 1. Assignment 1 — two spinlocks

Two threads each increment a shared counter 10,000 times; the correct answer is
20,000, and without protection it is reliably less.

**1.1** uses the library: `pthread_spin_lock` / `pthread_spin_unlock` around the
critical section. Three lines, and it works.

**1.2** is the interesting one — build the lock from scratch:

```c
void spin_lock() {
    asm volatile(
        "loop:\n\t"
        "mov $0, %%eax\n\t"          /* eax = LOCK                            */
        "xchg %%eax, %[lock]\n\t"    /* swap it in; eax now holds the old value */
        "cmp $0, %%eax\n\t"          /* was it already LOCK?                  */
        "je loop\n\t"                /* yes — someone holds it, spin          */
        : : [lock] "m" (lock) : "eax", "memory");
}
```

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)"  srcset="docs/figures/fig1-xchg-spinlock-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/figures/fig1-xchg-spinlock-light.png">
  <img alt="Why a single xchg works and a load followed by a store does not"
       src="docs/figures/fig1-xchg-spinlock-light.png" width="920">
</picture>
</div>

> **Figure 1.** The lock is correct because read-and-write happen in one
> instruction. Split them in two and both threads can observe "free".

Three details carry the correctness:

- **`xchg` on a memory operand asserts the bus `LOCK` signal automatically** on
  x86, with no `lock` prefix needed. The read and the write cannot be separated
  by another core.
- **The `"memory"` clobber** tells the compiler that memory may have changed
  arbitrarily, preventing it from caching the protected variable in a register
  across the lock.
- **`volatile int lock`** stops the compiler from optimising the spin loop into
  a single load followed by an infinite branch.

Only `spin_unlock` needs no loop: releasing is an unconditional swap of UNLOCK
back in.

---

## 2. Assignment 2 — the wrong axis

`m1.txt` is 1234 × 250, `m2.txt` is 250 × 4. `2_1.c` multiplies them on one
thread; `2_2.c` is asked to do it on two. The interesting question is *which
loop to split*, and the two halves of this repository answer it differently.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)"  srcset="docs/figures/fig2-partition-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/figures/fig2-partition-light.png">
  <img alt="Splitting the k axis versus splitting the i axis"
       src="docs/figures/fig2-partition-light.png" width="920">
</picture>
</div>

> **Figure 2.** Split the summed-over axis and both threads write the same
> element, so every update needs a lock. Split the output axis and they never
> meet.

`2_2.c` splits **k**, the reduction axis:

```c
for (int k = 0; k < matrix_row_y / 2; k++) {       /* thread 1 takes k < 125 */
    pthread_spin_lock(&lock);
    z[i][j] += x[i][k] * y[k][j];
    pthread_spin_unlock(&lock);
}
```

Both threads accumulate into the same `z[i][j]`, so the lock is mandatory — and
it is taken **1,234,000 times**, once per multiply-add. The critical section is
one arithmetic operation, which means essentially the whole computation is
serialised, both threads burn CPU spinning, and the cache line holding
`z[i][j]` ping-pongs between cores on every iteration.

`3/3_1.c`, written for the next assignment, splits **i** instead:

```c
void *thread1(void *arg) {                          /* rows 0 .. 616 */
    for (int i = 0; i < matrix_row_x / 2; i++)
        for (int j = 0; j < matrix_col_y; j++)
            for (int k = 0; k < matrix_row_y; k++)
                z[i][j] += x[i][k] * y[k][j];       /* no lock anywhere */
}
```

Each thread owns a disjoint set of rows of `z`. No two threads ever touch the
same element, so there is nothing to protect. **The same repository contains
both the contended version and the lock-free one**, which is what makes the
measurement in §4 worth reporting.

---

## 3. Assignment 3 — a kernel module with a /proc file

`/proc` is a pseudo-filesystem: nothing is stored, and a read is a function call
into the kernel that formats an answer on the spot. `proc_create()` registers a
file and a `struct proc_ops`, and from then on `cat` and `echo` are an ABI.

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)"  srcset="docs/figures/fig3-procfs-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/figures/fig3-procfs-light.png">
  <img alt="The write and read round trip through /proc/Mythread_info"
       src="docs/figures/fig3-procfs-light.png" width="920">
</picture>
</div>

> **Figure 3.** A worker thread writes a string, the module appends the caller's
> own identity from `current`, and the thread reads the combined line back.

**3.1 — read.** Walk the calling thread group and report every sibling thread:

```c
for_each_thread(current, thread) {
    if (current->pid == thread->pid) continue;
    cnt = sprintf(bufptr, "PID: %d, TID: %d, Priority: %d, State: %ld\n",
                  current->pid, thread->pid, thread->prio, thread->__state);
    ...
}
if (copy_to_user(ubuf, buf, len)) return -EFAULT;
```

`current` is the kernel's pointer to the task that entered the system call — the
module is reading the scheduler's own bookkeeping for whoever happened to call
it. `copy_to_user` rather than `memcpy` is not a style choice: the user pointer
is untrusted and may be unmapped, and only `copy_to_user` can fault safely and
return `-EFAULT` instead of panicking.

**3.2 — read and write.** `Mywrite` copies the caller's string in, then appends
the caller's identity and CPU time:

```c
copy_from_user(buf, ubuf, buffer_len);
len = sprintf(buf + buffer_len, "PID: %d, TID: %d, time: %lld\n",
              current->tgid, current->pid, current->utime / 100 / 1000);
```

`current->tgid` is the thread **group** id — what user space calls the PID —
while `current->pid` is the kernel's per-thread id, what user space calls the
TID. The naming is inverted relative to POSIX, and getting it backwards is the
classic first mistake in this assignment.

The `*offset > 0` guard at the top of both handlers is what makes `cat`
terminate: returning 0 on the second call signals EOF. Without it, `cat` loops
forever.

---

## 4. Results

Measured by [`scripts/benchmark.sh`](scripts/benchmark.sh), 5 runs each, both
programs compiled and run unmodified. Environment and raw numbers in
[`docs/results.md`](docs/results.md).

| Version | mean | min |
| --- | ---: | ---: |
| `2_1.c` — single thread | 27.5 ms | 27.2 ms |
| `2_2.c` — two threads, spinlock in the inner loop | **123.0 ms** | 114.3 ms |

Both produce the correct matrix; `2.txt` matches `2_2_ans.txt`. The 4.5×
slowdown is entirely the cost of synchronisation, and it is the result I would
lead with if asked what this lab taught: **parallelism applied to the wrong axis
is not merely useless, it is expensive.**

Assignments 1 and 3 are validated for correctness rather than speed — `judge.out`
checks the locks produce 20,000, and the kernel module is checked by loading it
and reading the proc file.

---

## 5. Discussion and limitations

**`2_2.c` is slower than `2_1.c`, and the fix is a one-line change of loop.**
Splitting **i** instead of **k** removes the lock entirely, as `3/3_1.c` already
demonstrates. Failing that, hoisting the lock out of the `k` loop — accumulate
into a local, take the lock once per `(i, j)` pair — would cut the lock
operations from 1,234,000 to 4,936 and recover most of the loss. The version in
`2_2.c` is the literal reading of "use a spinlock to protect the critical
section"; the lesson is that where you put the critical section matters more
than that you have one.

**`z` is read before it is written.** All three multi-threaded programs allocate
the output with `malloc` and then accumulate with `z[i][j] += …`, so the first
read of every element is of uninitialised memory. The results are correct only
because fresh pages from the kernel happen to be zero-filled. `calloc`, or an
explicit zeroing pass, makes that guaranteed instead of incidental.

**A spinlock is the wrong primitive for a long critical section.** Spinning
burns a whole core while waiting, which is only a good trade when the wait is
shorter than a context switch. It pays for a multiply-add; it would be a
disaster around the file I/O these programs also do. A mutex sleeps instead,
and `pthread_mutex_t` is what a real implementation would use here.

**The kernel module's buffer is global and unlocked.** `My_Kernel.c` keeps one
`char buf[1024]` and one `buf_len` shared by every caller. In assignment 3.2 two
threads write to `/proc/Mythread_info` concurrently, so one can overwrite the
other's string between its write and its read — a race, in a module written for
a lab about races. A per-open buffer allocated in a `proc_open` handler, or a
mutex around the pair, would fix it.

**Return values are not checked in kernel code.** `copy_from_user` and
`copy_to_user` return the number of bytes *not* copied, and both call sites
ignore it. In `Mywrite` a partial copy would leave `buf` holding a mix of new
and stale bytes. Kernel code has no `errno` and no exception to fall back on;
checking is the only mechanism there is.

**`Mywrite` trusts `buffer_len`.** It copies `buffer_len` bytes into a 1024-byte
buffer and then `sprintf`s past the end of what was copied, with no check that
`buffer_len + the formatted text` fits. A user-space program writing more than
about a kilobyte overflows a kernel buffer — which, in a module, means
overwriting whatever the linker placed next to it.

---

## 6. Building and running

### Assignments 1 and 2 — user space

```bash
cd 1/1_1 && make        # pthread spinlock;   judge.out checks a == 20000
cd 1/1_2 && make        # hand-written xchg spinlock
cd 2     && make judge1 # single-threaded matrix multiplication
cd 2     && make judge2 # two-threaded, ten runs
```

Timing comparison:

```bash
./scripts/benchmark.sh 5
```

### Assignment 3 — kernel module

Needs the kernel headers and root. **Load and unload it on a machine you are
willing to reboot** — a faulty module takes the kernel with it, which is why the
lab is set in a VM.

```bash
sudo apt install linux-headers-$(uname -r)

cd 3/3_2
make all            # builds My_Kernel.ko against /lib/modules/$(uname -r)/build
make load           # sudo insmod My_Kernel.ko
sudo dmesg | tail   # "My kernel says Hi"

make Prog_1thread   # user-space tester, 1 thread
make Prog_2thread   # 2 threads

make unload         # sudo rmmod My_Kernel
make clean
```

`Prog_1thread` and `Prog_2thread` generate `3_2_Config.h` with a
`#define THREAD_NUMBER`, so thread count is chosen at compile time rather than
at run time.

---

## 7. References

1. A. Silberschatz, P. Galvin, G. Gagne. *Operating System Concepts.*
   Chapter 4 (Threads), Chapter 6 (Synchronization), Chapter 21 (Linux).
2. *The Linux Kernel Module Programming Guide.*
   <https://sysprog21.github.io/lkmpg/>
3. Intel® 64 and IA-32 Architectures Software Developer's Manual — `XCHG`,
   and the implicit bus lock on memory operands.
4. `man 5 proc`, `man 3 pthread_spin_lock`, `man 2 syscall`.
5. Linux kernel documentation, *Pathname lookup* and `include/linux/sched.h`
   for `task_struct`, `tgid` and `__state`.

---

## Provenance

Implementation by **部政佑 (Cheng-Yu Pu)** — Department of Computer Science and
Information Engineering, National Cheng Kung University
([github.com/pukyle](https://github.com/pukyle)).

Written for *Operating Systems* (2025), Lab 3, NCKU CSIE. The scaffolding —
matrix data, `judge.out`, Makefiles and the function skeletons marked
`/*YOUR CODE HERE*/` — comes from the course template; the code filling those
sections is mine. The lab handout is not redistributed here.

Released under the [MIT License](LICENSE).
