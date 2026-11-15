# Kiến trúc

```mermaid
flowchart LR
 UI[React Vite] --> API[FastAPI]
 API --> DB[(SQLite WAL)]
 API --> ML[Module ML Python]
 ML --> ART[Artifact local]
 UI --> SF[Stockfish worker tùy quyền]
```

Một backend, không ML HTTP service. Server dùng python-chess xác thực luật/line; Stockfish không chốt nhãn. Cấp bài → đóng băng feature/model → move/hint → terminal → cập nhật năng lực → snapshot → retrain ứng viên → gate → thay active pointer.

SQLite foreign_keys=ON, WAL, busy_timeout; một writer, transaction ngắn. Retrain subprocess đọc snapshot bất biến, một job; không có dịch vụ mới. Model load startup, thay pointer có lock; request đang chạy giữ handle cũ. Backup DB trước migration.

Vite 127.0.0.1:5173, FastAPI 127.0.0.1:8000; CORS đúng origin, admin secret backend. Không Docker/Redis/cloud cho MVP. [ADR](ARCHITECTURE_DECISIONS.md), [module](MODULE_DESIGN.md).
