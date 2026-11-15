# ChessMentor

Bộ kế hoạch và đặc tả hệ thống huấn luyện chiến thuật cờ vua cá nhân hóa, nhóm ba sinh viên, kế hoạch chính **4 tuần**, dự trù khoảng **20 giờ/người/tuần**. **Chưa triển khai sản phẩm, chưa có dữ liệu người học hoặc kết quả thực nghiệm.**

Kiến trúc chọn: React/Vite/TypeScript → một backend FastAPI → SQLite; scikit-learn chạy trong backend. Stockfish chỉ hỗ trợ đánh giá. MVP: hồ sơ, kiểm tra đầu vào, puzzle nhiều nước, gợi ý, telemetry, dự đoán giải đúng không gợi ý, đề xuất, retrain theo đợt và dashboard.

| Người | Phần chính | Reviewer |
|---|---|---|
| TV1 — Trần Nhựt Phong | Frontend, UX, E2E, báo cáo giao diện | TV2 — Lê Tiến Hưng |
| TV2 — Lê Tiến Hưng | API, DB, luật, telemetry, tích hợp, báo cáo hệ thống | TV3 — Khổng Phú Cường |
| TV3 — Khổng Phú Cường | Dataset, ML, đề xuất, thực nghiệm và báo cáo kết quả | TV1 — Trần Nhựt Phong |

| Phase | Tuần | Gate |
|---|---|---|
| P0 | 1, ngày 1–3 | Contract, mock, consent, quyền sử dụng |
| P1 | 1, ngày 4–7 | Mở bài → trả lời → lưu attempt → lấy bài tiếp |
| P2 | 2 | Pilot, thu thập, baseline |
| P3 | 3 | Retrain có kiểm định và cá nhân hóa |
| P4 | 4 | Đánh giá khóa, demo và báo cáo |

Kế hoạch dữ liệu: 30 người × 4 buổi × 15 bài = 1.800 attempt thô; mục tiêu ≥1.500 hợp lệ, dự kiến train/validation/test = 1.050/225/225 theo thời gian. Đây là mục tiêu chưa đạt. Kho nội dung riêng: lấy 5.000 puzzle, giữ ≥3.000 hợp lệ; puzzle không thay thế tương tác có nhãn.

| Tiêu chí môn học | Cơ chế | Bằng chứng cần có |
|---|---|---|
| Kết nối người học với ML có ích | Dự đoán để chọn mức thử thách | Recommendation có probability và lý do |
| Trí thông minh cải thiện | Retrain từ tương tác mới, gate trước kích hoạt | Frozen vs updated trên cùng dữ liệu tương lai |
| Học từ tương tác | Nhãn và lịch sử trước attempt | Feature snapshot, provenance, TrainingRun |
| ≥1.000 mẫu | Audit attempt thật hợp lệ | Số mẫu theo split/source và xác nhận giảng viên |

## Máy mới

Cần Git và Python 3.11+. Clone `https://github.com/LeTHung/ChessMentor.git`, cd ChessMentor rồi chạy:

```powershell
python scripts/check_docs.py
python scripts/audit_dataset.py --help
```

Script chỉ dùng thư viện chuẩn. Khi có dữ liệu: `python scripts/audit_dataset.py data/private/attempts.jsonl --minimum-train 1000`. Không có dữ liệu thật hoặc model trong repo.

Lệnh sản phẩm **dự kiến sau triển khai**, chưa chạy được tại repo này: `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000` và `npm run dev -- --host 127.0.0.1`. TV2 sẽ thêm requirements/migrations/.env.example; TV1 thêm package.json. Cấu hình dự kiến DATABASE_URL, MODEL_DIR, DEMO_ADMIN_TOKEN (backend), VITE_API_BASE_URL. Không đưa token vào biến VITE_.

Đã đọc Chessany local commit `d98556f588706c3596b29e212bb3cfd978dfaa9d`. README ghi application code proprietary; repo này chỉ chứa tài liệu tự soạn. Không sao chép mã upstream trước khi giải quyết quyền sử dụng.

## Tài liệu

- [Tổng quan](docs/product/PROJECT_OVERVIEW.md), [PRD](docs/product/PRD.md), [tính năng](docs/product/FEATURE_SPEC.md), [luồng](docs/product/USER_FLOWS.md).
- [Kiến trúc](docs/architecture/SYSTEM_ARCHITECTURE.md), [module](docs/architecture/MODULE_DESIGN.md), [DB](docs/architecture/DATABASE_SCHEMA.md), [API](docs/architecture/API_SPECIFICATION.md), [ADR](docs/architecture/ARCHITECTURE_DECISIONS.md), [audit nền](docs/architecture/UPSTREAM_AUDIT.md).
- [Kế hoạch](docs/planning/IMPLEMENTATION_PLAN.md), [backlog và ba ngày đầu](docs/planning/TASK_BREAKDOWN.md), [ownership](docs/planning/MODULE_OWNERSHIP.md), [dependency](docs/planning/DEPENDENCY_MAP.md).
- [Dữ liệu](docs/ml/DATA_PLAN.md), [ML](docs/ml/ML_CONTRACT.md), [đánh giá/demo](docs/ml/EVALUATION.md), [contract chuẩn](contracts/v1.json).
- [Nghiệm thu](docs/quality/ACCEPTANCE_CRITERIA.md), [DoD](docs/quality/DEFINITION_OF_DONE.md), [rủi ro/câu hỏi](docs/quality/KNOWN_ISSUES.md), [kiểm tra thực tế](docs/quality/VALIDATION.md).
- [Cấu trúc](docs/development/PROJECT_STRUCTURE.md), [coding](docs/development/CODING_STANDARDS.md), [lỗi](docs/development/ERROR_HANDLING.md), [test](docs/development/TESTING_STRATEGY.md), [Git](docs/development/GIT_WORKFLOW.md).
- [Agent workflow](docs/agent/WORKFLOW.md), [review](docs/agent/CODE_REVIEW.md), [context](docs/agent/CONTEXT_GUIDE.md). Đọc AGENTS.md trước khi sửa.
