# Dàn bài báo cáo PDF (Phase 2, hạn 25/11)

Đề (mục 6.2) có 6 phần, nhưng thầy đã bỏ phần 1 (bài nộp Phase 1) vì Phase 1 lạc đề, nên báo cáo này **bắt đầu từ mục 2** và giữ nguyên số thứ tự của đề. Bảng dưới là phần nào lấy từ đâu và ai viết. File nộp:
`Spe-Ass-final-<TênNhóm>.zip` chứa code và PDF này.

| # | Mục theo đề 6.2 | Nội dung | Lấy từ | Ai |
|---|---|---|---|---|
| 2 | Kiến trúc và sơ đồ lớp | Sơ đồ: Client, Server (3 biến thể), Collector, Simulation của thầy; sơ đồ lớp `AsyncServerLP` và 3 lớp con; luồng sự kiện của một request (REQUEST, CPU_DONE, IO_DONE, RESPONSE) | `sysmodel/base.py`, `docs/MODEL_GUIDE.md` | 1 và 7 |
| 3 | Mô tả workload | Poisson với λ, thời gian CPU và I/O (mũ hoặc hằng), timeout, 3 dòng ngẫu nhiên độc lập, cùng seed thì cùng dãy request cho cả ba mô hình | `sysmodel/workload.py`, `docs/DECISIONS.md` mục 8 | 6 |
| 4 | Mô tả thí nghiệm | Yếu tố và mức (λ, `io_mean`, `thread_limit`), 20 seed, cửa sổ 30 s, bỏ 5 s đầu, lưới chính và lưới độ nhạy, thời gian chạy | `experiments/run_grid.py`, `docs/DECISIONS.md` mục 6 và 9 | 6 |
| 5a | Mô tả từng cơ chế | Mỗi cơ chế một đoạn: đại diện thật, quy tắc mô hình hóa, điều gì mô hình **không** thể hiện | `docs/REPORT_PARTS.md` + `docs/DECISIONS.md` mục 11 | 2, 3, 4 |
| 5b | Verification | Sửa `LadderQueue` (6 test fail rồi pass), test lõi, khớp công thức M/M/1 và M/G/1, định luật Little, test từng mô hình, test chéo, mutation | `tests/`, `sysmodel/checks.py` | 5 |
| 5c | Validation | So xu hướng với bài so sánh bên thứ ba đã đăng diễn đàn, nói rõ chỗ khớp và chỗ lệch, vì sao lệch | bài tham chiếu | 5 |
| 5d | Kết quả và đánh giá | Biểu đồ 1 đến 5 (có thanh sai số 95%), bảng tóm tắt, kết luận kèm "khác biệt lớn hơn khoảng tin cậy không" | `results/figures/`, `summary.md` | 7 |
| 5e | Hạn chế | Một đoạn CPU rồi một đoạn I/O, không hủy request, hằng số chi phí là giả định, Bun có thể không đúng phân loại | `docs/DECISIONS.md` mục 13 | 1 |
| 6 | Hướng dẫn sử dụng | Cài đặt, chạy test, chạy thí nghiệm nhanh và đầy đủ, vẽ biểu đồ, đọc CSV | `docs/USER_MANUAL.md` | 1 |

## Quy tắc khi viết

- Mỗi số trong báo cáo phải truy ra được một dòng trong CSV hoặc một test. Người 7 kiểm tra lần cuối.
- Giả định thì ghi là giả định. Chỗ nào là của thầy (phân loại ba cơ chế) và chỗ nào là của nhóm (bảng ánh xạ ở mục 11 của DECISIONS) phải tách riêng.
- Không viết kết luận mạnh hơn dữ liệu cho phép. Khoảng tin cậy chồng nhau thì nói "chưa phân biệt được".
- Không nói mô phỏng "chứng minh Node.js nhanh hơn Bun". Mô phỏng chỉ nói: **với các giả định này**, cơ chế nào hợp với loại tải nào.
- Mọi người trong nhóm phải đọc cả báo cáo trước khi nộp, vì vấn đáp có thể hỏi bất kỳ phần nào.
