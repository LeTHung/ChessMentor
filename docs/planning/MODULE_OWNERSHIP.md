# Ownership

| Người | Sở hữu | Input | Bàn giao | Review | Nghiệm thu |
|---|---|---|---|---|---|
| TV1 — Trần Nhựt Phong | src/modules, shared UI, E2E, docs/product | API fixture và public contract từ TV2 | UI, state, E2E, UX report | TV2 — Lê Tiến Hưng | Luồng P1 và reload/hint/error hoạt động |
| TV2 — Lê Tiến Hưng | backend api/services/db/migrations, shared API, contracts, docs/architecture | ML interface TV3, nhu cầu UI TV1 | DB/API, validation, export, integration report | TV3 (API consumer TV1 đồng review) | Atomic attempt, idempotency, không leak solution |
| TV3 — Khổng Phú Cường | backend/app/ml, scripts/data, data/manifests, docs/ml | Attempt snapshot và consent TV2 | Dataset audit, pipeline, artifact manifest, experiment report | TV1 (data TV2 đồng review) | Leakage checks, gate/rollback, kết quả có giới hạn |

TV2 điều phối tích hợp 2h/tuần, không gánh mọi test. TV1 viết E2E và phần UX, TV2 integration và kiến trúc, TV3 dataset/ML và thực nghiệm; mỗi người viết kết luận/slide phần mình. Cả ba thu người tham gia, ghép báo cáo luân phiên: Trần Nhựt Phong tuần 2, Lê Tiến Hưng tuần 3, Khổng Phú Cường tuần 4; cả ba hoàn thiện phần riêng trước ngày 25.

File chung/quy trình sửa tại [Git](../development/GIT_WORKFLOW.md). docs/planning do TV2 điều phối; quality mỗi người cập nhật bằng chứng phần mình. Khi đổi phạm vi thống nhất trước, không tự sửa ownership người khác. Thời hạn chính 4 tuần; dự trù khoảng 20h/người/tuần, cân lại sau pilot nhưng giữ mốc bàn giao ngày 28.
