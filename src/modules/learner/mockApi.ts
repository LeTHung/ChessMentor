import { Chess } from "chess.js";
import assessmentManifest from "../../../data/manifests/assessment_sets_v1.json";
import type {
  Attempt,
  LearnerProfile,
  ProgressSummary,
  PuzzlePublic,
  ThemeStat,
  TrainingSession,
  User,
} from "../../../contracts/types";
import type {
  CreateLearnerRequest,
  LearnerAuthResponse,
  MoveResult,
  RecommendationBundle,
  SessionDetailResponse,
} from "./types";

interface ManifestPuzzle {
  id: string;
  dataset_version: string;
  form_code: "A" | "B";
  position_order: number;
  fen: string;
  solution_uci: string[];
  themes: string[];
  rating: number;
  position_group: string;
  source_url: string;
}

interface MockUser extends User {
  experiment_group: "personalized" | "fixed";
  pretest_form: "A" | "B";
  profile_token: string;
}

const BLOCK_2X2: ReadonlyArray<["personalized" | "fixed", "A" | "B"]> = [
  ["personalized", "A"],
  ["fixed", "B"],
  ["personalized", "B"],
  ["fixed", "A"],
];

interface MockDb {
  users: MockUser[];
  profiles: Record<string, LearnerProfile>;
  sessions: TrainingSession[];
  attempts: Attempt[];
  recommendations: RecommendationBundle["recommendation"][];
}

const STORAGE_KEY = "chessmentor.tv1.mock.v1";
const DEADLINE_MS = 300_000;
const ASSESSMENT_TOTAL = 12;
const CATALOG = assessmentManifest as ManifestPuzzle[];
const PUZZLE_MAP = new Map(CATALOG.map((p) => [p.id, p]));

export class Tv1ApiError extends Error {
  status: number;
  code: string;
  requestId: string;
  details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    requestId = "mock",
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

function nowIso(): string {
  return new Date().toISOString();
}

function uuid(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function loadDb(): MockDb {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw) as MockDb;
  } catch {
    /* reset corrupt mock store */
  }
  return { users: [], profiles: {}, sessions: [], attempts: [], recommendations: [] };
}

function saveDb(db: MockDb): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(db));
}

function initStats(): Record<string, ThemeStat> {
  return {
    fork: { alpha: 1, beta: 1, count: 0 },
    pin: { alpha: 1, beta: 1, count: 0 },
    mate: { alpha: 1, beta: 1, count: 0 },
  };
}

function toPublicUser(u: MockUser): User {
  return { id: u.id, display_name: u.display_name, consent: u.consent, created_at: u.created_at };
}

function toPublicPuzzle(p: ManifestPuzzle, hideThemes = true): PuzzlePublic {
  return {
    id: p.id,
    dataset_version: p.dataset_version,
    fen: p.fen,
    themes: hideThemes ? [] : p.themes,
    rating: p.rating,
  };
}

function sessionThemeBreakdown(db: MockDb, sessionId: string): Record<string, { solved: number; total: number }> {
  const out: Record<string, { solved: number; total: number }> = {
    fork: { solved: 0, total: 0 },
    pin: { solved: 0, total: 0 },
    mate: { solved: 0, total: 0 },
  };
  for (const a of db.attempts) {
    if (a.session_id !== sessionId || a.status === "active") continue;
    const p = PUZZLE_MAP.get(a.puzzle_id);
    if (!p) continue;
    for (const t of p.themes) {
      if (!(t in out)) continue;
      out[t].total += 1;
      if (a.status === "solved_no_hint" && a.label === 1) {
        out[t].solved += 1;
      }
    }
  }
  return out;
}

function formForSession(user: MockUser, mode: TrainingSession["mode"]): "A" | "B" | null {
  if (mode === "assessment_pre") return user.pretest_form;
  if (mode === "assessment_post") return user.pretest_form === "A" ? "B" : "A";
  return null;
}

function authMockUser(db: MockDb, profileToken: string | null): MockUser {
  const user = db.users.find((u) => u.profile_token === profileToken);
  if (!user) throw new Tv1ApiError(401, "UNAUTHORIZED", "Phiên hồ sơ mô phỏng không hợp lệ.");
  return user;
}

function updateProfile(db: MockDb, userId: string, puzzle: ManifestPuzzle, label: 0 | 1, ts: string): void {
  const profile = db.profiles[userId];
  if (!profile) return;
  const expected = 1 / (1 + Math.pow(10, (puzzle.rating - profile.rating) / 400));
  profile.rating = Math.round((profile.rating + 16 * (label - expected)) * 10000) / 10000;
  for (const t of puzzle.themes) {
    const cur = profile.theme_stats[t] ?? { alpha: 1, beta: 1, count: 0 };
    profile.theme_stats[t] = {
      alpha: cur.alpha + label,
      beta: cur.beta + (1 - label),
      count: cur.count + 1,
    };
  }
  profile.updated_at = ts;
}

function finalizeAttempt(
  db: MockDb,
  attempt: Attempt,
  userId: string,
  status: Exclude<Attempt["status"], "active">,
  newFen?: string,
  newPly?: number,
): void {
  if (attempt.status !== "active") return;
  const ended = nowIso();
  const durationMs = Math.max(0, Date.parse(ended) - Date.parse(attempt.started_at));
  const label: 0 | 1 = status === "solved_no_hint" ? 1 : 0;
  attempt.status = status;
  attempt.ended_at = ended;
  attempt.duration_ms = durationMs;
  attempt.label = label;
  attempt.revision += 1;
  if (newFen) attempt.current_fen = newFen;
  if (typeof newPly === "number") attempt.next_ply = newPly;
  const puzzle = PUZZLE_MAP.get(attempt.puzzle_id);
  if (puzzle) updateProfile(db, userId, puzzle, label, ended);
}

function checkDeadline(db: MockDb, attempt: Attempt, userId: string): void {
  if (attempt.status !== "active") return;
  if (Date.now() - Date.parse(attempt.started_at) >= DEADLINE_MS) {
    finalizeAttempt(db, attempt, userId, "timeout");
  }
}

export function mockListLearners(): User[] {
  return loadDb().users.map(toPublicUser);
}

export function mockCreateLearner(payload: CreateLearnerRequest): LearnerAuthResponse {
  const name = payload.display_name.trim();
  if (name.length < 1 || name.length > 40) {
    throw new Tv1ApiError(422, "VALIDATION_ERROR", "Tên hiển thị phải dài từ 1 đến 40 ký tự.");
  }
  const db = loadDb();
  const id = uuid();
  const token = `mock_${uuid()}`;
  const created = nowIso();
  const [experiment_group, pretest_form] = BLOCK_2X2[db.users.length % BLOCK_2X2.length];
  const user: MockUser = {
    id,
    display_name: name,
    consent: payload.consent,
    created_at: created,
    experiment_group,
    pretest_form,
    profile_token: token,
  };
  const profile: LearnerProfile = {
    user_id: id,
    rating: 1200,
    theme_stats: initStats(),
    updated_at: created,
  };
  db.users.unshift(user);
  db.profiles[id] = profile;
  saveDb(db);
  return { user: toPublicUser(user), profile, profile_token: token };
}

export function mockSelectLearner(learnerId: string): LearnerAuthResponse {
  const db = loadDb();
  const user = db.users.find((u) => u.id === learnerId);
  if (!user) throw new Tv1ApiError(404, "NOT_FOUND", "Không tìm thấy hồ sơ mô phỏng.");
  user.profile_token = `mock_${uuid()}`;
  saveDb(db);
  return { user: toPublicUser(user), profile: db.profiles[user.id], profile_token: user.profile_token };
}

export function mockDeleteLearner(learnerId: string, token: string | null): void {
  const db = loadDb();
  const user = authMockUser(db, token);
  if (user.id !== learnerId) throw new Tv1ApiError(403, "FORBIDDEN", "Chỉ được phép xóa hồ sơ đang chọn.");
  const sessionIds = new Set(db.sessions.filter((s) => s.user_id === learnerId).map((s) => s.id));
  db.users = db.users.filter((u) => u.id !== learnerId);
  delete db.profiles[learnerId];
  db.sessions = db.sessions.filter((s) => s.user_id !== learnerId);
  db.attempts = db.attempts.filter((a) => !sessionIds.has(a.session_id));
  db.recommendations = db.recommendations.filter((r) => !sessionIds.has(r.session_id));
  saveDb(db);
}

export function mockGetProfile(learnerId: string, token: string | null): LearnerProfile {
  const db = loadDb();
  const user = authMockUser(db, token);
  if (user.id !== learnerId) throw new Tv1ApiError(403, "FORBIDDEN", "Không có quyền xem hồ sơ này.");
  return db.profiles[learnerId];
}

export function mockCreateSession(mode: TrainingSession["mode"], token: string | null): TrainingSession {
  const db = loadDb();
  const user = authMockUser(db, token);
  const session: TrainingSession = {
    id: uuid(),
    user_id: user.id,
    mode,
    status: "active",
    started_at: nowIso(),
    ended_at: null,
  };
  db.sessions.unshift(session);
  saveDb(db);
  return session;
}

export function mockGetSession(sessionId: string, token: string | null): SessionDetailResponse {
  const db = loadDb();
  const user = authMockUser(db, token);
  const session = db.sessions.find((s) => s.id === sessionId);
  if (!session) throw new Tv1ApiError(404, "NOT_FOUND", "Không tìm thấy phiên làm bài.");
  if (session.user_id !== user.id) throw new Tv1ApiError(403, "FORBIDDEN", "Không có quyền xem phiên này.");

  const active = db.attempts.find((a) => a.session_id === sessionId && a.status === "active") ?? null;
  let activePuzzle: PuzzlePublic | null = null;
  if (active) {
    checkDeadline(db, active, user.id);
    if (active.status === "active") {
      const p = PUZZLE_MAP.get(active.puzzle_id);
      if (p) activePuzzle = toPublicPuzzle(p);
    }
  }
  saveDb(db);

  const stillActive = active && active.status === "active" ? active : null;
  const completedCount = db.attempts.filter((a) => a.session_id === sessionId && a.status !== "active").length;
  const form_code = formForSession(user, session.mode);
  const activeBundle =
    stillActive && activePuzzle
      ? {
          attempt: stillActive,
          puzzle: activePuzzle,
          recommendation: db.recommendations.find((r) => r.id === stillActive.recommendation_id) ?? null,
          remaining_seconds: Math.max(
            0,
            Math.ceil((Date.parse(stillActive.started_at) + DEADLINE_MS - Date.now()) / 1000),
          ),
        }
      : null;
  return {
    ...session,
    active_attempt: activeBundle,
    completed_count: completedCount,
    total_count: form_code ? ASSESSMENT_TOTAL : null,
    form_code,
    theme_breakdown: form_code ? sessionThemeBreakdown(db, sessionId) : null,
  };
}

export function mockEndSession(sessionId: string, token: string | null): TrainingSession {
  const db = loadDb();
  const user = authMockUser(db, token);
  const session = db.sessions.find((s) => s.id === sessionId);
  if (!session) throw new Tv1ApiError(404, "NOT_FOUND", "Không tìm thấy phiên làm bài.");
  if (session.user_id !== user.id) throw new Tv1ApiError(403, "FORBIDDEN", "Không có quyền kết thúc phiên này.");
  const active = db.attempts.find((a) => a.session_id === sessionId && a.status === "active");
  if (active) finalizeAttempt(db, active, user.id, "abandoned");
  if (session.status !== "completed") {
    session.status = "completed";
    session.ended_at = nowIso();
  }
  saveDb(db);
  return session;
}

export function mockRecommendNext(sessionId: string, token: string | null): RecommendationBundle {
  const db = loadDb();
  const user = authMockUser(db, token);
  const session = db.sessions.find((s) => s.id === sessionId);
  if (!session) throw new Tv1ApiError(404, "NOT_FOUND", "Không tìm thấy phiên làm bài.");
  if (session.user_id !== user.id) throw new Tv1ApiError(403, "FORBIDDEN", "Không có quyền lấy bài.");
  if (session.status !== "active") throw new Tv1ApiError(409, "ATTEMPT_TERMINAL", "Phiên làm bài đã kết thúc.");

  const active = db.attempts.find((a) => a.session_id === sessionId && a.status === "active");
  if (active) {
    checkDeadline(db, active, user.id);
    saveDb(db);
    if (active.status === "active") {
      throw new Tv1ApiError(409, "ACTIVE_ATTEMPT", "Đang có bài chưa hoàn thành trong phiên.");
    }
  }

  const formCode = formForSession(user, session.mode);
  if (!formCode) {
    throw new Tv1ApiError(409, "CATALOG_EXHAUSTED", "Chức năng giao bài luyện tập thích nghi thuộc phân hệ TV2/TV3.");
  }
  const seen = new Set(db.attempts.filter((a) => a.session_id === sessionId).map((a) => a.puzzle_id));
  const next = CATALOG.filter((p) => p.form_code === formCode)
    .sort((a, b) => a.position_order - b.position_order)
    .find((p) => !seen.has(p.id));
  if (!next) throw new Tv1ApiError(409, "CATALOG_EXHAUSTED", "Đã hoàn thành đủ 12 câu trong bộ đề.");

  const ts = nowIso();
  const rec: RecommendationBundle["recommendation"] = {
    id: uuid(),
    session_id: sessionId,
    puzzle_id: next.id,
    model_version_id: null,
    policy_version: "assessment-v1",
    feature_schema_version: "features-v1",
    predicted_probability: 0.5,
    reason: "assessment",
    created_at: ts,
  };
  const attempt: Attempt = {
    id: uuid(),
    session_id: sessionId,
    recommendation_id: rec.id,
    puzzle_id: next.id,
    model_version_id: null,
    status: "active",
    started_at: ts,
    ended_at: null,
    duration_ms: null,
    hint_count: 0,
    revision: 0,
    current_fen: next.fen,
    next_ply: 0,
    label: null,
    source: "real",
    consent_at_start: user.consent,
  };
  db.recommendations.push(rec);
  db.attempts.push(attempt);
  saveDb(db);
  return { recommendation: rec, puzzle: toPublicPuzzle(next), attempt };
}

export function mockSubmitMove(
  attemptId: string,
  uci: string,
  revision: number,
  token: string | null,
): MoveResult {
  const db = loadDb();
  const user = authMockUser(db, token);
  const attempt = db.attempts.find((a) => a.id === attemptId);
  if (!attempt) throw new Tv1ApiError(404, "NOT_FOUND", "Không tìm thấy lượt làm bài.");
  const session = db.sessions.find((s) => s.id === attempt.session_id);
  if (!session || session.user_id !== user.id) throw new Tv1ApiError(403, "FORBIDDEN", "Không có quyền.");

  checkDeadline(db, attempt, user.id);
  const puzzle = PUZZLE_MAP.get(attempt.puzzle_id)!;
  if (attempt.status === "timeout") {
    saveDb(db);
    return { attempt, accepted: false, opponent_uci: null, last_san: null, terminal_themes: puzzle.themes };
  }
  if (attempt.status !== "active") throw new Tv1ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.");
  if (attempt.revision !== revision) {
    throw new Tv1ApiError(409, "REVISION_CONFLICT", "Trạng thái bàn cờ đã thay đổi. Vui lòng tải lại.", "mock", {
      expected_revision: attempt.revision,
    });
  }

  if (!/^[a-h][1-8][a-h][1-8][qrbn]?$/.test(uci)) {
    throw new Tv1ApiError(422, "ILLEGAL_MOVE", "Nước đi không hợp lệ theo luật cờ vua.");
  }
  const board = new Chess(attempt.current_fen);
  let moveRes;
  try {
    moveRes = board.move({
      from: uci.slice(0, 2),
      to: uci.slice(2, 4),
      promotion: uci.length === 5 ? uci[4] : undefined,
    });
  } catch {
    throw new Tv1ApiError(422, "ILLEGAL_MOVE", "Nước đi không hợp lệ theo luật cờ vua.");
  }
  if (!moveRes) throw new Tv1ApiError(422, "ILLEGAL_MOVE", "Nước đi không hợp lệ theo luật cờ vua.");

  if (uci !== puzzle.solution_uci[attempt.next_ply]) {
    finalizeAttempt(db, attempt, user.id, "failed");
    saveDb(db);
    return { attempt, accepted: false, opponent_uci: null, last_san: moveRes.san, terminal_themes: puzzle.themes };
  }

  let ply = attempt.next_ply + 1;
  let opponentUci: string | null = null;
  if (ply < puzzle.solution_uci.length) {
    opponentUci = puzzle.solution_uci[ply];
    board.move({
      from: opponentUci.slice(0, 2),
      to: opponentUci.slice(2, 4),
      promotion: opponentUci.length === 5 ? opponentUci[4] : undefined,
    });
    ply += 1;
  }

  if (ply >= puzzle.solution_uci.length) {
    finalizeAttempt(db, attempt, user.id, attempt.hint_count === 0 ? "solved_no_hint" : "solved_with_hint", board.fen(), ply);
  } else {
    attempt.current_fen = board.fen();
    attempt.next_ply = ply;
    attempt.revision += 1;
  }
  saveDb(db);
  return {
    attempt,
    accepted: true,
    opponent_uci: opponentUci,
    last_san: moveRes.san,
    ...(attempt.status !== "active" ? { terminal_themes: puzzle.themes } : {}),
  };
}

export function mockFinishAttempt(attemptId: string, revision: number, token: string | null): Attempt {
  const db = loadDb();
  const user = authMockUser(db, token);
  const attempt = db.attempts.find((a) => a.id === attemptId);
  if (!attempt) throw new Tv1ApiError(404, "NOT_FOUND", "Không tìm thấy lượt làm bài.");
  const session = db.sessions.find((s) => s.id === attempt.session_id);
  if (!session || session.user_id !== user.id) throw new Tv1ApiError(403, "FORBIDDEN", "Không có quyền.");
  checkDeadline(db, attempt, user.id);
  if (attempt.status === "timeout") {
    saveDb(db);
    return attempt;
  }
  if (attempt.status !== "active") throw new Tv1ApiError(409, "ATTEMPT_TERMINAL", "Lượt làm bài đã kết thúc.");
  if (attempt.revision !== revision) {
    throw new Tv1ApiError(409, "REVISION_CONFLICT", "Trạng thái bàn cờ đã thay đổi. Vui lòng tải lại.");
  }
  finalizeAttempt(db, attempt, user.id, "abandoned");
  saveDb(db);
  return attempt;
}

function calcAssessmentScore(db: MockDb, userId: string, mode: TrainingSession["mode"]): number | null {
  const sessions = db.sessions
    .filter((s) => s.user_id === userId && s.mode === mode)
    .filter((s) => db.attempts.some((a) => a.session_id === s.id && a.status !== "active"))
    .sort((a, b) => Date.parse(b.started_at) - Date.parse(a.started_at));
  if (sessions.length === 0) return null;
  const solved = db.attempts.filter(
    (a) => a.session_id === sessions[0].id && a.status === "solved_no_hint" && a.label === 1,
  ).length;
  return Math.round((solved / ASSESSMENT_TOTAL) * 10000) / 10000;
}

export function mockGetProgress(
  learnerId: string,
  token: string | null,
  fromAt?: string,
  toAt?: string,
): ProgressSummary {
  const db = loadDb();
  const user = authMockUser(db, token);
  if (user.id !== learnerId) throw new Tv1ApiError(403, "FORBIDDEN", "Không có quyền.");
  const toDt = toAt ? new Date(toAt) : new Date();
  const fromDt = fromAt ? new Date(fromAt) : new Date(toDt.getTime() - 30 * 86_400_000);
  if (Number.isNaN(fromDt.getTime()) || Number.isNaN(toDt.getTime()) || fromDt > toDt) {
    throw new Tv1ApiError(422, "VALIDATION_ERROR", "Ngày bắt đầu không được lớn hơn ngày kết thúc.");
  }
  if (toDt.getTime() - fromDt.getTime() > 366 * 86_400_000) {
    throw new Tv1ApiError(422, "VALIDATION_ERROR", "Khoảng lọc tối đa là 366 ngày.");
  }
  const fromIso = fromDt.toISOString();
  const toIso = toDt.toISOString();
  const practiceSessions = new Set(
    db.sessions.filter((s) => s.user_id === learnerId && s.mode === "practice").map((s) => s.id),
  );
  const practiceAttempts = db.attempts.filter(
    (a) =>
      practiceSessions.has(a.session_id) &&
      a.source === "real" &&
      a.status !== "active" &&
      a.ended_at !== null &&
      Date.parse(a.ended_at) >= fromDt.getTime() &&
      Date.parse(a.ended_at) <= toDt.getTime(),
  );
  const count = practiceAttempts.length;
  let noHintRate: number | null = null;
  let medianDuration: number | null = null;
  let meanHints: number | null = null;
  if (count > 0) {
    noHintRate = Math.round((practiceAttempts.reduce((s, a) => s + (a.label ?? 0), 0) / count) * 10000) / 10000;
    const durs = practiceAttempts.map((a) => a.duration_ms ?? 0).sort((a, b) => a - b);
    const mid = Math.floor(durs.length / 2);
    medianDuration = durs.length % 2 === 1 ? durs[mid] : Math.round((durs[mid - 1] + durs[mid]) / 2);
    meanHints = Math.round((practiceAttempts.reduce((s, a) => s + a.hint_count, 0) / count) * 10000) / 10000;
  }
  const profile = db.profiles[learnerId];
  return {
    user_id: learnerId,
    from_at: fromIso,
    to_at: toIso,
    attempt_count: count,
    no_hint_success_rate: noHintRate,
    median_duration_ms: medianDuration,
    mean_hints: meanHints,
    theme_stats: profile ? profile.theme_stats : initStats(),
    pretest_score: calcAssessmentScore(db, learnerId, "assessment_pre"),
    posttest_score: calcAssessmentScore(db, learnerId, "assessment_post"),
  };
}
