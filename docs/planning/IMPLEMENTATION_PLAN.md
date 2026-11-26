# Kế hoạch triển khai 4 tuần

ChessMentor là huấn luyện viên chiến thuật cờ vua cá nhân hóa. MVP local gồm ba chủ đề fork, pin, mate, một gợi ý về chủ đề, một Logistic Regression, một màn hình tiến bộ và lệnh cập nhật mô hình chạy thủ công.

| Tuần | Phong — Đánh giá và tiến bộ | Hưng — Luyện giải bài | Cường — Đề xuất | Bàn giao |
|---|---|---|---|---|
| 1 | Hồ sơ, consent, chuẩn bị hai bộ đề | Kho puzzle, mở bài, xác thực và lưu lượt | Chọn bài theo quy tắc đơn giản, trả lý do | Cuối tuần chạy hồ sơ → mở bài → lưu → nhận bài kế |
| 2 | Pretest, trang tiến bộ, pilot | Puzzle nhiều nước, gợi ý, export | Pipeline feature và kiểm định thử | Pilot trước khi thu chính thức. Cả ba cùng thu tuần 2–3 |
| 3 | Hoàn thiện báo cáo theo chủ đề | Kiểm dữ liệu và sửa lỗi luyện tập | Huấn luyện LR, đề xuất, cập nhật thủ công và ghi phiên bản | Chốt số mẫu và chạy luồng cập nhật trên dữ liệu thu được |
| 4 | Posttest và đo tiến bộ | Kiểm luồng trên máy demo | So mô hình cũ/mới trên cùng holdout | Báo cáo, diễn tập và bàn giao ngày 28 |

Tuần 1 chốt dữ liệu chung trước khi ghép. Từ ngày 1 cả ba tuyển người, mục tiêu 30 người × 4 buổi × 15 bài luyện. Theo dõi số mẫu hợp lệ và xác nhận với thầy mốc 1.000 áp dụng cho tổng hay riêng tập train. Nếu thiếu mẫu, báo số thực và giới hạn. Dùng kết quả test để quyết định có thể kết luận mô hình cải thiện hay chưa.

Demo: đánh giá → giao bài vừa sức → luyện và lưu ngữ cảnh/hành động/kết quả → cập nhật bằng lượt luyện mới → so bản cũ/mới và xem bài tiếp theo. Đo riêng điểm pre/post của người học. Mở rộng sau qua các module và contract có phiên bản.

[Phân công](MODULE_OWNERSHIP.md) · [Backlog](TASK_BREAKDOWN.md) · [Kế hoạch dữ liệu](../ml/DATA_PLAN.md).
