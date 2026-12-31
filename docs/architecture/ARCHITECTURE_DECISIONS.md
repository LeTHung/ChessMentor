# ADR

| ADR | Bối cảnh | Quyết định/lý do | Hệ quả | Trạng thái |
|---|---|---|---|---|
| 001 | 3 người, lịch gốc 8 tuần | FastAPI+SQLite cùng ML | Dễ local, hạn chế nhiều writer | Chốt đề xuất |
| 002 | Nền proprietary | Repo docs riêng | Quyết định cũ thay bằng ADR 009 | Đã thay thế |
| 003 | Chưa có backend | Spec-first contracts/v1.json | Chuyển OpenAPI trong PR cả ba review | Chốt v1 |
| 004 | Ít dữ liệu | Logistic Regression L2 | Dễ giải thích, hạn chế phi tuyến | Chốt |
| 005 | Client không tin cậy | Server tính nhãn | Cần luật server/revision | Chốt |
| 006 | Retrain có thể tệ | Gate + rollback | Không hứa luôn cải thiện | Chốt |
| 007 | Chưa có interactions | Thu thật, synthetic riêng | Thiếu mẫu cần báo giảng viên | Cần xác nhận |

Thêm ADR mới có ngày, owner/reviewer, migration và phương án bỏ qua; không viết lại lịch sử. [Câu hỏi](../quality/KNOWN_ISSUES.md).

## ADR 008 — Rút lịch xuống 4 tuần (15/11/2026)

Theo yêu cầu chủ dự án, lịch chính đổi thành 4 tuần, dự trù khoảng 20 giờ/người/tuần. TV1 Trần Nhựt Phong, TV2 Lê Tiến Hưng, TV3 Khổng Phú Cường. Giữ kiến trúc/contract v1, đưa slice lên cuối tuần 1, thu thật tuần 2–3, nghiệm thu tuần 4. Cắt mở rộng và UI phụ; giữ kiểm soát dữ liệu/consent. ADR 001 giữ bối cảnh lịch sử; lịch có hiệu lực ở IMPLEMENTATION_PLAN. Hệ quả: tuyển ngày 1, kết quả học tập thời gian ngắn chỉ thăm dò. Trạng thái: thời hạn và thành viên đã chốt theo người dùng; ngân sách giờ là ước lượng cần nhóm cân đối.

## ADR 009 — Nhập nguyên nền Chessany local (19/11/2026)

Chủ dự án yêu cầu dùng nguyên ../chessany, không xây lại từ đầu. Nhập 150 file tracked, giữ UI/engine/Android/assets và notice, giữ .git/docs/contracts của nhóm. Workflow deploy/release lưu tham chiếu không active. Thay ADR 002 và phương án UI tự viết.

TV1 mở rộng navigation/ChessgroundBoard qua adapter, state luyện riêng. TV2 bổ sung FastAPI/SQLite/telemetry/registry; TV3 ML học tương tác. Giữ contract v1, lịch 4 tuần. Đây là thay đổi nền/phân công, không khẳng định backend/ML đã chạy. Owner TV2; reviewer TV1 nền/UI, TV3 ML/data. [Tiêu chí môn học](../product/COURSE_REQUIREMENTS.md).

## ADR — Phân công theo chức năng

Kế hoạch hiện hành thay thế cách chia cắt ngang FE/BE cũ nêu trong ADR 009 bằng mô hình phân công theo chức năng dọc: mỗi thành viên sở hữu giao diện, API, lưu trữ, kiểm thử và báo cáo của chức năng mình (TV1: đánh giá & tiến bộ; TV2: luyện giải bài & điều phối file chung gồm schema 17 bảng, `App`/`nav`, `package.json`/lockfile; TV3: đề xuất cá nhân hóa, ML & màn quản trị ML). Bản 4 tuần giữ một mức gợi ý (`level=1`) và cơ chế cập nhật mô hình thủ công có Validation Gate và rollback. Xem [phân công hiện hành](../planning/MODULE_OWNERSHIP.md).
