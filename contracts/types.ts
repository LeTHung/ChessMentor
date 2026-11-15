// Bản chiếu đọc kiểu từ v1.json; khi triển khai thay bằng types sinh từ OpenAPI.
// Runtime constraints/defaults vẫn thuộc v1.json, không phải file này.
export type UUID = string;
export type UTC = string;
export type UCI = string;
export interface User { id: UUID; display_name: string; consent: boolean; created_at: UTC }
export interface ThemeStat { alpha: number; beta: number; count: number }
export interface LearnerProfile { user_id: UUID; rating: number; theme_stats: Record<string, ThemeStat>; updated_at: UTC }
export interface Puzzle { id: string; dataset_version: string; fen: string; solution_uci: UCI[]; themes: string[]; rating: number; position_group: string; source_url: string }
export type PuzzlePublic = Pick<Puzzle, 'id'|'dataset_version'|'fen'|'themes'|'rating'>;
export interface TrainingSession { id: UUID; user_id: UUID; mode: 'practice'|'assessment_pre'|'assessment_post'; status: 'active'|'completed'; started_at: UTC; ended_at: UTC|null }
export interface FeatureVector { puzzle_rating: number; solution_plies: number; theme_fork: number; theme_pin: number; theme_mate: number; prior_count: number; prior_no_hint_rate: number; prior_mean_hints: number; prior_median_duration_ms: number; theme_mastery: number }
export interface Recommendation { id: UUID; session_id: UUID; puzzle_id: string; model_version_id: UUID|null; policy_version: string; feature_schema_version: string; feature_snapshot: FeatureVector; predicted_probability: number; reason: 'weakness'|'explore'|'assessment'|'fallback'; created_at: UTC }
export type RecommendationPublic = Omit<Recommendation, 'feature_snapshot'>;
export interface Attempt { id: UUID; session_id: UUID; recommendation_id: UUID; puzzle_id: string; model_version_id: UUID|null; status: 'active'|'solved_no_hint'|'solved_with_hint'|'failed'|'abandoned'|'timeout'; started_at: UTC; ended_at: UTC|null; duration_ms: number|null; hint_count: number; revision: number; current_fen: string; next_ply: number; label: 0|1|null; source: 'real'|'synthetic'; consent_at_start: boolean }
export interface MoveSubmission { uci: UCI; revision: number }
export interface InteractionEvent { id: UUID; attempt_id: UUID; event_type: 'move'|'hint'|'finish'|'focus'|'blur'; client_at: UTC|null; server_at: UTC; payload: Record<string, unknown> }
export interface HintEvent { id: UUID; attempt_id: UUID; level: 1|2|3; created_at: UTC }
export interface ModelVersion { id: UUID; training_run_id: UUID; feature_schema_version: string; dataset_version: string; artifact_sha256: string; artifact_path: string; status: 'candidate'|'active'|'retired'|'rejected'; created_at: UTC }
export type ModelPublic = Omit<ModelVersion, 'artifact_path'>;
export interface TrainingRun { id: UUID; status: 'queued'|'running'|'accepted'|'rejected'|'failed'; dataset_version: string; cutoff_at: UTC; seed: number; metrics: Record<string, unknown>|null; reason: string|null; created_at: UTC; completed_at: UTC|null }
export interface ProgressSummary { user_id: UUID; from_at: UTC; to_at: UTC; attempt_count: number; no_hint_success_rate: number|null; median_duration_ms: number|null; mean_hints: number|null; theme_stats: Record<string, ThemeStat>; pretest_score: number|null; posttest_score: number|null }
