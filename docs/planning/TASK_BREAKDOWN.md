# Backlog 4 tuần và ba ngày đầu

TV1 — Trần Nhựt Phong; TV2 — Lê Tiến Hưng; TV3 — Khổng Phú Cường. Giữ ID và dependency để ba người triển khai song song.

| ID | Owner/review | Phụ thuộc | Đầu ra | Nghiệm thu |
|---|---|---|---|---|
| T01 | TV2/TV1+TV3 | — | Nhập nền Chessany, manifest, cài/build, kiểm nguyên trạng và ranh giới dừng Stockfish/Coach khi vào chế độ ChessMentor | Nền chạy từ ChessMentor; UI cũ giữ nguyên; không active deploy upstream; dừng Stockfish/Coach khi vào luyện/kiểm tra |
| T02 | TV2/TV1+TV3 | T01 | Contract v1 (14 entities, 18 routes), schema SQLite 17 bảng (thêm `assessment_sets`, cột A/B `experiment_group`/`pretest_form` trên `users`) và fixture v1 | Field/enum/routes đồng nhất; 17 bảng khớp `backend/app/db/schema.sql`, `foreign_keys=ON`, WAL và các ràng buộc CHECK/unique |
| T03 | TV1/TV2 | T01,T02 | Hồ sơ, consent, UC09 xóa hồ sơ cascade & ghi `deletion_tombstones` + UI cảnh báo rút dữ liệu, gán `experiment_group`/`pretest_form`, bootstrap `device_token` và mock đánh giá | Tạo/chọn/xóa hồ sơ (204, 0 bản ghi dư, 1 tombstone) và bàn giao ID; từ chối consent vẫn trải nghiệm nhưng loại khỏi train |
| T04 | TV2/TV3 | T01 | Importer Lichess CC0 (mốc tuần 1 ≥100 bài; mở rộng kho chính thức 3.000 bài hoặc mốc chốt báo cáo) + phối hợp TV1 tách 24 bài cân bằng cho 2 bộ đề đối ứng A/B (`assessment_sets`) | Line hợp lệ, nguồn rõ; 2 bộ A/B mỗi bộ 12 bài (4 fork/4 pin/4 mate), chênh Elo ≤100 và tách biệt `position_group` khỏi kho luyện |
| T05 | TV2/TV3 | T02,T04 | API mở bài, chấm UCI nhiều nước, tự đáp đối thủ, timeout 300s, ẩn `themes`/lời giải khi `active`, mở khóa phản hồi + biến thiên Beta/Elo khi terminal | Retry không trùng (`Idempotency-Key`, khóa `revision`); không lộ `solution_uci`, `source_url` hay tên đòn chiến thuật khi đang làm |
| T06 | TV2/TV1 | T03,T05 | Màn Luyện tập trên `ChessgroundBoard` (tự dừng Stockfish/Coach), Mentor Card, Quick Replies (không LLM), 2 pha ẩn/hiện chủ đề & phản hồi, tóm tắt cuối buổi (UC06) và ghép hồ sơ + đề xuất baseline của TV3 | Mở, trả lời, lưu, xem phản hồi sau lượt, nhận bài kế; không dùng chatbot nhập chữ tự do hay lộ lời giải trước terminal |
| T07 | TV2/TV3 | T05 | Một mức gợi ý (`level=1`, khóa ở assessment), telemetry `focus`/`blur`, export JSONL private và kiểm biên `audit_dataset.py` (chặn >300s và >1 gợi ý) | Nhãn server và cutoff đúng; gợi ý lần hai/assessment trả 409; `audit_dataset.py` chặn đúng mọi lỗi biên và rò rỉ |
| T08 | TV1/TV2 | T06,T07 | Màn Đánh giá Pre/Post 12 câu chế độ thi nghiêm ngặt (đối hoán A↔B, khóa Stockfish/gợi ý 409, ẩn xác suất & Mentor Card) + Màn Tiến bộ Lộ trình thích nghi Live View | Pre/post tách biệt, hint bị chặn; Pretest chỉ hiệu chuẩn R₀/Beta khởi điểm và phân tầng dải `fixed` chứ không đưa vào `practice`; Live View 3 chặng, vạch mục tiêu 70%, lọc ≤366 ngày, bảng đối chiếu Pre/Post giữ `"Chưa làm"` thay vì 0 |
| T09 | TV3/TV2 | T04,T07 | Feature builder dùng chung (`features-v1`, 10 đặc trưng, `ended_at < started_at`) + kiểm toán chống rò rỉ dữ liệu | Không dùng dữ liệu tương lai, `user_id` hay `learner_rating`; loại hoàn toàn lượt `assessment` và `source='synthetic'` khỏi `prior_*`/train chính; tái dựng `feature_snapshot` khớp tuyệt đối tại `started_at` |
| T10 | TV1/TV2 | T06 | Pilot/thu dữ liệu thật (30–36 người × 4 buổi × 15 bài, cả ba hỗ trợ); tách riêng benchmark mô phỏng tái lập (`seed=42`, `source='synthetic'`) chỉ cho kiểm chứng kỹ thuật | Consent, lịch 30–36×4×15, biên bản pilot; ghi nhận minh bạch nếu thiếu mẫu thật, tuyệt đối không trộn synthetic vào đánh giá thật |
| T11 | TV3/TV1 | T09,T10 | Snapshot bất biến, huấn luyện LR ứng viên (V1/V2, `C ∈ {0.1,1,10}`) và đối chứng các mô hình cổ điển (Prior, Elo, Naïve Bayes, Decision Tree `max_depth=5`, kNN `k=15`, LR V1/V2 trên cùng holdout) | Count/split/hash, train≥1k khi yêu cầu; scaler fit train-only; báo đủ Log Loss, Brier, ROC-AUC, Accuracy và F1 trên cùng tập kiểm tra |
| T12 | TV3/TV2 | T07,T11 | Cơ chế cập nhật thủ công, Validation Gate, lưu phiên bản/SHA-256/rollback (≥2 bản) và Màn Quản trị ML (`src/modules/admin/` xem trạng thái, chạy train, đối chứng gate và nút khôi phục) | Giữ bản cũ nếu ứng viên lỗi hoặc không qua ngưỡng; đổi con trỏ active nguyên tử; mở PR contract nếu chuẩn hóa thêm route helper ngoài `v1.json` |
| T13 | TV3/TV1+TV2 | T11,T12 | Policy 80/20 + `|p-0,65|` cho `personalized` và nhánh đối chứng `fixed` (dải độ khó cố định theo Pretest), thực nghiệm ba tiêu chí, kiểm định Mann-Whitney U / bootstrap theo người học và biểu đồ đánh giá | Frozen/update cùng holdout; truy vết tương tác→model→đề xuất; có biểu đồ Log Loss/Brier, Reliability 5 bins + trọng số chuẩn hóa và Pre/Post |
| T14 | TV3/TV1+TV2 | T08,T12,T13 | Tích hợp thành phần đề xuất AI/giải thích/fallback vào luồng chung (Luyện tập + Quản trị ML) và kiểm thử E2E (`TC01–TC10`) kèm đo độ trễ API `P95 < 500ms` | Hiện lý do, kiểm reload và fallback Elo; bộ E2E `TC01–TC10` đạt đủ chức năng/bảo mật và độ trễ P95 < 500ms trên máy demo |
| T15 | TV2/TV1+TV3 | T14 | Hợp nhất module vào `dev`, kiểm máy mới theo docs, đồng bộ số liệu báo cáo cuối kỳ (quy mô kho bài, split train/val/test, tách bạch dữ liệu thật vs mô phỏng) và diễn tập bàn giao | Máy mới chạy theo docs; mọi người có phần báo cáo; số liệu giữa repo, docs và báo cáo nhất quán |

T10 bắt đầu tuyển/consent ngay P0, dependency T06 chỉ áp dụng buổi thu thật, không chặn tuyển. T13 có thể viết policy scaffold sớm với mock; nghiệm thu cần model/version thật.

## Checklist ba ngày đầu

| Người | Ngày1 | Ngày2 | Ngày3 |
|---|---|---|---|
| TV1 — Trần Nhựt Phong | Chạy nền và phác luồng hồ sơ | Chốt định dạng ID và bài kiểm tra | Mock hồ sơ và pretest |
| TV2 — Lê Tiến Hưng | Chạy nền và kiểm bàn cờ | Chốt lượt luyện và nguồn puzzle | Import thử và ghép bàn cờ |
| TV3 — Khổng Phú Cường | Chốt baseline và cách đo | Chốt input đề xuất | Mock đề xuất và pipeline |

Cả ba: ngày1 phân lịch/recruit, ngày2 thống nhất ownership, ngày3 demo mock + ghi blockers. Đã nhập mã nền không đồng nghĩa T01 đã review hết runtime, hoặc các task backend/ML đã hoàn thành. Xem VALIDATION cho check thực tế.

## Mốc bàn giao theo task

| Task | Mốc trong kế hoạch 28 ngày |
|---|---|
| T01,T02 | Ngày 1–2: kiểm nền/contract trước code phụ thuộc |
| T03,T04 | Ngày 2–3: mock và 100 puzzle hợp lệ |
| T05,T06 | Ngày 4–7: slice thật tích hợp trước cuối tuần 1 |
| **T07** | Telemetry/consent tối thiểu ngày 7, hoàn thiện hint/export ngày 9 |
| T08,T09 | Ngày 8–12: assessment/dashboard và feature audit |
| **T10** | Tuyển ngày 1–7; pilot ngày 8–9; thu ngày 10–19, dự phòng đến ngày 21 |
| **T11** | Pipeline pilot tuần 2; snapshot thật và ứng viên ngày 19–20 |
| T12,T13 | Scaffold với fixture tuần 2; tích hợp thật/gate/policy ngày 20–21; đánh giá khóa ngày 24–25 |
| **T14** | Case E2E viết từ tuần 1; nghiệm thu đầy đủ ngày 24–25 |
| **T15** | Máy mới ngày 26, rehearsal ngày 27, bàn giao ngày 28 |

Ngày 21 kiểm count sau lọc: thiếu mẫu phải ghi số thực tế và hướng xử lý với giảng viên, không dùng synthetic để báo đủ tương tác thật. Mỗi người viết báo cáo phần mình trong cả 4 tuần; ghép bản cuối trước ngày 25.
