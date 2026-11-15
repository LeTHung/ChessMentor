# Backlog và ba ngày đầu

| ID | Owner/review | Phụ thuộc | Đầu ra | Nghiệm thu |
|---|---|---|---|---|
| T01 | TV2/TV3 | — | Quyết định quyền/kiến trúc | Có phương án UI hợp quyền |
| T02 | TV2/TV1+TV3 | T01 | Contract/DB/fixture v1 | Field/enum/routes đồng nhất |
| T03 | TV1/TV2 | T02 | Mock và wireframe | Flow hồ sơ→bài→next |
| T04 | TV3/TV2 | T01 | Importer và 100 puzzle | FEN setup+line hợp lệ, provenance |
| T05 | TV2/TV3 | T02,T04 | API vertical slice | Transaction/retry không trùng |
| T06 | TV1/TV2 | T03,T05 | UI vertical slice | P1 demo end-to-end thật |
| T07 | TV2/TV3 | T05 | Hint/telemetry/export | Label server, consent/cutoff đúng |
| T08 | TV1/TV2 | T06,T07 | Assessment/dashboard | Pre/post tách, hint bị chặn |
| T09 | TV3/TV2 | T04,T07 | Feature builder + audit | Không dùng dữ liệu tương lai |
| T10 | TV1/TV2 | T06 | Pilot/thu dữ liệu (cả ba hỗ trợ) | Consent, lịch30×4×15, biên bản pilot |
| T11 | TV3/TV1 | T09,T10 | Snapshot và LR ứng viên | Count/split/hash, train≥1k khi cần |
| T12 | TV2/TV3 | T07,T11 | Registry/job/gate/rollback | Fail không thay active |
| T13 | TV3/TV1 | T11,T12 | Policy+thực nghiệm | Frozen/update cùng holdout |
| T14 | TV1/TV2 | T08,T12,T13 | UI lý do + E2E | Reload/retry/fallback rõ |
| T15 | TV2/TV1+TV3 | T14 | Release/demo/report ghép | Máy mới chạy theo docs; mọi người có phần báo cáo |

T10 bắt đầu tuyển/consent ngay P0, dependency T06 chỉ áp dụng buổi thu thật, không chặn tuyển. T13 có thể viết policy scaffold sớm với mock; nghiệm thu cần model/version thật.

## Checklist ba ngày đầu

| Người | Ngày1 | Ngày2 | Ngày3 |
|---|---|---|---|
| TV1 | Đọc PRD/flow; sketch 5 màn | Review contract và public fields | Mock route, error và handoff TV2 |
| TV2 | Audit quyền + gửi câu hỏi cần nhóm/giảng viên chốt | Chốt phương án UI, contract/DDL | DB fixture và endpoint scaffold, review TV1 |
| TV3 | Xác minh CC0/header + kế hoạch thu | Review feature/label và split | Import thử100 bài, audit line và handoff TV2 |

Cả ba: ngày1 phân lịch/recruit, ngày2 thống nhất ownership, ngày3 demo mock + ghi blockers. Chưa gọi thu thập hoặc code scaffold là đã hoàn thành ở repo tài liệu này.
