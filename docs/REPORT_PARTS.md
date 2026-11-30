# Các đoạn báo cáo của từng người

Nội dung từng phần nằm trong `docs/report_parts/`. Khi ghép báo cáo PDF, dán theo thứ tự trong `docs/REPORT_OUTLINE.md`.

| Phần | Người | File | Mục trong báo cáo (REPORT_OUTLINE) |
|---|---|---|---|
| Event loop | A | `report_parts/A_event_loop.docx` | 5a |
| Multi kernel thread | B | `report_parts/B_kernel_thread.docx` (phần chữ, 2 sơ đồ và bảng trace) | 5a |
| Multi virtual thread | C | `report_parts/C_virtual_thread.txt` | 5a |
| Verification và Validation | D | `report_parts/D_verification_validation.docx` | 5b, 5c |
| Workload và thí nghiệm | E | `report_parts/E_workload_experiments.docx` (cùng nội dung với mục bên dưới) | 3, 4 |
| Kết quả và đánh giá | F | mục bên dưới, kèm `results/figures/*.png` và `results/summary.md` | 5d |

## Kiểm tra chéo

Mỗi người kiểm tra viết một dòng "đã đọc, hiểu, hỏi lại: ..." cho người được kiểm tra.

- Event loop (A), kiểm tra bởi C (Nguyễn Phạm Hiếu Hòa - 2411142): đã đọc code và bài viết; cài thử 8 lỗi vào một bản sao của code và cả 8 lỗi đều bị test phát hiện; đề nghị sửa lại câu trả lời 3 và câu trả lời 4 của bài viết.
- Multi kernel thread (B), kiểm tra bởi A: 
- Multi virtual thread (C), kiểm tra bởi B: 
- Thí nghiệm (E), kiểm tra bởi D: 
- Lõi, tích hợp, hướng dẫn sử dụng (người 1), kiểm tra bởi F: 

## Vấn đề tìm thấy

- `reject_rate` luôn bằng 0 vì cấu hình mặc định `queue_limit = None`, nên không có request nào bị từ chối. Biểu đồ `fig_success.png` vì vậy chỉ có ý nghĩa ở `success_rate`.
- `cpu_load` tính theo `cfg.cores` (2 lõi) còn event loop chỉ dùng 1 CPU, nên trục hoành dùng `arrival_rate`.
- `resp_*` chỉ tính request đã được trả lời, nên luôn đọc cùng `success_rate`.
- Hằng số `ctx_switch_cost` và `park_cost` là giả định; phân tích độ nhạy cho thấy kết quả hầu như không phụ thuộc vào chúng.

## Workload và thí nghiệm  (người E / người 6)

### Workload
- Nhóm mô phỏng request đến theo quá trình Poisson bằng cách lấy khoảng cách giữa hai lần đến theo phân phối mũ.
- Mỗi request dùng CPU rồi chờ I/O. Nhóm lấy 200 request/giây, 5 ms CPU trung bình và 50 ms I/O trung bình làm mốc.
- Thời gian CPU và I/O ở mức gốc đều theo phân phối mũ để mỗi request cho thấy được thời gian xử lý và chờ khác nhau. Request mất hơn 5 giây để nhận phản hồi được tính là trễ.
- Thời điểm đến, thời gian CPU và I/O được sinh từ ba luồng ngẫu nhiên riêng. Cùng cấu hình tải và cùng seed thì các mô hình nhận cùng danh sách request. Mỗi cấu hình chạy 20 seed để tính trung bình và khoảng tin cậy 95%.

### Mô tả thí nghiệm
- Lưới chính: Nhóm thử 40, 80, 120, 160, 200, 300 và 360 request/giây, từ tải nhẹ đến vượt sức một lõi với 5 ms CPU trung bình. I/O có ba mức 5, 50 và 500 ms để thử từ chờ ngắn đến chờ dài. Kernel thread thử thêm giới hạn 16, 64 và 256 thread vì request đang chờ I/O vẫn giữ thread.
- Event loop và virtual thread mỗi mô hình có 7 × 3 = 21 cấu hình. Kernel thread có 7 × 3 × 3 = 63 cấu hình. (21 + 21 + 63) × 20 = 2.100 lượt.
- Lưới độ nhạy: Mốc đặt 2 lõi và giới hạn kernel thread ở 200 thread. Chi phí chuyển ngữ cảnh và chi phí park là hai giả định của nhóm.

| Yếu tố | Mức thử | Mô hình áp dụng |
|---|---|---|
| Số lõi cấu hình | 1, 2, 4 | Cả ba |
| Thời gian CPU trung bình | 2, 5, 10 ms | Cả ba |
| Phân phối thời gian CPU | Mũ, cố định | Cả ba |
| Chi phí chuyển ngữ cảnh | 0,005 / 0,01 / 0,05 ms | Kernel thread |
| Chi phí park | 0,0005 / 0,001 / 0,005 ms | Virtual thread |

- Khi thử số lõi hoặc thời gian CPU, nhóm chỉnh tốc độ đến để giữ nhu cầu CPU trung bình trên mỗi lõi. Ví dụ, khi CPU giảm từ 5 xuống 2 ms, tốc độ đến tăng từ 200 lên 500 request/giây vì 200 × 5 = 500 × 2. Khi đổi số lõi, event loop giữ 200 request/giây vì mô hình chỉ dùng một lõi.
- Số lượt độ nhạy là (9 + 9 + 6 + 3 + 3) × 20 = 600 lượt.
- Cửa sổ đo và thời gian chạy: Mỗi lượt nhận request trong 30 giây mô phỏng. Nhóm bỏ 5 giây đầu vì server bắt đầu rỗng, rồi đo trong 25 giây còn lại. Cộng thời gian từng lượt trong CSV, lưới chính mất khoảng 35 phút. Lệnh chạy độ nhạy mất 12 phút 38 giây.

## Kết quả và đánh giá  (người F / người 7)

Đơn vị: `arrival_rate` tính theo request/ms (0,2 req/ms = 200 req/s); `resp_*` tính theo ms mô phỏng.

- Tất cả 6 biểu đồ (`fig_response.png`, `fig_throughput.png`, `fig_success.png`, `fig_cpu.png`, `fig_threads.png`, `fig_sensitivity.png`) và bảng `results/summary.md` được tạo từ `main_grid.csv` và `sensitivity.csv` bằng `experiments/analyze.py`. Mọi điểm đều có thanh sai số 95% (95% CI).
- **`io_mean` = 5 ms và 50 ms:** Virtual Threads có `resp_mean` thấp nhất ở mọi mức `arrival_rate` (0,04 đến 0,36), nhưng khoảng tin cậy 95% luôn **chồng lấn** với Kernel Threads (`thread_limit` = 64), ví dụ tại `io_mean` = 50, `arrival_rate` = 0,2: 56,769 ± 0,203 và 56,785 ± 0,203 ms. Chưa phân biệt được hai cơ chế này.
- **`io_mean` = 500 ms, tải thấp (`arrival_rate` = 0,04 và 0,08):** Virtual Threads và Kernel Threads chồng lấn (509,111 ± 7,360 và 509,120 ± 7,360 ms).
- **`io_mean` = 500 ms, từ `arrival_rate` = 0,12 đến 0,36:** Virtual Threads thấp nhất và khác biệt lớn hơn khoảng tin cậy 95% so với cơ chế đứng thứ hai (Event Loop), ví dụ tại 0,36: 529,750 ± 2,635 ms và 11197,937 ± 110,754 ms. Hai nguyên nhân khác nhau:
  - Kernel Threads (`thread_limit` = 64) giữ thread suốt 500 ms I/O nên thông lượng bị chặn ở khoảng 126 req/s (≈ 64 / 0,505 s), `cpu_utilization` chỉ khoảng 0,32. Từ `arrival_rate` = 0,16 trở lên thì `success_rate` giảm mạnh (khoảng 0,54 ở 0,16 và khoảng 0,14 ở 0,2).
  - Event Loop chỉ có 1 CPU nên chạm trần 200 req/s (≈ 1 / 5 ms) và `cpu_utilization` ≈ 1 từ `arrival_rate` ≈ 0,2. Ở 0,3 và 0,36, `success_rate` còn khoảng 0,17 và 0,03.
- **Lưu ý khi đọc `resp_mean`:** đây là trung bình trên request đã được trả lời, nên các con số rất lớn của Event Loop (8256,707 và 11197,937 ms) đi kèm `success_rate` thấp. Luôn đọc `resp_mean` cùng `success_rate`.
- **Độ nhạy:** `ctx_switch_cost` (0,005 đến 0,05 ms) và `park_cost` (0,0005 đến 0,005 ms) hầu như không đổi `resp_mean` (Kernel Threads 56,78 đến 56,86 ms; Virtual Threads 56,77 đến 56,78 ms, khoảng tin cậy khoảng ±0,2 ms). Vậy hai hằng số giả định này không quyết định kết luận.
