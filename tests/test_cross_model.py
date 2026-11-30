"""Tests that compare the three mechanisms with each other.  They only make sense when ALL three
models are written.   Run:  python3 -m unittest tests.test_cross_model -v

Each test states a relation that must hold if the models are built the way docs/DECISIONS.md section 11
describes. A failure here means one of the models is wrong, or the decision table itself needs to change
(talk to the person who owns the core before changing a test).
"""
import unittest

from sysmodel.config import SimConfig
from sysmodel.models.event_loop import EventLoopServer
from sysmodel.models.kernel_threads import KernelThreadServer
from sysmodel.models.reference import ReferenceServer
from sysmodel.models.virtual_threads import VirtualThreadServer
from sysmodel.runner import run_once

from .support import assert_same_results

MODELS = (EventLoopServer, KernelThreadServer, VirtualThreadServer)


class CrossModelTest(unittest.TestCase):
    def test_every_model_gets_the_same_requests(self):
        cfg = SimConfig(duration=10_000.0, arrival_rate=0.1)
        rows = [run_once(m, cfg) for m in MODELS]
        self.assertEqual(len({r["n_measured"] for r in rows}), 1)

    def test_models_have_different_names(self):
        self.assertEqual(len({m.NAME for m in MODELS}), 3)

    def test_kernel_threads_with_no_limits_and_one_core_equal_the_event_loop(self):
        cfg = SimConfig(duration=20_000.0, arrival_rate=0.1, cores=1, thread_limit=10 ** 6, ctx_switch_cost=0.0)
        assert_same_results(run_once(KernelThreadServer, cfg), run_once(EventLoopServer, cfg))

    def test_cpu_heavy_load_event_loop_cannot_use_second_core(self):
        # demand = 0.3 * 5 = 1.5 cores: more than the single event-loop thread can give, fine for 2 cores
        cfg = SimConfig(duration=30_000.0, arrival_rate=0.3, io_mean=5.0, seed=3)
        loop, kernel, virtual = (run_once(m, cfg) for m in MODELS)
        self.assertGreater(loop["resp_mean"], 5 * virtual["resp_mean"])
        self.assertGreater(loop["resp_mean"], 5 * kernel["resp_mean"])

    def test_io_heavy_load_small_thread_pool_is_the_bottleneck(self):
        # 0.12 * 500 = 60 requests inside the database on average, but only 16 threads
        cfg = SimConfig(duration=30_000.0, arrival_rate=0.12, io_mean=500.0, thread_limit=16, seed=3)
        loop, kernel, virtual = (run_once(m, cfg) for m in MODELS)
        self.assertGreater(kernel["resp_mean"], 3 * virtual["resp_mean"])
        self.assertGreater(kernel["resp_mean"], 3 * loop["resp_mean"])

    def test_light_load_all_mechanisms_are_close(self):
        cfg = SimConfig(duration=40_000.0, arrival_rate=0.02, io_mean=50.0, seed=3)
        means = [run_once(m, cfg)["resp_mean"] for m in MODELS]
        self.assertLess(max(means) / min(means), 1.2)


if __name__ == "__main__":
    unittest.main()
