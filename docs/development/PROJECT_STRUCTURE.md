# Cấu trúc thực tế và đích

Đã nhập nền Chessany: src/App.tsx, nav.ts, store.ts, components/, screens/, engines/, game/, public/, assets/, icons/, android/, package.json/lockfile, Vite/TypeScript/Capacitor và script upstream. Giữ docs/contracts/scripts audit ChessMentor. Metadata và manifest ở docs/upstream/chessany/. Backend và ML học tương tác chưa triển khai.

| Mã đang có | Mở rộng / owner |
|---|---|
| screens/*, App.tsx, nav.ts, Sidebar.tsx | TV2 điều phối navigation; mỗi người thêm màn hình chức năng mình |
| components/ChessgroundBoard.tsx | TV1 adapter qua props, không dựng board mới |
| components/Board.tsx, store.ts | Giữ state play/analysis; training có store riêng |
| game/*, engines/* | Giữ helper/engine, TV2 điều phối sửa khi cần, TV1 đồng review |
| package.json/lockfile, index.css | TV1 điều phối, giữ dependency nền |
| android/, capacitor.config.ts | TV2 bảo toàn shell; nghiệm thu web local |
| docs/upstream/chessany/ | README/.gitignore/config/workflow gốc, manifest; workflow không active |

Đích bổ sung: src/modules/{learner,assessment,training,progress}; src/shared/api do TV2 điều phối, TV1 dùng; backend/app/{api,services,db,ml}, backend/migrations; tests/{api,integration,e2e,ml}; scripts/data, data/manifests. Python ML ở backend/app/ml. data/raw,processed,private, artifacts, public/engines,pieces và node_modules/dist bị ignore.

Không chuyển hàng loạt mã nền sang cấu trúc mới. Module mới chỉ nâng sang shared khi có ≥2 nơi dùng và review. [Audit](../architecture/UPSTREAM_AUDIT.md), [ownership](../planning/MODULE_OWNERSHIP.md).
