# Phân công theo chức năng

Mỗi người sở hữu giao diện, API, phần lưu trữ, kiểm thử và báo cáo của chức năng mình.

| Thành viên | Chức năng | Phạm vi | Review |
|---|---|---|---|
| TV1 — Trần Nhựt Phong | Đánh giá và tiến bộ | Hồ sơ/consent, pretest/posttest, hai bộ đề tương đương, điểm theo chủ đề và báo cáo tiến bộ | TV2 |
| TV2 — Lê Tiến Hưng | Luyện giải bài | Kho puzzle, adapter bàn cờ Chessany, kiểm tra nước và đáp tự động, một mức gợi ý, lưu kết quả và export lượt luyện | TV3 |
| TV3 — Khổng Phú Cường | Đề xuất cá nhân hóa | Giao diện đề xuất/lý do, API, baseline, Logistic Regression, lệnh cập nhật thủ công, lưu phiên bản và so sánh mô hình | TV1 |

Ngày 1–3 chốt ba dữ liệu dùng chung: hồ sơ, puzzle và lượt luyện. Phong bàn giao ID hồ sơ và kết quả đánh giá; Hưng bàn giao puzzle và bản ghi lượt luyện gồm ngữ cảnh, hành động, kết quả; Cường bàn giao bài đề xuất và lý do để Hưng mở bài. Cả ba cùng tuyển người, thu dữ liệu và diễn tập.

Mỗi chức năng có module frontend và route/service riêng. Dùng chung SQLite, client API và navigation; Hưng điều phối PR chạm schema, App/nav hoặc lockfile, người sở hữu chức năng vẫn viết thay đổi của mình. Assessment dùng lại màn làm bài của Hưng ở chế độ không gợi ý. Giữ cửa mở cho thêm chủ đề, gợi ý và thay mô hình qua contract có phiên bản. Xem [backlog](TASK_BREAKDOWN.md) và [lịch](IMPLEMENTATION_PLAN.md).
