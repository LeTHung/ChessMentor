# Checklist review

- Correctness: transition active/terminal, deadline, line nhiều nước, castling/promotion, revision và idempotency có transaction?
- API: field/enum/null/status khớp nguồn chuẩn? Public payload có lộ lời giải/artifact/token?
- Dữ liệu: consent, provenance, unique first exposure và split group disjoint? Không đếm puzzle thành interaction?
- ML: feature chỉ history trước cutoff? Scaler train-only? Test không dùng tune? Source synthetic tách? Run/version/hash/rollback đầy đủ?
- Security: sở hữu nested resource, device/profile/admin token tách, không log secret/dữ liệu thật?
- Tests: có case lỗi/cạnh tranh đúng rủi ro, ghi lệnh và kết quả thật? Docs/migration/mock/client cập nhật cùng PR?
- Handoff: owner/reviewer rõ, không làm mất code người khác; hạn chế/known issues được ghi.

Review chặn merge nếu leakage, thiếu quyền dữ liệu, label client hoặc không giữ transaction; góp ý style không thay formatter đã chốt. [DoD](../quality/DEFINITION_OF_DONE.md).
