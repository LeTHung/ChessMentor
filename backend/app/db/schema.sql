-- ChessMentor v1 SQLite Schema (17 tables)
-- Requires: PRAGMA foreign_keys = ON; PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS devices (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    display_name TEXT NOT NULL CHECK(length(trim(display_name)) BETWEEN 1 AND 40),
    consent INTEGER NOT NULL CHECK(consent IN (0, 1)),
    experiment_group TEXT NOT NULL DEFAULT 'personalized' CHECK(experiment_group IN ('personalized', 'fixed')),
    pretest_form TEXT NOT NULL DEFAULT 'A' CHECK(pretest_form IN ('A', 'B')),
    profile_token_hash TEXT UNIQUE,
    created_at TEXT NOT NULL,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_users_device_id ON users(device_id);

CREATE TABLE IF NOT EXISTS learner_profiles (
    user_id TEXT PRIMARY KEY,
    rating REAL NOT NULL DEFAULT 1200.0,
    theme_stats TEXT NOT NULL CHECK(json_valid(theme_stats)),
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS puzzles (
    id TEXT PRIMARY KEY,
    dataset_version TEXT NOT NULL,
    fen TEXT NOT NULL,
    solution_uci TEXT NOT NULL CHECK(json_valid(solution_uci)),
    rating INTEGER NOT NULL,
    position_group TEXT NOT NULL,
    source_url TEXT NOT NULL,
    UNIQUE(dataset_version, id),
    UNIQUE(dataset_version, position_group)
);
CREATE INDEX IF NOT EXISTS idx_puzzles_rating ON puzzles(rating);

CREATE TABLE IF NOT EXISTS puzzle_themes (
    puzzle_id TEXT NOT NULL,
    theme TEXT NOT NULL CHECK(theme IN ('fork', 'pin', 'mate')),
    PRIMARY KEY (puzzle_id, theme),
    FOREIGN KEY (puzzle_id) REFERENCES puzzles(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_puzzle_themes_theme ON puzzle_themes(theme, puzzle_id);

CREATE TABLE IF NOT EXISTS assessment_sets (
    id TEXT PRIMARY KEY,
    form_code TEXT NOT NULL CHECK(form_code IN ('A', 'B')),
    position_order INTEGER NOT NULL CHECK(position_order BETWEEN 1 AND 12),
    primary_theme TEXT NOT NULL CHECK(primary_theme IN ('fork', 'pin', 'mate')),
    puzzle_id TEXT NOT NULL,
    UNIQUE(form_code, position_order),
    UNIQUE(puzzle_id),
    FOREIGN KEY (puzzle_id) REFERENCES puzzles(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS training_runs (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK(status IN ('queued', 'running', 'accepted', 'rejected', 'failed')),
    dataset_version TEXT NOT NULL,
    cutoff_at TEXT NOT NULL,
    seed INTEGER NOT NULL DEFAULT 42,
    metrics TEXT CHECK(metrics IS NULL OR json_valid(metrics)),
    reason TEXT,
    created_at TEXT NOT NULL,
    completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_training_runs_status ON training_runs(status, created_at);

CREATE TABLE IF NOT EXISTS model_versions (
    id TEXT PRIMARY KEY,
    training_run_id TEXT NOT NULL,
    feature_schema_version TEXT NOT NULL,
    dataset_version TEXT NOT NULL,
    artifact_sha256 TEXT NOT NULL,
    artifact_path TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('candidate', 'active', 'retired', 'rejected')),
    metrics TEXT CHECK(metrics IS NULL OR json_valid(metrics)),
    created_at TEXT NOT NULL,
    FOREIGN KEY (training_run_id) REFERENCES training_runs(id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_single_active_model ON model_versions(1) WHERE status = 'active';

CREATE TABLE IF NOT EXISTS training_sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    mode TEXT NOT NULL CHECK(mode IN ('practice', 'assessment_pre', 'assessment_post')),
    status TEXT NOT NULL CHECK(status IN ('active', 'completed')),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_sessions_user_started ON training_sessions(user_id, started_at);

CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    puzzle_id TEXT NOT NULL,
    model_version_id TEXT,
    policy_version TEXT NOT NULL,
    feature_schema_version TEXT NOT NULL,
    feature_snapshot TEXT NOT NULL CHECK(json_valid(feature_snapshot)),
    predicted_probability REAL NOT NULL CHECK(predicted_probability BETWEEN 0.0 AND 1.0),
    reason TEXT NOT NULL CHECK(reason IN ('weakness', 'explore', 'assessment', 'fallback')),
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES training_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (puzzle_id) REFERENCES puzzles(id) ON DELETE RESTRICT,
    FOREIGN KEY (model_version_id) REFERENCES model_versions(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_recommendations_session ON recommendations(session_id, created_at);

CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    recommendation_id TEXT NOT NULL UNIQUE,
    puzzle_id TEXT NOT NULL,
    model_version_id TEXT,
    status TEXT NOT NULL CHECK(status IN ('active', 'solved_no_hint', 'solved_with_hint', 'failed', 'abandoned', 'timeout')),
    started_at TEXT NOT NULL,
    ended_at TEXT,
    duration_ms INTEGER CHECK(duration_ms IS NULL OR duration_ms >= 0),
    hint_count INTEGER NOT NULL DEFAULT 0 CHECK(hint_count >= 0 AND hint_count <= 3),
    revision INTEGER NOT NULL DEFAULT 0 CHECK(revision >= 0),
    current_fen TEXT NOT NULL,
    next_ply INTEGER NOT NULL DEFAULT 0 CHECK(next_ply >= 0),
    label INTEGER CHECK(label IS NULL OR label IN (0, 1)),
    source TEXT NOT NULL CHECK(source IN ('real', 'synthetic')),
    consent_at_start INTEGER NOT NULL CHECK(consent_at_start IN (0, 1)),
    FOREIGN KEY (session_id) REFERENCES training_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (recommendation_id) REFERENCES recommendations(id) ON DELETE CASCADE,
    FOREIGN KEY (puzzle_id) REFERENCES puzzles(id) ON DELETE RESTRICT,
    FOREIGN KEY (model_version_id) REFERENCES model_versions(id) ON DELETE RESTRICT,
    CHECK(
        (status = 'active' AND ended_at IS NULL AND duration_ms IS NULL AND label IS NULL)
        OR
        (status != 'active' AND ended_at IS NOT NULL AND duration_ms IS NOT NULL AND label IS NOT NULL AND ended_at >= started_at)
    ),
    CHECK(status != 'solved_no_hint' OR (hint_count = 0 AND label = 1)),
    CHECK(status = 'solved_no_hint' OR status = 'active' OR label = 0)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_active_attempt_per_session ON attempts(session_id) WHERE status = 'active';
CREATE INDEX IF NOT EXISTS idx_attempts_session_started ON attempts(session_id, started_at);
CREATE INDEX IF NOT EXISTS idx_attempts_model_version ON attempts(model_version_id);

CREATE TABLE IF NOT EXISTS move_submissions (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL,
    uci TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK(revision >= 0),
    accepted INTEGER NOT NULL CHECK(accepted IN (0, 1)),
    opponent_uci TEXT,
    last_san TEXT,
    server_at TEXT NOT NULL,
    UNIQUE(attempt_id, revision),
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS interaction_events (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK(event_type IN ('move', 'hint', 'finish', 'focus', 'blur')),
    client_at TEXT,
    server_at TEXT NOT NULL,
    payload TEXT NOT NULL CHECK(json_valid(payload)),
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_events_attempt_server ON interaction_events(attempt_id, server_at);

CREATE TABLE IF NOT EXISTS hint_events (
    id TEXT PRIMARY KEY,
    attempt_id TEXT NOT NULL,
    level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 3),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(attempt_id, level),
    FOREIGN KEY (attempt_id) REFERENCES attempts(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_hints_attempt ON hint_events(attempt_id);

CREATE TABLE IF NOT EXISTS dataset_snapshots (
    version TEXT PRIMARY KEY,
    manifest_sha256 TEXT NOT NULL,
    cutoff_at TEXT NOT NULL,
    source_counts TEXT NOT NULL CHECK(json_valid(source_counts)),
    path TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_snapshots_cutoff ON dataset_snapshots(cutoff_at);

CREATE TABLE IF NOT EXISTS idempotency_records (
    principal TEXT NOT NULL,
    method TEXT NOT NULL,
    path TEXT NOT NULL,
    key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response TEXT NOT NULL CHECK(json_valid(response)),
    status_code INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    PRIMARY KEY (principal, method, path, key)
);
CREATE INDEX IF NOT EXISTS idx_idempotency_expires ON idempotency_records(expires_at);

CREATE TABLE IF NOT EXISTS deletion_tombstones (
    pseudonym_hash TEXT PRIMARY KEY,
    deleted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tombstones_deleted ON deletion_tombstones(deleted_at);
