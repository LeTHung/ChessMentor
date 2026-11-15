# Workflow agent

Đọc context → xác định task ID/owner/đường dẫn → kiểm git status và contract → thay đổi nhỏ trong scope → check liên quan → cập nhật tài liệu tác động → bàn giao file/check/hạn chế/reviewer.

Không sửa mã người khác hoặc API để tiện hoàn thành task. Nếu thiếu input dùng fixture chuẩn và ghi rõ mock; không bịa kết quả test/data. Contract change cần proposal trước. Xem [review](CODE_REVIEW.md), [context](CONTEXT_GUIDE.md), [Git](../development/GIT_WORKFLOW.md).
