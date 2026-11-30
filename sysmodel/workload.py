"""Workload: the list of requests every server model has to serve.

The list is generated from (config, seed) only. Same seed -> same list, for every
model. This is called "common random numbers": when two models are compared on the
same list, a difference in the results comes from the model, not from luck.

Arrival times, CPU times and I/O times use three independent random streams, so
changing io_mean does not move the arrival times (and vice versa).
"""
from __future__ import annotations

import random                       #lấy seed ngẫu nhiên
from dataclasses import dataclass
from typing import List, Optional   #để ghi một danh sách các request

from .config import SimConfig       #lấy framework

#ba trạng thái của request
PENDING, DONE, REJECTED = "PENDING", "DONE", "REJECTED"


@dataclass #không frozen vì kết quả điền trong lúc chạy -> có thay đổi
class Request:
    """One client request. The first five fields are the workload (never changed by a model);
    the rest are filled in during the run."""
    # thông số workload của req, mô hình chạy không thể thay đổi
    req_id: int
    t_arrival: float
    cpu_time: float
    io_time: float
    timeout: float
    # kết quả, được điền trong lúc chạy
    t_cpu_start: Optional[float] = None   # when it first got a CPU
    t_done: Optional[float] = None        # when the response reached the collector
    status: str = PENDING                 # PENDING | DONE | REJECTED

    @property #thời gian response
    def response_time(self) -> Optional[float]:
        return None if self.t_done is None else self.t_done - self.t_arrival

    @property #thời gian chờ CPU
    def wait_time(self) -> Optional[float]:
        """Time spent before first getting a CPU (queueing delay)."""
        return None if self.t_cpu_start is None else self.t_cpu_start - self.t_arrival


def _draw(rng: random.Random, dist: str, mean: float) -> float:
    if mean == 0.0: #trường hợp io_mean = 0, để kiểm tra với công thức M/M/1
        return 0.0
    if dist == "const": # const: luôn trả đúng giá trị trung bình
        return mean
    return rng.expovariate(1.0 / mean) # còn lại (exp): bốc theo phân phối mũ


def generate_requests(cfg: SimConfig) -> List[Request]:
    """Make the request list for cfg.seed. Arrivals form a Poisson process of rate cfg.arrival_rate."""
    #3 random: một cho giờ đến, một cho thời gian CPU, một cho thời gian I/O
    rng_arrival = random.Random(cfg.seed * 3 + 0)
    rng_cpu = random.Random(cfg.seed * 3 + 1)
    rng_io = random.Random(cfg.seed * 3 + 2)

    requests: List[Request] = []
    t = 0.0
    # bốc một khoảng cách đến request tiếp theo rồi cộng vào t, khoảng cách bốc từ phân 
    # phối mũ với tốc độ lamda ->tạo kiểu đến Poisson: khoảng cách giữa các lần đến là 
    # phân phối mũ độc lập thì số lần đến là quá trình Poisson (tính chất chuẩn trong lý thuyết hàng đợi)
    while True:
        t += rng_arrival.expovariate(cfg.arrival_rate)
        if t >= cfg.duration: #giờ đến đã vượt duration thì dừng, không tạo thêm
            break
        #còn không thì tạo req và đưa vào cuối danh sách
        requests.append(Request(
            req_id=len(requests), #số req đã có
            t_arrival=t,
            cpu_time=_draw(rng_cpu, cfg.cpu_dist, cfg.cpu_mean),
            io_time=_draw(rng_io, cfg.io_dist, cfg.io_mean),
            timeout=cfg.timeout,
        ))
    return requests #trả danh sách ra cho nơi gọi
