# Kiến trúc

```mermaid
flowchart LR
 UI[Chessany React Vite + modules ChessMentor] --> API[FastAPI]
 API --> DB[(SQLite WAL)]
 API --> ML[Module ML Python]
 ML --> ART[Artifact local]
 UI --> SF[Stockfish worker hiện có]
```

Một backend, không ML HTTP service. Server dùng python-chess xác thực luật/line; Stockfish không chốt nhãn. Cấp bài → đóng băng feature/model → move/hint → terminal → cập nhật năng lực → snapshot → retrain ứng viên → gate → thay active pointer.

SQLite foreign_keys=ON, WAL, busy_timeout; một writer, transaction ngắn. Retrain subprocess đọc snapshot bất biến, một job; không có dịch vụ mới. Model load startup, thay pointer có lock; request đang chạy giữ handle cũ. Backup DB trước migration.

Vite 127.0.0.1:5173, FastAPI 127.0.0.1:8000; CORS đúng origin, admin secret backend. Không Docker/Redis/cloud cho MVP. [ADR](ARCHITECTURE_DECISIONS.md), [module](MODULE_DESIGN.md).

UI/Stockfish đã nhập; API/DB/ML trong sơ đồ là phần bổ sung chưa triển khai. View cũ chạy độc lập backend. Training dùng ChessgroundBoard qua props, store riêng/API; không nối attempt vào store play/analysis. Khi chuyển view dừng search nền, không để Coach/analysis lộ lời giải assessment.
