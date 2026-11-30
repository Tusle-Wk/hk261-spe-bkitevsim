# Quyết định thiết kế — BTL Đánh giá hiệu năng hệ thống (Phase 2)

Tài liệu này chốt các quyết định chung để cả nhóm cùng làm một việc. Mỗi quyết định ghi rõ **căn cứ**
(đề gốc / diễn đàn / giả định của nhóm). Chữ **GIẢ ĐỊNH** nghĩa là nhóm tự chọn: báo cáo phải nêu nguồn
hoặc lý do, và nằm trong phần phân tích độ nhạy.

## 0. Tóm tắt một đoạn

Nhóm dùng framework `bkitevsim` của thầy (không viết lại) để **mô phỏng một server xử lý request có giao
tiếp không chặn (CPU rồi chờ database)**, trong ba cơ chế bất đồng bộ: **event loop**, **multi kernel
thread**, **multi virtual thread**. Cả ba chạy trên **cùng một dãy request**; so sánh hiệu năng bằng thời
gian đáp ứng, thông lượng, mức dùng CPU, hàng chờ và tỉ lệ thất bại. Node.js / Bun / Java Spring Loom
là ba hệ thống thật đại diện cho ba cơ chế; nhóm **không chạy chúng**, chỉ dùng một bài so sánh sẵn có của
người khác làm tham chiếu cho validation.

## 1. Căn cứ

| Nguồn | Nội dung dùng |
|---|---|
| Đề gốc, mục Goals và 5.1 | Mô phỏng sự kiện rời rạc cho hệ thống có giao tiếp/hoạt động bất đồng bộ; cần event queue, scheduler, completion notification, tính nhân quả, vòng đời tác vụ; **thời gian mô phỏng tách khỏi thời gian thật** |
| Đề gốc, mục 1 | Quy trình 10 bước (mục 2 đến 10 của tài liệu này bám theo) |
| Đề gốc, mục 6.2 và 7.2 | Nội dung bài nộp Phase 2; thang điểm (thiết kế 3, cài đặt và thí nghiệm 4, chấm chéo 3) |
| Diễn đàn, thầy 21/11 | Phân biệt hệ thống thật (asyncio, JavaScript, Bun, Spring Loom) với mô phỏng bằng DES; ba cách làm bất đồng bộ: event loop, multi kernel thread, multi virtual thread |
| Diễn đàn, thầy 21/11 | Yêu cầu **không liên quan tới 6 loại hàng đợi**; hàng đợi chỉ là công cụ nền |
| Diễn đàn, thầy 21/11 | "Mô tả dùng event simulator để mô phỏng system with asynchronous communication hoặc asynchronous operations" |
| Diễn đàn, thầy 14/11 | Phần so sánh Node/Bun/Loom: nhóm tìm **một bài viết có sẵn của người khác**, không tự viết report |
| Diễn đàn, thầy 14/11 | Developer nộp mã nguồn `.zip` và báo cáo PDF kết quả thực thi, đánh giá, đo đạc; hạn 25/11 |
| Diễn đàn, thầy 21/11 | Sửa `LadderQueue` được nếu có lỗi (đã sửa, xem mục 12) |

## 2. Hệ thống nghiên cứu và mục tiêu (bước 1)

- **Hệ thống**: một server nhận request. Mỗi request cần một đoạn tính toán CPU, rồi chờ một database
  trả lời (I/O), rồi server trả lời. Chuỗi xử lý: `đến → CPU → chờ I/O → trả lời`.
- **Mục tiêu**: so sánh ba cơ chế bất đồng bộ về hiệu năng khi tải thay đổi và khi thời gian chờ I/O thay đổi.
- **Ranh giới**: chỉ có server và hàng chờ của nó. Mạng, cache, nhiều server, nhiều database nằm ngoài phạm vi.

## 3. Dịch vụ và kết quả (bước 2)

Mỗi request trong cửa sổ đo kết thúc ở đúng một trong bốn trạng thái:

| Kết quả | Nghĩa |
|---|---|
| `ok` | trả lời trong thời hạn `timeout` |
| `late` | có trả lời nhưng chậm hơn `timeout` (tính là thất bại) |
| `rejected` | bị từ chối vì hàng chờ đầy (`queue_limit`) |
| `unfinished` | đến lúc hết mô phỏng vẫn chưa trả lời (tính là thất bại) |

## 4. Metrics (bước 3)

Cửa sổ đo = `[warmup, duration)`; `warmup = 5 000` bị bỏ vì hệ thống bắt đầu từ trạng thái rỗng.
Thời gian tính theo **ms mô phỏng** (1 đơn vị = 1 ms).

| Metric (cột CSV) | Định nghĩa |
|---|---|
| `resp_mean`, `resp_p50`, `resp_p95`, `resp_p99` | thời gian từ lúc request đến tới lúc trả lời, trên các request đã trả lời |
| `wait_mean` | thời gian từ lúc đến tới lúc **lần đầu được dùng CPU** |
| `throughput_per_s` | số request trả lời xong trong cửa sổ đo, chia thời lượng cửa sổ, nhân 1000 |
| `success_rate` | `ok` chia số request đến trong cửa sổ |
| `reject_rate` | `rejected` chia số request đến trong cửa sổ |
| `cpu_utilization` | trung bình theo thời gian của (số CPU đang bận / số CPU của cơ chế) |
| `mean_waiting`, `max_waiting` | số request đã đến nhưng **chưa bắt đầu dùng CPU** |
| `mean_in_system`, `max_in_system` | số request đã đến nhưng chưa trả lời |

Đo bằng p95 và p99 ngoài trung bình vì đuôi chậm là chỗ ba cơ chế khác nhau nhiều nhất.

## 5. Tham số (bước 4)

| Nhóm | Tham số | Mặc định | Ghi chú |
|---|---|---|---|
| Workload | `arrival_rate` λ | 0,2 req/ms | request đến theo quá trình Poisson |
| | `cpu_mean` | 5 ms | phân phối mũ |
| | `io_mean` | 50 ms | phân phối mũ |
| | `timeout` | 5 000 ms | đủ lớn để đuôi I/O không tự gây thất bại khi rảnh |
| Hệ thống | `cores` | 2 | **GIẢ ĐỊNH** |
| | `thread_limit` N | 200 | chỉ mô hình kernel thread dùng |
| | `queue_limit` | không giới hạn | khi đặt, request mới bị từ chối nếu không bắt đầu ngay được và hàng chờ đã đầy |
| | `ctx_switch_cost` | 0,01 ms | **GIẢ ĐỊNH**: CPU thêm cho mỗi lần một kernel thread lấy CPU |
| | `park_cost` | 0,001 ms | **GIẢ ĐỊNH**: CPU thêm mỗi lần virtual thread bắt đầu một đoạn CPU (được gắn lên carrier); mỗi request chỉ có một đoạn nên trả đúng một lần |
| Chạy | `duration`, `warmup`, `seed` | 30 000, 5 000, 1 | |

## 6. Yếu tố nghiên cứu (bước 5)

**Nghiên cứu chính** (so sánh cơ chế):

| Yếu tố | Mức |
|---|---|
| Cơ chế | event loop, kernel thread, virtual thread |
| Tốc độ đến λ (req/ms, với `cpu_mean` 5 thì nhu cầu CPU = 5λ "lõi") | 0,04 / 0,08 / 0,12 / 0,16 / 0,20 / 0,30 / 0,36 (nhu cầu 0,2 đến 1,8 lõi) |
| `io_mean` (ms) | 5 (nhẹ I/O) / 50 / 500 (nặng I/O) |
| `thread_limit` N (chỉ kernel thread) | 16 / 64 / 256 |

Lưu ý khi đọc kết quả: event loop chỉ có **1 CPU** còn hai cơ chế kia có `cores` CPU, nên event loop
bão hòa từ λ = 0,2 (nhu cầu 1 lõi). Đây là đặc tính của cơ chế một luồng, không phải lỗi. Nếu cần so
công bằng theo tài nguyên, thêm một nghiên cứu với `cores = 1`.

**Nghiên cứu độ nhạy** (từng yếu tố một, đề mục 3 yêu cầu sensitivity analysis): `cores` (1 / 2 / 4),
`ctx_switch_cost` (0,005 / 0,01 / 0,05), `park_cost` (0,0005 / 0,001 / 0,005), `cpu_mean` (2 / 5 / 10),
phân phối `cpu_dist` (`exp` / `const`). Mục đích: cho thấy kết luận có phụ thuộc vào các **GIẢ ĐỊNH** không.

## 7. Kỹ thuật đánh giá (bước 6)

**Mô phỏng sự kiện rời rạc** trên `bkitevsim`. Căn cứ: đề tài và thầy 21/11. Không đo hệ thống thật.
Bài so sánh có sẵn của người khác chỉ làm dữ liệu tham chiếu (mục 11).

## 8. Workload (bước 7)

Tải **mở** tổng hợp: request đến độc lập với tình trạng server (Poisson), CPU và I/O ngẫu nhiên theo
phân phối mũ. Một request có một đoạn CPU rồi một đoạn I/O. **Hạn chế đã biết**: không có đỉnh tải đột
biến, không có phân phối đuôi nặng, không có nhiều đoạn I/O; nêu trong báo cáo.

## 9. Thiết kế thí nghiệm (bước 8)

- Mỗi tổ hợp (λ, `io_mean`, N) chạy cả ba cơ chế, **cùng seed thì cùng dãy request** (common random numbers).
- **20 seed** mỗi tổ hợp (bản thăm dò dùng 5 đến 10); báo cáo trung bình và **khoảng tin cậy 95%**.
- Mỗi lần chạy 30 000 ms mô phỏng, bỏ 5 000 ms đầu. Vùng quá tải (nhu cầu trên 1 lõi với event loop) là
  **quá tải tạm thời trong 30 s**, không phải trạng thái ổn định; ghi rõ khi trình bày.
- Số lần chạy ước lượng: 7 (λ) × 3 (`io_mean`) × 5 (event loop, virtual, kernel × 3 giá trị N) × 20 seed ≈ 2 100.
  Server mẫu chạy khoảng 0,15 đến 0,3 giây mỗi lần, ba mô hình thật sẽ nặng hơn vài lần: tính theo vài phút đến
  khoảng nửa giờ.

## 10. Phân tích và trình bày (bước 9, 10)

Biểu đồ tối thiểu: (1) `resp_mean`, `resp_p99` theo λ, mỗi cơ chế một đường, mỗi `io_mean` một ô;
(2) `throughput_per_s` theo λ; (3) `success_rate` và `reject_rate`; (4) `cpu_utilization` và `mean_waiting`;
(5) hiệu ứng của N lên kernel thread; (6) biểu đồ độ nhạy. Mỗi điểm có thanh sai số 95%. Kết luận nào
được rút ra phải ghi kèm "khác biệt có lớn hơn khoảng tin cậy không".

## 11. Mô hình hóa ba cơ chế (GIẢ ĐỊNH về cách ánh xạ)

| | Event loop | Kernel thread | Virtual thread |
|---|---|---|---|
| Đại diện thật | JavaScript/Node.js, Python asyncio | Bun, Python 3.13 bỏ GIL | Java Spring Loom |
| `cpu_slots` | 1 | `cores` | `cores` (carrier) |
| Giới hạn request đang xử lý | không | `thread_limit` | không |
| Khi chờ I/O | nhả CPU, không giữ chỗ | **giữ nguyên thread** | nhả carrier, không giữ chỗ |
| CPU thêm | không | `ctx_switch_cost` mỗi lần lấy CPU | `park_cost` mỗi request |
| Đoạn CPU | chạy hết, không bị ngắt (một đoạn dài chặn mọi request sau) | như cũ | như cũ |

Quy ước chung: `waiting` = số request đã đến nhưng chưa bắt đầu CPU (với kernel thread gồm cả chờ thread
lẫn chờ lõi). Request bắt đầu được ngay thì không bao giờ bị từ chối; không thì bị từ chối khi `waiting`
đã bằng `queue_limit`.

Hiện thực chi tiết nằm trong `docs/MODEL_GUIDE.md`. Phân loại ba cơ chế là của thầy (diễn đàn 21/11);
**bảng này là cách mô hình hóa của nhóm**, không phải lời thầy. Riêng Bun, theo hiểu biết của nhóm phần
chạy JavaScript cũng dùng event loop (chưa kiểm chứng bằng tài liệu); báo cáo bám cách phân loại của thầy
và ghi chú sắc thái này nếu có nguồn.

## 12. Kế hoạch verification và validation

**Verification** (làm đúng cách chưa):
1. Sửa `LadderQueue` (lỗi quay vòng bucket làm sự kiện xa vào trước): 8 test, trước khi sửa 6 test fail.
2. Kiểm tra lõi: cùng seed thì cùng kết quả, bảo toàn request, thống kê theo thời gian.
3. Khớp công thức: server mẫu với `io_mean = 0` là hàng đợi **M/M/1** và **M/M/1/K**; sai lệch với
   công thức trong khoảng 5 đến 8% khi lấy trung bình 6 seed (xem `tests/test_core.py`). Đây chỉ là **công cụ kiểm tra lõi**, không phải yêu
   cầu của thầy; chưa hỏi thầy xem có đưa vào báo cáo được không.
4. Quy luật chung (`sysmodel/checks.py`): định luật Little, không request nào được trả lời nhanh hơn
   `cpu + io`, báo cáo CPU và hàng chờ đúng.
5. Mỗi mô hình có test riêng, gợi ý: kernel thread với N = 1 là hàng đợi M/G/1 với thời gian phục vụ
   `cpu + io` (công thức Pollaczek–Khinchine, đã kiểm tra sai lệch 3,3%); event loop phải cho kết quả
   **y hệt** server mẫu.

**Validation** (làm đúng thứ cần làm chưa): đối chiếu **xu hướng** của kết quả với bài so sánh
Node.js / Bun / Java Loom mà nhóm chọn (ví dụ cơ chế nào trội hơn khi nặng I/O, khi nặng CPU). Không cần
khớp số tuyệt đối vì mô hình không đo đúng phần cứng và phiên bản của họ. **Việc còn lại: chọn bài
tham chiếu và ghi lại các so sánh định lượng.**

## 13. Hạn chế đã biết (ghi vào báo cáo)

- Một đoạn CPU và một đoạn I/O mỗi request; request không bị hủy khi hết `timeout` (chỉ đo).
  Đề mục 5.1 nêu vòng đời tác vụ gồm hủy, timeout, lỗi giao tiếp: nếu còn thời gian, thêm tùy chọn hủy
  khi quá hạn và lỗi I/O ngẫu nhiên.
- Completion notification được hiện thực bằng **sự kiện `IO_DONE`** (cách "data-based" thầy nêu 12/11),
  chưa dùng `Future` / `TaskGroup` của asyncio.
- Mọi hằng số ở mục 5 đánh dấu GIẢ ĐỊNH chưa có nguồn.

## 14. Cần hỏi thầy nếu còn thời gian

1. Cách hiểu đề ở mục 0 (mô phỏng ba cơ chế, dùng bài Node/Bun/Loom làm tham chiếu) có đúng không?
2. Hiện thực completion notification bằng sự kiện (không dùng `Future`) có đạt yêu cầu mục 5.1 không?
3. Được dùng công thức M/M/1 để kiểm tra lõi trong phần verification không?

## 15. Phân loại tham số và những bẫy khi đọc số đo (bổ sung 23/11)

**Bốn loại giá trị trong `SimConfig`:**

| Loại | Tham số | Vai trò trong thí nghiệm |
|---|---|---|
| Điều khiển lần chạy (không phải đặc tính hệ thống) | `seed`, `duration`, `warmup`, `cooldown`, `bucket_width` | `seed` = chỉ số lần lặp (1 đến 20), dùng để tính khoảng tin cậy, không phải yếu tố nghiên cứu. `duration` 30 s, `warmup` 5 s cố định. `bucket_width` chỉ ảnh hưởng tốc độ chạy của framework. |
| Tham số tải (workload) | `arrival_rate`, `cpu_mean`, `io_mean`, `cpu_dist`, `io_dist`, `timeout` | `arrival_rate` và `io_mean` là **yếu tố chính**. `cpu_mean`, `cpu_dist` chỉ đổi trong độ nhạy. `timeout` cố định, chỉ là **ngưỡng đếm thất bại**, không hủy request. |
| Tham số hệ thống | `cores`, `thread_limit`, `queue_limit` | `thread_limit` là yếu tố chính (chỉ kernel thread). `cores` chỉ đổi trong độ nhạy. `queue_limit` hiện **không đổi** (không giới hạn), xem bẫy 1. |
| Hằng số của mô hình (**giả định nhóm**, chưa đo) | `ctx_switch_cost`, `park_cost` | Cố định ở mặc định, đổi trong độ nhạy để xem kết luận có phụ thuộc không. Cần nguồn hoặc ghi rõ là giả định. `cores = 2`, `cpu_mean = 5`, `io_mean` mặc định cũng là chọn của nhóm, không đo từ máy thật. |

Giá trị suy ra, không phải tham số: `cpu_load = arrival_rate * cpu_mean / cores` và `mean_in_io = arrival_rate * io_mean`.

**Bẫy khi đọc số đo (người phân tích và người viết báo cáo phải biết):**

1. **`reject_rate` luôn bằng 0 trong lưới chính**, vì `queue_limit = None` thì không bao giờ từ chối. Mục 10 lại yêu cầu vẽ `reject_rate`. Cần chốt: thêm một nghiên cứu nhỏ với `queue_limit` (ví dụ 50), hoặc bỏ biểu đồ reject_rate. Quyết định này của nhóm, chưa chốt.
2. **Cột `cpu_load` trong CSV tính theo `cores` cấu hình (2)**, trong khi event loop chỉ dùng 1 lõi. Với event loop, tải thật lên CPU của nó gấp đôi con số trong cột. Khi vẽ, dùng `arrival_rate` làm trục x, đừng dùng `cpu_load`.
3. **`resp_*` chỉ tính trên request đã được trả lời.** Khi quá tải, request chưa xong lúc hết mô phỏng bị loại khỏi `resp_mean`, nên số trung bình có thể trông đẹp giả tạo. Luôn đọc cùng `success_rate` và `n_unfinished`.
4. **`throughput_per_s` đếm theo lúc trả lời xong** (trong cửa sổ đo), còn các tỷ lệ thành công đếm theo lúc request đến. Hai mốc đếm khác nhau, ghi chú khi giải thích.
5. **`timeout` không hủy request**, chỉ phân loại sau khi xong (`late` tính là thất bại). Vì vậy request quá hạn vẫn chiếm CPU hoặc thread như thường. Ghi vào phần hạn chế.
