"""Tests of the shared core (sysmodel/).

Run from the framework root:
    python3 -m unittest tests.test_core -v

Three kinds of evidence that the core is right:
  1. Bookkeeping tests   (same seed -> same workload, nothing lost, time-weighted maths)
  2. Textbook formulas   (the reference server IS an M/M/1 or M/M/1/K queue when io_mean = 0)
  3. General laws        (Little's law, answers never faster than the work they need)
"""
import math
import random
import unittest

from sysmodel.checks import check_model_invariants
from sysmodel.config import SimConfig
from sysmodel.metrics import TimeWeighted, mean_ci95, percentile
from sysmodel.models.reference import ReferenceServer
from sysmodel.runner import aggregate, run_once, run_replications
from sysmodel.workload import DONE, REJECTED, generate_requests


class WorkloadTest(unittest.TestCase):
    def test_same_seed_same_workload(self):
        cfg = SimConfig(seed=7)
        a, b = generate_requests(cfg), generate_requests(cfg)
        self.assertEqual([(r.t_arrival, r.cpu_time, r.io_time) for r in a],
                         [(r.t_arrival, r.cpu_time, r.io_time) for r in b])

    def test_different_seed_different_workload(self):
        a = generate_requests(SimConfig(seed=1))
        b = generate_requests(SimConfig(seed=2))
        self.assertNotEqual([r.t_arrival for r in a[:20]], [r.t_arrival for r in b[:20]])

    def test_arrivals_sorted_and_inside_duration(self):
        cfg = SimConfig(seed=3)
        reqs = generate_requests(cfg)
        ts = [r.t_arrival for r in reqs]
        self.assertEqual(ts, sorted(ts))
        self.assertTrue(0 < ts[0] and ts[-1] < cfg.duration)
        self.assertEqual([r.req_id for r in reqs], list(range(len(reqs))))

    def test_streams_are_independent(self):
        # Changing io_mean or cpu_mean must not move the arrival times.
        base = SimConfig(seed=5)
        arr = [r.t_arrival for r in generate_requests(base)]
        self.assertEqual(arr, [r.t_arrival for r in generate_requests(base.with_(io_mean=500.0))])
        self.assertEqual(arr, [r.t_arrival for r in generate_requests(base.with_(cpu_mean=1.0))])

    def test_workload_statistics(self):
        cfg = SimConfig(seed=11, duration=400_000.0, warmup=0.0, arrival_rate=0.25, cpu_mean=4.0, io_mean=30.0)
        reqs = generate_requests(cfg)
        gaps = [b.t_arrival - a.t_arrival for a, b in zip(reqs, reqs[1:])]
        self.assertAlmostEqual(sum(gaps) / len(gaps), 1 / 0.25, delta=0.05 * 4)
        self.assertAlmostEqual(sum(r.cpu_time for r in reqs) / len(reqs), 4.0, delta=0.2)
        self.assertAlmostEqual(sum(r.io_time for r in reqs) / len(reqs), 30.0, delta=1.5)

    def test_const_distribution_and_zero_io(self):
        cfg = SimConfig(seed=1, cpu_dist="const", io_dist="const", io_mean=0.0)
        reqs = generate_requests(cfg)
        self.assertTrue(all(r.cpu_time == cfg.cpu_mean and r.io_time == 0.0 for r in reqs))

    def test_config_validation(self):
        with self.assertRaises(ValueError):
            SimConfig(warmup=50_000.0)           # warmup >= duration
        with self.assertRaises(ValueError):
            SimConfig(cpu_dist="normal")
        self.assertAlmostEqual(SimConfig.for_load(0.7, cores=4, cpu_mean=5.0).cpu_load, 0.7)


class MetricsTest(unittest.TestCase):
    def test_time_weighted_mean(self):
        tw = TimeWeighted(0.0, 10.0)
        tw.update(4.0, 2.0)               # 0 for 4 units, then 2 for 6 units
        self.assertAlmostEqual(tw.mean(), 1.2)
        self.assertEqual(tw.max, 2.0)

    def test_time_weighted_only_counts_window(self):
        tw = TimeWeighted(5.0, 10.0)
        tw.update(2.0, 3.0)               # value 3 from t=2; window starts at 5
        tw.update(8.0, 1.0)               # 3 for [5,8), then 1 for [8,10)
        self.assertAlmostEqual(tw.mean(), (3 * 3 + 1 * 2) / 5)

    def test_time_weighted_rejects_backwards_time(self):
        tw = TimeWeighted(0.0, 10.0)
        tw.update(5.0, 1.0)
        with self.assertRaises(ValueError):
            tw.update(4.0, 2.0)

    def test_percentile(self):
        v = [1.0, 2.0, 3.0, 4.0, 5.0]
        self.assertEqual(percentile(v, 0), 1.0)
        self.assertEqual(percentile(v, 50), 3.0)
        self.assertEqual(percentile(v, 100), 5.0)
        self.assertAlmostEqual(percentile(v, 25), 2.0)
        self.assertTrue(math.isnan(percentile([], 50)))

    def test_ci95(self):
        m, hw = mean_ci95([10.0, 12.0, 14.0])        # mean 12, sd 2, t(2)=4.303
        self.assertAlmostEqual(m, 12.0)
        self.assertAlmostEqual(hw, 4.303 * 2 / math.sqrt(3), places=3)
        self.assertTrue(math.isnan(mean_ci95([5.0])[1]))


class RunnerTest(unittest.TestCase):
    def test_deterministic(self):
        cfg = SimConfig(seed=4, arrival_rate=0.15)
        a, b = run_once(ReferenceServer, cfg), run_once(ReferenceServer, cfg)
        for k in a:
            if k != "wall_time_s":
                self.assertEqual(a[k], b[k], k)

    def test_same_workload_for_same_seed_across_runs(self):
        cfg = SimConfig(seed=9)
        r1 = run_once(ReferenceServer, cfg, keep_requests=True)["_requests"]
        r2 = run_once(ReferenceServer, cfg, keep_requests=True)["_requests"]
        self.assertEqual([(r.t_arrival, r.cpu_time, r.io_time) for r in r1],
                         [(r.t_arrival, r.cpu_time, r.io_time) for r in r2])

    def test_invariants_of_reference_server(self):
        check_model_invariants(ReferenceServer)

    def test_every_request_answered_once_when_stable(self):
        cfg = SimConfig(seed=2, arrival_rate=0.1, io_mean=20.0)
        row = run_once(ReferenceServer, cfg, keep_requests=True)
        self.assertEqual(row["n_unfinished"], 0)
        self.assertTrue(all(r.status == DONE for r in row["_requests"]))

    def test_overload_leaves_unfinished_work(self):
        # lambda * cpu = 1.0 on one CPU (the reference server has 1): the queue grows without bound.
        cfg = SimConfig(seed=2, arrival_rate=0.4, cpu_mean=5.0, duration=20_000.0, warmup=2_000.0)
        row = run_once(ReferenceServer, cfg)
        self.assertGreater(row["n_unfinished"] + row["n_late"], 0)

    def test_aggregate_over_seeds(self):
        rows = run_replications(ReferenceServer, SimConfig(arrival_rate=0.1, io_mean=0.0), seeds=range(1, 6))
        agg = aggregate(rows, ["resp_mean"])
        self.assertEqual(len(rows), 5)
        self.assertGreater(agg["resp_mean_ci95"], 0)


class TextbookFormulaTest(unittest.TestCase):
    """io_mean = 0 turns the reference server into a classic queue with a known exact answer."""

    def _average(self, cfg, seeds, key):
        rows = run_replications(ReferenceServer, cfg, seeds)
        return sum(r[key] for r in rows) / len(rows)

    def test_mm1(self):
        # lambda = 0.1, mu = 1/5 = 0.2  ->  rho = 0.5
        lam, mu = 0.1, 0.2
        cfg = SimConfig(arrival_rate=lam, cpu_mean=5.0, io_mean=0.0, duration=150_000.0, warmup=10_000.0)
        seeds = range(1, 7)
        rho = lam / mu
        self.assertAlmostEqual(self._average(cfg, seeds, "resp_mean"), 1 / (mu - lam), delta=0.05 * 10)
        self.assertAlmostEqual(self._average(cfg, seeds, "wait_mean"), rho / (mu - lam), delta=0.05 * 5)
        self.assertAlmostEqual(self._average(cfg, seeds, "cpu_utilization"), rho, delta=0.02)
        self.assertAlmostEqual(self._average(cfg, seeds, "mean_waiting"), rho ** 2 / (1 - rho), delta=0.04)
        self.assertAlmostEqual(self._average(cfg, seeds, "mean_in_system"), rho / (1 - rho), delta=0.07)

    def test_mm1_high_load(self):
        lam, mu = 0.16, 0.2     # rho = 0.8 -> W = 25
        cfg = SimConfig(arrival_rate=lam, cpu_mean=5.0, io_mean=0.0, duration=300_000.0, warmup=20_000.0)
        w = self._average(cfg, range(1, 7), "resp_mean")
        self.assertAlmostEqual(w, 1 / (mu - lam), delta=0.08 * 25)

    def test_mm1k_blocking_probability(self):
        # queue_limit = 2 waiting + 1 in service  ->  K = 3.   P_block = (1-rho) rho^K / (1 - rho^(K+1))
        lam, mu, K = 0.16, 0.2, 3
        rho = lam / mu
        expected = (1 - rho) * rho ** K / (1 - rho ** (K + 1))
        cfg = SimConfig(arrival_rate=lam, cpu_mean=5.0, io_mean=0.0, queue_limit=K - 1,
                        duration=250_000.0, warmup=10_000.0)
        got = self._average(cfg, range(1, 7), "reject_rate")
        self.assertAlmostEqual(got, expected, delta=0.015)

    def test_nonblocking_io_adds_exactly_io_time(self):
        # The CPU queue does not care about I/O: W(io) = W(no io) + mean io time.
        base = SimConfig(arrival_rate=0.1, cpu_mean=5.0, duration=150_000.0, warmup=10_000.0)
        w0 = self._average(base.with_(io_mean=0.0), range(1, 5), "resp_mean")
        w1 = self._average(base.with_(io_mean=40.0), range(1, 5), "resp_mean")
        self.assertAlmostEqual(w1 - w0, 40.0, delta=2.0)

    def test_littles_law_with_io(self):
        cfg = SimConfig(arrival_rate=0.12, cpu_mean=5.0, io_mean=60.0, duration=150_000.0, warmup=10_000.0)
        for row in run_replications(ReferenceServer, cfg, range(1, 4)):
            little = row["throughput_per_s"] / 1000.0 * row["resp_mean"]
            self.assertAlmostEqual(row["mean_in_system"], little, delta=0.05 * little)


class GuardTest(unittest.TestCase):
    def test_double_answer_is_caught(self):
        class Bad(ReferenceServer):
            NAME = "bad_double"

            def on_io_done(self, req):
                self.respond(req)
                self.respond(req)

        with self.assertRaises(RuntimeError):
            run_once(Bad, SimConfig(arrival_rate=0.1, duration=5_000.0, warmup=0.0))

    def test_scheduling_into_the_past_is_caught(self):
        class Bad(ReferenceServer):
            NAME = "bad_past"

            def on_cpu_done(self, req):
                self.schedule_self(-1.0, "X")

        with self.assertRaises(ValueError):
            run_once(Bad, SimConfig(arrival_rate=0.1, duration=5_000.0, warmup=0.0))

    def test_too_many_busy_cpus_is_caught(self):
        class Bad(ReferenceServer):
            NAME = "bad_cpu"

            def on_request(self, req):
                self.set_cpu_busy(99)

        with self.assertRaises(ValueError):
            run_once(Bad, SimConfig(arrival_rate=0.1, duration=5_000.0, warmup=0.0))


if __name__ == "__main__":
    unittest.main()
