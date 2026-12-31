# Chiến lược kiểm thử

Nền Chessany đã nhập: chạy npm ci và npm run build; smoke play/analysis/editor/archive/openings, engine worker, PGN/FEN. Script docs/fixture kiểm đặc tả ChessMentor. Backend/ML mới chưa triển khai; build/check docs không thay API/runtime/ML test.

| Lớp kiểm thử | Owner/review | Case cần chứng minh |
|---|---|---|
| Unit/API hồ sơ, đánh giá & tiến bộ | TV1/TV2 | Consent, UC09 xóa cascade & tombstone, A/B 12 câu khóa hint 409, Live View giữ `"Chưa làm"` |
| Unit/API luyện tập & luật cờ | TV2/TV3 | Castling, promotion UCI, nhiều nước/đáp đối thủ, ẩn `themes` lúc `active`, timeout 300s |
| Integration SQLite (17 bảng) | TV2/TV3 | Replay key, cùng key khác payload, hai tab/revision, rollback transaction, xóa cascade |
| Contract & hiệu năng API | TV2/TV1 | Validate fixture, public không lộ solution/URL/themes khi `active`, mock khớp nguồn chuẩn, đo `P95 < 500ms` |
| E2E (`TC01–TC10`) | TV1/TV2 | Schema 17 bảng, idempotency, UC09, chống lộ dữ liệu, luật cờ, gợi ý, revision, timeout, gate reject, độ trễ P95 |
| Dataset & audit | TV2 (export)/TV3 (audit) | Import setup move Lichess, group disjoint, chặn >300s và >1 gợi ý, label/count/source |
| ML & đối chứng | TV3/TV1 | Feature cutoff replay, scaler fit train, hash/version mismatch, gate reject/rollback, nhánh `fixed`, đối chứng 7 mô hình |

Fixture DB nhỏ, seed42, clock inject để kiểm timeout. Không dùng dataset thật/secret trong CI. Khi backend có OpenAPI chuẩn, CI sinh types, diff phải sạch và validate mock bằng schema; hiện DSL chỉ check cấu trúc tham chiếu, chưa là kiểm tương thích implementation. Trước release chạy E2E local và đo latency trên máy demo; lưu kết quả thật, không điền số dự kiến.
