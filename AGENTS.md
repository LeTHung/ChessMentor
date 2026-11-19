# Hướng dẫn agent

Đọc README.md, docs/agent/CONTEXT_GUIDE.md và docs/planning/MODULE_OWNERSHIP.md. Repo đã nhập nền ứng dụng Chessany local; backend và ML ChessMentor vẫn ở mức đặc tả.

- Quy trình nhánh: tạo nhánh công việc từ `dev`; mọi PR công việc merge vào `dev`. Chỉ merge `dev` vào `main` khi bản hoàn chỉnh đã nghiệm thu và nhóm duyệt. Không push trực tiếp hoặc force-push `main`/`dev`; xem docs/development/GIT_WORKFLOW.md.
- Chỉ sửa phạm vi task; phối hợp owner trước khi sửa module khác. Không hoàn tác thay đổi người khác.
- Không tự đổi API/schema/enum/feature. Nguồn chuẩn spec-first: contracts/v1.json; quy trình đổi tại docs/development/GIT_WORKFLOW.md.
- Theo yêu cầu chủ dự án ngày 19/11/2026, dùng nguyên nền Chessany local, không xây lại ứng dụng từ đầu. Giữ nguồn gốc/notice và chức năng cũ; chỉ mở rộng theo task, không tái cấu trúc hàng loạt.
- Không commit secret, dữ liệu cá nhân, node_modules, artifact lớn. Không báo test pass nếu chưa chạy.
- Lệnh repo: `npm ci`, `npm run dev`, `npm run build`, `python scripts/check_docs.py`, `python scripts/audit_dataset.py --help`; kết quả tại docs/quality/VALIDATION.md. Lệnh backend vẫn là dự kiến.
- Bàn giao phải có file sửa, tác động contract, check thực tế, hạn chế và reviewer. Mỗi người chịu trách nhiệm test/tài liệu phần mình.
