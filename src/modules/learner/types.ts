export type {
  Attempt,
  LearnerProfile,
  ProgressSummary,
  PuzzlePublic,
  RecommendationPublic,
  ThemeStat,
  TrainingSession,
  User,
} from "../../../contracts/types";

import type {
  Attempt,
  LearnerProfile,
  PuzzlePublic,
  RecommendationPublic,
  TrainingSession,
  User,
} from "../../../contracts/types";

export interface CreateLearnerRequest {
  display_name: string;
  consent: boolean;
}

export interface LearnerAuthResponse {
  user: User;
  profile: LearnerProfile;
  profile_token: string;
}

export interface ThemeBreakdownItem {
  solved: number;
  total: number;
}

export interface ActiveAttemptBundle {
  attempt: Attempt & { remaining_seconds?: number };
  puzzle: PuzzlePublic;
  recommendation: RecommendationPublic | null;
  remaining_seconds?: number;
}

export interface SessionDetailResponse extends TrainingSession {
  /** Matches TV2 sessions.py bundle shape; also tolerates legacy bare Attempt if returned. */
  active_attempt: ActiveAttemptBundle | Attempt | null;
  active_puzzle?: PuzzlePublic | null;
  completed_count: number;
  total_count?: number | null;
  form_code?: "A" | "B" | null;
  theme_breakdown?: Record<string, ThemeBreakdownItem> | null;
}

export interface RecommendationBundle {
  recommendation: RecommendationPublic;
  puzzle: PuzzlePublic;
  attempt: Attempt;
}

export interface MoveResult {
  attempt: Attempt;
  accepted: boolean;
  opponent_uci: string | null;
  last_san: string | null;
  terminal_themes?: string[];
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    request_id: string;
    details?: Record<string, unknown>;
  };
}

export type BackendMode = "api" | "mock";

export const THEME_LABELS: Record<string, string> = {
  fork: "Đòn đôi (Fork)",
  pin: "Ghim quân (Pin)",
  mate: "Chiếu hết (Mate)",
};

export function betaMean(stat: { alpha: number; beta: number }): number {
  const denom = stat.alpha + stat.beta;
  return denom > 0 ? stat.alpha / denom : 0.5;
}
