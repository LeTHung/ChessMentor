# Quy trình Pilot & Thu dữ liệu TV1 (T10)

Tài liệu này là biên bản kiểm tra vận hành cho **TV1 — Trần Nhựt Phong** (phối hợp TV2 và TV3) trước và trong đợt thu dữ liệu thật theo [TASK_BREAKDOWN](../planning/TASK_BREAKDOWN.md) và [EVALUATION](../ml/EVALUATION.md).

## 1. Mục tiêu tuyển mẫu & nguyên tắc đồng ý (Consent)

- **Quy mô mục tiêu:** 30–36 người tham gia × 4 buổi × 15 bài luyện tập (`source='real'`), mỗi thành viên phụ trách mời và theo dõi khoảng 10–12 người.
- **Giả danh:** Người học tạo hồ sơ bằng tên hiển thị 1–40 ký tự (ví dụ `NguoiHoc_01`), không nhập tên thật/email/SĐT vào hệ thống.
- **Consent bắt buộc trước thu huấn luyện:** Người từ chối (`consent=false`) vẫn được luyện đầy đủ nhưng mọi lượt luyện mang cờ `consent_at_start=0` và bị loại khỏi tập huấn luyện.
- **Quyền rút dữ liệu (UC09):** Khi người học yêu cầu xóa hồ sơ, thực hiện qua nút **Xóa hồ sơ** (`DELETE /api/v1/learners/{id}`) — xóa dây chuyền toàn bộ bảng liên quan và ghi mã băm ẩn danh vào `deletion_tombstones`. Giải thích rõ mô hình đã huấn luyện trước đó chỉ loại bỏ ảnh hưởng sau lần retrain kế tiếp.

## 2. Phân nhóm đối hoán 2×2

Khi tạo hồ sơ qua `POST /api/v1/learners`, máy chủ tự động xoay vòng cân bằng 4 tổ hợp:

| STT mod 4 | `experiment_group` | `pretest_form` | `posttest_form` |
|---|---|---|---|
| 0 | `personalized` | A | B |
| 1 | `fixed` | B | A |
| 2 | `personalized` | B | A |
| 3 | `fixed` | A | B |

Hai bộ đề `A` và `B` nằm tại [assessment_sets_v1.json](../../data/manifests/assessment_sets_v1.json) (12 bài/bộ: 4 `fork`, 4 `pin`, 4 `mate`, `mean_rating = 1071.7`, phân bố `solution_plies` giống hệt nhau, 0 trùng `position_group` với kho 3.000 bài luyện của TV2).

## 3. Checklist buổi Pilot (ngày 8–9)

- [ ] Khởi động SQLite 17 bảng (`backend/app/db/schema.sql`), bootstrap `device_token` bằng `python -m backend.app.tv1.bootstrap_device` (chỉ lưu hash SHA-256).
- [ ] Xác nhận màn **Đánh giá Pre/Post** tự dừng Stockfish/Coach, ẩn `themes`, ẩn xác suất AI và khóa gợi ý (`HTTP 409 HINT_NOT_ALLOWED`).
- [ ] Xác nhận gửi nước đi sai luật trả `422 ILLEGAL_MOVE` và giữ nguyên thế cờ; tải lại trang giữa câu khôi phục đúng `current_fen` và đồng hồ máy chủ 300 giây.
- [ ] Đo thời lượng trung bình hoàn thành 12 câu Pretest và 15 bài luyện tập; ghi nhận các thế cờ có lời giải tương đương hoặc quá khó/dễ.
- [ ] Kiểm tra màn **Tiến bộ & Chủ đề**: `Pretest`/`Posttest` chưa làm hiển thị `"Chưa làm"` (không đổi thành `0`), các chỉ số luyện tập chỉ lấy `mode='practice'` và `source='real'`.
- [ ] Ghi biên bản pilot trước khi mở thu chính thức (ngày 10–19, dự phòng đến ngày 21).

## 4. Tách bạch dữ liệu thật và dữ liệu mô phỏng

- **Tuyệt đối không trộn `source='synthetic'`** (bao gồm benchmark tái lập `seed=42` hoặc chế độ Mock cục bộ trong trình duyệt) vào `ProgressSummary`, tập huấn luyện V1/V2 hay báo cáo đánh giá người học thật.
- Nếu đến ngày 21 số mẫu thật chưa đạt ngưỡng tối thiểu, ghi rõ số lượng thực tế sau lọc, khoảng tin cậy và giới hạn kết luận theo quy định của đồ án.
