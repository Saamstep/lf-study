#!/usr/bin/env bash

# Run the federated voting system and pipe the Actuator's CSV into the plotter.
#
# Usage:
#   ./run-federated.sh                # decentralized
#
# We run the keyboard federate in the foreground so it owns /dev/tty (the generated
# launcher backgrounds it, so it can't read the keyboard). Build first with `lfc src/<file>.lf`.

set -uo pipefail

NAME=VotingSystemFederatedDecentralized

FED="fed-gen/$NAME/bin"
if [ ! -x "$FED/federate__kbd" ] || [ ! -x "$FED/RTI" ]; then
  echo "error: $FED not built. Run: lfc src/$NAME.lf" >&2
  exit 1
fi

# Left of the pipe shares one foreground group so the keyboard federate can read
# /dev/tty. The Actuator's stdout is the pipe to the plotter; RTI noise -> a log file.
launch() {
  local fid pids=()
  fid=$(openssl rand -hex 24)

  "$FED/RTI" -i "$fid" -n 6 -c init exchanges-per-interval 10 >/tmp/${NAME}_RTI.log 2>&1 &
  local rti=$!
  sleep 1

  local f
  for f in c1 c2 c3 fc act; do
    "$FED/federate__$f" -i "$fid" 2>/dev/null &
    pids+=($!)
  done

  # Kill the whole federation if the user hits Ctrl-C in the keyboard federate.
  trap 'kill "$rti" "${pids[@]}" 2>/dev/null' EXIT INT TERM

  "$FED/federate__kbd" -i "$fid" 2>/dev/null

  kill "$rti" "${pids[@]}" 2>/dev/null
}

launch | uv run plotter/plot_elevator.py
