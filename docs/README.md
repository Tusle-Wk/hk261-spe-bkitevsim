# Thư mục `docs/`

Thư mục này chứa **tài liệu làm việc nội bộ của nhóm** trong lúc làm bài, không phải báo cáo nộp. Báo cáo nộp là file PDF riêng. Các file `.md` dưới đây được viết để các thành viên đọc và thống nhất cách làm, nên giọng văn là ghi chú nội bộ (ví dụ "bạn viết một file…", "người 1", "người 7").

| File | Dùng để làm gì | Đọc khi |
|---|---|---|
| `DECISIONS.md` | Các quyết định thiết kế chung của nhóm theo 10 bước của đề (mục 1–10), cách ánh xạ ba cơ chế sang mô hình (mục 11), kế hoạch verification/validation (mục 12), hạn chế (mục 13). Mỗi quyết định ghi căn cứ; chữ GIẢ ĐỊNH là nhóm tự chọn. | muốn biết vì sao nhóm chọn một tham số hay một cách mô hình hóa |
| `FORMULAS_AND_SOURCES.md` | Danh sách công thức, hằng số và nguồn của từng con số trong báo cáo. Mỗi số gắn một nhãn: [CHỌN], [GIẢ ĐỊNH], [ĐO], [CÔNG THỨC], [BẢNG]. | muốn truy một con số trong báo cáo về công thức hoặc cột CSV |
| `MODEL_GUIDE.md` | Hướng dẫn cho ba thành viên viết ba file trong `sysmodel/models/` (event loop, kernel thread, virtual thread): hàm cần viết, công cụ có sẵn, test bắt buộc. | muốn thêm hoặc sửa một mô hình server |
| `USER_MANUAL.md` | Hướng dẫn cài đặt, chạy test, chạy thí nghiệm, đọc kết quả. Nội dung tương ứng mục 6 của báo cáo. | muốn chạy lại code |
| `REPORT_OUTLINE.md` | Dàn bài báo cáo theo mục 6.2 của đề: mỗi mục lấy nội dung từ đâu và ai viết. | muốn biết báo cáo được ghép từ đâu |
| `REPORT_PARTS.md` | Phân công từng phần báo cáo, ghi chú kiểm tra chéo giữa các thành viên, các vấn đề tìm thấy trong lúc làm. | muốn xem việc kiểm tra chéo nội bộ |
| `report_parts/` | Bản nháp phần viết của từng thành viên (A: event loop, B: kernel thread, C: virtual thread, D: verification và validation, E: workload và thí nghiệm). | muốn xem bản nháp từng người |
| `diagrams/` | Ba hình dùng trong báo cáo: kiến trúc, sơ đồ lớp, luồng một request. | — |

Lưu ý khi đọc:
- Các ghi chú trong `REPORT_PARTS.md` về kiểm tra chéo là nhật ký làm việc trong lúc làm bài.
- Khi nội dung trong `docs/` khác báo cáo PDF, lấy báo cáo PDF làm chuẩn.
- Mã nguồn nằm ở `bkitevsim/` (framework của giảng viên, chỉ sửa `queues/ladder_queue.py`), `sysmodel/`, `experiments/`, `tests/`; số liệu ở `results/`.