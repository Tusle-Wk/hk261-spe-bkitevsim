# Công thức và nguồn của từng con số trong báo cáo

Quy tắc: **mỗi con số hoặc công thức xuất hiện trong báo cáo phải kèm nhãn nguồn** ở ngay cạnh nó, một trong năm loại:

| Nhãn | Nghĩa | Ví dụ ghi trong báo cáo |
|---|---|---|
| [CHỌN] | nhóm chọn làm thí nghiệm, không phải sự thật về hệ thống | "λ = 0,04 đến 0,36 req/ms [CHỌN]" |
| [GIẢ ĐỊNH] | nhóm giả định, chưa có số đo hay nguồn | "park_cost = 0,001 ms [GIẢ ĐỊNH]" |
| [ĐO] | đo từ chính mô phỏng, truy được tới một cột trong CSV | "resp_mean = 61,3 ms [ĐO, results/main_grid.csv]" |
| [CÔNG THỨC] | công thức từ sách, ghi tên sách | "W = 1/(μ − λ) [CÔNG THỨC, hàng đợi M/M/1]" |
| [BẢNG] | tra bảng thống kê | "t = 2,093 [BẢNG, Student t, 19 bậc tự do]" |

Một con số không có nhãn thì không được đưa vào báo cáo.

---

## 1. Tham số và hằng số (file `sysmodel/config.py`)

Đơn vị thời gian: 1 đơn vị = 1 ms **mô phỏng**. Tốc độ đến tính theo request/ms.

| Tham số | Giá trị | Nhãn | Biện minh phải ghi |
|---|---|---|---|
| `seed` | 1 đến 20 | [CHỌN] | 20 lần lặp độc lập; mỗi seed là một danh sách request khác, ba mô hình dùng chung danh sách của cùng seed. |
| `duration` | 30 000 ms | [CHỌN] | thời gian nhận request. |
| `warmup` | 5 000 ms | [CHỌN] | bỏ đoạn đầu vì hệ thống bắt đầu rỗng. Lập luận: bằng 10 lần `io_mean` lớn nhất (500 ms), đủ để số request đang chờ I/O đạt mức ổn định. Đây là lập luận, chưa kiểm bằng đồ thị theo thời gian. |
| `cooldown` | 2 × timeout = 10 000 ms | [CHỌN] | để request đến cuối kịp xong. |
| `arrival_rate` λ | 0,04; 0,08; 0,12; 0,16; 0,20; 0,30; 0,36 | [CHỌN] | với `cpu_mean` = 5 ms, nhu cầu CPU = 5λ lõi, tức 0,2 đến 1,8 lõi, quét từ rảnh tới quá tải của event loop (1 lõi) và gần ngưỡng của 2 lõi (2 lõi chịu tối đa 0,4). |
| `cpu_mean` | 5 ms | [GIẢ ĐỊNH] | thời gian CPU một request, phân phối mũ. Không đo từ ứng dụng thật. |
| `io_mean` | 5; 50; 500 ms | [GIẢ ĐỊNH] | nhẹ I/O, vừa, nặng I/O. Không đo từ database thật. |
| `cpu_dist`, `io_dist` | `exp` | [GIẢ ĐỊNH] | phân phối mũ (không nhớ), cho phép so với công thức hàng đợi. Độ nhạy thử `const`. |
| `timeout` | 5 000 ms | [CHỌN] | chỉ là ngưỡng đếm "thất bại". Chọn lớn hơn nhiều `io_mean` lớn nhất: với I/O mũ trung bình 500 ms, xác suất I/O vượt 5 000 ms là e^(−10) ≈ 0,00005. |
| `cores` | 2 | [GIẢ ĐỊNH] | số lõi. Độ nhạy thử 1, 2, 4. |
| `thread_limit` N | 16; 64; 256 | [GIẢ ĐỊNH] | chỉ kernel thread. Giá trị mặc định 200 trong code là chọn của nhóm; nếu muốn nêu nguồn, kiểm tra tài liệu máy chủ như Tomcat (nhớ mặc định 200 thread) rồi trích đúng tài liệu và phiên bản. |
| `queue_limit` | không giới hạn | [CHỌN] | xem `DECISIONS.md` mục 15, bẫy 1. |
| `ctx_switch_cost` | 0,01 ms | [GIẢ ĐỊNH] | CPU thêm mỗi lần kernel thread lấy lõi. Không có số đo của nhóm. |
| `park_cost` | 0,001 ms | [GIẢ ĐỊNH] | CPU thêm mỗi request ở virtual thread. Lý do chọn: nhỏ hơn `ctx_switch_cost` 10 lần vì Java tự park, không qua hệ điều hành. Đây là lập luận, chưa phải số đo. |

Cách chữa chung cho mọi [GIẢ ĐỊNH]: thí nghiệm độ nhạy (đổi giá trị 3 mức, xem kết luận có đổi không). Nếu tìm được tài liệu đo thật (chi phí chuyển ngữ cảnh Linux, chi phí park của Loom) thì thay nhãn thành [CÔNG THỨC] hoặc trích nguồn và ghi phiên bản, phần cứng của họ. **Mình không có tài liệu đó trong tay, nên không ghi sẵn con số nào từ nguồn ngoài.**

---

## 2. Công thức dùng để thiết kế và giải thích kết quả

**Nhu cầu CPU (số lõi cần):** `demand = λ × cpu_mean`. Ví dụ λ = 0,30, cpu_mean = 5: 0,30 × 5 = 1,5 lõi.
- Số lấy từ: λ và `cpu_mean` trong `config.py` ([CHỌN], [GIẢ ĐỊNH]).
- Dùng để: giải thích vì sao event loop (1 lõi) quá tải từ λ = 1/5 = 0,2.

**Khả năng chịu tải tối đa của từng cơ chế (thông lượng):**

| Cơ chế | Công thức | Số lấy ở đâu |
|---|---|---|
| Event loop | `1 / cpu_mean` = 0,2 req/ms = 200 req/s | `cpu_mean`, 1 lõi |
| Virtual thread | `cores / cpu_mean` = 0,4 req/ms = 400 req/s | `cores`, `cpu_mean`; bỏ qua `park_cost` |
| Kernel thread | `min( N / (cpu_mean + io_mean), cores / cpu_mean )` | N = `thread_limit`; ví dụ N = 16, io = 500: 16/505 = 0,0317 req/ms ≈ 31,7 req/s |

Cơ sở của công thức kernel thread: một thread bị giữ ít nhất `cpu + io` cho mỗi request, nên N thread phục vụ tối đa N/(cpu+io) request mỗi ms. Đây là **cận trên**, bỏ qua `ctx_switch_cost` và thời gian chờ lõi.

Mình đã đối chiếu các cận này với mô phỏng (chạy thử 3 seed, cửa sổ 50 s, tải vượt cận):

| Trường hợp | Cận lý thuyết | Mô phỏng |
|---|---|---|
| Kernel, N=16, io=500 | 31,7 req/s | 32,6 req/s |
| Kernel, N=64, io=500 | 126,7 req/s | 126,4 req/s |
| Event loop | 200 req/s | 201,1 req/s |
| Virtual thread | 400 req/s | 400,4 req/s |

Số chênh dưới 3%, cho thấy mô hình khớp với suy luận lý thuyết (kiểm tra thêm, không phải yêu cầu của thầy). Ai viết báo cáo nên chạy lại bằng đúng seed và cửa sổ của lưới thật rồi ghi số của mình.

**Số request đồng thời cần có (định luật Little):** `L = λ × W`, với thread giữ suốt `cpu + io`: `threads cần ≈ λ × (cpu_mean + io_mean)`. Ví dụ λ = 0,12, io = 500: 0,12 × 505 = 60,6 thread, trong khi N = 16, nên kernel thread bị nghẽn dù lõi rảnh. [CÔNG THỨC: Little, J. D. C., "A Proof for the Queuing Formula: L = λW", Operations Research 9(3), 1961. Nhóm tự kiểm tra thông tin và ghi lại đúng trang.]

---

## 3. Công thức đo (file `sysmodel/metrics.py`)

Cửa sổ đo = `[warmup, duration)` = 25 000 ms. "Request đo được" = request **đến** trong cửa sổ này.

| Số đo (cột CSV) | Công thức | Số lấy ở đâu |
|---|---|---|
| `resp_mean` | trung bình của `t_done − t_arrival` | từng request, mô phỏng [ĐO]. Chỉ tính request đã được trả lời (cả đúng hạn và trễ). |
| `resp_p50`, `p95`, `p99` | phân vị p, nội suy tuyến tính: vị trí `k = (n−1)·p/100`, lấy giữa hai giá trị liền kề | cùng tập trên [ĐO] |
| `wait_mean` | trung bình `t_cpu_start − t_arrival` | [ĐO]: thời gian chờ đến lần đầu có CPU |
| `success_rate` | `n_ok / n_measured`, `ok` = trả lời với `response_time ≤ timeout` | [ĐO] |
| `reject_rate` | `n_rejected / n_measured` | [ĐO] |
| `throughput_per_s` | `số request trả lời xong trong cửa sổ / 25 000 × 1000` | [ĐO]. Đếm theo lúc **trả lời xong**, khác `success_rate` (đếm theo lúc đến). |
| `cpu_utilization` | `(1/T) ∫ busy(t) dt / cpu_slots`, T = 25 000 ms | [ĐO]: `busy(t)` do mô hình báo qua `set_cpu_busy` |
| `mean_waiting` | `(1/T) ∫ waiting(t) dt` | [ĐO]: request đã đến nhưng chưa có CPU |
| `mean_in_system` | `(1/T) ∫ N(t) dt` | [ĐO]: request đã đến nhưng chưa trả lời |

**Khoảng tin cậy 95% giữa các seed:** `mean ± t × s / √n`, với n = 20 seed, s = độ lệch chuẩn mẫu, `t` = hệ số Student bậc tự do n−1 = 19, **t = 2,093**. Số tra: [BẢNG, phân phối Student t, mức 97,5%]; code lưu bảng này trong `metrics.py` (`_T975`). Nhóm nên đối chiếu một vài giá trị với bảng t trong sách thống kê và ghi tên sách.
Hệ quả: nếu hai khoảng tin cậy chồng nhau thì không được kết luận "A tốt hơn B".

**Phân phối ngẫu nhiên (`workload.py`):** khoảng cách giữa hai lần đến lấy từ phân phối mũ trung bình `1/λ` (tức đến kiểu Poisson tốc độ λ); thời gian CPU và I/O từ phân phối mũ với trung bình `cpu_mean`, `io_mean`. Ba dòng ngẫu nhiên độc lập (hạt `seed·3 + 0, 1, 2`), nên đổi `io_mean` không làm dịch thời điểm đến. [CÔNG THỨC: định nghĩa quá trình Poisson; ghi tên sách hàng đợi đang dùng.]

---

## 4. Công thức dùng để kiểm chứng (verification)

Mục đích: chứng minh lõi và các mô hình đúng bằng cách so với kết quả lý thuyết **đã biết chính xác**. Chỉ là công cụ kiểm tra của nhóm, không phải yêu cầu của thầy (chưa hỏi thầy xem có đưa vào báo cáo được không, xem `DECISIONS.md` mục 14).

**4.1. Hàng đợi M/M/1** (server mẫu, `io_mean = 0`). Với λ = 0,1 và μ = 1/5 = 0,2 (ρ = λ/μ = 0,5):

| Đại lượng | Công thức | Giá trị | Cột đối chiếu |
|---|---|---|---|
| Thời gian đáp ứng | `W = 1/(μ − λ)` | 10 ms | `resp_mean` |
| Thời gian chờ | `Wq = ρ/(μ − λ)` | 5 ms | `wait_mean` |
| Số chờ | `Lq = ρ²/(1 − ρ)` | 0,5 | `mean_waiting` |
| Số trong hệ thống | `L = ρ/(1 − ρ)` | 1,0 | `mean_in_system` |
| Độ bận CPU | `ρ` | 0,5 | `cpu_utilization` |

Số lấy ở đâu: λ = `arrival_rate`, μ = 1/`cpu_mean`, cả hai từ `config.py`. Cho λ = 0,16 (ρ = 0,8): W = 1/(0,2 − 0,16) = 25 ms. Mô phỏng khớp trong sai số 5% đến 8% khi lấy trung bình 6 seed (`tests/test_core.py`). [CÔNG THỨC: hàng đợi M/M/1, sách lý thuyết hàng đợi, ví dụ Kleinrock, *Queueing Systems, Vol. 1*, 1975. Nhóm tự ghi chương và trang.]

**4.2. Hàng đợi M/M/1/K** (có `queue_limit`). Xác suất từ chối `P = (1 − ρ)·ρ^K / (1 − ρ^(K+1))`, với K = `queue_limit` + 1 (đang phục vụ + hàng chờ). Với λ = 0,16, ρ = 0,8, K = 3: P = 0,2 × 0,512 / (1 − 0,4096) = **0,1734**; mô phỏng ra 0,1732 (`test_mm1k_blocking_probability`). Cột đối chiếu: `reject_rate`.

**4.3. M/G/1 với một thread** (kernel thread, `thread_limit = 1`, `ctx_switch_cost = 0`). Mỗi request chiếm thread suốt `S = cpu + io`, nên là hàng đợi M/G/1. Công thức Pollaczek–Khinchine: `W = E[S] + λ·E[S²] / (2·(1 − ρ))`, `ρ = λ·E[S]`.
Số lấy ở đâu: λ = 0,02, cpu_mean = 5, io_mean = 20 từ cấu hình của test.
- `E[S] = 5 + 20 = 25`
- `E[S²] = E[X²] + E[Y²] + 2·E[X]·E[Y]` (X = cpu, Y = io độc lập). Với biến mũ `E[X²] = 2·mean²`, nên `E[S²] = 2·5² + 2·20² + 2·5·20 = 50 + 800 + 200 = 1050`.
- `ρ = 0,02 × 25 = 0,5`
- `W = 25 + 0,02 × 1050 / (2 × 0,5) = 46 ms`

Mô phỏng lệch dưới 8% (`test_one_thread_matches_the_mg1_formula`). [CÔNG THỨC: Pollaczek–Khinchine, ví dụ Kleinrock, *Queueing Systems, Vol. 1*.]

**4.4. Định luật Little** (`sysmodel/checks.py`): `mean_in_system ≈ λ_hiệu_dụng × resp_mean`, trong đó `λ_hiệu_dụng = throughput_per_s / 1000`. Chỉ kiểm khi hệ thống ổn định (`λ × cpu_mean < 0,8`), sai số cho phép 8%. [CÔNG THỨC: Little 1961.]

**4.5. Quy luật khác trong `checks.py`:** không request nào được trả lời nhanh hơn `cpu_time + io_time` (đó là giới hạn vật lý của mô hình, không cần nguồn), độ bận CPU nằm trong [0, 1], không mất hoặc nhân đôi request.

---

## 5. Nguồn tài liệu nhóm cần mở và ghi lại

Mình không có sách trong tay, nên **không ghi số trang**. Mỗi người điền khi viết mục của mình:

1. Little, J. D. C. (1961). A Proof for the Queuing Formula: L = λW. *Operations Research* 9(3). Dùng cho 2 và 4.4.
2. Kleinrock, L. (1975). *Queueing Systems, Volume 1: Theory*. Dùng cho M/M/1, M/M/1/K, M/G/1 (P–K). Có thể thay bằng sách hàng đợi mà nhóm có.
3. Quy trình đánh giá hiệu năng 10 bước và 6 loại hàng đợi: tài liệu môn học và đề bài của thầy (ghi tên slide hoặc mục của đề đã dùng).
4. Bảng Student t: bất kỳ giáo trình thống kê; ghi tên sách.
5. Cách phân loại ba cơ chế bất đồng bộ: **diễn đàn của thầy ngày 12/11 và 21/11**.
6. Bài so sánh bên thứ ba Node.js/Bun/Java Loom: bài D chọn, ghi tác giả, ngày, điều kiện đo của họ.

## 6. Những chỗ hiện chưa có nguồn (nói thẳng trong báo cáo)

- `cpu_mean`, `io_mean`, `cores`, `thread_limit`, `ctx_switch_cost`, `park_cost` đều là [GIẢ ĐỊNH]; độ nhạy là cách duy nhất để chứng minh kết luận không phụ thuộc vào chúng.
- Bảng quy tắc ba cơ chế (`DECISIONS.md` mục 11) là cách mô hình hóa của nhóm, không phải lời thầy; phân loại ba cơ chế mới là của thầy.
- Đã kiểm tra các công thức khả năng chịu tải ở mục 2 bằng mô phỏng, nhưng chưa có số đo từ hệ thống thật (Node.js, Bun, Java) nào.
- Nhãn "kiểu Bun là kernel thread" là phân loại theo cách hiểu của nhóm, chưa kiểm chứng bằng tài liệu của Bun.
