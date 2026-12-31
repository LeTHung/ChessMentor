# Phân công theo chức năng

Mỗi người sở hữu giao diện, API, phần lưu trữ, kiểm thử và báo cáo của chức năng mình.

| Thành viên | Chức năng | Phạm vi | Review |
|---|---|---|---|
| TV1 — Trần Nhựt Phong | Đánh giá và tiến bộ | Hồ sơ/consent, UC09 xóa hồ sơ cascade & `deletion_tombstones`, gán `experiment_group`/`pretest_form`, pretest/posttest (phối hợp TV2 tách 2 bộ đề đối ứng A/B 24 bài, chế độ thi nghiêm ngặt), báo cáo tiến bộ Live View 3 chặng + vạch mục tiêu 70% | TV2 |
| TV2 — Lê Tiến Hưng | Luyện giải bài | Kho puzzle (mốc tuần 1 ≥100, kho chính thức 3.000 bài + phối hợp tách 24 bài A/B), adapter bàn cờ Chessany (tự dừng Stockfish/Coach), ẩn `themes` lúc `active`, Mentor Card & Quick Replies trên màn luyện, tóm tắt cuối buổi (UC06), kiểm tra nước/đáp tự động, một mức gợi ý, lưu/export lượt luyện, `audit_dataset.py` và E2E/đo P95 | TV3 |
| TV3 — Khổng Phú Cường | Đề xuất cá nhân hóa | Thành phần đề xuất/lý do, Màn Quản trị ML (`src/modules/admin/` + rollback UI), API đề xuất/huấn luyện, baseline Elo, nhánh đối chứng `fixed` vs `personalized`, Logistic Regression L2, đối chứng 7 mô hình (NB/DT/kNN + Prior/Elo/LR V1/V2), lệnh cập nhật thủ công, lưu phiên bản, kiểm định Mann-Whitney U và biểu đồ đánh giá | TV1 |

Ngày 1–3 chốt ba dữ liệu dùng chung: hồ sơ, puzzle và lượt luyện. Phong bàn giao ID hồ sơ và kết quả đánh giá; Hưng bàn giao puzzle và bản ghi lượt luyện gồm ngữ cảnh, hành động, kết quả; Cường bàn giao bài đề xuất và lý do để Hưng mở bài. Cả ba cùng tuyển người, thu dữ liệu và diễn tập.

Mỗi chức năng có module frontend và route/service riêng. Dùng chung SQLite, client API và navigation; Hưng điều phối PR chạm schema, App/nav hoặc lockfile, người sở hữu chức năng vẫn viết thay đổi của mình. Assessment dùng lại màn làm bài của Hưng ở chế độ không gợi ý. Giữ cửa mở cho thêm chủ đề, gợi ý và thay mô hình qua contract có phiên bản. Xem [backlog](TASK_BREAKDOWN.md) và [lịch](IMPLEMENTATION_PLAN.md).
