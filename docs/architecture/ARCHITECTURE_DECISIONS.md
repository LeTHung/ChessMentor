# ADR

| ADR | Bối cảnh | Quyết định/lý do | Hệ quả | Trạng thái |
|---|---|---|---|---|
| 001 | 3 người, lịch gốc 8 tuần | FastAPI+SQLite cùng ML | Dễ local, hạn chế nhiều writer | Chốt đề xuất |
| 002 | Nền proprietary | Repo docs riêng | Xin phép hoặc tự viết UI | Chốt |
| 003 | Chưa có backend | Spec-first contracts/v1.json | Chuyển OpenAPI trong PR cả ba review | Chốt v1 |
| 004 | Ít dữ liệu | Logistic Regression L2 | Dễ giải thích, hạn chế phi tuyến | Chốt |
| 005 | Client không tin cậy | Server tính nhãn | Cần luật server/revision | Chốt |
| 006 | Retrain có thể tệ | Gate + rollback | Không hứa luôn cải thiện | Chốt |
| 007 | Chưa có interactions | Thu thật, synthetic riêng | Thiếu mẫu cần báo giảng viên | Cần xác nhận |

Thêm ADR mới có ngày, owner/reviewer, migration và phương án bỏ qua; không viết lại lịch sử. [Câu hỏi](../quality/KNOWN_ISSUES.md).

## ADR 008 — Rút lịch xuống 4 tuần (15/11/2026)

Theo yêu cầu chủ dự án, lịch chính đổi thành 4 tuần, dự trù khoảng 20 giờ/người/tuần. TV1 Trần Nhựt Phong, TV2 Lê Tiến Hưng, TV3 Khổng Phú Cường. Giữ kiến trúc/contract v1, đưa slice lên cuối tuần 1, thu thật tuần 2–3, nghiệm thu tuần 4. Cắt mở rộng và UI phụ; giữ kiểm soát dữ liệu/consent. ADR 001 giữ bối cảnh lịch sử; lịch có hiệu lực ở IMPLEMENTATION_PLAN. Hệ quả: tuyển ngày 1, kết quả học tập thời gian ngắn chỉ thăm dò. Trạng thái: thời hạn và thành viên đã chốt theo người dùng; ngân sách giờ là ước lượng cần nhóm cân đối.
