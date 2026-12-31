# Module và interface

| Đường dẫn đích | Owner | Đầu ra/interface |
|---|---|---|
| src/modules/learner, assessment | TV1 | Hồ sơ, consent, UC09 xóa dữ liệu, pre/post đối ứng A/B |
| src/modules/progress | TV1 | Lộ trình thích nghi Live View 3 chặng, vạch 70%, điểm theo chủ đề |
| src/modules/training | TV2 | Board/revision, Mentor Card, Quick Replies, 1 gợi ý và phản hồi sau lượt |
| src/modules/admin | TV3 | Quản trị huấn luyện, đối chứng Validation Gate và rollback mô hình |
| src/shared/api | TV2 điều phối, TV1/TV3 dùng | API client/types sinh từ nguồn chuẩn |
| backend/app/api, services | TV1/TV2/TV3 theo chức năng | Mỗi người viết route/service phần mình; TV2 điều phối tầng dùng chung (`db`, auth, idempotency, router) |
| backend/app/db, backend/migrations | TV2 | Schema 17 bảng, repository/migration tăng dần |
| backend/app/ml | TV3 | features/predict/select/train/evaluate |
| scripts/data, data/manifests | TV2 (puzzle/export), TV3 (audit ML) | Import/export, audit/provenance |

Interface Python: build_features(history_before, puzzle, feature_schema_version) -> FeatureVector; predict(vector, model_handle) -> float; select(candidates, profile, probabilities, seed) -> Selection; train(snapshot_path, config) -> CandidateArtifact; evaluate(artifact, validation_snapshot) -> Metrics.

Một features.py dùng chung inference/train. predict không đọc DB ngầm; TV2 truyền lịch sử/snapshot đúng cutoff. TV3 sở hữu API đề xuất, Màn Quản trị ML và lưu phiên bản mô hình. Trên `dev`, phần TV2 (`src/modules/training`, `backend/app/attempts.py`, `backend/app/db/schema.sql`, `scripts/data/import_puzzles.py`, `scripts/export_training.py`) đã có; các module TV1/TV3 tích hợp qua PR vào `dev`. Nền Chessany đã nhập ở screens/components/game/engines. TV2 dùng ChessgroundBoard qua props, giữ store game cũ; TV2 giữ engine/native và điều phối tích hợp khi cần. [ML contract](../ml/ML_CONTRACT.md), [ownership](../planning/MODULE_OWNERSHIP.md).
