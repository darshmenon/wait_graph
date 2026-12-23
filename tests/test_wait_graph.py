import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, ROOT)
from wait_graph.__main__ import main  # noqa: E402
from wait_graph.graph import (explain, find_cycles, first_deadlock, load_frames,  # noqa: E402
                              load_map, svg, wait_edges)

SAMPLE = os.path.join(ROOT, 'sample', 'deadlock.jsonl')
MAP = os.path.join(ROOT, 'sample', 'room.map')


def robot(i, x, y, goal, state='waiting'):
    return {'id': i, 'x': x, 'y': y, 'goal': list(goal), 'idle_ticks': 6, 'state': state}


class TestWaitGraph(unittest.TestCase):
    def test_head_on_pair_in_a_corridor_is_a_two_cycle(self):
        free = {(x, 0) for x in range(5)}
        fr = {'t': 0, 'robots': [robot(0, 1, 0, (3, 0)), robot(1, 2, 0, (0, 0))]}
        edges = wait_edges(fr, free)
        self.assertEqual(edges, {0: [1], 1: [0]})
        self.assertEqual(find_cycles(edges), [[0, 1]])

    def test_free_wanted_cell_means_not_blocked(self):
        fr = {'t': 0, 'robots': [robot(0, 1, 1, (3, 3)), robot(1, 2, 1, (2, 1))]}
        self.assertEqual(wait_edges(fr), {})   # open grid: (1,2) is also closer

    def test_recently_moving_robot_is_not_blocked(self):
        free = {(x, 0) for x in range(5)}
        fr = {'t': 0, 'robots': [robot(0, 1, 0, (3, 0)), robot(1, 2, 0, (0, 0))]}
        fr['robots'][0]['idle_ticks'] = 1
        self.assertEqual(wait_edges(fr, free), {1: [0]})

    def test_arrived_robot_wants_nothing(self):
        fr = {'t': 0, 'robots': [robot(0, 1, 0, (1, 0), 'at_goal'), robot(1, 2, 0, (0, 0))]}
        self.assertNotIn(0, wait_edges(fr, {(x, 0) for x in range(4)}))

    def test_sample_rotation_cycle_and_chain(self):
        frames, free = load_frames(SAMPLE), load_map(MAP)
        self.assertEqual(find_cycles(wait_edges(frames[0], free)), [])
        fr = first_deadlock(frames, free)
        self.assertEqual(fr['t'], 2)
        text = explain(fr, free)
        self.assertIn('DEADLOCK: 0 -> 1 -> 2 -> 3 -> 0', text)
        self.assertIn('robot 4 is held up by chain 4 -> 1 -> 2 -> 3 -> 0', text)

    def test_cycles_are_not_reported_twice(self):
        edges = {0: [1], 1: [2], 2: [0]}
        self.assertEqual(find_cycles(edges), [[0, 1, 2]])

    def test_svg_has_a_red_edge_per_cycle_edge(self):
        frames, free = load_frames(SAMPLE), load_map(MAP)
        s = svg(frames[1], free)
        self.assertEqual(s.count('#c0392b'), 4)
        self.assertTrue(s.startswith('<svg'))

    def test_cli(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(main([SAMPLE, '--map', MAP]), 0)
        self.assertIn('DEADLOCK', buf.getvalue())
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([SAMPLE, '--t', '99']), 2)


if __name__ == '__main__':
    unittest.main()
