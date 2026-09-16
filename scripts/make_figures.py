"""Regenerate docs/figures/ — run from the repository root.

    python3 scripts/make_figures.py

Schematic figures drawn from the implementations in 1/, 2/ and 3/.
Each is rendered light and dark for GitHub theme switching.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from theme import MODES, apply, save

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "docs", "figures")
os.makedirs(OUT, exist_ok=True)


def box(ax, x, y, w, h, fc, txt="", fg="#ffffff", fs=10, weight="600", r=0.10,
        mono=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle=f"round,pad=0,rounding_size={r}",
                                facecolor=fc, edgecolor="none"))
    if txt:
        ax.text(x + w / 2, y + h / 2, txt, ha="center", va="center", color=fg,
                fontsize=fs, weight=weight, linespacing=1.5,
                family="monospace" if mono else None)


# ------------------------------------------------------------------ figure 1
def fig_xchg(c, mode):
    """Why one xchg is enough, and why load-then-store is not."""
    fig, axes = plt.subplots(1, 2, figsize=(9.8, 4.4))

    panels = [
        ("Broken: test, then set", c["s8"], [
            ("T1  load lock → sees UNLOCK", c["s1"]),
            ("T2  load lock → sees UNLOCK", c["s2"]),
            ("T1  store LOCK   — enters", c["s1"]),
            ("T2  store LOCK   — enters too", c["s2"]),
        ], "Two instructions, so the scheduler can interleave\nbetween them. "
           "Both threads believe they won."),
        ("Correct: a single xchg", c["s3"], [
            ("T1  xchg(0, lock) → gets 1 (was free)", c["s1"]),
            ("T2  xchg(0, lock) → gets 0 (taken)", c["s2"]),
            ("T1  enters the critical section", c["s1"]),
            ("T2  spins on the loop", c["s2"]),
        ], "Read and write happen in one instruction, and on a\nmemory operand x86 "
           "asserts LOCK automatically."),
    ]
    for ax, (title, col, steps, note) in zip(axes, panels):
        ax.set_xlim(-0.2, 10.4); ax.set_ylim(-2.6, 6.2); ax.axis("off")
        ax.text(0, 5.5, title, color=col, fontsize=12, weight="600")
        for i, (txt, scol) in enumerate(steps):
            y = 4.1 - i * 1.05
            box(ax, 0, y, 10.0, 0.8, scol, txt, fs=9.6, mono=True)
            if i < len(steps) - 1:
                ax.add_patch(FancyArrowPatch((0.6, y - 0.02), (0.6, y - 0.23),
                                             arrowstyle="-|>", mutation_scale=8,
                                             color=c["faint"], lw=1.0))
        ax.text(0, -0.55, note, color=c["muted"], fontsize=9.4, va="top",
                linespacing=1.6)

    fig.suptitle("Assignment 1.2 — the whole lock rests on one atomic exchange",
                 x=0.012, ha="left", color=c["text"], fontsize=12.8, weight="600")
    fig.text(0.012, 0.02,
             "spin_lock() is a four-instruction loop: put 0 in eax, xchg eax with lock, compare the"
             "\nresult against 0, branch back if it was 0 \u2014 it keeps swapping LOCK in and checking what"
             "\ncame back out. spin_unlock() swaps UNLOCK in. In this code 0 means held and 1 means free.",
             color=c["faint"], fontsize=9.2, va="bottom", linespacing=1.6,
             parse_math=False)
    fig.tight_layout(rect=[0, 0.07, 1, 0.93])
    save(fig, os.path.join(OUT, "fig1-xchg-spinlock"), mode)


# ------------------------------------------------------------------ figure 2
def fig_partition(c, mode):
    """Splitting the reduction axis vs. splitting the output axis."""
    fig, axes = plt.subplots(1, 2, figsize=(9.8, 4.6))

    for ax, (title, sub, col, split_k, note, locks) in zip(axes, [
        ("2/2_2.c — split the k axis", "each thread owns half of the sum",
         c["s2"], True,
         "Both threads accumulate into the same z[i][j], so every update needs the\n"
         "spinlock. The lock is taken inside the innermost loop.", "1,234,000"),
        ("3/3_1.c — split the i axis", "each thread owns half of the rows",
         c["s3"], False,
         "Threads write disjoint rows of z, so no two threads ever touch the same\n"
         "element. No lock is needed at all.", "0"),
    ]):
        ax.set_xlim(-0.4, 10.6); ax.set_ylim(-3.4, 6.4); ax.axis("off")
        ax.text(-0.4, 5.75, title, color=c["text"], fontsize=11.6, weight="600")
        ax.text(-0.4, 5.25, sub, color=c["faint"], fontsize=9.6)

        # z matrix, 4 row-bands
        for r in range(4):
            y = 3.6 - r * 0.62
            if split_k:
                fc = c["s7"]          # every row touched by both threads
            else:
                fc = c["s1"] if r < 2 else c["s2"]
            box(ax, 0, y, 3.4, 0.52, fc, "", r=0.05)
        ax.text(1.7, 4.55, "z (output)", ha="center", color=c["text"],
                fontsize=10, weight="600")
        ax.text(1.7, 0.95, "purple = written by\nboth threads" if split_k
                else "blue = thread 1\norange = thread 2",
                ha="center", va="top", color=c["muted"], fontsize=9,
                linespacing=1.5)

        # the k-dimension bar
        ax.text(6.9, 4.55, "k (250 terms)", ha="center", color=c["text"],
                fontsize=10, weight="600")
        if split_k:
            box(ax, 4.5, 3.0, 2.3, 1.12, c["s1"], "t1\nk < 125", fs=9.6)
            box(ax, 7.0, 3.0, 2.3, 1.12, c["s2"], "t2\nk ≥ 125", fs=9.6)
        else:
            box(ax, 4.5, 3.0, 4.8, 1.12, c["panel"], "both threads sweep all k",
                fg=c["muted"], fs=9.6, weight="400")

        ax.text(-0.4, -0.35, f"{locks} lock/unlock pairs",
                color=col, fontsize=13.5, weight="700")
        ax.text(-0.4, -1.15, note, color=c["muted"], fontsize=9.4, va="top",
                linespacing=1.6)

    fig.suptitle("The same 1234×250 · 250×4 product, parallelised two ways",
                 x=0.012, ha="left", color=c["text"], fontsize=12.8, weight="600")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    save(fig, os.path.join(OUT, "fig2-partition"), mode)


# ------------------------------------------------------------------ figure 3
def fig_procfs(c, mode):
    """The /proc round trip implemented in 3/3_2."""
    fig, ax = plt.subplots(figsize=(9.6, 4.6))
    ax.set_xlim(-0.3, 12.6); ax.set_ylim(-2.6, 6.6); ax.axis("off")

    ax.plot([-0.3, 12.5], [2.85, 2.85], color=c["grid"], lw=1.4, ls="--")
    ax.text(12.45, 3.05, "user space", ha="right", color=c["faint"], fontsize=9.4)
    ax.text(12.45, 2.5, "kernel space", ha="right", va="top",
            color=c["faint"], fontsize=9.4)

    box(ax, 0.0, 4.5, 4.4, 1.35, c["s1"],
        "worker thread\nfprintf(fp, \"Hello World from 1\")", fs=9.4)
    box(ax, 7.4, 4.5, 4.4, 1.35, c["s3"],
        "same thread\nfgets(...) → printf", fs=9.4)
    box(ax, 2.6, 0.5, 6.6, 1.5, c["s4"],
        "My_Kernel.c   —   char buf[1024]\n"
        "Mywrite: copy_from_user, then append\n"
        "PID / TID / utime via `current`", fs=9.4)

    ax.add_patch(FancyArrowPatch((2.2, 4.45), (4.6, 2.06),
                                 arrowstyle="-|>", mutation_scale=13,
                                 color=c["s1"], lw=1.7))
    ax.text(2.35, 3.0, "copy_from_user", color=c["s1"], fontsize=9.2,
            family="monospace", rotation=-46)
    ax.add_patch(FancyArrowPatch((7.3, 2.06), (9.6, 4.45),
                                 arrowstyle="-|>", mutation_scale=13,
                                 color=c["s3"], lw=1.7))
    ax.text(8.75, 3.0, "copy_to_user", color=c["s3"], fontsize=9.2,
            family="monospace", rotation=46)

    ax.text(-0.3, 6.25, "/proc/Mythread_info — one write, one read, one buffer",
            color=c["text"], fontsize=12.6, weight="600")
    ax.text(-0.3, -0.35,
            "The module keeps a single static 1 KiB buffer. Mywrite copies the "
            "caller's string into it and appends the\ncaller's PID, TID and CPU time, "
            "read straight from the `current` task_struct; Myread hands the whole "
            "buffer back.\nBecause the buffer is one global, two threads writing at "
            "once overwrite each other — see the Discussion section.",
            color=c["muted"], fontsize=9.4, va="top", linespacing=1.6)
    save(fig, os.path.join(OUT, "fig3-procfs"), mode)


for mode, c in MODES:
    apply(c)
    fig_xchg(c, mode)
    fig_partition(c, mode)
    fig_procfs(c, mode)
print("figures written to", OUT)
