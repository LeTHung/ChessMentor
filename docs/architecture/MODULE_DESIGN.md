# Module và interface

| Đường dẫn đích | Owner | Đầu ra/interface |
|---|---|---|
| src/modules/learner, assessment | TV1 | Hồ sơ, pre/post |
| src/modules/progress | TV1 | Điểm theo chủ đề |
| src/modules/training | TV2 | Board/revision, dashboard |
| src/shared/api | TV2 điều phối, TV1 dùng | API client/types sinh từ nguồn chuẩn |
| backend/app/api, services | TV2 | Route/service theo chức năng; TV2 điều phối phần chung |
| backend/app/db, backend/migrations | TV2 | Repository/migration tăng dần |
| backend/app/ml | TV3 | features/predict/select/train/evaluate |
| scripts/data, data/manifests | TV2 (puzzle/export), TV3 (audit ML) | Import/export, audit/provenance |

Interface Python: build_features(history_before, puzzle, feature_schema_version) -> FeatureVector; predict(vector, model_handle) -> float; select(candidates, profile, probabilities, seed) -> Selection; train(snapshot_path, config) -> CandidateArtifact; evaluate(artifact, validation_snapshot) -> Metrics.

Một features.py dùng chung inference/train. predict không đọc DB ngầm; TV2 truyền lịch sử/snapshot đúng cutoff. TV3 sở hữu API đề xuất và lưu phiên bản mô hình. Danh sách trên là module ChessMentor bổ sung chưa triển khai; nền Chessany đã nhập ở screens/components/game/engines. TV2 dùng ChessgroundBoard qua props, giữ store game cũ; TV2 giữ engine/native và điều phối tích hợp khi cần. [ML contract](../ml/ML_CONTRACT.md), [ownership](../planning/MODULE_OWNERSHIP.md).
