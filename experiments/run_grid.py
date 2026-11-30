"""Run the experiments and save ONE csv file (one row = one simulation run).

    python3 -m experiments.run_grid --quick                 # 30 seconds, only to see it works
    python3 -m experiments.run_grid                         # full main grid (DECISIONS.md section 9)
    python3 -m experiments.run_grid --what sensitivity      # sensitivity grid: 600 runs
    python3 -m experiments.run_grid --out results/my.csv --seeds 10

Output default: results/main_grid.csv   (analyze.py reads it)

Owner: Nguyễn Anh Khoa      Reviewer: Lê Thành Nhân
"""
from __future__ import annotations

import argparse
import os
import sys
import time

from sysmodel.config import SimConfig
from sysmodel.models.event_loop import EventLoopServer
from sysmodel.models.kernel_threads import KernelThreadServer
from sysmodel.models.virtual_threads import VirtualThreadServer
from sysmodel.runner import run_grid, write_csv

LAMBDAS = [0.04, 0.08, 0.12, 0.16, 0.20, 0.30, 0.36]
IO_MEANS = [5.0, 50.0, 500.0]
THREAD_LIMITS = [16, 64, 256]          # kernel threads only
QUICK_LAMBDAS = [0.08, 0.30]
QUICK_IO_MEANS = [50.0]
QUICK_THREAD_LIMITS = [16, 64]


def main_grid(seeds, quick=False, progress=None):
    """Event loop and virtual threads: grid over (lambda, io_mean).
    Kernel threads: the same grid x thread_limit.   Same seeds => same requests for every model."""
    lam, io, tl = (QUICK_LAMBDAS, QUICK_IO_MEANS, QUICK_THREAD_LIMITS) if quick else (LAMBDAS, IO_MEANS, THREAD_LIMITS)
    base = SimConfig(duration=10_000.0 if quick else 30_000.0, warmup=2_000.0 if quick else 5_000.0)
    rows = run_grid([EventLoopServer, VirtualThreadServer], base,
                    {"arrival_rate": lam, "io_mean": io}, seeds, progress)
    for r in rows:
        r["thread_limit"] = ""          # not used by these models
    rows += run_grid([KernelThreadServer], base,
                     {"arrival_rate": lam, "io_mean": io, "thread_limit": tl}, seeds, progress)
    return rows


def sensitivity_grid(seeds, quick=False, progress=None):
    """Chạy lưới độ nhạy trên năm yếu tố theo thiết kế thí nghiệm."""
    base = SimConfig(
        duration=10_000.0 if quick else 30_000.0,
        warmup=2_000.0 if quick else 5_000.0,
    )
    trials = (
        ("park_cost", [0.0005, 0.001, 0.005], [VirtualThreadServer]),
        ("ctx_switch_cost", [0.005, 0.01, 0.05], [KernelThreadServer]),
        ("cpu_dist", ["exp", "const"],
         [EventLoopServer, KernelThreadServer, VirtualThreadServer]),
    )

    rows = []
    for factor, values, models in trials:
        batch = run_grid(models, base, {factor: values}, seeds)
        for row in batch:
            row["factor"] = factor
            row["factor_value"] = row[factor]
        rows.extend(batch)
        if progress is not None:
            progress(len(rows))

    models = [EventLoopServer, KernelThreadServer, VirtualThreadServer]
    for cpu_mean in (2.0, 5.0, 10.0):
        new_rate = base.arrival_rate * base.cpu_mean / cpu_mean
        cfg = base.with_(arrival_rate=new_rate)
        batch = run_grid(models, cfg, {"cpu_mean": [cpu_mean]}, seeds)
        for row in batch:
            row["factor"] = "cpu_mean"
            row["factor_value"] = cpu_mean
        rows.extend(batch)
        if progress is not None:
            progress(len(rows))

    for cores in (1, 2, 4):
        for model in models:
            if model is EventLoopServer:
                new_rate = base.arrival_rate
            else:
                new_rate = base.arrival_rate * cores / base.cores

            cfg = base.with_(arrival_rate=new_rate)
            batch = run_grid([model], cfg, {"cores": [cores]}, seeds)
            for row in batch:
                row["factor"] = "cores"
                row["factor_value"] = cores
            rows.extend(batch)
            if progress is not None:
                progress(len(rows))

    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--what", choices=["main", "sensitivity"], default="main")
    ap.add_argument("--quick", action="store_true", help="tiny grid, 3 seeds, to check that everything runs")
    ap.add_argument("--seeds", type=int, default=None, help="number of seeds (default 20, quick 3)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    n_seeds = a.seeds or (3 if a.quick else 20)
    seeds = list(range(1, n_seeds + 1))
    out = a.out or ("results/main_grid.csv" if a.what == "main" else "results/sensitivity.csv")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    t0 = time.time()
    last = [0.0]

    def progress(n):
        if time.time() - last[0] > 5:
            last[0] = time.time()
            print(f"  {n} runs done, {time.time() - t0:.0f}s", file=sys.stderr)

    fn = main_grid if a.what == "main" else sensitivity_grid
    rows = fn(seeds, a.quick, progress)
    write_csv(rows, out)
    print(f"{len(rows)} runs in {time.time() - t0:.0f}s -> {out}")


if __name__ == "__main__":
    main()
