"""Helpers shared by the model tests.

scripted() runs a model on a hand-written list of requests, so a test can check an
exact timeline (e.g. "the second request must wait until t=110").

    reqs = scripted(MyServer, [(1.0, 10.0, 100.0),    # (arrival, cpu_time, io_time)
                               (2.0, 10.0, 100.0)],
                    thread_limit=1, ctx_switch_cost=0.0)
    assert reqs[1].t_cpu_start >= 111.0

Defaults: no warm-up, no queue limit, no switch cost, so the numbers in a test are exact.
"""
from __future__ import annotations

from typing import List, Sequence, Tuple

from sysmodel.config import SimConfig
from sysmodel.runner import run_once
from sysmodel.workload import Request

APPROX = 1e-6


def scripted(server_cls, specs: Sequence[Tuple[float, float, float]], **cfg_changes) -> List[Request]:
    """Run `server_cls` on requests (arrival, cpu_time, io_time) and return them after the run."""
    params = dict(duration=10_000.0, warmup=0.0, cooldown=10_000.0, arrival_rate=0.01,
                  ctx_switch_cost=0.0, park_cost=0.0, timeout=100_000.0)
    params.update(cfg_changes)
    cfg = SimConfig(**params)
    reqs = [Request(req_id=i, t_arrival=a, cpu_time=c, io_time=io, timeout=cfg.timeout)
            for i, (a, c, io) in enumerate(specs)]
    run_once(server_cls, cfg, requests=reqs)
    return reqs


# Columns that must be IDENTICAL when two models are supposed to behave the same.
SAME_COLUMNS = ("n_measured", "n_ok", "n_late", "n_rejected", "n_unfinished",
                "resp_mean", "resp_p50", "resp_p95", "resp_p99", "wait_mean",
                "cpu_utilization", "mean_waiting", "mean_in_system")


def assert_same_results(row_a, row_b, columns=SAME_COLUMNS, rel=1e-9):
    for k in columns:
        a, b = row_a[k], row_b[k]
        assert abs(a - b) <= rel * max(1.0, abs(a), abs(b)), \
            f"column {k!r} differs: {row_a['model']}={a} vs {row_b['model']}={b}"
