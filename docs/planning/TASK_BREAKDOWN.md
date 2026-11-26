# Backlog 4 tuần và ba ngày đầu

TV1 — Trần Nhựt Phong; TV2 — Lê Tiến Hưng; TV3 — Khổng Phú Cường. Giữ ID và dependency để ba người triển khai song song.

| ID | Owner/review | Phụ thuộc | Đầu ra | Nghiệm thu |
|---|---|---|---|---|
| T01 | TV2/TV1+TV3 | — | Nhập nền Chessany, manifest, cài/build, kiểm nguyên trạng | Nền chạy từ ChessMentor; UI cũ giữ nguyên; không active deploy upstream |
| T02 | TV2/TV1+TV3 | T01 | Contract/DB/fixture v1 | Field/enum/routes đồng nhất |
| T03 | TV1/TV2 | T01,T02 | Hồ sơ, consent và mock đánh giá | Tạo/chọn hồ sơ và bàn giao ID |
| T04 | TV2/TV3 | T01 | Importer và 100 puzzle | Line hợp lệ, nguồn rõ |
| T05 | TV2/TV3 | T02,T04 | API mở bài, chấm và lưu kết quả | Retry không trùng |
| T06 | TV2/TV1 | T03,T05 | Bàn cờ và ghép với hồ sơ, đề xuất baseline của TV3 | Mở, trả lời, lưu, nhận bài kế |
| T07 | TV2/TV3 | T05 | Một gợi ý, telemetry, export | Nhãn server và cutoff đúng |
| T08 | TV1/TV2 | T06,T07 | Assessment/dashboard | Pre/post tách, hint bị chặn |
| T09 | TV3/TV2 | T04,T07 | Feature builder + audit | Không dùng dữ liệu tương lai |
| T10 | TV1/TV2 | T06 | Pilot/thu dữ liệu (cả ba hỗ trợ) | Consent, lịch30×4×15, biên bản pilot |
| T11 | TV3/TV1 | T09,T10 | Snapshot và LR ứng viên | Count/split/hash, train≥1k khi cần |
| T12 | TV3/TV2 | T07,T11 | Lệnh cập nhật thủ công và lưu phiên bản | Giữ bản cũ nếu ứng viên lỗi hoặc không qua ngưỡng |
| T13 | TV3/TV1+TV2 | T11,T12 | Policy, gate metrics và thực nghiệm ba tiêu chí | Frozen/update cùng holdout; truy vết tương tác→model→đề xuất |
| T14 | TV3/TV1+TV2 | T08,T12,T13 | Màn đề xuất và kiểm luồng chung với TV1/TV2 | Hiện lý do, kiểm reload và fallback |
| T15 | TV2/TV1+TV3 | T14 | Release/demo/report ghép | Máy mới chạy theo docs; mọi người có phần báo cáo |

T10 bắt đầu tuyển/consent ngay P0, dependency T06 chỉ áp dụng buổi thu thật, không chặn tuyển. T13 có thể viết policy scaffold sớm với mock; nghiệm thu cần model/version thật.

## Checklist ba ngày đầu

| Người | Ngày1 | Ngày2 | Ngày3 |
|---|---|---|---|
| TV1 — Trần Nhựt Phong | Chạy nền và phác luồng hồ sơ | Chốt định dạng ID và bài kiểm tra | Mock hồ sơ và pretest |
| TV2 — Lê Tiến Hưng | Chạy nền và kiểm bàn cờ | Chốt lượt luyện và nguồn puzzle | Import thử và ghép bàn cờ |
| TV3 — Khổng Phú Cường | Chốt baseline và cách đo | Chốt input đề xuất | Mock đề xuất và pipeline |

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
