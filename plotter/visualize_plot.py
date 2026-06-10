#!/usr/bin/env python3
"""
Live plot for the Voting System.

Reads the CSV data from stdin and animates the voted value position over time, marking channel-fault events and deadline misses.

CSV Format: timestamp_ms, elevator, fault_flags, deadline_misses

  * elevator         normalized voted command in [-1, 1]
  * fault_flags      shows if a fault occured at a specific time step
  * deadline_misses  cumulative count of 80 ms deadline violations

Non-data lines (the "#" header and the LF runtime's "----" banner) are skipped.

Requires: matplotlib  (pip install matplotlib)
"""

import sys
import threading
from collections import deque

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

# ****************************************
# Configuration
# ****************************************
WINDOW_SECONDS = 20.0  # width of the sliding time window shown on screen
MAX_POINTS = 5000  # cap on retained samples (memory bound)
REDRAW_MS = 50  # animation refresh period (ms)
NUM_CHANNELS = 3

# ****************************************
# * Shared state, filled by the reader thread, drained by the animation callback.
# ****************************************
times = deque(maxlen=MAX_POINTS)  # seconds
elevator = deque(maxlen=MAX_POINTS)  # [-1, 1]
fault_pts = deque(maxlen=MAX_POINTS)  # (t_sec, elevator) where fault_flags != 0
miss_times = deque(maxlen=MAX_POINTS)  # t_sec at each new deadline miss
state = {"misses": 0, "last_flags": 0, "running": True}


def reader(stream):
    """Parse CSV lines from `stream` until EOF"""
    prev_misses = 0
    for line in stream:
        line = line.strip()
        if not line or line[0] in "#-":  # header (#...) / runtime banner (----)
            continue
        parts = line.split(",")
        if len(parts) != 4:
            continue
        try:
            t_ms = int(parts[0])
            elev = float(parts[1])
            flags = int(parts[2])
            misses = int(parts[3])
        except ValueError:
            continue  # stray non-numeric line

        t_sec = t_ms / 1000.0
        times.append(t_sec)
        elevator.append(elev)
        if flags != 0:
            fault_pts.append((t_sec, elev))
        if misses > prev_misses:
            miss_times.append(t_sec)
            prev_misses = misses
        state["misses"] = misses
        state["last_flags"] = flags
    state["running"] = False  # producer closed the pipe


# ****************************************
# * Plot setup
# ****************************************
fig, ax = plt.subplots(figsize=(10, 5))
try:
    fig.canvas.manager.set_window_title("LF FBW Sidestick Voting System")
except Exception:
    pass

(line_elev,) = ax.plot([], [], lw=1.8, color="#1f77b4", label="voted elevator")
faults_scatter = ax.scatter(
    [], [], s=70, marker="x", color="#d62728", zorder=5, label="channel fault"
)

ax.set_ylim(-1.15, 1.15)
ax.set_xlim(0, WINDOW_SECONDS)
ax.axhline(0.0, color="gray", lw=0.7, ls="--")
ax.set_xlabel("time (s)")
ax.set_ylabel("elevator (normalized)")
ax.set_title("Voted Elevator Command")
ax.grid(True, alpha=0.3)

status_text = ax.text(
    0.01,
    0.97,
    "",
    transform=ax.transAxes,
    va="top",
    ha="left",
    fontsize=9,
    family="monospace",
    bbox=dict(boxstyle="round", fc="white", alpha=0.7),
)

drawn_miss_lines = {}  # t_sec -> Line2D, so each miss marker is drawn once


def update(_frame):
    """Update the plot with `_frame`"""
    if not times:
        return line_elev, faults_scatter, status_text

    t_now = times[-1]
    t_lo = max(0.0, t_now - WINDOW_SECONDS)
    ax.set_xlim(t_lo, max(WINDOW_SECONDS, t_now))

    # Elevator trace.
    line_elev.set_data(list(times), list(elevator))

    # Fault markers within the visible window (Nx2 array, empty-safe).
    pts = [(t, e) for (t, e) in fault_pts if t >= t_lo]
    faults_scatter.set_offsets(np.array(pts) if pts else np.empty((0, 2)))

    # Deadline-miss vertical lines: add new ones, prune those scrolled off.
    for t in list(miss_times):
        if t >= t_lo and t not in drawn_miss_lines:
            drawn_miss_lines[t] = ax.axvline(t, color="#ff7f0e", lw=1.2, alpha=0.8)
    for t in list(drawn_miss_lines):
        if t < t_lo:
            drawn_miss_lines.pop(t).remove()

    status = (
        f"t = {t_now:7.2f} s\n"
        f"elevator = {elevator[-1]:+.3f}\n"
        f"last flags = 0x{state['last_flags']:X}\n"
        f"deadline misses = {state['misses']}\n"
        f"fault ticks = {len(fault_pts)}"
    )
    if not state["running"]:
        status += "\n[stream ended]"
    status_text.set_text(status)

    return line_elev, faults_scatter, status_text


def main():
    if sys.stdin.isatty():
        sys.exit("No piped input. Run:  ./bin/VotingSystem")

    threading.Thread(
        target=reader, args=(sys.stdin,), daemon=True
    ).start()  # Spawn thread

    # Animation function setup
    anim = FuncAnimation(
        fig, update, interval=REDRAW_MS, blit=False, cache_frame_data=False
    )

    # Options for plotter
    ax.legend(loc="upper right", fontsize=9)
    plt.tight_layout()

    plt.show()  # Display plot


if __name__ == "__main__":
    main()
