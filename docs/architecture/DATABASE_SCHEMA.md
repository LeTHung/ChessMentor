# Database v1

SQLite, foreign_keys ON, WAL. Lược đồ gồm **17 bảng** (tương ứng 14 entity trong [contract](../../contracts/v1.json) cùng các bảng phụ trợ xác thực, lưu vết, rút dữ liệu và bộ đề đối ứng); cài đặt tham chiếu tại [schema.sql](../../backend/app/db/schema.sql). Kiểu logic/field/null/default chuẩn tại [contract](../../contracts/v1.json); UUID/Timestamp/FEN/UCI lưu TEXT, bool INTEGER CHECK IN(0,1), probability REAL CHECK BETWEEN 0 AND 1, duration INTEGER CHECK>=0, object/array JSON TEXT có json_valid. PK id trừ profile PK user_id; FK ON DELETE RESTRICT mặc định.

| Bảng | Field bổ sung/constraint | Index |
|---|---|---|
| users | User + device_id FK devices, experiment_group ('personalized'\|'fixed'), pretest_form ('A'\|'B'), profile_token_hash nullable UNIQUE | device_id |
| devices | id TEXT PK, token_hash TEXT UNIQUE, created_at TEXT NOT NULL | token_hash |
| learner_profiles | LearnerProfile; theme_stats JSON | PK user_id FK users CASCADE |
| puzzles | Puzzle; UNIQUE(dataset_version,id), UNIQUE(dataset_version,position_group) sau dedup | rating; themes qua puzzle_themes |
| puzzle_themes | puzzle_id FK, theme TEXT CHECK('fork','pin','mate'), PK(puzzle_id,theme) | theme,puzzle_id |
| assessment_sets | id PK, form_code CHECK('A','B'), position_order CHECK(1..12), primary_theme CHECK('fork','pin','mate'), puzzle_id FK puzzles UNIQUE; UNIQUE(form_code,position_order) | UNIQUE(form_code,position_order), UNIQUE(puzzle_id) |
| training_sessions | TrainingSession; user_id FK users CASCADE | user_id,started_at |
| recommendations | Recommendation; session_id FK sessions CASCADE,puzzle_id FK puzzles,model FK nullable | session_id,created_at |
| attempts | Attempt; FK session,rec,puzzle,model; recommendation_id UNIQUE | session_id,started_at; model_version_id |
| move_submissions | id PK,attempt_id FK CASCADE,uci TEXT,revision INTEGER,accepted bool,opponent_uci TEXT nullable,last_san TEXT nullable,server_at TEXT | UNIQUE(attempt_id,revision) |
| interaction_events | InteractionEvent; FK attempt CASCADE, payload JSON | attempt_id,server_at |
| hint_events | HintEvent; content TEXT NOT NULL, FK attempt CASCADE, UNIQUE(attempt_id,level) | attempt_id |
| model_versions | ModelVersion; training_run_id FK training_runs, metrics JSON nullable | unique partial status='active' |
| training_runs | TrainingRun; metrics JSON nullable | status,created_at |
| idempotency_records | principal,method,path,key composite PK; request_hash,response JSON,status_code,expires_at | expires_at |
| dataset_snapshots | version PK,manifest_sha256,cutoff_at,source_counts JSON,path | cutoff_at |
| deletion_tombstones | pseudonym_hash PK,deleted_at | deleted_at |

ProgressSummary là query/view, không bảng ghi tay. attempts không chứa user_id: lấy qua session. CHECK terminal thì ended_at,duration_ms,label NOT NULL; active thì ba field NULL. label=1 iff status solved_no_hint, còn terminal khác=0. CHECK ended_at>=started_at, hint_count≥0; solved_no_hint bắt buộc hint_count=0. Partial UNIQUE attempts(session_id) WHERE status='active'; model active singleton bằng index biểu thức constant. Một recommendation/attempt cùng transaction, FK model_id đối chiếu bằng service và integration test (SQLite FK đơn không đủ ép hai field bằng nhau).

Tạo attempt, snapshot, recommendation atomic. Move: lookup idempotency → check ownership/deadline/revision → xác thực và cập nhật board+event+terminal/profile → lưu replay response → commit. Hint transaction cùng nguyên tắc. Không ghi telemetry từ client thành nhãn. End session chốt active attempt abandoned trước đóng phiên.

Migration tương lai backend/migrations/0001_initial.sql do TV2; TV3 review ML fields, TV1 review public contract. Không sửa migration đã merge; thêm 0002... có backup và thử upgrade DB trống + DB fixture; SQLite table rebuild nếu đổi constraint. Xóa hồ sơ cascade sessions/attempts/events/profile/recs; giữ aggregate model manifest không chứa ID, ghi tombstone và rebuild dataset/model ở lần tiếp theo. Model đã train không tự quên ngay: nói rõ trong consent; muốn xóa ảnh hưởng phải retrain. Không commit DB thật.
