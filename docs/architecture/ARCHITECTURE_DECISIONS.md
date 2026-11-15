# ADR

| ADR | Bối cảnh | Quyết định/lý do | Hệ quả | Trạng thái |
|---|---|---|---|---|
| 001 | 3 người, 8 tuần | FastAPI+SQLite cùng ML | Dễ local, hạn chế nhiều writer | Chốt đề xuất |
| 002 | Nền proprietary | Repo docs riêng | Xin phép hoặc tự viết UI | Chốt |
| 003 | Chưa có backend | Spec-first contracts/v1.json | Chuyển OpenAPI trong PR cả ba review | Chốt v1 |
| 004 | Ít dữ liệu | Logistic Regression L2 | Dễ giải thích, hạn chế phi tuyến | Chốt |
| 005 | Client không tin cậy | Server tính nhãn | Cần luật server/revision | Chốt |
| 006 | Retrain có thể tệ | Gate + rollback | Không hứa luôn cải thiện | Chốt |
| 007 | Chưa có interactions | Thu thật, synthetic riêng | Thiếu mẫu cần báo giảng viên | Cần xác nhận |

Thêm ADR mới có ngày, owner/reviewer, migration và phương án bỏ qua; không viết lại lịch sử. [Câu hỏi](../quality/KNOWN_ISSUES.md).
