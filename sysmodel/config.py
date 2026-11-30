"""SimConfig: the single place where every parameter of an experiment lives.

All three server models (event loop, kernel threads, virtual threads) read the
SAME config object, so a comparison between them only differs by the model.

TIME UNIT: 1.0 = 1 millisecond of *simulated* time (not wall-clock time).
Rates are therefore "requests per millisecond".

Values marked ASSUMPTION are modelling choices of the group, not facts. The report
must say where each one comes from (a source, or "our assumption" + why).
"""
from __future__ import annotations #để cách viết kiểu dữ liệu chạy ổn trên mọi bản Python

from dataclasses import dataclass, replace # tool tạo nhanh class và copy lại class
from typing import Optional # ô có thể có số hoặc để trống


@dataclass(frozen=True) #không được sửa các ô đã điền
class SimConfig:
    # ---- run control ------------------------------------------------------
    seed: int = 1                   # chỉ số lần lặp (1 đến 20). Nó không phải yếu tố nghiên cứu, chỉ dùng để có 20 mẫu và tính khoảng tin cậy 95%.
    duration: float = 30_000.0       # nhận request trong 30.000 ms (30 giây mô phỏng)
    warmup: float = 5_000.0          # bỏ 5 giây đầu lúc hệ thống còn rỗng.
    cooldown: Optional[float] = None  #sau khi ngừng nhận request, chạy thêm một lúc để các request đang dở kịp xong
                                      # (mặc định -> 2 * timeout)

    # Hằng số do nhóm giả định bao gồm: 
    #ctx_switch_cost = 0,01 ms, park_cost = 0,001 ms
    # cores = 2, cpu_mean = 5, io_mean = 50

    # ---- workload (what the clients ask for) -------------------------------
    # tham số tải
    arrival_rate: float = 0.2        # yếu tố chính, trung bình 0,2 req/ms -> 200 req/s
    cpu_mean: float = 5.0            # cố định, chỉ đổi trong độ nhạy, một request cần trung bình 5 ms làm việc trên CPU
    io_mean: float = 50.0            # yếu tố chính, một request chờ database trung bình 50 ms. Khi chờ thì không dùng CPU.
    # cách các thời gian trên dao động. 
    #"exp" -> ngẫu nhiên (có lúc ngắn, có lúc rất dài) 
    #"const" -> luôn bằng đúng giá trị trung bình
    # str là kiểu chữ
    cpu_dist: str = "exp"            # cố định, chỉ đổi trong độ nhạy
    io_dist: str = "exp"             # cố định, chỉ đổi trong độ nhạy
    timeout: float = 5_000.0         # một request mất hơn 5 giây thì tính là thất bại 
                                     # Note: nó chỉ để đếm, không hủy request

    # ---- server resources (what the mechanism has to work with) ------------
    # tham số hệ thống
    cores: int = 2                   # lõi CPU available (ASSUMPTION) ->Chỉ đổi trong độ nhạy
    thread_limit: int = 200          # số kernel threads tối đa (chỉ dùng trong mô hình kernel-thread) ->Yếu tố chính
    queue_limit: Optional[int] = None  # hàng chờ tối đa bao nhiêu request, None = unlimited
    ctx_switch_cost: float = 0.01    # kernel thread mất thêm 0,01 ms CPU mỗi lần giành lõi (ASSUMPTION)
    park_cost: float = 0.001         # virtual thread mất thêm 0,001 ms mỗi request (ASSUMPTION)

    # ---- framework ---------------------------------------------------------
    bucket_width: float = 1.0        # tham số của framework, chỉ ảnh hưởng tốc độ chạy.
    #tự chạy sau khi được khởi tạo 
    def __post_init__(self) -> None:
        if self.duration <= 0 or not (0 <= self.warmup < self.duration): #duration phải dương và warm up phải < duration
            raise ValueError("need 0 <= warmup < duration")
        if self.arrival_rate <= 0: # tốc độ req đến trung bình phải dương
            raise ValueError("arrival_rate must be > 0")
        if self.cpu_mean <= 0 or self.io_mean < 0 or self.timeout <= 0: #3 thông số phải dương, io_mean có thể bằng 0 trong trường hợp M/M/1
            raise ValueError("cpu_mean > 0, io_mean >= 0, timeout > 0 required")
        if self.cores < 1 or self.thread_limit < 1: #cores và thread_limit phải ít nhất là 1.
            raise ValueError("cores and thread_limit must be >= 1")
        if self.queue_limit is not None and self.queue_limit < 0: #nếu có thì queuelimit phải >=0
            raise ValueError("queue_limit must be >= 0 or None")
        for d in (self.cpu_dist, self.io_dist): #dist chỉ có thể là exp hoặc const
            if d not in ("exp", "const"):
                raise ValueError(f"unknown distribution {d!r} (use 'exp' or 'const')")

    # ---- derived values ----------------------------------------------------
    @property
    def end_time(self) -> float: # chưa chọn cooldown thì mặc định bằng 2*timeout
        """When the simulation stops (arrivals stop at `duration`, then a cooldown)."""
        cool = 2.0 * self.timeout if self.cooldown is None else self.cooldown
        return self.duration + cool

    @property
    def cpu_load(self) -> float: # mức sử dụng CPU (tỉ lệ bận của CPU), >=1 là quá tải(không đúng cho event loop chỉ dùng 1 core)
        """Offered CPU load rho = lambda * cpu_mean / cores. rho >= 1 means overload."""
        return self.arrival_rate * self.cpu_mean / self.cores

    @property
    def mean_in_io(self) -> float: #số request trung bình đang chờ database
        """Little's law: on average this many requests are waiting for the database."""
        return self.arrival_rate * self.io_mean
    # dùng hàm này để quét: lấy một framework gốc rồi tạo hàng trăm bản đổi lamda, io_mean, seed cho việc mô phỏng
    def with_(self, **changes) -> "SimConfig":
        """Copy of this config with some fields changed (configs are immutable)."""
        return replace(self, **changes)

    @classmethod #cho tải mong muốn -> tính ngược ra lamda (ngược lại công thức cpu_load)
    def for_load(cls, rho: float, **kw) -> "SimConfig":
        """Build a config whose CPU load (relative to `cores`) is `rho`."""
        base = cls(**kw)
        return base.with_(arrival_rate=rho * base.cores / base.cpu_mean)
