"""Verification checks that ANY server model must pass.

Each model author runs this on their own model (see tests/test_models_template.py):

    from sysmodel.checks import check_model_invariants
    check_model_invariants(MyServer)

It catches the mistakes that silently ruin results: lost or duplicated requests,
answers faster than physically possible, impossible CPU usage, and a mismatch
with Little's law (L = lambda * W).
"""
from __future__ import annotations

from typing import Iterable, Optional, Type

from .base import AsyncServerLP
from .config import SimConfig
from .runner import run_once
from .workload import DONE, PENDING, REJECTED

EPS = 1e-6


def check_model_invariants(server_cls: Type[AsyncServerLP], configs: Optional[Iterable[SimConfig]] = None,
                           little_tolerance: float = 0.08, util_tolerance: float = 0.15) -> None:
    """Raise AssertionError with a clear message if the model breaks a basic rule."""
    if configs is None:
        base = SimConfig(duration=40_000.0, warmup=5_000.0, cores=2)
        # Rates are chosen so that even a mechanism with ONE CPU is stable
        # (rate * cpu_mean < 0.8), except the last config which is an overload on purpose.
        configs = [
            base.with_(arrival_rate=0.1),                      # tải nhẹ, trường hợp bình thường
            base.with_(arrival_rate=0.15, io_mean=0.0),        # không có I/O: kiểm tra mô hình xử lý được I/O bằng 0
            base.with_(arrival_rate=0.12, io_mean=200.0),      # I/O rất nặng: kiểm tra mô hình giữ/nhả thread đúng
            base.with_(arrival_rate=0.5, queue_limit=5),       # quá tải có chủ ý, có giới hạn hàng đợi: kiểm tra logic từ chối
        ]
    for cfg in configs:
        row = run_once(server_cls, cfg, keep_requests=True) # chạy 1 lần, giữ danh sách request
        reqs = row["_requests"]
        # nhãn in kèm mọi thông báo lỗi để biết lỗi ở mô hình nào, cấu hình nào
        tag = f"[{server_cls.NAME} rate={cfg.arrival_rate} io={cfg.io_mean} qlimit={cfg.queue_limit}]"

        # Kiểm tra 1: bảo toàn, Mỗi request phải ở đúng một trong ba trạng thái
        ids = [r.req_id for r in reqs]
        assert len(ids) == len(set(ids)), f"{tag} duplicate request ids"
        n_done = sum(r.status == DONE for r in reqs)
        n_rej = sum(r.status == REJECTED for r in reqs)
        n_pen = sum(r.status == PENDING for r in reqs)
        assert n_done + n_rej + n_pen == len(reqs), f"{tag} requests lost"

        for r in reqs:
            if r.status == DONE:
                # kiểm tra 2: không thể nhanh hơn vật lý, với mỗi request DONE
                # đã dùng CPU mới được trả lời
                assert r.t_cpu_start is not None, f"{tag} request {r.req_id} answered without ever using a CPU"
                #không bắt đầu chạy trước lúc đến
                assert r.t_cpu_start >= r.t_arrival - EPS, f"{tag} CPU started before arrival"
                #thời gian đáp ứng không thể nhỏ hơn thời gian làm việc của chính nó
                assert r.response_time >= r.cpu_time + r.io_time - EPS, \
                    f"{tag} request {r.req_id} answered faster than cpu+io"
            if r.status == REJECTED:
                assert r.t_cpu_start is None, f"{tag} rejected request {r.req_id} used a CPU"

        # Kiểm tra 3: tài nguyên
        u = row["cpu_utilization"]
        # cpu_utilization phải nằm trong [0, 1]
        assert -EPS <= u <= 1 + EPS, f"{tag} cpu_utilization={u} outside [0,1]"
        if cfg.queue_limit is None: #if queue_limit là None thì không được có request bị từ chối
            assert n_rej == 0, f"{tag} rejected requests although queue_limit is None"

        # Kiểm tra 3b: báo cáo trung thực (set_cpu_busy / set_waiting)
        # tự tính độc lập rồi so với số mô hình báo
        window = cfg.duration - cfg.warmup
        measured_done = [r for r in reqs if r.status == DONE and cfg.warmup <= r.t_arrival < cfg.duration]
        if measured_done:
            #lượng việc CPU đã làm xong, quy ra tỷ lệ
            work = sum(r.cpu_time for r in measured_done) / window / row["cpu_slots"]
            #đã phục vụ request mà CPU "chưa bao giờ bận" thì chắc chắn quên gọi set_cpu_busy
            assert u > 0, f"{tag} cpu_utilization is 0 although requests were served: set_cpu_busy() never called?"
            #nếu hệ thống ổn định: |u - work| không lệch quá 15% (+ 0,01)
            if cfg.queue_limit is None and cfg.arrival_rate * cfg.cpu_mean < 0.8:
                assert abs(u - work) <= util_tolerance * work + 0.01, \
                    f"{tag} cpu_utilization={u:.3f} but the CPU work served implies {work:.3f}: set_cpu_busy() wrong?"
            #nếu có request chờ hơn 1 ms thì mean_waiting phải lớn hơn 0
            queued = [r for r in measured_done if r.wait_time is not None and r.wait_time > 1.0]
            if queued:
                assert row["mean_waiting"] > 0, \
                    f"{tag} {len(queued)} requests waited but mean_waiting=0: set_waiting() never called?"

        # Kiểm tra 4: hệ thống ổn định phải trả lời hết và theo  Little's law  L = lambda * W
        stable = cfg.queue_limit is None and cfg.arrival_rate * cfg.cpu_mean < 0.8
        if stable:
            #nếu ổn định thì n_unfinished phải bằng 0
            assert row["n_unfinished"] == 0, f"{tag} {row['n_unfinished']} requests never answered although the load is light"
            # Little lă: số request trung bình trong hệ thống L = tốc độ đến × thời gian trung bình trong hệ thống W
            lam_eff = row["throughput_per_s"] / 1000.0
            little = lam_eff * row["resp_mean"]
            L = row["mean_in_system"]
            assert abs(L - little) <= little_tolerance * max(little, 1e-9) + 0.02, \
                f"{tag} Little's law broken: mean_in_system={L:.3f} vs lambda*W={little:.3f}"
