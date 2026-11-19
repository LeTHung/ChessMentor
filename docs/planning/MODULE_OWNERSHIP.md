# Phân công trên nền Chessany — 19/11/2026

Chủ dự án yêu cầu nhập nguyên nền và phân công lại. Đây là phân công có hiệu lực thay kế hoạch tự xây frontend; các thành viên chưa được ghi nhận là đã review/hoàn thành task chỉ vì có tên trong bảng. Lịch chính 4 tuần, dự trù 20 giờ/người/tuần.

| Thành viên | Sở hữu / phạm vi | Bàn giao | Reviewer và nghiệm thu |
|---|---|---|---|
| TV1 — Trần Nhựt Phong | App.tsx, nav.ts, Sidebar, screens/components/CSS, package/lock; src/modules/{learner,assessment,training,progress}; docs/product; tests/e2e | Giữ UI Chessany; thêm navigation, consent/hồ sơ, board adapter, pre/post, hint, progress, probability/reason/version; báo cáo UX | TV2 — Lê Tiến Hưng: luồng thật, reload/retry/fallback; không phá các màn nền |
| TV2 — Lê Tiến Hưng | backend/app/{api,services,db}, migrations, src/shared/api, contracts; tích hợp game/engines/native khi cần; CI, docs/architecture và planning | API/SQLite/auth local, nhãn server, telemetry, export snapshot, registry/job/active pointer/rollback; hướng dẫn chạy và báo cáo hệ thống | TV3 — Khổng Phú Cường: dữ liệu/transaction/registry; TV1 đồng review public API và regression UI |
| TV3 — Khổng Phú Cường | backend/app/ml, scripts/data, scripts/audit_dataset.py, scripts/check_audit.py, data/manifests, docs/ml, tests/ml | Importer puzzle, features cutoff, baseline/LR/policy, train/evaluate, gate decision/manifest, frozen vs updated và báo cáo ML | TV1 — Trần Nhựt Phong: ý nghĩa người học/kết quả; TV2 đồng review nguồn/feature/interface |

## Ranh giới phải giữ

- TV1 dùng ChessgroundBoard qua props; giữ Board.tsx/store.ts cho play/analysis. Training có state riêng; xử lý promotion, khóa thao tác khi pending, revision và phục hồi từ API. Không tự chốt label.
- TV2 giữ nền engine/native khi nhập. Thay đổi store/game/engines phục vụ tích hợp phải phối hợp TV1; không viết lại Stockfish hoặc kiến trúc app. Không yêu cầu TV1 dựng mới các màn Chessany.
- TV3 thiết kế thuật toán/gate và trả kết quả đánh giá; TV2 triển khai job, transaction và kích hoạt/rollback model. Không để hai người cùng sửa registry hoặc hiểu nhầm ai chịu trách nhiệm gate.
- src/shared/api do TV2 điều phối, TV1 sử dụng. Contract/enum/feature không đổi ngoài quy trình [Git](../development/GIT_WORKFLOW.md); đợt nhập nền giữ nguyên v1.
- package/lock/App/nav do TV1 điều phối, CI/docs nền TV2, manifest feature/model TV3. Android shell giữ nguyên, chưa giao phát triển mobile mới trong 4 tuần.

## Công việc từng tuần và tải dự kiến

| Người | Tuần 1 | Tuần 2 | Tuần 3 | Tuần 4 |
|---|---|---|---|---|
| Phong | 6h đọc/smoke nền + 10h adapter/luồng + 4h review/tuyển | 12h assessment/dashboard + 5h pilot/thu + 3h test/docs | 8h probability/reason/fallback + 8h thu/hỗ trợ + 4h E2E | 10h E2E/regression + 6h UX/report + 4h demo |
| Hưng | 4h kiểm import/build + 12h contract/DB/API slice + 4h review/tuyển | 12h telemetry/auth/export + 5h pilot/thu + 3h test/docs | 10h job/registry/rollback + 7h thu/tích hợp + 3h review | 8h hardening/máy mới + 8h report + 4h demo |
| Cường | 6h nguồn/importer + 10h baseline/features/fixture + 4h review/tuyển | 10h audit/pipeline pilot + 7h thu + 3h protocol/docs | 10h snapshot/train/gate + 7h thu + 3h policy/integration | 10h đánh giá khóa + 6h report ML + 4h demo |

Giờ là dự trù, không phải time log; gồm khoảng 2h/tuần Hưng điều phối. Cân lại sau pilot, không dồn mọi test/report cho một người. Cả ba mỗi người tuyển khoảng 10 người và hỗ trợ đủ 4 buổi; không chỉ Cường thu dữ liệu. Mỗi người viết test và báo cáo phần mình; ghép báo cáo luân phiên Phong tuần 2, Hưng tuần 3, Cường tuần 4; hoàn thiện phần riêng trước ngày 25.

Bàn giao TV2→TV1: endpoint/fixture/token/errors và hướng dẫn mock. TV3→TV2: interface, feature order/version, artifact/manifest, gate result/fallback. TV1→nhóm: E2E, ảnh và log request đã lọc. Mỗi PR có file sửa, tác động contract, lệnh/check thực tế, hạn chế, reviewer. [Backlog](TASK_BREAKDOWN.md), [ba tiêu chí](../product/COURSE_REQUIREMENTS.md).
