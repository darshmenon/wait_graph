# wait_graph

Explain why grid robots are stuck. Given telemetry frames (JSON lines with robot cells and goals), it builds the wait-for graph, finds deadlock cycles and prints which robots block each other, as text and optionally as an SVG drawing. Python 3, no dependencies.

A robot that has been idle for at least 5 ticks and whose every step toward its goal is occupied waits for the robots standing there. A cycle of such robots is a deadlock. Robots outside a cycle but held up by it are listed with their chain.

```bash
python3 -m wait_graph sample/deadlock.jsonl --map sample/room.map --svg out.svg
python3 -m pytest -q tests
```

Options: `--map file.map` (MAPF-style map; without it the grid is open and distance is Manhattan), `--t N` for one frame (default: first frame with a deadlock, else the last).

Input is one frame per line: `{"t", "robots": [{"id", "x", "y", "goal": [x, y], "state", "idle_ticks"}]}`, the same layout as the fleet_pulse telemetry format.

Output for the sample:

```
t=2: 5 blocked robot(s), 1 deadlock cycle(s)
  ...
  DEADLOCK: 0 -> 1 -> 2 -> 3 -> 0
  robot 4 is held up by chain 4 -> 1 -> 2 -> 3 -> 0
```

Checked on a hand-made four-robot rotation and on a 150-tick PIBT run of 14 robots on a warehouse grid, which had no deadlock cycles. It has not been run on a real deadlock from a live fleet, and it only sees 4-connected grid moves.

## Install

```bash
pip install git+https://github.com/darshmenon/wait_graph
wait_graph --help
```

## Credits
Inspired by PIBT (priority inheritance with backtracking, Okumura et al.) and the wider multi-agent path finding literature, and by the study of multi-robot deadlock classes (Grover, Liu, Sycara, "The Before, During, and After of Multi-Robot Deadlock", IJRR 2023). The code here is original and does not reuse theirs.
