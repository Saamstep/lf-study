#!/usr/bin/env bash
#
# Run the voting system and pipe its CSV telemetry into the live plotter.

./bin/VotingSystem | uv run plotter/plot_elevator.py
