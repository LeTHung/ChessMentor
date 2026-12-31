# Kế hoạch triển khai 4 tuần

ChessMentor là huấn luyện viên chiến thuật cờ vua cá nhân hóa. MVP local gồm 5 màn hình mở rộng (Hồ sơ & quyền dữ liệu, Đánh giá Pre/Post, Luyện tập kèm Mentor Card & Quick Replies, Tiến bộ Live View 3 chặng + vạch 70%, Quản trị ML), 17 bảng SQLite, ba chủ đề fork/pin/mate, một gợi ý chủ đề (`level=1`), Logistic Regression L2 kèm nhánh đối chứng `fixed` và cơ chế cập nhật mô hình thủ công có Validation Gate và rollback.

| Tuần | Phong — Đánh giá và tiến bộ | Hưng — Luyện giải bài | Cường — Đề xuất | Bàn giao |
|---|---|---|---|---|
| 1 | Hồ sơ, consent, UC09 xóa dữ liệu, gán A/B và chuẩn bị hai bộ đề đối ứng | Kho puzzle, schema 17 bảng, mở bài, xác thực UCI, tự dừng Stockfish/Coach và lưu lượt | Chọn bài baseline Elo, khung `personalized` vs `fixed`, trả xác suất & lý do | Cuối tuần chạy hồ sơ → mở bài → lưu → nhận bài kế |
| 2 | Pretest chế độ thi nghiêm ngặt, trang tiến bộ Live View 3 chặng, pilot | Mở rộng kho bài, Mentor Card/Quick Replies, gợi ý `level=1`, ẩn `themes` khi `active`, export & kiểm biên `audit_dataset.py` | Pipeline `features-v1`, kiểm định chống rò rỉ và khung Màn Quản trị ML | Pilot trước khi thu chính thức. Cả ba cùng thu tuần 2–3 |
| 3 | Hoàn thiện bảng đối chiếu Pre/Post theo chủ đề (`"Chưa làm"` thay vì 0) | Kiểm dữ liệu, sửa lỗi luyện tập và chuẩn bị bộ E2E `TC01–TC10` | Huấn luyện LR V1/V2, đối chứng mô hình cổ điển (NB/DT/kNN), Validation Gate, rollback UI | Chốt số mẫu và chạy luồng cập nhật trên dữ liệu thu được |
| 4 | Posttest và đo tiến bộ (kèm Mann-Whitney U) | Kiểm luồng E2E `TC01–TC10`, đo độ trễ API `P95 < 500ms` trên máy demo | So sánh 7 phương pháp trên cùng holdout, biểu đồ đánh giá (Log Loss/Brier, Reliability, trọng số) | Đồng bộ số liệu báo cáo, diễn tập và bàn giao ngày 28 |

Tuần 1 chốt dữ liệu chung trước khi ghép. Từ ngày 1 cả ba tuyển người, mục tiêu 30 người × 4 buổi × 15 bài luyện. Theo dõi số mẫu hợp lệ và xác nhận với thầy mốc 1.000 áp dụng cho tổng hay riêng tập train. Nếu thiếu mẫu, báo số thực và giới hạn. Dùng kết quả test để quyết định có thể kết luận mô hình cải thiện hay chưa.

Demo: đánh giá → giao bài vừa sức → luyện và lưu ngữ cảnh/hành động/kết quả → cập nhật bằng lượt luyện mới → so bản cũ/mới và xem bài tiếp theo. Đo riêng điểm pre/post của người học. Mở rộng sau qua các module và contract có phiên bản.

[Phân công](MODULE_OWNERSHIP.md) · [Backlog](TASK_BREAKDOWN.md) · [Kế hoạch dữ liệu](../ml/DATA_PLAN.md).
