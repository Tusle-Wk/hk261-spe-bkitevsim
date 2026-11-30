"""Tests of the MULTI KERNEL THREAD model.  Run:  python3 -m unittest tests.test_kernel_threads -v

RED until sysmodel/models/kernel_threads.py is written.
"""
import unittest

from sysmodel.checks import check_model_invariants
from sysmodel.config import SimConfig
from sysmodel.metrics import mean_ci95
from sysmodel.models.kernel_threads import KernelThreadServer
from sysmodel.runner import run_once

from .support import APPROX, scripted


class KernelThreadTest(unittest.TestCase):
    def test_basic_invariants(self):
        check_model_invariants(KernelThreadServer)

    def test_cpu_slots_equal_cores(self):
        row = run_once(KernelThreadServer, SimConfig(cores=3, duration=2000.0, warmup=0.0))
        self.assertEqual(row["cpu_slots"], 3)

    def test_threads_use_all_cores_in_parallel(self):
        # two bursts of 100 at the same time on 2 cores finish together; a third waits for a core
        r = scripted(KernelThreadServer, [(1.0, 100.0, 0.0), (1.0, 100.0, 0.0), (2.0, 100.0, 0.0)], cores=2)
        self.assertAlmostEqual(r[0].t_done, 101.0, delta=APPROX)
        self.assertAlmostEqual(r[1].t_done, 101.0, delta=APPROX)
        self.assertAlmostEqual(r[2].t_cpu_start, 101.0, delta=APPROX)

    def test_thread_is_held_during_io(self):
        # thread_limit=1: r1 cannot even start until r0 has finished its I/O, although cores are idle
        r = scripted(KernelThreadServer, [(1.0, 10.0, 100.0), (2.0, 10.0, 100.0)], thread_limit=1, cores=2)
        self.assertAlmostEqual(r[0].t_done, 111.0, delta=APPROX)
        self.assertAlmostEqual(r[1].t_cpu_start, 111.0, delta=APPROX)
        self.assertAlmostEqual(r[1].t_done, 221.0, delta=APPROX)

    def test_second_thread_lets_io_overlap(self):
        r = scripted(KernelThreadServer, [(1.0, 10.0, 100.0), (2.0, 10.0, 100.0)], thread_limit=2, cores=1)
        self.assertAlmostEqual(r[1].t_cpu_start, 11.0, delta=APPROX)      # core is free after r0's CPU
        self.assertAlmostEqual(r[1].t_done, 121.0, delta=APPROX)

    def test_threads_run_out_before_cores_do(self):
        # 3 requests, 2 threads, 4 cores: the third waits for a THREAD (freed at t=111)
        r = scripted(KernelThreadServer, [(1.0, 10.0, 100.0)] * 3, thread_limit=2, cores=4)
        self.assertAlmostEqual(r[2].t_cpu_start, 111.0, delta=APPROX)

    def test_context_switch_cost_is_paid_once_per_cpu_burst(self):
        r = scripted(KernelThreadServer, [(1.0, 10.0, 0.0)], ctx_switch_cost=2.0)
        self.assertAlmostEqual(r[0].response_time, 12.0, delta=APPROX)

    def test_queue_limit_counts_both_waiting_lines(self):
        # thread_limit=1, queue_limit=1: r0 running, r1 waits for the thread, r2 is rejected
        r = scripted(KernelThreadServer, [(1.0, 10.0, 100.0), (2.0, 10.0, 100.0), (3.0, 10.0, 100.0)],
                     thread_limit=1, queue_limit=1)
        self.assertEqual([q.status for q in r], ["DONE", "DONE", "REJECTED"])

    def test_queue_limit_also_counts_requests_waiting_for_a_core(self):
        # plenty of threads, one core, queue_limit=1: r0 computes, r1 has a thread but waits for the core,
        # r2 finds the waiting line full -> rejected
        r = scripted(KernelThreadServer, [(1.0, 100.0, 0.0), (2.0, 10.0, 0.0), (3.0, 10.0, 0.0)],
                     thread_limit=50, cores=1, queue_limit=1)
        self.assertEqual([q.status for q in r], ["DONE", "DONE", "REJECTED"])

    def test_waiting_requests_are_served_in_arrival_order(self):
        r = scripted(KernelThreadServer, [(1.0, 10.0, 50.0), (2.0, 10.0, 50.0), (3.0, 10.0, 50.0), (4.0, 10.0, 50.0)],
                     thread_limit=1)
        starts = [q.t_cpu_start for q in r]
        self.assertEqual(starts, sorted(starts))

    def test_one_thread_matches_the_mg1_formula(self):
        # thread_limit=1, no switch cost: one request at a time, service S = cpu + io  ->  M/G/1.
        # Pollaczek-Khinchine:  W = E[S] + lambda*E[S^2] / (2*(1-rho)).
        cfg = SimConfig(duration=300_000.0, warmup=20_000.0, arrival_rate=0.02, cpu_mean=5.0, io_mean=20.0,
                        thread_limit=1, ctx_switch_cost=0.0, timeout=50_000.0, cooldown=50_000.0)
        es = cfg.cpu_mean + cfg.io_mean
        es2 = cfg.cpu_mean ** 2 + cfg.io_mean ** 2 + es ** 2          # E[(X+Y)^2] for independent exponentials
        rho = cfg.arrival_rate * es
        theory = es + cfg.arrival_rate * es2 / (2 * (1 - rho))
        sim, _ = mean_ci95(run_once(KernelThreadServer, cfg.with_(seed=s))["resp_mean"] for s in range(1, 7))
        self.assertLess(abs(sim - theory) / theory, 0.08, f"simulated {sim:.2f} vs theory {theory:.2f}")


if __name__ == "__main__":
    unittest.main()
