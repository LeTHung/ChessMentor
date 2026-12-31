# Contract và API v1

Nguồn chuẩn **spec-first**: [contracts/v1.json](../../contracts/v1.json), ký pháp kiểu và default được định nghĩa trong file. Đây là DSL đặc tả đọc được, không giả là JSON Schema/OpenAPI đã chạy. TV2 khi implement phải chuyển đầy đủ sang Pydantic/OpenAPI trong một PR được TV1/TV3 review; lúc đó lưu snapshot OpenAPI sinh và bỏ vai trò nguồn chuẩn DSL. Không sửa hai nguồn chuẩn song song.

Base `/api/v1`. Phân công routes theo chức năng dọc khớp [MODULE_OWNERSHIP](../planning/MODULE_OWNERSHIP.md): TV1 sở hữu `/learners*`, `/learners/{id}/progress` và chế độ assessment; TV2 sở hữu `/sessions*`, `/attempts*` và điều phối tầng dùng chung (`db`, auth, idempotency, router); TV3 sở hữu `/sessions/{id}/recommendations`, `/models/active`, `/admin/training-runs*`. User và LearnerProfile 1–1. ID UUID v4 do server cấp, ngoại lệ Puzzle ID nguồn có namespace `lichess:<id>`, event UUID client. Trường bắt buộc trừ ký hiệu ?, null chỉ nếu có |null; không ngầm đổi null thành 0. Timestamp UTC ISO8601 Z; duration ms; FEN chuẩn 6 trường; UCI regex trong contract, SAN chỉ hiển thị. Enum lowercase, field snake_case.

Kiểu TypeScript tham khảo nằm tại [types.ts](../../contracts/types.ts); đây là bản chiếu không được thay đổi độc lập với v1.json. CI đối chiếu tên field. Không dùng kiểu server Puzzle làm response public.

## Route và ràng buộc riêng

| Method/path (sau base) | Request → response | Success | Validation/fallback |
|---|---|---|---|
| POST /learners | CreateLearner → User+LearnerProfile+profile_token | 201 | name 1–40, boolean consent |
| GET /learners | none → User[] | 200 | device token; chỉ hồ sơ thiết bị |
| POST /learners/{id}/select | none → User+Profile+profile_token | 200 | device token và profile cùng thiết bị |
| DELETE /learners/{id} | none → empty | 204 | profile token; xóa cascade, tombstone export |
| GET /learners/{id}/profile | none → LearnerProfile | 200 | profile thuộc token; thiếu history trả prior |
| POST /sessions | CreateSession → TrainingSession | 201 | lấy user từ token; assessment_pre/post tạo bộ 12 bài |
| GET /sessions/{id} | none → session+active_attempt nullable | 200 | phục hồi reload |
| POST /sessions/{id}/end | none → session | 200 | active attempt bị abandoned cùng transaction |
| POST /sessions/{id}/recommendations | none → RecommendationPublic+PuzzlePublic+Attempt | 201 | phiên active; thiếu model dùng fallback; active attempt trả 409 |
| GET /attempts/{id} | none → Attempt | 200 | tự chốt timeout nếu đã quá deadline |
| POST /attempts/{id}/moves | MoveSubmission → MoveResult | 200 | revision đúng, UCI hợp lệ và đúng lượt; sai line trả accepted=false và failed |
| POST /attempts/{id}/hints | HintRequest → HintEvent+content+Attempt | 200 | MVP chỉ nhận level=1, tối đa một lần; assessment 409 |
| POST /attempts/{id}/finish | FinishRequest → Attempt | 200 | chỉ abandoned; server tự chốt solved/failed/timeout |
| POST /attempts/{id}/events | ClientEvent → InteractionEvent | 201 | chỉ focus/blur; không được gửi move/hint/finish giả |
| GET /learners/{id}/progress | from_at?,to_at? → ProgressSummary | 200 | window ≤366 ngày, from≤to; rỗng metrics null |
| GET /models/active | none → model nullable+fallback | 200 | model hỏng/thiếu trả null, fallback=true |
| POST /admin/training-runs | TrainRequest → TrainingRun | 202 | snapshot tồn tại, cutoff không tương lai, 1 job; thiếu mẫu run rejected |
| GET /admin/training-runs/{id} | none → TrainingRun | 200 | admin; lỗi train giữ model active |

Mọi GET an toàn retry, không cache token. Mọi POST và DELETE yêu cầu `Idempotency-Key` UUID, trừ select (an toàn gọi lại nhưng token có thể được cấp mới). Lưu key+hash request+response ít nhất 24h theo principal/method/path; key cũ payload khác →409 KEY_REUSED; replay cùng key trả đúng body/status cũ. Client không tạo key mới khi timeout chưa rõ kết quả. Event có thêm UNIQUE(id). Retry lỗi 5xx/network tối đa 3 lần với backoff 0,5/1/2s; không retry tự động 4xx. GET timeout được phép hoàn tất attempt theo clock server một lần, kết quả đọc sau vẫn bất biến.

Auth local tối thiểu: device token tạo lúc bootstrap cài đặt bằng CLI tương lai, lưu hash tại DB/config, dùng Bearer khi list/select/create; create public trong DSL nghĩa chưa có profile token nhưng **vẫn yêu cầu device token** trên deployment local. Profile token opaque random cấp khi select/create, lưu hash, kiểm tra sở hữu tất cả nested resources. Admin token tách riêng qua biến môi trường. Không publish server ra LAN/Internet; nếu muốn phải thiết kế auth mạnh hơn. DELETE chỉ cho profile đang chọn, không dùng user_id tùy ý. Không đưa token vào log.

Lỗi chung `{"error":{"code":"REVISION_CONFLICT","message":"Tải lại trạng thái bài","request_id":"uuid","details":{"expected_revision":2}}}`. 400 BAD_REQUEST/thiếu key, 401 UNAUTHORIZED, 403 FORBIDDEN, 404 NOT_FOUND, 409 REVISION_CONFLICT/ATTEMPT_TERMINAL/ACTIVE_ATTEMPT/CATALOG_EXHAUSTED/KEY_REUSED/TRAINING_BUSY, 422 VALIDATION_ERROR/ILLEGAL_MOVE, 429 RATE_LIMITED, 500 INTERNAL_ERROR, 503 DB_BUSY. Không trả stack hoặc lời giải. Hint/move/finish tăng revision trong transaction; unique/compare-and-swap chống hai tab. Clock client chỉ metadata, clock server chốt duration.

RecommendationPublic bỏ feature_snapshot. PuzzlePublic giữ nguyên các trường `id,dataset_version,fen,themes,rating` trong `contracts/v1.json` v1.0.0; không gửi solution/source URL (URL gốc có thể lộ lời giải). Khi attempt đang `active`, máy chủ/UI ẩn tên đòn chiến thuật (`themes` rỗng hoặc ẩn khỏi giao diện) để tránh lộ gợi ý trước khi nộp bài, chỉ mở khóa sau terminal. ModelPublic bỏ artifact_path. Model version nullable chỉ khi baseline; policy_version vẫn phải có. Hai cột `experiment_group` (`personalized|fixed`) và `pretest_form` (`A|B`) lưu tại bảng `users` trong SQLite và giữ ẩn khỏi payload công khai `User` của `v1.0.0` để bảo đảm tính mù đơn (`single-blind`) cho thực nghiệm A/B, đồng thời giữ nguyên `CreateLearner` `(display_name, consent)`. `ProgressSummary` phục vụ Live View lộ trình thích nghi trực tiếp từ `theme_stats`, không tạo bảng `Roadmap` riêng. Attempt liên kết recommendation, model trùng recommendation; label chỉ server tính khi terminal. Không trả consent_at_start/source cho client nếu không cần.

## Route phụ trợ cục bộ ngoài `contracts/v1.json` v1.0.0

Contract chuẩn v1.0.0 giữ nguyên **18 routes**. Nếu bản tích hợp dùng thêm route phụ trợ như `GET /health`, `GET /bootstrap` (bootstrap `device_token` local), `GET /admin/overview` hoặc `POST /admin/models/{id}/activate` (phục vụ đối chứng và nút rollback trên Màn Quản trị ML), các route này phải đi qua một PR đề xuất đổi contract riêng được TV1/TV2/TV3 duyệt trước khi đưa vào `contracts/v1.json` và `contracts/types.ts`.

## Ví dụ nhất quán

POST sessions `{"mode":"practice"}` → session active; POST recommendations tạo một attempt, feature được chụp trước started_at. Ví dụ đầy đủ entity tham chiếu và nước đi ở [examples.json](../../contracts/examples.json). Đây là fixture đặc tả, không phải dữ liệu thu thập. Mọi breaking change tăng major/base path; additive optional tăng minor; PR cần migration, regenerate client và mock contract test.
