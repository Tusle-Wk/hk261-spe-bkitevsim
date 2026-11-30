# Hướng dẫn sử dụng (bản nháp, người 1 thử trên máy sạch rồi hoàn thiện)

## Yêu cầu
- Python 3.10 trở lên (đã chạy với 3.13). Mô phỏng chỉ dùng thư viện chuẩn.
- Biểu đồ cần `matplotlib`: `python3 -m pip install matplotlib`.

## Cấu trúc thư mục
| Thư mục | Nội dung |
|---|---|
| `bkitevsim/` | framework của thầy (chỉ sửa một chỗ: `queues/ladder_queue.py`) |
| `sysmodel/` | phần nhóm viết: cấu hình, workload, số đo, lớp nền `AsyncServerLP`, runner, kiểm tra |
| `sysmodel/models/` | `event_loop.py`, `kernel_threads.py`, `virtual_threads.py`, `reference.py` (mẫu) |
| `experiments/` | `run_grid.py` (chạy thí nghiệm), `analyze.py` (vẽ biểu đồ) |
| `tests/` | test lõi, test từng mô hình, test chéo, test `LadderQueue` |
| `results/` | CSV và biểu đồ |
| `docs/` | quyết định thiết kế, hướng dẫn viết mô hình, báo cáo |

## Chạy test
Chạy từ thư mục gốc của dự án:

    python3 -m unittest discover -s tests -t .          # toàn bộ (khoảng 1 phút)
    python3 -m unittest tests.test_event_loop -v   # riêng một mô hình
    python3 -m unittest tests.test_cross_model -v  # so sánh chéo

## Chạy một mô phỏng

    python3 -c "
    from sysmodel.runner import run_once
    from sysmodel.config import SimConfig
    from sysmodel.models.virtual_threads import VirtualThreadServer
    row = run_once(VirtualThreadServer, SimConfig(arrival_rate=0.2, io_mean=50))
    print(row['resp_mean'], row['resp_p99'], row['cpu_utilization'])
    "

Đơn vị thời gian: 1 đơn vị là 1 mili giây **mô phỏng** (không phải thời gian máy chạy thật).

## Chạy thí nghiệm

    python3 -m experiments.run_grid --quick --out results/quick.csv   # kiểm tra nhanh, vài giây (không có --out thì ghi đè results/main_grid.csv)
    python3 -m experiments.run_grid                           # lưới chính, 20 seed: 2.100 lượt, khoảng 35 phút
    python3 -m experiments.run_grid --what sensitivity        # lưới độ nhạy: 600 lượt, khoảng 12 phút
    python3 -m experiments.analyze results/main_grid.csv      # biểu đồ (results/figures/) và results/summary.md

Thời gian chạy phụ thuộc máy (con số trên đo bằng cách cộng `wall_time_s` trong CSV). Hai file kết quả đã chạy sẵn
nằm trong `results/` (`main_grid.csv`, `sensitivity.csv`); chạy lại sẽ ghi đè.

## Đọc kết quả
Mỗi dòng CSV là một lần chạy. Cột chính: `model`, `seed`, `arrival_rate`, `io_mean`, `thread_limit`
(chỉ kernel thread), `resp_mean`, `resp_p50`, `resp_p95`, `resp_p99` (ms, tính trên mọi request đã được trả lời, kể cả trả lời quá `timeout`, và đến trong cửa sổ đo), `success_rate`, `reject_rate`, `throughput_per_s`, `cpu_utilization`,
`mean_waiting`, `mean_in_system`. Ý nghĩa đầy đủ: `docs/DECISIONS.md` mục 4.

## Thêm một mô hình mới
Xem `docs/MODEL_GUIDE.md`.
