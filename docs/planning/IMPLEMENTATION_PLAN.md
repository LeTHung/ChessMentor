# Kế hoạch triển khai 4 tuần

Thời hạn chính: **4 tuần (28 ngày từ ngày nhóm bắt đầu)**. TV1: **Trần Nhựt Phong**; TV2: **Lê Tiến Hưng**; TV3: **Khổng Phú Cường**. Dự trù khoảng 20 giờ/người/tuần, cần nhóm cân đối lịch thực tế. Chưa ấn định ngày bắt đầu hoặc ngày nộp cụ thể.

| Phase/thời gian | TV1 — Trần Nhựt Phong | TV2 — Lê Tiến Hưng | TV3 — Khổng Phú Cường | Song song và bàn giao | Deliverable/gate/demo |
|---|---|---|---|---|---|
| P0 / Tuần 1, ngày 1–3 | Smoke UI Chessany, adapter ChessgroundBoard, mock module, review API | Kiểm import/build, manifest, contract, schema | Audit nguồn, importer, feature schema | Contract→mock/interface; UI/data độc lập | Nền Chessany giữ nguyên, consent/fixture; ngày 3 demo module mock trên UI cũ, cả ba duyệt contract |
| P1 / Tuần 1, ngày 4–7 | Board luyện, API client, state phiên | Session, move, attempt, baseline; telemetry tối thiểu | 100 puzzle hợp lệ, baseline và scaffold feature | Puzzle→API→UI; ghép từ ngày 5, kiểm mỗi ngày | Ngày 7 mở→trả→lưu→bài tiếp thật; retry không trùng, consent/log đủ pilot |
| P2 / Tuần 2, ngày 8–14 | Pretest/hint/dashboard tối thiểu; tổ chức pilot | Telemetry/export, auth và validation | Feature builder, audit, LR pilot, split | Ngày 8–9 pilot 5 người, sửa lỗi rồi thu chính thức; snapshot→ML song song UI | Khóa schema/protocol trước thu; 2 buổi/người ngày 10–14; ngày 14 demo dashboard/audit |
| P3 / Tuần 3, ngày 15–21 | Lý do đề xuất/banner, hỗ trợ thu | Admin job/registry/rollback, export | 2 buổi còn lại ngày 15–19, train/gate/policy | Scaffold job/policy từ tuần 2; artifact thật→registry→UI ngày 20–21 | Chốt dữ liệu ngày 19, dự phòng đến 21; audit mục tiêu ≥1.000 real train khi cần; demo update/reject có hash |
| P4 / Tuần 4, ngày 22–28 | Posttest, E2E, usability/slide UX | Máy mới/backup, báo cáo hệ thống | Posttest, đánh giá khóa, báo cáo ML | Posttest ngày 22–23; phân tích/hardening song song, đóng băng code ngày 25 | Máy mới ngày 26, rehearsal 27, bàn giao 28; AC/DoD có bằng chứng và giới hạn |

## Phạm vi giữ và cắt

Giữ hồ sơ local, 3 chủ đề fork/pin/mate, assessment, luyện nhiều nước, 3 mức hint, telemetry, Logistic Regression, retrain có gate/rollback và dashboard đơn giản. Giữ toàn bộ chức năng Chessany đã nhập, gồm phân tích cả ván và Android shell. Không phát triển mobile mới, chatbot, sinh puzzle, đối thủ học cá nhân hóa hoặc UI trang trí phức tạp trong đợt 4 tuần. Không thêm microservices/cloud, không dựng lại frontend. Thêm module luyện lên navigation hiện có.

## Nhịp phối hợp và gate

Mỗi ngày cập nhật blocker ngắn; ngày 5 trở đi ghép vào dev thường xuyên, cuối mỗi tuần demo 15 phút. TV2 điều phối; mỗi người kiểm thử và viết báo cáo phần mình ngay trong tuần. Gate không đạt thì sửa trước mở thu thật/kích hoạt model; cắt UI phụ, không cắt consent/validation/leakage checks.

Tuyển và hẹn lịch từ ngày 1, mỗi thành viên khoảng 10 người. Pretest trước buổi luyện đầu, posttest sau buổi cuối; 4 buổi luyện ngày 10–19, không cộng pre/post vào mẫu train. Hiệu quả học tập trong thời gian ngắn chỉ là thăm dò. Ngày 14 hụt lịch thì tuyển dự phòng để thu bù trước ngày 21. Nếu vẫn thiếu, báo số thực và giới hạn; không nhân bản hoặc âm thầm kéo quá 4 tuần.

[Backlog và ba ngày đầu](TASK_BREAKDOWN.md), [dependency](DEPENDENCY_MAP.md), [dữ liệu](../ml/DATA_PLAN.md), [demo cuối](../ml/EVALUATION.md).
