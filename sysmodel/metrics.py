"""Metrics: how a finished run is turned into numbers.

Pure standard library (no numpy/scipy needed).

Measurement window = [warmup, duration). The first `warmup` time units are thrown
away because the system starts empty and is not yet in its normal state.
"""
from __future__ import annotations

import math         #math tool
from typing import Dict, Iterable, List, Sequence, Tuple

from .config import SimConfig
from .workload import DONE, REJECTED, Request #status từ workload.py


class TimeWeighted: #tính trung bình theo thời gian cho các biến thay đổi theo thời gian
    """Average of a quantity that changes over time (queue length, busy cores...).

    Example: value is 0 for 4 time units and 2 for 6 time units -> mean = (0*4 + 2*6) / 10 = 1.2.
    Only the part inside [t_start, t_end] counts.
    """
    def __init__(self, t_start: float, t_end: float, value: float = 0.0):
        self.t0, self.t1 = t_start, t_end   #hai đầu cửa sổ đo
        self._last_t = 0.0      #lần cập nhật cuối cùng, bắt đầu từ 0
        self._v = value         #giá trị hiện tại
        self._area = 0.0        #diện tích đã cộng dồn
        self.max = 0.0          #giá trị lớn nhất từng thấy trong cửa sổ

    # mỗi khi có giá trị mới -> lấy (giờ hiện tại − _last_t) nhân với 
    # giá trị cũ (_v trước khi bị ghi đè), cộng vào _area, cập nhật max néu có 
    # rồi mới ghi giờ mới vào _last_t (trong accumulate) và giá trị mới vào _v (trong update)
    def _accumulate(self, now: float) -> None:
        a, b = max(self._last_t, self.t0), min(now, self.t1) #rào lại a, b nằm trong cửa sổ
        if b > a:
            self._area += self._v * (b - a)
            if self._v > self.max:
                self.max = self._v
        if now > self._last_t:
            self._last_t = now

    def update(self, now: float, value: float) -> None: 
        if now < self._last_t - 1e-9:   #thời gian lúc sau phải luôn lớn hơn lúc trước
            raise ValueError(f"time went backwards: {now} < {self._last_t}")
        self._accumulate(now)
        self._v = value

    # lấy tổng area đã có chia cho độ dài cửa sổ -> mean
    def mean(self) -> float:
        self._accumulate(self.t1)
        return self._area / (self.t1 - self.t0)

#tính phân vị, phân vị thứ 95 là giá trị mà 95% request nhanh hơn, p là phân vị mong muốn
def percentile(sorted_values: Sequence[float], p: float) -> float:
    """p-th percentile (0..100) of an already sorted list, linear interpolation."""
    if not sorted_values:
        return math.nan
    #tính "vị trí lý tưởng" của phân vị trong danh sách, có thể là số lẻ.
    k = (len(sorted_values) - 1) * p / 100.0
    lo, hi = math.floor(k), math.ceil(k)
    if lo == hi: #nếu lo=hi tức là số nguyên -> lấy luôn giá trị k đó
        return float(sorted_values[lo])
    #nếu ko thì lấy điểm ở giữa hai phần tử, nghiêng về phía nào gần hơn
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (k - lo)

#hệ số t tra bảng student 
_T975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
         2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
         2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]

#khoảng tin cậy 95%
def mean_ci95(values: Iterable[float]) -> Tuple[float, float]:
    """(mean, half-width of the 95% confidence interval) over independent replications."""
    v = [x for x in values if not math.isnan(x)]
    n = len(v)
    if n == 0:
        return math.nan, math.nan
    m = sum(v) / n #duyệt hết các phần tử, tính tổng rồi chia số lượng các phần tử -> tính mean
    if n == 1:
        return m, math.nan

    # tổng bình phương độ lệch của từng phần tử so với mean chia cho n-1 rồi lấy căn toàn bộ
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1))
    # tính phần sai số
    df = n - 1
    t = _T975[df - 1] if df <= 30 else (2.0 if df <= 120 else 1.96)
    return m, t * sd / math.sqrt(n)

# nhận list request sau khi chạy xong rồi chọn lọc, đếm, tính và gom thành một dòng kết quả
def summarize(requests: List[Request], cfg: SimConfig, server_stats: Dict[str, float]) -> Dict[str, float]:
    """One row of results for one run.

    Outcome of each measured request (arrived inside the window):
      ok         answered within `timeout`
      late       answered, but slower than `timeout`  (counts as failed)
      rejected   refused by the server (queue_limit)
      unfinished still not answered when the simulation ended (counts as failed)
    """
    measured = [r for r in requests if cfg.warmup <= r.t_arrival < cfg.duration] # số req trong khoảng cửa sổ
    done = [r for r in measured if r.status == DONE and r.t_done is not None] # số req được response trong measured
    rejected = [r for r in measured if r.status == REJECTED] # số req bị từ chối trong measured
    ok = [r for r in done if r.response_time <= r.timeout] # số req trong done có response_time ≤ timeout
    n = len(measured) # số req

    resp = sorted(r.response_time for r in done) # thời gian đáp ứng của done, sorted để dùng cho phân vị
    waits = [r.wait_time for r in done if r.wait_time is not None] #thời gian chờ CPU của done
    window = cfg.duration - cfg.warmup # độ dài cửa số là 5 -> 30: 25000ms
    #số request xong trong cửa sổ (đếm theo giờ xong t_done, trên toàn bộ danh sách, không chỉ measured).
    completions = sum(1 for r in requests
                      if r.status == DONE and r.t_done is not None and cfg.warmup <= r.t_done < cfg.duration)

    
    def frac(x: int) -> float:
        return x / n if n else math.nan
    # gom thành 1 dòng kết quả (dict) rồi runner/run_grid sẽ ghi các dòng này ra CSV
    row = {
        "n_measured": n,
        "n_ok": len(ok),
        "n_late": len(done) - len(ok),
        "n_rejected": len(rejected),
        "n_unfinished": n - len(done) - len(rejected),
        "success_rate": frac(len(ok)),
        "reject_rate": frac(len(rejected)),
        "resp_mean": sum(resp) / len(resp) if resp else math.nan,
        "resp_p50": percentile(resp, 50),
        "resp_p95": percentile(resp, 95),
        "resp_p99": percentile(resp, 99),
        "wait_mean": sum(waits) / len(waits) if waits else math.nan,
        "throughput_per_s": completions / window * 1000.0,   # 1 time unit = 1 ms
    }
    row.update(server_stats)
    return row
