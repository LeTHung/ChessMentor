# Chiến lược kiểm thử

Hiện tại chạy script docs và kiểm fixture; chưa có test ứng dụng vì chưa implement. Check này không thay API/runtime/ML test.

| Lớp tương lai | Owner/review | Case cần chứng minh |
|---|---|---|
| Unit UI | TV1/TV2 | Revision, reload, hint assessment bị chặn |
| Unit API/luật | TV2/TV3 | Castling, promotion UCI, nhiều nước/đáp đối thủ, timeout boundary |
| Integration SQLite | TV2/TV3 | Replay key, cùng key khác payload, hai tab, rollback transaction, xóa cascade |
| Contract | TV2/TV1 | Validate fixture, public không lộ solution, mock khớp nguồn chuẩn |
| E2E | TV1/TV2 | Hồ sơ→pre→practice→attempt→next→dashboard |
| Dataset | TV3/TV2 | Import setup move Lichess, group disjoint, label/count/source |
| ML | TV3/TV1 | Feature cutoff replay, scaler fit train, hash/version mismatch, gate reject/rollback |

Fixture DB nhỏ, seed42, clock inject để kiểm timeout. Không dùng dataset thật/secret trong CI. Khi backend có OpenAPI chuẩn, CI sinh types, diff phải sạch và validate mock bằng schema; hiện DSL chỉ check cấu trúc tham chiếu, chưa là kiểm tương thích implementation. Trước release chạy E2E local và đo latency trên máy demo; lưu kết quả thật, không điền số dự kiến.
