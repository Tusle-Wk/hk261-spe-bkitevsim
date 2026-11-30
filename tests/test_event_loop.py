"""Tests of the EVENT LOOP model. Owner of the model runs:  python3 -m unittest tests.test_event_loop -v

All tests are RED until sysmodel/models/event_loop.py is written. When they are all green the model is done.
"""
import unittest

from sysmodel.checks import check_model_invariants
from sysmodel.config import SimConfig
from sysmodel.models.event_loop import EventLoopServer
from sysmodel.models.reference import ReferenceServer
from sysmodel.runner import run_once

from .support import APPROX, assert_same_results, scripted


class EventLoopTest(unittest.TestCase):
    def test_basic_invariants(self):
        check_model_invariants(EventLoopServer)

    def test_uses_exactly_one_cpu_even_with_many_cores(self):
        row = run_once(EventLoopServer, SimConfig(cores=8, duration=2000.0, warmup=0.0))
        self.assertEqual(row["cpu_slots"], 1)

    def test_long_cpu_burst_blocks_everybody_behind_it(self):
        # r0 computes for 1000; r1 needs only 1 but must wait although cores=4 (one thread!)
        r = scripted(EventLoopServer, [(1.0, 1000.0, 0.0), (2.0, 1.0, 0.0)], cores=4)
        self.assertAlmostEqual(r[0].t_done, 1001.0, delta=APPROX)
        self.assertAlmostEqual(r[1].t_cpu_start, 1001.0, delta=APPROX)   # waited for r0
        self.assertAlmostEqual(r[1].t_done, 1002.0, delta=APPROX)

    def test_waiting_for_io_does_not_block_the_loop(self):
        # r0 spends 1000 in the database, r1 must be served meanwhile
        r = scripted(EventLoopServer, [(1.0, 1.0, 1000.0), (2.0, 1.0, 0.0)])
        self.assertAlmostEqual(r[1].t_done, 3.0, delta=APPROX)            # not delayed by r0's I/O
        self.assertAlmostEqual(r[0].t_done, 1002.0, delta=APPROX)

    def test_no_limit_on_requests_waiting_for_io(self):
        specs = [(1.0 + 0.1 * i, 1.0, 5000.0) for i in range(300)]
        r = scripted(EventLoopServer, specs)
        self.assertTrue(all(q.status == "DONE" for q in r))
        # 300 requests were in the database at the same time without any rejection

    def test_fifo_order_for_the_cpu(self):
        r = scripted(EventLoopServer, [(1.0, 50.0, 0.0), (2.0, 5.0, 0.0), (3.0, 5.0, 0.0)])
        self.assertLess(r[1].t_cpu_start, r[2].t_cpu_start)

    def test_queue_limit_rejects_only_when_waiting_is_full(self):
        # r0 runs, r1 waits (queue_limit=1), r2 is rejected, r3 arrives after r1 started: accepted
        r = scripted(EventLoopServer,
                     [(1.0, 100.0, 0.0), (2.0, 10.0, 0.0), (3.0, 10.0, 0.0), (105.0, 10.0, 0.0)],
                     queue_limit=1)
        self.assertEqual([q.status for q in r], ["DONE", "DONE", "REJECTED", "DONE"])

    def test_idle_server_never_rejects_even_with_queue_limit_zero(self):
        r = scripted(EventLoopServer, [(1.0, 10.0, 0.0), (50.0, 10.0, 0.0)], queue_limit=0)
        self.assertEqual([q.status for q in r], ["DONE", "DONE"])

    def test_identical_to_the_reference_server(self):
        # The event loop IS the reference model; any difference means a bug in one of them.
        for cfg in (SimConfig(duration=20_000.0, arrival_rate=0.1),
                    SimConfig(duration=20_000.0, arrival_rate=0.3, queue_limit=4),
                    SimConfig(duration=20_000.0, arrival_rate=0.15, io_mean=500.0, seed=7)):
            assert_same_results(run_once(EventLoopServer, cfg), run_once(ReferenceServer, cfg))


if __name__ == "__main__":
    unittest.main()
