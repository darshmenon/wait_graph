"""Wait-for graph for grid robots stuck in a lifelong planner. No dependencies.

A frame is one line of fleet_pulse JSON lines: {"t", "robots": [{"id", "x", "y",
"goal": [x, y], "state", ...}]}. A robot that has arrived (state at_goal) or
stands on its goal has no wishes. Every other robot wants the neighbouring cells
that are closer to its goal (shortest-path distance on the map, or Manhattan
distance on an open grid when no map is given). If every wanted cell holds
another robot, it waits for those robots: edge a -> b. A robot with a free
wanted cell is not blocked, even if it is waiting for other reasons.

deadlock = a cycle of blocked robots. They cannot all move forward by waiting;
only a robot stepping aside (not toward its goal) or a swap rule can break it.
Only robots that have been idle for at least MIN_IDLE ticks count as blocked: a
robot that can still sidestep and keeps moving is not stuck, and without this
rule an ordinary busy fleet shows cycles in most frames.
Moves are 4-connected, as in the grid sims this was written for.
"""
import json
from collections import deque

MIN_IDLE = 5
MOVES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def load_frames(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_map(path):
    """Read a MAPF .map file; returns the set of free cells."""
    with open(path) as f:
        lines = f.read().splitlines()
    rows = lines[lines.index('map') + 1:]
    return {(x, y) for y, r in enumerate(rows) for x, c in enumerate(r) if c == '.'}


def _dist_fn(free):
    cache = {}

    def dist(goal):
        if free is None:
            return None
        if goal not in cache:
            d, q = {goal: 0}, deque([goal])
            while q:
                c = q.popleft()
                for dx, dy in MOVES:
                    n = (c[0] + dx, c[1] + dy)
                    if n in free and n not in d:
                        d[n] = d[c] + 1
                        q.append(n)
            cache[goal] = d
        return cache[goal]
    return dist


def wait_edges(frame, free=None, min_idle=MIN_IDLE):
    """Return {robot id: sorted list of robot ids it waits for}, blocked robots only."""
    robots = frame['robots']
    at = {(r['x'], r['y']): r['id'] for r in robots}
    dist = _dist_fn(free)
    edges = {}
    for r in robots:
        here, goal = (r['x'], r['y']), tuple(r['goal'])
        if r['state'] == 'at_goal' or here == goal or r.get('idle_ticks', 0) < min_idle:
            continue
        d = dist(goal)
        if d is None:
            def cost(c):
                return abs(c[0] - goal[0]) + abs(c[1] - goal[1])
            ok = lambda c: True  # noqa: E731
        else:
            cost = d.get
            ok = lambda c: c in d  # noqa: E731
        wanted = [(here[0] + dx, here[1] + dy) for dx, dy in MOVES]
        wanted = [c for c in wanted if ok(c) and (free is None or c in free)
                  and cost(c) < cost(here)]
        if wanted and all(c in at for c in wanted):
            edges[r['id']] = sorted({at[c] for c in wanted})
    return edges


def find_cycles(edges):
    """Elementary cycles found by DFS, each as a list of ids, smallest id first."""
    found, seen_keys = [], set()

    def walk(start, node, path):
        for nxt in edges.get(node, []):
            if nxt == start:
                key = tuple(path)
                if key not in seen_keys:
                    seen_keys.add(key)
                    found.append(list(path))
            elif nxt > start and nxt not in path:
                walk(start, nxt, path + [nxt])
    for s in sorted(edges):
        walk(s, s, [s])
    return found


def chains(edges, cycles):
    """Blocked robots outside every cycle, each with the robot id chain it hangs on."""
    in_cycle = {i for c in cycles for i in c}
    out = {}
    for a in sorted(edges):
        if a in in_cycle:
            continue
        path, cur = [a], a
        while cur in edges and len(path) <= len(edges):
            nxt = next((b for b in edges[cur] if b not in path), None)
            if nxt is None:
                break
            path.append(nxt)
            cur = nxt
        out[a] = path
    return out


def explain(frame, free=None):
    """Plain-text report for one frame."""
    edges = wait_edges(frame, free)
    cycles = find_cycles(edges)
    lines = [f"t={frame.get('t')}: {len(edges)} blocked robot(s), {len(cycles)} deadlock cycle(s)"]
    for a in sorted(edges):
        lines.append(f"  robot {a} waits for {', '.join(map(str, edges[a]))}")
    for c in cycles:
        lines.append('  DEADLOCK: ' + ' -> '.join(map(str, c + [c[0]])))
    for a, path in chains(edges, cycles).items():
        lines.append(f"  robot {a} is held up by chain {' -> '.join(map(str, path))}")
    if not edges:
        lines.append('  nobody is blocked')
    return '\n'.join(lines)


def first_deadlock(frames, free=None):
    """First frame that has a cycle, or None."""
    for fr in frames:
        if find_cycles(wait_edges(fr, free)):
            return fr
    return None


def svg(frame, free=None, size=360):
    """Circle-layout SVG of the wait-for graph; cycle edges are red."""
    import math
    edges = wait_edges(frame, free)
    cycles = find_cycles(edges)
    hot = {(c[i], c[(i + 1) % len(c)]) for c in cycles for i in range(len(c))}
    ids = sorted({r['id'] for r in frame['robots']})
    mid, rad = size / 2, size / 2 - 40
    pos = {i: (mid + rad * math.cos(2 * math.pi * k / len(ids) - math.pi / 2),
               mid + rad * math.sin(2 * math.pi * k / len(ids) - math.pi / 2))
           for k, i in enumerate(ids)}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
           f'viewBox="0 0 {size} {size}">',
           '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" '
           'orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="context-stroke"/></marker></defs>']
    for a, bs in edges.items():
        for b in bs:
            (x1, y1), (x2, y2) = pos[a], pos[b]
            dx, dy = x2 - x1, y2 - y1
            n = math.hypot(dx, dy) or 1
            x1, y1, x2, y2 = (x1 + dx / n * 16, y1 + dy / n * 16, x2 - dx / n * 18, y2 - dy / n * 18)
            col = '#c0392b' if (a, b) in hot else '#7f8c8d'
            out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                       f'stroke="{col}" stroke-width="2" marker-end="url(#a)"/>')
    for i, (x, y) in pos.items():
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="15" fill="#ecf0f1" stroke="#34495e"/>'
                   f'<text x="{x:.1f}" y="{y + 4:.1f}" text-anchor="middle" '
                   f'font-family="sans-serif" font-size="12">{i}</text>')
    out.append('</svg>')
    return '\n'.join(out)
