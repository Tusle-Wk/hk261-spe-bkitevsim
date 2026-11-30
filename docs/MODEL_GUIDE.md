# Hướng dẫn viết một mô hình server (cho 3 bạn viết event loop / kernel thread / virtual thread)

Bạn viết **một file** trong `sysmodel/models/`, một lớp kế thừa `AsyncServerLP`. Không sửa gì trong
`bkitevsim/` và `sysmodel/base.py`. Bắt đầu bằng cách **copy `sysmodel/models/reference.py`** (một server 1 CPU, hàng chờ FIFO, I/O không chặn, chỉ vài
chục dòng) rồi sửa.

## Bạn nhận được gì và phải làm gì

Một request đi: `ClientLP → REQUEST → server của bạn → RESPONSE → CollectorLP`. Server của bạn viết 3 hàm:

| Hàm | Được gọi khi | Việc thường làm |
|---|---|---|
| `on_request(req)` | request mới đến | xếp hàng, hoặc cho chạy ngay, hoặc `self.reject(req)` |
| `on_cpu_done(req)` | đoạn CPU của `req` xong | giải phóng CPU, gọi `self.start_io(req)`, cho request kế tiếp chạy |
| `on_io_done(req)` | database trả lời | `self.respond(req)` (và giải phóng chỗ nếu cơ chế đang giữ) |

Công cụ có sẵn (mọi việc tính giờ đã làm giúp):

| Lệnh | Tác dụng |
|---|---|
| `self.now` | giờ mô phỏng hiện tại |
| `self.start_cpu(req, extra=0.0)` | `req` bắt đầu dùng CPU bây giờ; `on_cpu_done` được gọi sau `cpu_time + extra` |
| `self.start_io(req)` | `req` chờ database; `on_io_done` được gọi sau `io_time` |
| `self.respond(req)` / `self.reject(req)` | trả lời / từ chối. **Mỗi request chỉ được gọi đúng một lần** |
| `self.set_cpu_busy(n)` | **bắt buộc gọi mỗi khi số CPU bận thay đổi** |
| `self.set_waiting(n)` | **bắt buộc gọi mỗi khi số request chờ (chưa bắt đầu CPU) thay đổi** |
| `self.schedule_self(delay, "TÊN", payload)` | sự kiện riêng của bạn; xử lý trong `on_other_event` |
| `self.cfg` | cấu hình (`cores`, `thread_limit`, `ctx_switch_cost`, `park_cost`, `queue_limit`) |
| `self.cpu_slots` | số CPU cơ chế dùng được (mặc định `cfg.cores`; event loop đặt bằng 1) |

Một request nói "việc này tốn 5 ms" bằng cách **hẹn sự kiện ở tương lai**, không có `sleep` thật.
Đừng bao giờ dùng `time.sleep` hoặc `asyncio.sleep`.

## Quy tắc cho từng cơ chế (đúng như `docs/DECISIONS.md` mục 11)

- **Event loop**: `cpu_slots = 1`; đoạn CPU chạy hết, không bị ngắt; khi chờ I/O thì nhả CPU.
  Nếu bạn làm đúng như vậy thì kết quả **trùng hoàn toàn** `reference.py` (hãy viết test so sánh).
- **Kernel thread**: tối đa `thread_limit` request được xử lý cùng lúc; mỗi request **giữ thread từ lúc
  bắt đầu CPU đến lúc trả lời, kể cả lúc chờ I/O**; đoạn CPU cần một trong `cores` lõi (thread chờ lõi
  nằm trong hàng `waiting`); mỗi lần lấy CPU thêm `extra = cfg.ctx_switch_cost`.
- **Virtual thread**: không giới hạn số request; chỉ có `cores` carrier cho đoạn CPU; khi chờ I/O thì
  **nhả carrier**; mỗi request thêm `extra = cfg.park_cost` cho đoạn CPU.
- `queue_limit` (mọi cơ chế): request bắt đầu được ngay thì không bao giờ bị từ chối; không thì từ chối
  khi số request đang chờ đã bằng `queue_limit`.

## Test bắt buộc trước khi báo "xong"

```
cp tests/test_models_template.py tests/test_<ten_mo_hinh>.py      # đổi dòng import
python3 -m unittest tests.test_<ten_mo_hinh> -v
```

`check_model_invariants` bắt các lỗi hay gặp: mất hoặc trả lời hai lần một request, trả lời nhanh hơn
`cpu + io`, quên `set_cpu_busy` / `set_waiting`, vi phạm định luật Little. Sau đó viết thêm test riêng
của cơ chế, gợi ý có công thức đúng:

| Mô hình | Test | Kết quả mong đợi |
|---|---|---|
| Event loop | so với `ReferenceServer`, cùng cấu hình và seed | giống hệt từng con số |
| Kernel thread | `thread_limit=1`, `cfg.arrival_rate=0.02`, `cpu_mean=5`, `io_mean=20` | `wait_mean` ≈ λ·E[S²] / (2(1−ρ)) với S = cpu + io, E[S²] = cpu² + io² + (cpu+io)²; ở ví dụ này ≈ 21,0 (sai số nhỏ hơn 8% với 6 seed, 600 000 ms) |
| Kernel thread | `cores=1`, `io_mean=0`, `ctx_switch_cost=0`, `thread_limit` rất lớn | bằng M/M/1: `resp_mean = 1/(μ−λ)` |
| Virtual thread | `cores=1`, `park_cost=0` | trùng `ReferenceServer` |
| Virtual thread | `io_mean` rất lớn | `mean_in_system` lớn nhưng `cpu_utilization` vẫn nhỏ |
| Cả ba | `queue_limit` nhỏ, tải cao | có `reject_rate > 0`, các số vẫn bảo toàn |

## Chạy thử một mô hình

```python
from sysmodel.config import SimConfig
from sysmodel.runner import run_once
from sysmodel.models.reference import ReferenceServer       # đổi thành lớp của bạn

row = run_once(ReferenceServer, SimConfig(arrival_rate=0.12, io_mean=50.0))
print(row["resp_mean"], row["resp_p99"], row["cpu_utilization"], row["mean_waiting"])
```

Lưu ý khi viết: nếu code trong `on_*` báo lỗi, mô phỏng **dừng và in lỗi** (đây là dispatcher đồng bộ),
nên lỗi không thể bị bỏ qua âm thầm. Hãy đọc thông báo lỗi.
