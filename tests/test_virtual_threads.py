"""Tests of the MULTI VIRTUAL THREAD model.  Run:  python3 -m unittest tests.test_virtual_threads -v

RED until sysmodel/models/virtual_threads.py is written.
"""
import unittest

from sysmodel.checks import check_model_invariants
from sysmodel.config import SimConfig
from sysmodel.models.reference import ReferenceServer
from sysmodel.models.virtual_threads import VirtualThreadServer
from sysmodel.runner import run_once

from .support import APPROX, assert_same_results, scripted


class VirtualThreadTest(unittest.TestCase):
    def test_basic_invariants(self):
        check_model_invariants(VirtualThreadServer)

    def test_cpu_slots_equal_cores(self):
        row = run_once(VirtualThreadServer, SimConfig(cores=3, duration=2000.0, warmup=0.0))
        self.assertEqual(row["cpu_slots"], 3)

    def test_carriers_work_in_parallel(self):
        r = scripted(VirtualThreadServer, [(1.0, 100.0, 0.0), (1.0, 100.0, 0.0), (2.0, 100.0, 0.0)], cores=2)
        self.assertAlmostEqual(r[0].t_done, 101.0, delta=APPROX)
        self.assertAlmostEqual(r[1].t_done, 101.0, delta=APPROX)
        self.assertAlmostEqual(r[2].t_cpu_start, 101.0, delta=APPROX)

    def test_parked_thread_gives_its_carrier_back(self):
        # r0 and r1 sit in the database for 1000; r2 needs the CPU and must not wait for them
        r = scripted(VirtualThreadServer, [(1.0, 1.0, 1000.0), (1.0, 1.0, 1000.0), (5.0, 1.0, 0.0)], cores=1)
        self.assertAlmostEqual(r[2].t_done, 6.0, delta=APPROX)   # carrier was free at t=5

    def test_no_limit_on_threads_even_if_thread_limit_is_tiny(self):
        # thread_limit belongs to the kernel-thread model only; here it must be ignored
        specs = [(1.0 + 0.1 * i, 1.0, 5000.0) for i in range(300)]
        r = scripted(VirtualThreadServer, specs, thread_limit=1)
        self.assertTrue(all(q.status == "DONE" for q in r))

    def test_park_cost_is_paid_once_per_request(self):
        r = scripted(VirtualThreadServer, [(1.0, 10.0, 0.0)], park_cost=2.0)
        self.assertAlmostEqual(r[0].response_time, 12.0, delta=APPROX)

    def test_queue_limit_counts_requests_waiting_for_a_carrier(self):
        r = scripted(VirtualThreadServer,
                     [(1.0, 100.0, 0.0), (2.0, 10.0, 0.0), (3.0, 10.0, 0.0)], cores=1, queue_limit=1)
        self.assertEqual([q.status for q in r], ["DONE", "DONE", "REJECTED"])

    def test_huge_io_keeps_many_requests_in_system_but_cpu_stays_calm(self):
        cfg = SimConfig(duration=40_000.0, warmup=10_000.0, arrival_rate=0.05, io_mean=2000.0,
                        timeout=20_000.0, cooldown=20_000.0)
        row = run_once(VirtualThreadServer, cfg)
        self.assertGreater(row["mean_in_system"], 60)           # Little: about 0.05 * 2000 = 100
        self.assertLess(row["cpu_utilization"], 0.3)            # 0.05 * 5 / 2 cores = 0.125
        self.assertEqual(row["n_rejected"], 0)

    def test_one_core_and_no_park_cost_equals_the_event_loop(self):
        for cfg in (SimConfig(duration=20_000.0, arrival_rate=0.1, cores=1, park_cost=0.0),
                    SimConfig(duration=20_000.0, arrival_rate=0.3, cores=1, park_cost=0.0, queue_limit=4)):
            assert_same_results(run_once(VirtualThreadServer, cfg), run_once(ReferenceServer, cfg))


if __name__ == "__main__":
    unittest.main()
