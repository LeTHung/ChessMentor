# Ownership

| Người | Sở hữu | Input | Bàn giao | Review | Nghiệm thu |
|---|---|---|---|---|---|
| TV1 | src/modules, shared UI, E2E, docs/product | API fixture và public contract từ TV2 | UI, state, E2E, UX report | TV2 | Luồng P1 và reload/hint/error hoạt động |
| TV2 | backend api/services/db/migrations, shared API, contracts, docs/architecture | ML interface TV3, nhu cầu UI TV1 | DB/API, validation, export, integration report | TV3 (API consumer TV1 đồng review) | Atomic attempt, idempotency, không leak solution |
| TV3 | backend/app/ml, scripts/data, data/manifests, docs/ml | Attempt snapshot và consent TV2 | Dataset audit, pipeline, artifact manifest, experiment report | TV1 (data TV2 đồng review) | Leakage checks, gate/rollback, kết quả có giới hạn |

TV2 điều phối tích hợp 2h/tuần, không gánh mọi test. TV1 viết E2E và phần UX, TV2 integration và kiến trúc, TV3 dataset/ML và thực nghiệm; mỗi người viết kết luận/slide phần mình. Cả ba thu người tham gia, ghép báo cáo luân phiên: TV1 tuần2, TV2 tuần4, TV3 tuần6.

File chung/quy trình sửa tại [Git](../development/GIT_WORKFLOW.md). docs/planning do TV2 điều phối; quality mỗi người cập nhật bằng chứng phần mình. Khi đổi phạm vi thống nhất trước, không tự sửa ownership người khác. Phân công giả định cân bằng 12–15h/người/tuần, cân lại pilot.
