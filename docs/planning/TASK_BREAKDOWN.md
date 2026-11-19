# Backlog 4 tuần và ba ngày đầu

TV1 — Trần Nhựt Phong; TV2 — Lê Tiến Hưng; TV3 — Khổng Phú Cường. Giữ ID và dependency để ba người triển khai song song.

| ID | Owner/review | Phụ thuộc | Đầu ra | Nghiệm thu |
|---|---|---|---|---|
| T01 | TV2/TV1+TV3 | — | Nhập nền Chessany, manifest, cài/build, kiểm nguyên trạng | Nền chạy từ ChessMentor; UI cũ giữ nguyên; không active deploy upstream |
| T02 | TV2/TV1+TV3 | T01 | Contract/DB/fixture v1 | Field/enum/routes đồng nhất |
| T03 | TV1/TV2 | T01,T02 | Tích hợp nav và mock module luyện trên UI cũ; adapter ChessgroundBoard | Hồ sơ→bài→next; không dùng store game để chốt attempt |
| T04 | TV3/TV2 | T01 | Importer và 100 puzzle | FEN setup+line hợp lệ, provenance |
| T05 | TV2/TV3 | T02,T04 | API vertical slice | Transaction/retry không trùng |
| T06 | TV1/TV2 | T03,T05 | Nối module training vào API, giữ các màn Chessany | P1 thật; promotion/revision/reload, play/analysis không hồi quy |
| T07 | TV2/TV3 | T05 | Hint/telemetry/export | Label server, consent/cutoff đúng |
| T08 | TV1/TV2 | T06,T07 | Assessment/dashboard | Pre/post tách, hint bị chặn |
| T09 | TV3/TV2 | T04,T07 | Feature builder + audit | Không dùng dữ liệu tương lai |
| T10 | TV1/TV2 | T06 | Pilot/thu dữ liệu (cả ba hỗ trợ) | Consent, lịch30×4×15, biên bản pilot |
| T11 | TV3/TV1 | T09,T10 | Snapshot và LR ứng viên | Count/split/hash, train≥1k khi cần |
| T12 | TV2/TV3 | T07,T11 | Job/registry/active pointer/rollback; dùng gate result của TV3 | Fail/reject không thay active; hash/schema đúng |
| T13 | TV3/TV1+TV2 | T11,T12 | Policy, gate metrics và thực nghiệm ba tiêu chí | Frozen/update cùng holdout; truy vết tương tác→model→đề xuất |
| T14 | TV1/TV2 | T08,T12,T13 | UI lý do/xác suất/version + E2E mới và smoke Chessany | Reload/retry/fallback rõ; play/analysis/PGN/editor/archive/openings giữ hành vi |
| T15 | TV2/TV1+TV3 | T14 | Release/demo/report ghép | Máy mới chạy theo docs; mọi người có phần báo cáo |

T10 bắt đầu tuyển/consent ngay P0, dependency T06 chỉ áp dụng buổi thu thật, không chặn tuyển. T13 có thể viết policy scaffold sớm với mock; nghiệm thu cần model/version thật.

## Checklist ba ngày đầu

| Người | Ngày1 | Ngày2 | Ngày3 |
|---|---|---|---|
| TV1 — Trần Nhựt Phong | Chạy nền, đọc App/nav/Sidebar/ChessgroundBoard; ghi smoke | Review API, thiết kế adapter và state luyện riêng | Mock module trên UI hiện có, lỗi/promotion và handoff TV2 |
| TV2 — Lê Tiến Hưng | Kiểm import manifest/cài/build và máy chạy; ghi nguồn nền | Review contract/DDL, chốt adapter với TV1, interface TV3 | DB fixture/endpoint scaffold, hướng dẫn chạy, review UI |
| TV3 — Khổng Phú Cường | Xác minh CC0/header + kế hoạch thu | Review feature/label và split | Import thử100 bài, audit line và handoff TV2 |

Cả ba: ngày1 phân lịch/recruit, ngày2 thống nhất ownership, ngày3 demo mock + ghi blockers. Đã nhập mã nền không đồng nghĩa T01 đã review hết runtime, hoặc các task backend/ML đã hoàn thành. Xem VALIDATION cho check thực tế.

## Mốc bàn giao theo task

| Task | Mốc trong kế hoạch 28 ngày |
|---|---|
| T01,T02 | Ngày 1–2: kiểm nền/contract trước code phụ thuộc |
| T03,T04 | Ngày 2–3: mock và 100 puzzle hợp lệ |
| T05,T06 | Ngày 4–7: slice thật tích hợp trước cuối tuần 1 |
| **T07** | Telemetry/consent tối thiểu ngày 7, hoàn thiện hint/export ngày 9 |
| T08,T09 | Ngày 8–12: assessment/dashboard và feature audit |
| **T10** | Tuyển ngày 1–7; pilot ngày 8–9; thu ngày 10–19, dự phòng đến ngày 21 |
| **T11** | Pipeline pilot tuần 2; snapshot thật và ứng viên ngày 19–20 |
| T12,T13 | Scaffold với fixture tuần 2; tích hợp thật/gate/policy ngày 20–21; đánh giá khóa ngày 24–25 |
| **T14** | Case E2E viết từ tuần 1; nghiệm thu đầy đủ ngày 24–25 |
| **T15** | Máy mới ngày 26, rehearsal ngày 27, bàn giao ngày 28 |

Ngày 21 kiểm count sau lọc: thiếu mẫu phải ghi số thực tế và hướng xử lý với giảng viên, không dùng synthetic để báo đủ tương tác thật. Mỗi người viết báo cáo phần mình trong cả 4 tuần; ghép bản cuối trước ngày 25.
