# Hướng dẫn agent

Đọc README.md, docs/agent/CONTEXT_GUIDE.md và docs/planning/MODULE_OWNERSHIP.md. Đây là repo đặc tả, chưa triển khai sản phẩm.

- Chỉ sửa phạm vi task; phối hợp owner trước khi sửa module khác. Không hoàn tác thay đổi người khác.
- Không tự đổi API/schema/enum/feature. Nguồn chuẩn spec-first: contracts/v1.json; quy trình đổi tại docs/development/GIT_WORKFLOW.md.
- Không copy Chessany hoặc tái cấu trúc hàng loạt khi chưa có quyền và task cụ thể.
- Không commit secret, dữ liệu cá nhân, node_modules, artifact lớn. Không báo test pass nếu chưa chạy.
- Lệnh repo: `python scripts/check_docs.py`, `python scripts/audit_dataset.py --help`; kết quả tại docs/quality/VALIDATION.md. Lệnh chạy sản phẩm trong README là dự kiến.
- Bàn giao phải có file sửa, tác động contract, check thực tế, hạn chế và reviewer. Mỗi người chịu trách nhiệm test/tài liệu phần mình.
