# Cấu trúc thực tế và đích

Hiện có AGENTS.md, README.md, docs/{product,architecture,development,planning,agent,quality,ml}, contracts/, scripts/, .github/workflows/, src/modules/README.md và src/shared/README.md. Chưa có frontend/backend runnable; không giả thư mục kế hoạch là module đã làm.

Đích thêm backend/app/{api,services,db,ml}, backend/migrations, tests/{api,integration,e2e,ml}, scripts/data, data/manifests; data/raw,processed,private và artifacts bị ignore. Python ở backend/app/ml, không ép vào src. src/modules chứa feature UI; src/shared chứa client/UI dùng chung, không trạng thái nghiệp vụ toàn cục.

| Chessany hiện có | Đích/chiến lược khi được phép |
|---|---|
| src/screens/*, App.tsx, nav.ts | Giữ nguyên, thêm route training bằng PR TV1 |
| src/store.ts | Giữ state chơi cũ; thêm store riêng trong modules/training |
| src/components/Board.tsx, ChessgroundBoard.tsx | Adapter nhỏ, kiểm chứng không phá play/analysis |
| src/game/chess.ts | Dùng helper qua adapter, không chuyển hàng loạt |
| src/engines/* | Giữ engine riêng, không trộn với ML |
| package.json/lockfile | TV1 điều phối; review dependency/license |

Nếu không có quyền reuse, cấu trúc mới tự viết; không chuyển file upstream. Module mới chỉ được nâng sang shared sau có ≥2 nơi dùng và review. [Audit](../architecture/UPSTREAM_AUDIT.md).
