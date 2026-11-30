"""Runner: run one model on one config, many seeds, many configs.

    from sysmodel.runner import run_once
    from sysmodel.config import SimConfig
    from sysmodel.models.reference import ReferenceServer

    row = run_once(ReferenceServer, SimConfig.for_load(0.7))
    print(row["resp_mean"], row["resp_p99"])
"""
from __future__ import annotations

import csv
import itertools
from typing import Dict, Iterable, List, Optional, Sequence, Type

# bkitevsim.core must be imported before bkitevsim.queues (circular import in the framework)
from bkitevsim.core import Simulation, SimulationOptions

from .base import (CLIENT_ID, COLLECTOR_ID, SERVER_ID, AsyncServerLP, ClientLP, CollectorLP)
from .config import SimConfig
from .metrics import mean_ci95, summarize
from .workload import Request, generate_requests

#1 mô hình x 1 cấu hình x 1 seed -> 1 dòng kết quả (dict)
#cho một kết quả của một danh sách request ngẫu nhiên
def run_once(server_cls: Type[AsyncServerLP], cfg: SimConfig,
             requests: Optional[List[Request]] = None, keep_requests: bool = False) -> Dict[str, float]:
    """Run one simulation and return one row of metrics.

    Pass `requests` only in tests. With keep_requests=True the row also carries
    the finished Request objects under "_requests" (for checks, not for CSV).
    """
    #Nếu không cho sẵn thì generate_requests(cfg) sinh danh sách mới
    #lần chạy nào cũng cần danh sách mới vì Request bị ghi trực tiếp (status, t_done...)
    requests = generate_requests(cfg) if requests is None else requests
    options = SimulationOptions(end_time=cfg.end_time, dispatcher="sequential", #chạy đến end_time, dùng bộ điều phối tuần tự
                                bucket_width=cfg.bucket_width)
    #dựng mô phỏng rỗng kèm định danh
    sim = Simulation(options, models={"client": ClientLP, "server": server_cls,
                                      "collector": CollectorLP})
    #tạo 3 logical process, client giữ tham chiếu đến danh sách
    sim.create_lp(CLIENT_ID, "client", requests=requests)
    server = sim.create_lp(SERVER_ID, "server", cfg=cfg)
    sim.create_lp(COLLECTOR_ID, "collector")

    #lấy sự kiện có giờ nhỏ nhất, đặt đồng hồ, gọi handle_event, 
    #lặp lại, cho đến khi hết sự kiện hoặc quá end_time
    stats = sim.run()

    #bắt đầu phần đo, dòng kết quả bắt đầu bằng thông tin nhận diện
    row: Dict[str, float] = {"model": server_cls.NAME, "seed": cfg.seed,
                             "arrival_rate": cfg.arrival_rate, "cpu_load": cfg.cpu_load}
    #gom thông tin của req và của server vào thành một, rồi thêm 3 cột ở dưới nữa (và requests nếu có) rồi return row này
    row.update(summarize(requests, cfg, server.collect_stats()))
    row["cpu_slots"] = server.cpu_slots
    row["events"] = stats["events_processed"]
    row["wall_time_s"] = stats["wall_time"]    
    if keep_requests:
        row["_requests"] = requests
    return row

#1 mô hình x 1 cấu hình x N seed -> N dòng
def run_replications(server_cls: Type[AsyncServerLP], cfg: SimConfig,
                     seeds: Iterable[int]) -> List[Dict[str, float]]:
    """Same config, different seeds. Needed because one random run proves nothing."""
    return [run_once(server_cls, cfg.with_(seed=s)) for s in seeds]

#hàm tính trung bình và phần sai số
def aggregate(rows: Sequence[Dict[str, float]], keys: Sequence[str]) -> Dict[str, float]:
    """Mean and 95% confidence half-width of each metric over replications."""
    out: Dict[str, float] = {}
    for k in keys:
        m, hw = mean_ci95(r[k] for r in rows)
        out[k], out[k + "_ci95"] = m, hw
    return out

# nhân run_once lên, duyệt qua mọi tổ hợp có thể của value, model, seed
def run_grid(models: Sequence[Type[AsyncServerLP]], base: SimConfig,
             grid: Dict[str, Sequence], seeds: Sequence[int], progress=None) -> List[Dict[str, float]]:
    """Every combination of the `grid` values x every model x every seed.

        grid = {"arrival_rate": [0.1, 0.2], "io_mean": [5, 50]}

    All models see the same request list for the same (config, seed).
    Each returned row also holds the grid values it was run with.
    """
    names = list(grid)
    rows: List[Dict[str, float]] = []
    for combo in itertools.product(*(grid[n] for n in names)):
        cfg0 = base.with_(**dict(zip(names, combo)))
        for model in models:
            for s in seeds:
                row = run_once(model, cfg0.with_(seed=s))
                row.update(dict(zip(names, combo)))
                rows.append(row)
                if progress:
                    progress(len(rows))
    return rows

#viết ra file csv
def write_csv(rows: Sequence[Dict[str, float]], path: str) -> None:
    rows = [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]
    if not rows:
        return
    cols: List[str] = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
