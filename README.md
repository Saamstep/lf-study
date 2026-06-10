# Lingua Franca Study

A triplex fly-by-wire voting system in Lingua Franca, modeled after the F-8C Digital
Fly-By-Wire backup control system. 

## Dependencies

- **Lingua Franca compiler (`lfc`)** and the **`lingo`** package manager — see the
  [installation guide](https://www.lf-lang.org/docs/installation/). `lfc` brings the C
  runtime (reactor-c).
- **The RTI** (Run-Time Infrastructure) on your `PATH` — required only for the federated
  run. This should be installed from the LF installer above.
- **A C toolchain** — `cc`/`clang` and `cmake` (used by the generated C build).
- **[`uv`](https://docs.astral.sh/uv/)** — runs the Python plotter. It resolves the
  plotter's dependencies (matplotlib, numpy, pandas) automatically from
  `plotter/pyproject.toml` on first run; no manual `pip install` needed. uv was used 
  here for convinience of accessing a python binary.

## Getting Started

Two top-level forms share the reactors in `src/lib/`:

- `src/VotingSystem.lf` — single-process build, for fast iteration and the live demo.
- `src/VotingSystemFederatedDecentralized.lf` — 6-federate build (separate processes),
  with decentralized coordination (`@maxwait` / `@absent_after` / `tardy`).

### Single-process

```bash
lfc src/VotingSystem.lf      # builds ./bin/VotingSystem
./run.sh                     # runs it and pipes CSV telemetry into the live plotter
```

### Federated (Decentralized)

```bash
lfc src/VotingSystemFederatedDecentralized.lf   # builds fed-gen/.../bin
./run-federated.sh                              # launches the RTI + all 6 federates
```

`run-federated.sh` runs the keyboard federate in the foreground so it owns `/dev/tty`,
and pipes the Actuator's CSV into the plotter. Make sure the RTI is on your `PATH` first.

## References

- https://www.lf-lang.org/docs/installation/
- https://www.lf-lang.org/blog/lingo/

# Program Controls

**NOTE** Ensure you are focused on the terminal window to register commands.

| Key(s) | Action | What it changes | Reactor | Step / clamp |
|---|---|---|---|---|
| `w` / ↑ | Pitch command **up** (+0.1) | The pilot signal itself | `Sidestick` | — |
| `s` / ↓ | Pitch command **down** (−0.1) | The pilot signal itself | `Sidestick` | — |
| `z` | **Center** the stick (command = 0) | The pilot signal itself | `Sidestick` | — |
| `[` / `]` | Lower / raise **mean transport delay** | *Timing* — constant lag (logical) | `DelayModule` | ±5 ms, 0–500 |
| `,` / `.` | Lower / raise **jitter** | *Timing* — random +- spread (logical) | `DelayModule` | ±5 ms, 0–500 |
| `o` / `p` | Lower / raise **voter compute overrun** | *Compute budget* — burns real time (physical) | `FlightComputer` | ±10 ms, 0–300 |
| `q` | Quit | — | — | — |