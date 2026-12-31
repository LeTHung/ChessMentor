// Shared ChessMentor API client (TV2 coordinates, TV1/TV3 consume).
// Re-exports contract types directly from contracts/types.ts without duplicating definitions.
export type {
  Attempt,
  FeatureVector,
  HintEvent,
  InteractionEvent,
  LearnerProfile,
  ModelPublic,
  ModelVersion,
  MoveSubmission,
  ProgressSummary,
  Puzzle,
  PuzzlePublic,
  Recommendation,
  RecommendationPublic,
  ThemeStat,
  TrainingRun,
  TrainingSession,
  UCI,
  UTC,
  UUID,
  User,
} from "../../../contracts/types";

export type AuthKind = "none" | "device" | "profile" | "admin";

export interface ApiErrorEnvelope {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
    details?: Record<string, unknown>;
  };
  detail?: string;
}

export class ChessMentorApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string;
  readonly details: Record<string, unknown>;

  constructor(
    status: number,
    code: string,
    message: string,
    requestId = "",
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ChessMentorApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

export interface ApiFetchOptions {
  method?: "GET" | "POST" | "DELETE";
  body?: unknown;
  auth?: AuthKind;
  token?: string;
  idempotencyKey?: string;
  basePath?: string;
  signal?: AbortSignal;
}

const RETRY_DELAYS_MS = [500, 1000, 2000];

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function makeKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function authHeader(auth: AuthKind, token?: string): Record<string, string> {
  if (!token || auth === "none") return {};
  if (auth === "device") return { "X-Device-Token": token };
  if (auth === "admin") return { "X-Admin-Token": token };
  return { "X-Profile-Token": token };
}

/**
 * Execute an HTTP call against ChessMentor API.
 * - Reuses the same Idempotency-Key across retries on network / 5xx errors (max 3 retries: 0.5s, 1s, 2s).
 * - Never retries 4xx responses.
 */
export async function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  const method = options.method ?? (options.body !== undefined ? "POST" : "GET");
  const auth = options.auth ?? (options.token ? "profile" : "none");
  const needsKey = method === "POST" || method === "DELETE";
  const idemKey = needsKey ? options.idempotencyKey ?? makeKey() : undefined;
  const basePath = options.basePath ?? "";
  const url = `${basePath}${path}`;

  const headers: Record<string, string> = {
    ...authHeader(auth, options.token),
    ...(idemKey ? { "Idempotency-Key": idemKey } : {}),
    ...(options.body !== undefined ? { "Content-Type": "application/json" } : {}),
  };
  const payload = options.body !== undefined ? JSON.stringify(options.body) : undefined;

  let lastError: unknown;
  for (let attempt = 0; attempt <= RETRY_DELAYS_MS.length; attempt++) {
    let response: Response;
    try {
      response = await fetch(url, { method, headers, body: payload, signal: options.signal });
    } catch (networkErr) {
      lastError = networkErr;
      if (attempt < RETRY_DELAYS_MS.length) {
        await sleep(RETRY_DELAYS_MS[attempt]);
        continue;
      }
      throw new ChessMentorApiError(0, "NETWORK_ERROR", "Không thể kết nối máy chủ.");
    }

    if (response.status >= 500 && attempt < RETRY_DELAYS_MS.length) {
      await sleep(RETRY_DELAYS_MS[attempt]);
      continue;
    }

    if (response.status === 204) {
      return undefined as T;
    }

    let data: unknown = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      const env = (data ?? {}) as ApiErrorEnvelope;
      const errObj = env.error;
      throw new ChessMentorApiError(
        response.status,
        errObj?.code ?? `HTTP_${response.status}`,
        errObj?.message ?? env.detail ?? "Yêu cầu API thất bại.",
        errObj?.request_id ?? "",
        errObj?.details ?? {},
      );
    }

    return data as T;
  }

  throw lastError instanceof Error
    ? lastError
    : new ChessMentorApiError(0, "NETWORK_ERROR", "Không thể kết nối máy chủ.");
}
