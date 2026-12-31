import type {
  Attempt,
  LearnerProfile,
  ProgressSummary,
  TrainingSession,
  User,
} from "../../../contracts/types";
import {
  Tv1ApiError,
  mockCreateLearner,
  mockCreateSession,
  mockDeleteLearner,
  mockEndSession,
  mockFinishAttempt,
  mockGetProfile,
  mockGetProgress,
  mockGetSession,
  mockListLearners,
  mockRecommendNext,
  mockSelectLearner,
  mockSubmitMove,
} from "./mockApi";
import type {
  ApiErrorEnvelope,
  BackendMode,
  CreateLearnerRequest,
  LearnerAuthResponse,
  MoveResult,
  RecommendationBundle,
  SessionDetailResponse,
} from "./types";

export { Tv1ApiError };

const RETRY_DELAYS_MS = [500, 1000, 2000];

export function generateIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

async function parseError(response: Response): Promise<Tv1ApiError> {
  try {
    const data = (await response.json()) as Partial<ApiErrorEnvelope>;
    if (data?.error?.code) {
      return new Tv1ApiError(
        response.status,
        data.error.code,
        data.error.message || "Lỗi máy chủ.",
        data.error.request_id || "",
        data.error.details ?? {},
      );
    }
  } catch {
    /* ignore non-JSON body */
  }
  return new Tv1ApiError(
    response.status,
    response.status >= 500 ? "INTERNAL_ERROR" : "HTTP_ERROR",
    `Yêu cầu thất bại (HTTP ${response.status}).`,
  );
}

interface RequestOptions {
  method?: "GET" | "POST" | "DELETE";
  body?: unknown;
  token: string | null;
  idempotencyKey?: string;
}

async function apiFetch<T>(path: string, opts: RequestOptions): Promise<T> {
  const method = opts.method ?? "GET";
  const headers: Record<string, string> = {};
  if (opts.token) headers["Authorization"] = `Bearer ${opts.token}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if ((method === "POST" || method === "DELETE") && opts.idempotencyKey) {
    headers["Idempotency-Key"] = opts.idempotencyKey;
  }

  let lastErr: unknown;
  for (let attempt = 0; attempt <= RETRY_DELAYS_MS.length; attempt++) {
    try {
      const response = await fetch(`/api/v1${path}`, {
        method,
        headers,
        body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      });
      if (response.ok) {
        if (response.status === 204) return undefined as T;
        return (await response.json()) as T;
      }
      const err = await parseError(response);
      // Never auto-retry 4xx errors
      if (response.status < 500) throw err;
      lastErr = err;
    } catch (err) {
      if (err instanceof Tv1ApiError && err.status < 500) throw err;
      lastErr =
        err instanceof Tv1ApiError
          ? err
          : new Tv1ApiError(
              0,
              "NETWORK_ERROR",
              "Không thể kết nối máy chủ API (/api/v1). Kiểm tra backend TV1 hoặc chuyển sang chế độ Mô phỏng cục bộ.",
            );
    }
    if (attempt < RETRY_DELAYS_MS.length) {
      await sleep(RETRY_DELAYS_MS[attempt]);
    }
  }
  throw lastErr;
}

export const tv1Api = {
  async listLearners(mode: BackendMode, deviceToken: string): Promise<User[]> {
    if (mode === "mock") return mockListLearners();
    return apiFetch<User[]>("/learners", { token: deviceToken });
  },

  async createLearner(
    mode: BackendMode,
    deviceToken: string,
    payload: CreateLearnerRequest,
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<LearnerAuthResponse> {
    if (mode === "mock") return mockCreateLearner(payload);
    return apiFetch<LearnerAuthResponse>("/learners", {
      method: "POST",
      token: deviceToken,
      body: payload,
      idempotencyKey,
    });
  },

  async selectLearner(mode: BackendMode, deviceToken: string, learnerId: string): Promise<LearnerAuthResponse> {
    if (mode === "mock") return mockSelectLearner(learnerId);
    return apiFetch<LearnerAuthResponse>(`/learners/${encodeURIComponent(learnerId)}/select`, {
      method: "POST",
      token: deviceToken,
    });
  },

  async deleteLearner(
    mode: BackendMode,
    profileToken: string,
    learnerId: string,
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<void> {
    if (mode === "mock") return mockDeleteLearner(learnerId, profileToken);
    return apiFetch<void>(`/learners/${encodeURIComponent(learnerId)}`, {
      method: "DELETE",
      token: profileToken,
      idempotencyKey,
    });
  },

  async getProfile(mode: BackendMode, profileToken: string, learnerId: string): Promise<LearnerProfile> {
    if (mode === "mock") return mockGetProfile(learnerId, profileToken);
    return apiFetch<LearnerProfile>(`/learners/${encodeURIComponent(learnerId)}/profile`, {
      token: profileToken,
    });
  },

  async getProgress(
    mode: BackendMode,
    profileToken: string,
    learnerId: string,
    fromAt?: string,
    toAt?: string,
  ): Promise<ProgressSummary> {
    if (mode === "mock") return mockGetProgress(learnerId, profileToken, fromAt, toAt);
    const params = new URLSearchParams();
    if (fromAt) params.set("from_at", fromAt);
    if (toAt) params.set("to_at", toAt);
    const qs = params.toString();
    return apiFetch<ProgressSummary>(
      `/learners/${encodeURIComponent(learnerId)}/progress${qs ? `?${qs}` : ""}`,
      { token: profileToken },
    );
  },

  async createSession(
    mode: BackendMode,
    profileToken: string,
    sessionMode: TrainingSession["mode"],
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<TrainingSession> {
    if (mode === "mock") return mockCreateSession(sessionMode, profileToken);
    return apiFetch<TrainingSession>("/sessions", {
      method: "POST",
      token: profileToken,
      body: { mode: sessionMode },
      idempotencyKey,
    });
  },

  async getSession(mode: BackendMode, profileToken: string, sessionId: string): Promise<SessionDetailResponse> {
    if (mode === "mock") return mockGetSession(sessionId, profileToken);
    return apiFetch<SessionDetailResponse>(`/sessions/${encodeURIComponent(sessionId)}`, {
      token: profileToken,
    });
  },

  async endSession(
    mode: BackendMode,
    profileToken: string,
    sessionId: string,
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<TrainingSession> {
    if (mode === "mock") return mockEndSession(sessionId, profileToken);
    return apiFetch<TrainingSession>(`/sessions/${encodeURIComponent(sessionId)}/end`, {
      method: "POST",
      token: profileToken,
      idempotencyKey,
    });
  },

  async recommendNext(
    mode: BackendMode,
    profileToken: string,
    sessionId: string,
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<RecommendationBundle> {
    if (mode === "mock") return mockRecommendNext(sessionId, profileToken);
    return apiFetch<RecommendationBundle>(`/sessions/${encodeURIComponent(sessionId)}/recommendations`, {
      method: "POST",
      token: profileToken,
      idempotencyKey,
    });
  },

  async submitMove(
    mode: BackendMode,
    profileToken: string,
    attemptId: string,
    uci: string,
    revision: number,
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<MoveResult> {
    if (mode === "mock") return mockSubmitMove(attemptId, uci, revision, profileToken);
    return apiFetch<MoveResult>(`/attempts/${encodeURIComponent(attemptId)}/moves`, {
      method: "POST",
      token: profileToken,
      body: { uci, revision },
      idempotencyKey,
    });
  },

  async finishAttempt(
    mode: BackendMode,
    profileToken: string,
    attemptId: string,
    revision: number,
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<Attempt> {
    if (mode === "mock") return mockFinishAttempt(attemptId, revision, profileToken);
    return apiFetch<Attempt>(`/attempts/${encodeURIComponent(attemptId)}/finish`, {
      method: "POST",
      token: profileToken,
      body: { reason: "abandoned", revision },
      idempotencyKey,
    });
  },
};
