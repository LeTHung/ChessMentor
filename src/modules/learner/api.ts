import type {
  Attempt,
  LearnerProfile,
  ProgressSummary,
  TrainingSession,
  User,
} from "../../../contracts/types";
import { apiFetch, ChessMentorApiError } from "../../shared/api/client";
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
  BackendMode,
  CreateLearnerRequest,
  LearnerAuthResponse,
  MoveResult,
  RecommendationBundle,
  SessionDetailResponse,
} from "./types";

export { Tv1ApiError, ChessMentorApiError };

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

async function callSharedApi<T>(
  path: string,
  options: {
    method?: "GET" | "POST" | "DELETE";
    body?: unknown;
    auth: "device" | "profile";
    token: string;
    idempotencyKey?: string;
  },
): Promise<T> {
  try {
    return await apiFetch<T>(path, {
      ...options,
      basePath: "/api/v1",
    });
  } catch (err) {
    if (err instanceof ChessMentorApiError) {
      throw new Tv1ApiError(
        err.status,
        err.code,
        err.code === "NETWORK_ERROR"
          ? "Không thể kết nối máy chủ API (/api/v1). Kiểm tra backend hoặc chuyển sang chế độ Mô phỏng cục bộ."
          : err.message,
        err.requestId,
        err.details,
      );
    }
    throw err;
  }
}

export const tv1Api = {
  async listLearners(mode: BackendMode, deviceToken: string): Promise<User[]> {
    if (mode === "mock") return mockListLearners();
    return callSharedApi<User[]>("/learners", {
      auth: "device",
      token: deviceToken,
    });
  },

  async createLearner(
    mode: BackendMode,
    deviceToken: string,
    payload: CreateLearnerRequest,
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<LearnerAuthResponse> {
    if (mode === "mock") return mockCreateLearner(payload);
    return callSharedApi<LearnerAuthResponse>("/learners", {
      method: "POST",
      auth: "device",
      token: deviceToken,
      body: payload,
      idempotencyKey,
    });
  },

  async selectLearner(mode: BackendMode, deviceToken: string, learnerId: string): Promise<LearnerAuthResponse> {
    if (mode === "mock") return mockSelectLearner(learnerId);
    return callSharedApi<LearnerAuthResponse>(`/learners/${encodeURIComponent(learnerId)}/select`, {
      method: "POST",
      auth: "device",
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
    return callSharedApi<void>(`/learners/${encodeURIComponent(learnerId)}`, {
      method: "DELETE",
      auth: "profile",
      token: profileToken,
      idempotencyKey,
    });
  },

  async getProfile(mode: BackendMode, profileToken: string, learnerId: string): Promise<LearnerProfile> {
    if (mode === "mock") return mockGetProfile(learnerId, profileToken);
    return callSharedApi<LearnerProfile>(`/learners/${encodeURIComponent(learnerId)}/profile`, {
      auth: "profile",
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
    return callSharedApi<ProgressSummary>(
      `/learners/${encodeURIComponent(learnerId)}/progress${qs ? `?${qs}` : ""}`,
      { auth: "profile", token: profileToken },
    );
  },

  async createSession(
    mode: BackendMode,
    profileToken: string,
    sessionMode: TrainingSession["mode"],
    idempotencyKey = generateIdempotencyKey(),
  ): Promise<TrainingSession> {
    if (mode === "mock") return mockCreateSession(sessionMode, profileToken);
    return callSharedApi<TrainingSession>("/sessions", {
      method: "POST",
      auth: "profile",
      token: profileToken,
      body: { mode: sessionMode },
      idempotencyKey,
    });
  },

  async getSession(mode: BackendMode, profileToken: string, sessionId: string): Promise<SessionDetailResponse> {
    if (mode === "mock") return mockGetSession(sessionId, profileToken);
    return callSharedApi<SessionDetailResponse>(`/sessions/${encodeURIComponent(sessionId)}`, {
      auth: "profile",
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
    return callSharedApi<TrainingSession>(`/sessions/${encodeURIComponent(sessionId)}/end`, {
      method: "POST",
      auth: "profile",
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
    return callSharedApi<RecommendationBundle>(`/sessions/${encodeURIComponent(sessionId)}/recommendations`, {
      method: "POST",
      auth: "profile",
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
    return callSharedApi<MoveResult>(`/attempts/${encodeURIComponent(attemptId)}/moves`, {
      method: "POST",
      auth: "profile",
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
    return callSharedApi<Attempt>(`/attempts/${encodeURIComponent(attemptId)}/finish`, {
      method: "POST",
      auth: "profile",
      token: profileToken,
      body: { reason: "abandoned", revision },
      idempotencyKey,
    });
  },
};
