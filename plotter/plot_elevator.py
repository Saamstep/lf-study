#!/usr/bin/env python3
"""
Live plot for the Voting System.

Reads the Actuator's CSV from stdin and shows, in real time, that LF absorbs
latency *uncertainty*: as you dial the transport delay/jitter up (keys [ ] , .),
the voted elevator command stays clean and the fault rate stays flat -- the
output just shifts later in time.

Usage:
    ./bin/VotingSystem | python3 scripts/plot_elevator.py

CSV columns (see Actuator in src/lib/Voting.lf):
    t_ms, elevator, ch1, ch2, ch3, fault_flags, healthy, deadline_misses, mean_ms, jit_ms

Top panel:    raw per-channel inputs (faint) vs. the voted command (bold),
              with orange marks on channel faults and red marks on deadline misses.
Bottom panel: the live latency you dialed in (mean + worst-case jitter) against
              the rolling fault rate. The story: latency goes up, faults do not.
"""
import sys
from collections import deque

import matplotlib.pyplot as plt

WINDOW_S = 20.0          # seconds of history to show
FAULT_RATE_WIN_S = 2.0   # window for the rolling fault-rate estimate


def parse(line):
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = [p.strip() for p in line.split(",")]
    if len(parts) < 10:
        return None
    try:
        t = float(parts[0]) / 1000.0  # ms -> s
        return {
            "t": t,
            "elevator": float(parts[1]),
            "ch": [float(parts[2]), float(parts[3]), float(parts[4])],
            "flags": int(parts[5]),
            "healthy": int(parts[6]),
            "misses": int(parts[7]),
            "mean_ms": float(parts[8]),
            "jit_ms": float(parts[9]),
            "phys_ms": float(parts[10]) if len(parts) > 10 else 0.0,
        }
    except ValueError:
        return None


def main():
    t = deque()
    elevator = deque()
    chans = [deque(), deque(), deque()]
    mean_ms = deque()
    lat_ms = deque()        # mean + worst-case jitter == worst-case latency
    phys_ms = deque()       # voter physical compute delay (trips the deadline)
    fault_events = deque()  # timestamps of ticks with any fault flag
    miss_events = deque()   # timestamps of deadline misses
    last_misses = 0

    plt.ion()
    # Three separate panels (no twinx overlay -- that hid the ms lines under the
    # fault-rate axis in the live macOS backend). Each signal gets its own axis.
    fig, (ax_top, ax_mid, ax_rate) = plt.subplots(
        3, 1, figsize=(10, 8), sharex=True, gridspec_kw={"height_ratios": [3, 2, 1.3]}
    )
    fig.suptitle("LF FBW Sidestick Voting System")

    (ln_elev,) = ax_top.plot([], [], lw=2.5, color="black", label="voted elevator", zorder=5)
    ch_lines = [
        ax_top.plot([], [], lw=0.8, alpha=0.45, label=f"ch{i + 1} raw")[0]
        for i in range(3)
    ]
    ax_top.set_ylabel("elevator (norm.)")
    ax_top.set_ylim(-1.2, 1.2)
    ax_top.grid(True, alpha=0.3)
    ax_top.legend(loc="upper left", ncol=4, fontsize=8)

    (ln_lat,) = ax_mid.plot([], [], lw=2, color="tab:blue", label="worst-case latency (ms)")
    (ln_phys,) = ax_mid.plot([], [], lw=2, color="tab:purple", label="voter compute delay (ms)")
    ax_mid.axhline(80, ls="--", lw=1.2, color="tab:red", alpha=0.7, label="deadline (80 ms)")
    ax_mid.set_ylabel("delay (ms)")
    ax_mid.grid(True, alpha=0.3)
    ax_mid.legend(loc="upper left", ncol=3, fontsize=8)

    (ln_rate,) = ax_rate.plot([], [], lw=2, color="tab:red", label="fault rate (/s)")
    ax_rate.set_ylabel("faults / s")
    ax_rate.set_xlabel("time (s)")
    ax_rate.grid(True, alpha=0.3)
    ax_rate.set_ylim(0, 5)  # floor; grows below if the rate exceeds it

    status = ax_top.text(
        0.99, 0.04, "", transform=ax_top.transAxes, ha="right", va="bottom",
        fontsize=9, family="monospace",
        bbox=dict(boxstyle="round", fc="white", alpha=0.7),
    )

    def trim(tnow):
        while t and t[0] < tnow - WINDOW_S:
            t.popleft(); elevator.popleft(); mean_ms.popleft(); lat_ms.popleft()
            phys_ms.popleft()
            for c in chans:
                c.popleft()
        while fault_events and fault_events[0] < tnow - WINDOW_S:
            fault_events.popleft()
        while miss_events and miss_events[0] < tnow - WINDOW_S:
            miss_events.popleft()

    draw_every = 5  # redraw every N samples to keep up with the stream
    n = 0
    # readline() (not "for line in sys.stdin") so each flushed line is processed
    # immediately -- iterating the file object read-aheads a multi-KB buffer and
    # makes the plot lag the stream by seconds.
    while True:
        raw = sys.stdin.readline()
        if raw == "":  # EOF
            break
        row = parse(raw)
        if row is None:
            continue

        t.append(row["t"])
        elevator.append(row["elevator"])
        for i in range(3):
            chans[i].append(row["ch"][i])
        mean_ms.append(row["mean_ms"])
        lat_ms.append(row["mean_ms"] + row["jit_ms"])
        phys_ms.append(row["phys_ms"])
        if row["flags"] != 0:
            fault_events.append(row["t"])
        if row["misses"] > last_misses:
            miss_events.append(row["t"])
        last_misses = row["misses"]

        trim(row["t"])
        n += 1
        if n % draw_every:
            continue

        ln_elev.set_data(t, elevator)
        for i in range(3):
            ch_lines[i].set_data(t, chans[i])
        ln_lat.set_data(t, lat_ms)
        ln_phys.set_data(t, phys_ms)

        # Rolling fault rate: count fault ticks in the trailing window ending at
        # each sample time (events are sorted, so walk them with two pointers).
        tnow = row["t"]
        fe = list(fault_events)
        rate_t, rate_v = [], []
        lo = 0
        for tt in t:
            while lo < len(fe) and fe[lo] < tt - FAULT_RATE_WIN_S:
                lo += 1
            hi = lo
            while hi < len(fe) and fe[hi] <= tt:
                hi += 1
            rate_t.append(tt)
            rate_v.append((hi - lo) / FAULT_RATE_WIN_S)
        ln_rate.set_data(rate_t, rate_v)
        # Keep the fault-rate line in view: grow the axis when the rate exceeds
        # the default 5/s ceiling (with headroom), shrink back once it settles.
        ax_rate.set_ylim(0, max(5.0, max(rate_v) * 1.2) if rate_v else 5.0)

        # clear old vlines and redraw fault/miss markers
        for coll in list(ax_top.collections):
            coll.remove()
        if fault_events:
            ax_top.vlines(list(fault_events), -1.2, 1.2, color="orange", alpha=0.25, lw=1)
        if miss_events:
            ax_top.vlines(list(miss_events), -1.2, 1.2, color="red", alpha=0.6, lw=1.5)

        if t:
            ax_top.set_xlim(max(0, tnow - WINDOW_S), tnow + 0.5)
        if lat_ms:
            top = max(max(lat_ms), max(phys_ms), 90)  # keep the 80 ms line in view
            ax_mid.set_ylim(0, top * 1.2)

        recent_faults = sum(1 for f in fault_events if f >= tnow - FAULT_RATE_WIN_S)
        status.set_text(
            f"latency {row['mean_ms']:.0f}+/-{row['jit_ms']:.0f} ms   "
            f"compute {row['phys_ms']:.0f} ms   "
            f"healthy {row['healthy']}/3   "
            f"faults {recent_faults / FAULT_RATE_WIN_S:.1f}/s   "
            f"deadline misses {last_misses}"
        )

        fig.canvas.draw_idle()
        fig.canvas.flush_events()
        plt.pause(0.001)

    plt.ioff()
    plt.show()


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
