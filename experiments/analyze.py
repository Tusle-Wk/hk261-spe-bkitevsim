"""Turn results/*.csv into the tables and plots of the report.

    python3 -m experiments.analyze results/main_grid.csv --out results/figures

Needs matplotlib (pip install matplotlib). The simulation itself needs only the standard library.

Owner: Nguyễn Lê Huy - 2411227      Reviewer: Nguyễn Trí Tú - 2413858, Nguyễn Phạm Hiếu Hòa - 2411142, Nguyễn Minh Khôi - 2411708, Trần Thiện Huy - 2311254

What must come out (docs/DECISIONS.md section 10). EVERY point has a 95% error bar, and every
conclusion in the report says whether the difference is bigger than the error bars.

  [x] 1. fig_response.png   resp_mean and resp_p99 versus arrival_rate; one line per mechanism,
                            one panel per io_mean. (Kernel threads: pick thread_limit=64 here.)
  [x] 2. fig_throughput.png throughput_per_s versus arrival_rate.
  [x] 3. fig_success.png    success_rate and reject_rate versus arrival_rate.
  [x] 4. fig_cpu.png        cpu_utilization and mean_waiting versus arrival_rate.
  [x] 5. fig_threads.png    effect of thread_limit on kernel threads (resp_mean versus arrival_rate,
                            one line per thread_limit), for io_mean=500.
  [x] 6. fig_sensitivity.png  from results/sensitivity.csv, once that exists.
  [x] 7. summary.md         a table: for each (io_mean, arrival_rate) which mechanism has the lowest
                            resp_mean, and whether the 95% intervals overlap.
  [x] 8. Check each plot against the numbers in the csv by eye for at least 3 points. A plot that
         "looks fine" is not verified.

Helpers you can use already: load_rows, group_mean_ci (below).
"""
# review: file đạt yêu cầu
# file đọc results/main_grid.csv (2.100 dòng) và sensitivity.csv (600 dòng), tính 
# trung bình theo seed và khoảng tin cậy 95% cho từng điểm, rồi tạo:
# fig_response.png: resp_mean và resp_p99 theo lamda, 3 đường (cơ chế), 3 ô (io_mean)
# fig_throughput.png: throughput_per_s theo lamda
# fig_success.png: success_rate và reject_rate theo lamda
# fig_cpu.png: cpu_utilization và mean_waiting theo λ
# fig_threads.png: ảnh hưởng của thread_limit lên kernel thread, ở io_mean=500
# fig_sensitivity.png: độ nhạy, mỗi yếu tố một ô
# summary.md: 21 dòng (3 io_mean × 7 λ): cơ chế có resp_mean thấp nhất, mean ± CI của 
# hạng nhất và hạng nhì, và hai CI có chồng nhau không

from __future__ import annotations

import argparse
import csv
import math
import os
from collections import defaultdict
from typing import Dict, Iterable, List, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sysmodel.metrics import mean_ci95

MODELS = ["event_loop", "kernel_threads", "virtual_threads"]
MODEL_LABELS = {
    "event_loop": "Event Loop",
    "kernel_threads": "Kernel Threads",
    "virtual_threads": "Virtual Threads",
}
MODEL_COLORS = {
    "event_loop": "#1f77b4",
    "kernel_threads": "#d62728",
    "virtual_threads": "#2ca02c",
}
MODEL_MARKERS = {
    "event_loop": "o",
    "kernel_threads": "s",
    "virtual_threads": "^",
}


def load_rows(path: str) -> List[Dict[str, object]]:
    """Read the csv; numbers become floats, empty cells become None."""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            row: Dict[str, object] = {}
            for k, v in r.items():
                if v == "":
                    row[k] = None
                else:
                    try:
                        row[k] = float(v)
                    except ValueError:
                        row[k] = v
            rows.append(row)
    return rows


def group_mean_ci(rows: Iterable[Dict[str, object]], keys: Sequence[str], metric: str
                  ) -> Dict[Tuple, Tuple[float, float]]:
    """{(key values...): (mean over seeds, 95% half-width)} for one metric."""
    buckets = defaultdict(list)
    for r in rows:
        buckets[tuple(r[k] for k in keys)].append(r[metric])
    return {k: mean_ci95(v) for k, v in buckets.items()}


def _filter_main_64(rows: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    """Keep all event_loop/virtual_threads rows and kernel_threads with thread_limit==64."""
    return [
        r for r in rows
        if r["model"] != "kernel_threads" or r.get("thread_limit") == 64.0
    ]


def _plot_metric_grid(
    rows: List[Dict[str, object]],
    metrics: Sequence[Tuple[str, str]],
    out_path: str,
    title: str,
) -> None:
    """Plot a (len(metrics) x len(io_means)) grid with 95% CI error bars."""
    io_means = sorted({r["io_mean"] for r in rows if r.get("io_mean") is not None})
    rates = sorted({r["arrival_rate"] for r in rows if r.get("arrival_rate") is not None})
    nrows, ncols = len(metrics), len(io_means)
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.8 * ncols, 3.8 * nrows), squeeze=False, sharex=True)

    for row_idx, (metric, ylabel) in enumerate(metrics):
        stats = group_mean_ci(rows, ["model", "io_mean", "arrival_rate"], metric)
        for col_idx, io_m in enumerate(io_means):
            ax = axes[row_idx][col_idx]
            for m in MODELS:
                xs, ys, errs = [], [], []
                for ar in rates:
                    val = stats.get((m, io_m, ar))
                    if val is not None and not math.isnan(val[0]):
                        xs.append(ar)
                        ys.append(val[0])
                        errs.append(0.0 if math.isnan(val[1]) else val[1])
                if xs:
                    ax.errorbar(
                        xs, ys, yerr=errs,
                        label=MODEL_LABELS[m],
                        color=MODEL_COLORS[m],
                        marker=MODEL_MARKERS[m],
                        capsize=3, linewidth=1.6, markersize=5,
                    )
            if row_idx == 0:
                ax.set_title(f"io_mean = {io_m:g} ms")
            if col_idx == 0:
                ax.set_ylabel(ylabel)
            if row_idx == nrows - 1:
                ax.set_xlabel("arrival_rate (req/ms)")
            ax.grid(True, linestyle="--", alpha=0.4)
            if row_idx == 0 and col_idx == ncols - 1:
                ax.legend(fontsize=8)

    fig.suptitle(title, fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_threads(rows: List[Dict[str, object]], out_path: str) -> None:
    """Effect of thread_limit on kernel threads (resp_mean vs arrival_rate) for io_mean=500."""
    kt_rows = [
        r for r in rows
        if r["model"] == "kernel_threads" and r.get("io_mean") == 500.0
    ]
    limits = sorted({r["thread_limit"] for r in kt_rows if r.get("thread_limit") is not None})
    rates = sorted({r["arrival_rate"] for r in kt_rows if r.get("arrival_rate") is not None})
    stats = group_mean_ci(kt_rows, ["thread_limit", "arrival_rate"], "resp_mean")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    colors = ["#1f77b4", "#ff7f0e", "#d62728", "#9467bd"]
    markers = ["o", "s", "^", "D"]
    for idx, lim in enumerate(limits):
        xs, ys, errs = [], [], []
        for ar in rates:
            val = stats.get((lim, ar))
            if val is not None and not math.isnan(val[0]):
                xs.append(ar)
                ys.append(val[0])
                errs.append(0.0 if math.isnan(val[1]) else val[1])
        ax.errorbar(
            xs, ys, yerr=errs,
            label=f"thread_limit = {int(lim)}",
            color=colors[idx % len(colors)],
            marker=markers[idx % len(markers)],
            capsize=3, linewidth=1.6, markersize=5,
        )
    ax.set_title("Kernel Threads: Effect of thread_limit (io_mean = 500 ms, 95% CI)")
    ax.set_xlabel("arrival_rate (req/ms)")
    ax.set_ylabel("resp_mean (ms)")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_sensitivity(sens_rows: List[Dict[str, object]], out_path: str) -> None:
    """One panel per factor: resp_mean vs factor value, one line per mechanism (95% CI).

    The arrival rate is NOT the same in every panel: when `cores` or `cpu_mean` change, E rescales
    arrival_rate to keep the CPU demand per core comparable (see sensitivity_grid), so every
    (factor, value, model) triple has exactly one arrival_rate. All rows are used.
    """
    sub = sens_rows
    factors = sorted({str(r["factor"]) for r in sub})
    ncols = 3
    nrows = math.ceil(len(factors) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(5.0 * ncols, 3.8 * nrows), squeeze=False)

    for idx, fac in enumerate(factors):
        ax = axes[idx // ncols][idx % ncols]
        fac_rows = [r for r in sub if str(r["factor"]) == fac]
        # Sort factor_value numerically if possible, else lexicographically
        raw_vals = list({r["factor_value"] for r in fac_rows})
        try:
            vals = sorted(raw_vals, key=lambda x: float(x))
        except (TypeError, ValueError):
            vals = sorted(raw_vals, key=lambda x: str(x))

        stats = group_mean_ci(fac_rows, ["model", "factor_value"], "resp_mean")
        x_pos = list(range(len(vals)))
        for m in MODELS:
            if not any(r["model"] == m for r in fac_rows):
                continue                      # this mechanism was not varied for this factor
            ys, errs = [], []
            for v in vals:
                res = stats.get((m, v))
                if res is not None and not math.isnan(res[0]):
                    ys.append(res[0])
                    errs.append(0.0 if math.isnan(res[1]) else res[1])
                else:
                    ys.append(math.nan)
                    errs.append(0.0)
            ax.errorbar(
                x_pos, ys, yerr=errs,
                label=MODEL_LABELS[m],
                color=MODEL_COLORS[m],
                marker=MODEL_MARKERS[m],
                capsize=3, linewidth=1.6, markersize=5,
            )
        ax.set_xticks(x_pos)
        ax.set_xticklabels([str(v) for v in vals])
        ax.set_title(f"Factor: {fac}")
        ax.set_xlabel(fac)
        ax.set_ylabel("resp_mean (ms)")
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.legend(fontsize=8)

    for idx in range(len(factors), nrows * ncols):
        axes[idx // ncols][idx % ncols].axis("off")

    fig.suptitle("Sensitivity analysis: resp_mean (95% CI; arrival_rate rescaled for cores / cpu_mean)",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def write_summary(rows: List[Dict[str, object]], out_path: str) -> None:
    """Write summary.md: lowest resp_mean per (io_mean, arrival_rate) and 95% CI overlap."""
    stats = group_mean_ci(rows, ["model", "io_mean", "arrival_rate"], "resp_mean")
    io_means = sorted({r["io_mean"] for r in rows if r.get("io_mean") is not None})
    rates = sorted({r["arrival_rate"] for r in rows if r.get("arrival_rate") is not None})

    lines = [
        "# Summary of `resp_mean` (Kernel Threads with `thread_limit = 64`)",
        "",
        "| io_mean (ms) | arrival_rate | Lowest `resp_mean` | Best (mean ± 95% CI) | Second Best (mean ± 95% CI) | 95% CIs Overlap? |",
        "|---:|---:|---|---|---|---:|",
    ]
    for io_m in io_means:
        for ar in rates:
            candidates = []
            for m in MODELS:
                val = stats.get((m, io_m, ar))
                if val is not None and not math.isnan(val[0]):
                    candidates.append((val[0], 0.0 if math.isnan(val[1]) else val[1], m))
            candidates.sort(key=lambda x: x[0])
            if len(candidates) >= 2:
                b_m, b_ci, b_name = candidates[0]
                s_m, s_ci, s_name = candidates[1]
                overlap = (b_m + b_ci) >= (s_m - s_ci)
                overlap_str = "Yes (inconclusive)" if overlap else "No (significant)"
                lines.append(
                    f"| {io_m:g} | {ar:g} | **{MODEL_LABELS[b_name]}** | "
                    f"{b_m:.3f} ± {b_ci:.3f} | {MODEL_LABELS[s_name]}: {s_m:.3f} ± {s_ci:.3f} | {overlap_str} |"
                )
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--out", default="results/figures")
    ap.add_argument("--sensitivity", default=None, help="Optional path to sensitivity.csv")
    a = ap.parse_args(argv)

    os.makedirs(a.out, exist_ok=True)
    rows = load_rows(a.csv)
    print(f"{len(rows)} rows read from {a.csv}")
    main64 = _filter_main_64(rows)

    _plot_metric_grid(
        main64,
        [("resp_mean", "resp_mean (ms)"), ("resp_p99", "resp_p99 (ms)")],
        os.path.join(a.out, "fig_response.png"),
        "Response Time vs Arrival Rate (95% CI, Kernel Threads limit=64)",
    )
    _plot_metric_grid(
        main64,
        [("throughput_per_s", "throughput_per_s (req/s)")],
        os.path.join(a.out, "fig_throughput.png"),
        "Throughput vs Arrival Rate (95% CI, Kernel Threads limit=64)",
    )
    _plot_metric_grid(
        main64,
        [("success_rate", "success_rate"), ("reject_rate", "reject_rate")],
        os.path.join(a.out, "fig_success.png"),
        "Success & Reject Rates vs Arrival Rate (95% CI, Kernel Threads limit=64)",
    )
    _plot_metric_grid(
        main64,
        [("cpu_utilization", "cpu_utilization"), ("mean_waiting", "mean_waiting")],
        os.path.join(a.out, "fig_cpu.png"),
        "CPU Utilization & Mean Waiting vs Arrival Rate (95% CI, Kernel Threads limit=64)",
    )
    plot_threads(rows, os.path.join(a.out, "fig_threads.png"))

    sens_path = a.sensitivity
    if sens_path is None:
        candidate = os.path.join(os.path.dirname(os.path.abspath(a.csv)), "sensitivity.csv")
        if os.path.exists(candidate):
            sens_path = candidate
    if sens_path and os.path.exists(sens_path):
        sens_rows = load_rows(sens_path)
        print(f"{len(sens_rows)} rows read from {sens_path}")
        plot_sensitivity(sens_rows, os.path.join(a.out, "fig_sensitivity.png"))

    summary_path = os.path.join(os.path.dirname(os.path.abspath(a.out)), "summary.md")
    write_summary(main64, summary_path)

    # Verification printout: 3 sample points
    stats = group_mean_ci(main64, ["model", "io_mean", "arrival_rate"], "resp_mean")
    print("Verification points (resp_mean, 95% CI):")
    for key in [("event_loop", 5.0, 0.04), ("kernel_threads", 50.0, 0.2), ("virtual_threads", 500.0, 0.36)]:
        if key in stats:
            m, ci = stats[key]
            print(f"  {key}: {m:.4f} +/- {ci:.4f}")
    print(f"Saved figures to {a.out} and summary to {summary_path}")


if __name__ == "__main__":
    main()
