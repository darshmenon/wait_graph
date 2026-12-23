"""python3 -m wait_graph frames.jsonl [--map file.map] [--t N] [--svg out.svg]"""
import argparse
import sys

from wait_graph.graph import explain, first_deadlock, load_frames, load_map, svg


def main(argv=None):
    ap = argparse.ArgumentParser(prog='wait_graph')
    ap.add_argument('frames')
    ap.add_argument('--map')
    ap.add_argument('--t', type=int, help='frame with this t (default: first deadlock, else last)')
    ap.add_argument('--svg')
    a = ap.parse_args(argv)
    frames = load_frames(a.frames)
    free = load_map(a.map) if a.map else None
    if a.t is not None:
        fr = next((f for f in frames if f.get('t') == a.t), None)
        if fr is None:
            print(f'no frame with t={a.t}', file=sys.stderr)
            return 2
    else:
        fr = first_deadlock(frames, free) or frames[-1]
    print(explain(fr, free))
    if a.svg:
        with open(a.svg, 'w') as f:
            f.write(svg(fr, free))
        print('wrote', a.svg)
    return 0


if __name__ == '__main__':
    sys.exit(main())
