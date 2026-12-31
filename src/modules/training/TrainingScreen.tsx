import { type FormEvent, useEffect, useRef, useState } from "react";
import { Chess } from "chess.js";
import { ChessgroundBoard } from "../../components/ChessgroundBoard";
import { getEngine } from "../../engines/registry";
import { useStore } from "../../store";
import { apiFetch, ChessMentorApiError } from "../../shared/api/client";
import "./TrainingScreen.css";

interface RecommendationInfo {
  predicted_probability: number;
  reason: "weakness" | "explore" | "assessment" | "fallback";
  model_version_id: string | null;
  policy_version: string;
}

interface SessionSummary {
  total_attempts: number;
  solved_no_hint: number;
  solved_with_hint: number;
  failed: number;
  abandoned: number;
  timeout: number;
  total_hints: number;
  no_hint_rate: number | null;
}

interface Ticket {
  id: string;
  puzzle: { id?: string; fen: string; rating: number };
  recommendation?: RecommendationInfo | null;
  explanation?: string;
  used_fallback?: boolean;
  completed_count?: number;
  session_summary?: SessionSummary;
}

interface AttemptFeedback {
  themes?: string[];
  solution_uci: string[];
  theme_labels_vi: string[];
  rating?: number;
  rating_delta?: number | null;
  rating_after?: number | null;
}

interface AttemptState extends Ticket {
  current_fen: string;
  revision: number;
  status: "timeout" | "active" | "solved_no_hint" | "solved_with_hint" | "abandoned" | "failed";
  remaining_seconds?: number;
  hint_count: number;
  hint_content?: string;
  consent_at_start: boolean;
  feedback?: AttemptFeedback;
}

export interface PracticeSource {
  token: string;
  sessionId?: string;
  assessment?: boolean;
  learnerLabel?: string;
  sessionTarget?: number;
  mentorSummary?: string;
  load: (next: boolean) => Promise<Ticket | null>;
  endSession?: () => Promise<SessionSummary | null>;
}

const REASON_LABELS_VI: Record<string, string> = {
  weakness: "Ưu tiên chủ đề yếu (80%)",
  explore: "Khám phá chủ đề ít luyện (20%)",
  assessment: "Đề kiểm tra cố định",
  fallback: "Dự phòng Elo Baseline",
};

function fmtTimer(sec: number): string {
  const s = Math.max(0, sec);
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
}

function statusMessage(status: AttemptState["status"]): string {
  switch (status) {
    case "solved_no_hint":
      return "[Đạt] Tự giải đúng toàn bộ chuỗi lời giải (nhãn y = 1).";
    case "solved_with_hint":
      return "[Hoàn thành có gợi ý] Đã giải đúng sau khi dùng gợi ý (nhãn y = 0).";
    case "failed":
      return "[Chưa đúng phương án] Nước đi hợp lệ theo luật cờ nhưng chưa khớp phương án chuẩn của bài (nhãn y = 0).";
    case "abandoned":
      return "[Đã bỏ bài] Lượt luyện đã kết thúc theo yêu cầu (nhãn y = 0).";
    case "timeout":
      return "[Hết giờ] Đã quá hạn 300 giây theo đồng hồ máy chủ (nhãn y = 0).";
    default:
      return "Tìm nước đi tốt nhất theo thế cờ trên bàn.";
  }
}

/** Bind the board to a session opened by the learner or assessment module. */
export function sessionSource(
  token: string,
  sessionId: string,
  assessment = false,
  options?: Pick<PracticeSource, "learnerLabel" | "sessionTarget" | "mentorSummary">,
): PracticeSource {
  const path = "/api/v1/sessions/" + encodeURIComponent(sessionId);
  type Bundle = {
    attempt: { id: string };
    puzzle: Ticket["puzzle"];
    recommendation?: RecommendationInfo | null;
    explanation?: string;
    used_fallback?: boolean;
  };
  type SessionPayload = {
    active_attempt: Bundle | null;
    completed_count?: number;
    session_summary?: SessionSummary;
  };
  return {
    token,
    sessionId,
    assessment,
    learnerLabel: options?.learnerLabel,
    sessionTarget: options?.sessionTarget ?? (assessment ? 12 : 15),
    mentorSummary: options?.mentorSummary,
    async load(next) {
      if (next) {
        const bundle = await apiFetch<Bundle>(path + "/recommendations", {
          method: "POST",
          auth: "profile",
          token,
          body: {},
        });
        return {
          id: bundle.attempt.id,
          puzzle: bundle.puzzle,
          recommendation: bundle.recommendation,
          explanation: bundle.explanation,
          used_fallback: bundle.used_fallback ?? (bundle.recommendation?.model_version_id === null),
        };
      }
      const data = await apiFetch<SessionPayload>(path, { auth: "profile", token });
      const bundle = data.active_attempt;
      return bundle
        ? {
            id: bundle.attempt.id,
            puzzle: bundle.puzzle,
            recommendation: bundle.recommendation,
            explanation: bundle.explanation,
            used_fallback: bundle.used_fallback ?? (bundle.recommendation?.model_version_id === null),
            completed_count: data.completed_count,
            session_summary: data.session_summary,
          }
        : null;
    },
    async endSession() {
      const res = await apiFetch<{ session_summary?: SessionSummary }>(path + "/end", {
        method: "POST",
        auth: "profile",
        token,
        body: {},
      });
      return res.session_summary ?? null;
    },
  };
}

const demo: PracticeSource = {
  token: "tv2-local-demo",
  learnerLabel: "Hồ sơ mẫu (không dùng huấn luyện)",
  sessionTarget: 15,
  load: (next) =>
    apiFetch<Ticket | null>("/api/demo/training" + (next ? "/next" : ""), {
      method: next ? "POST" : "GET",
      body: next ? {} : undefined,
      auth: "none",
    }),
  endSession: async () => {
    const res = await apiFetch<{ session_summary?: SessionSummary }>("/api/demo/training/end", {
      method: "POST",
      body: {},
      auth: "none",
    });
    return res.session_summary ?? null;
  },
};

export function TrainingScreen({ source = demo }: { source?: PracticeSource }) {
  return <Practice key={(source.sessionId ?? "demo") + ":" + source.token} source={source} />;
}

function Practice({ source }: { source: PracticeSource }) {
  const [attempt, setAttempt] = useState<AttemptState | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(true);
  const [promotion, setPromotion] = useState<string | null>(null);
  const [lastMove, setLastMove] = useState<[string, string] | null>(null);
  const [uciInput, setUciInput] = useState("");
  const [quickReply, setQuickReply] = useState<string | null>(null);
  const [completedCount, setCompletedCount] = useState(0);
  const [endedSummary, setEndedSummary] = useState<SessionSummary | null>(null);
  const [boardVersion, setBoardVersion] = useState(0);
  const [seconds, setSeconds] = useState(0);
  const pending = useRef(false);

  const sessionTarget = source.sessionTarget ?? (source.assessment ? 12 : 15);

  // Stop any background Stockfish/Coach search when entering practice or assessment.
  useEffect(() => {
    try {
      getEngine(useStore.getState().engineId).stop();
    } catch {
      /* engine may not be initialized yet */
    }
  }, []);

  async function refresh(ticket: Ticket) {
    const state = await apiFetch<AttemptState>("/api/v1/attempts/" + ticket.id, {
      auth: "profile",
      token: source.token,
    });
    setAttempt({
      ...state,
      puzzle: ticket.puzzle,
      recommendation: ticket.recommendation ?? state.recommendation,
      explanation: ticket.explanation ?? state.explanation,
      used_fallback: ticket.used_fallback ?? state.used_fallback,
    });
    setSeconds(state.remaining_seconds ?? 0);
    if (typeof ticket.completed_count === "number") {
      setCompletedCount(ticket.completed_count);
    }
  }

  async function run(action?: string, payload?: object) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    setPromotion(null);
    try {
      if (attempt && action && action !== "next") {
        const res = await apiFetch<{
          attempt?: AttemptState;
          accepted?: boolean;
          opponent_uci?: string | null;
          feedback?: AttemptFeedback;
        }>("/api/v1/attempts/" + attempt.id + "/" + action, {
          method: "POST",
          auth: "profile",
          token: source.token,
          body: { ...payload, revision: attempt.revision },
        });
        if (action === "moves" && res.accepted && res.opponent_uci && res.opponent_uci.length >= 4) {
          setLastMove([res.opponent_uci.slice(0, 2), res.opponent_uci.slice(2, 4)]);
        } else if (action === "moves" && res.accepted && payload && "uci" in payload) {
          const uci = String((payload as { uci: string }).uci);
          if (uci.length >= 4) setLastMove([uci.slice(0, 2), uci.slice(2, 4)]);
        }
        const prevStatus = attempt.status;
        await refresh(attempt);
        if (res.attempt && res.attempt.status !== "active" && prevStatus === "active") {
          setCompletedCount((c) => c + 1);
        } else if (action === "finish" && prevStatus === "active") {
          setCompletedCount((c) => c + 1);
        }
      } else {
        setEndedSummary(null);
        setQuickReply(null);
        setLastMove(null);
        setUciInput("");
        const ticket = action === "next" ? await source.load(true) : attempt ?? (await source.load(false));
        if (ticket) {
          await refresh(ticket);
        }
      }
    } catch (cause) {
      if (cause instanceof ChessMentorApiError) {
        if (cause.code === "REVISION_CONFLICT" && attempt) {
          setNotice("Trạng thái bàn cờ vừa được cập nhật ở tab khác. Đã tải lại bản mới nhất.");
          try {
            await refresh(attempt);
          } catch {
            setError(cause.message);
          }
        } else if (cause.code === "CATALOG_EXHAUSTED") {
          setError("Kho bài tập đủ điều kiện đã hết. Vui lòng liên hệ người phụ trách bổ sung kho bài.");
        } else {
          setError(cause.message);
        }
      } else {
        setError(cause instanceof Error ? cause.message : "Không thể kết nối máy chủ.");
      }
    } finally {
      setBoardVersion((v) => v + 1);
      setBusy(false);
      pending.current = false;
    }
  }

  async function handleEndSession() {
    if (!source.endSession || pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const summary = await source.endSession();
      setAttempt(null);
      setLastMove(null);
      setPromotion(null);
      setQuickReply(null);
      setEndedSummary(
        summary ?? {
          total_attempts: completedCount,
          solved_no_hint: 0,
          solved_with_hint: 0,
          failed: 0,
          abandoned: 0,
          timeout: 0,
          total_hints: 0,
          no_hint_rate: null,
        },
      );
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Không thể kết thúc phiên luyện.");
    } finally {
      setBusy(false);
      pending.current = false;
    }
  }

  useEffect(() => {
    void run();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (attempt?.status !== "active") return;
    const deadline = Date.now() + (attempt.remaining_seconds ?? 0) * 1000;
    const tick = () => setSeconds(Math.max(0, Math.ceil((deadline - Date.now()) / 1000)));
    const timer = window.setInterval(tick, 500);
    document.addEventListener("visibilitychange", tick);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [attempt]);

  useEffect(() => {
    if (attempt?.status !== "active" || seconds || busy || error) return;
    const timer = window.setTimeout(() => void run(), 150);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [attempt, seconds, busy, error]);

  useEffect(() => {
    if (!attempt?.consent_at_start || source.assessment || attempt.status !== "active") return;
    const notify = (event: Event) => {
      void apiFetch("/api/v1/attempts/" + attempt.id + "/events", {
        method: "POST",
        auth: "profile",
        token: source.token,
        body: { id: crypto.randomUUID(), event_type: event.type, client_at: new Date().toISOString() },
      }).catch(() => {
        /* Optional focus/blur telemetry must not block play. */
      });
    };
    window.addEventListener("focus", notify);
    window.addEventListener("blur", notify);
    return () => {
      window.removeEventListener("focus", notify);
      window.removeEventListener("blur", notify);
    };
  }, [attempt, source]);

  function submitMove(uci: string) {
    if (attempt?.status === "active" && seconds > 0) {
      setUciInput("");
      void run("moves", { uci: uci.trim().toLowerCase() });
    }
  }

  function handleUciSubmit(event: FormEvent) {
    event.preventDefault();
    const cleaned = uciInput.trim().toLowerCase();
    if (!/^[a-h][1-8][a-h][1-8][qrbn]?$/.test(cleaned)) {
      setError("Định dạng UCI không hợp lệ. Ví dụ: e2e4 hoặc a7a8q.");
      return;
    }
    submitMove(cleaned);
  }

  const color = attempt?.puzzle.fen.split(" ")[1] === "b" ? "black" : "white";
  function onMove(from: string, to: string) {
    if (!seconds || !attempt || pending.current || promotion) return;
    const uci = from + to;
    const board = new Chess(attempt.current_fen);
    if (board.moves({ verbose: true }).some((move) => move.from === from && move.to === to && move.promotion)) {
      setPromotion(uci);
      setBoardVersion((version) => version + 1);
      return;
    }
    submitMove(uci);
  }

  const rec = attempt?.recommendation;
  const probPct = rec ? Math.round(rec.predicted_probability * 100) : null;
  const isActive = attempt?.status === "active";
  const displayIndex = attempt ? Math.min(sessionTarget, completedCount + (isActive ? 1 : 0)) : completedCount;

  return (
    <section className="cm-train-page" aria-label={source.assessment ? "Kiểm tra đánh giá" : "Luyện giải chiến thuật"}>
      <div className="cm-train-topbar">
        <div className="cm-train-badges">
          <span className={`cm-train-badge${source === demo ? " warn" : " accent"}`}>
            {source.learnerLabel ?? (source === demo ? "Hồ sơ mẫu — Không dùng huấn luyện" : "Hồ sơ học viên")}
          </span>
          <span className="cm-train-badge">Stockfish/Coach: Tạm tắt</span>
          {!source.assessment && (
            <span className="cm-train-badge">
              {attempt?.used_fallback || rec?.model_version_id == null
                ? "Dự phòng: Elo Baseline"
                : "Mô hình: Logistic Regression L2"}
            </span>
          )}
          {source.assessment && <span className="cm-train-badge warn">Chế độ thi nghiêm ngặt — Gợi ý đã khóa</span>}
        </div>
        {source.endSession && !endedSummary && (
          <button className="cm-train-btn small" disabled={busy} onClick={() => void handleEndSession()}>
            Kết thúc phiên
          </button>
        )}
      </div>

      {!source.assessment && !endedSummary && (
        <div className="cm-train-mentor">
          <div className="cm-train-mentor-left">
            <div className="cm-train-avatar" aria-hidden="true">M</div>
            <div>
              <div className="cm-train-mentor-title">
                Mentor Card — {source.mentorSummary ?? "Luyện chiến thuật thích nghi (fork, pin, mate)"}
              </div>
              <div className="cm-train-mentor-sub">
                Nhịp gợi ý: {sessionTarget} bài/buổi · Tên đòn chiến thuật được ẩn trước khi nộp bài.
              </div>
            </div>
          </div>
          <span className="cm-train-badge accent">
            Bài {displayIndex} / {sessionTarget}
          </span>
        </div>
      )}

      {endedSummary && (
        <div className="cm-train-card" role="status">
          <h3>Tóm tắt cuối buổi luyện</h3>
          <div className="cm-train-summary-grid">
            <div className="cm-train-kpi">
              <div className="cm-train-kpi-label">Tổng số bài</div>
              <div className="cm-train-kpi-val">{endedSummary.total_attempts}</div>
            </div>
            <div className="cm-train-kpi">
              <div className="cm-train-kpi-label">Tự giải không gợi ý</div>
              <div className="cm-train-kpi-val">{endedSummary.solved_no_hint}</div>
            </div>
            <div className="cm-train-kpi">
              <div className="cm-train-kpi-label">Tỷ lệ tự giải</div>
              <div className="cm-train-kpi-val">
                {endedSummary.no_hint_rate === null ? "—" : `${Math.round(endedSummary.no_hint_rate * 100)}%`}
              </div>
            </div>
            <div className="cm-train-kpi">
              <div className="cm-train-kpi-label">Gợi ý đã dùng</div>
              <div className="cm-train-kpi-val">{endedSummary.total_hints}</div>
            </div>
          </div>
          <div className="cm-train-btn-row">
            <button className="cm-train-btn primary" disabled={busy} onClick={() => void run("next")}>
              Bắt đầu phiên luyện mới
            </button>
          </div>
        </div>
      )}

      {notice && <p className="cm-train-well" role="status">{notice}</p>}
      {error && (
        <p className="cm-train-well alert" role="alert">
          {error}{" "}
          <button className="cm-train-btn small" onClick={() => void run()}>
            Tải lại lượt
          </button>
        </p>
      )}

      {!endedSummary && attempt && (
        <div className="cm-train-grid">
          <div className="cm-train-board-col">
            <div className="cm-train-meta-row">
              <span>
                <strong>{color === "white" ? "Lượt Trắng đi" : "Lượt Đen đi"}</strong> · Độ khó {attempt.puzzle.rating} · Rev {attempt.revision}
              </span>
              {isActive && (
                <span className={`cm-train-timer${seconds <= 30 ? " urgent" : ""}`} aria-live="polite">
                  Hạn: {fmtTimer(seconds)}
                </span>
              )}
            </div>

            <ChessgroundBoard
              key={boardVersion}
              fen={attempt.current_fen}
              orientation={color}
              lastMove={lastMove}
              movableColor={!busy && seconds > 0 && !promotion && !error && isActive ? color : undefined}
              onMove={onMove}
            />

            {promotion && seconds > 0 && (
              <div className="cm-train-card" aria-label="Chọn quân phong cấp">
                <h3>Chọn quân phong cấp</h3>
                <div className="cm-train-btn-row">
                  {["q", "r", "b", "n"].map((piece, index) => (
                    <button key={piece} className="cm-train-btn small primary" onClick={() => submitMove(promotion + piece)}>
                      {["Hậu", "Xe", "Tượng", "Mã"][index]}
                    </button>
                  ))}
                  <button className="cm-train-btn small" onClick={() => setPromotion(null)}>
                    Hủy
                  </button>
                </div>
              </div>
            )}

            {isActive && (
              <form className="cm-train-uci-form" onSubmit={handleUciSubmit}>
                <label htmlFor="cm-uci-input" className="cm-train-muted">
                  Nước đi (UCI):
                </label>
                <input
                  id="cm-uci-input"
                  className="cm-train-input"
                  value={uciInput}
                  onChange={(e) => setUciInput(e.target.value)}
                  placeholder="vd: e2e4"
                  disabled={busy || !seconds}
                  autoComplete="off"
                />
                <button className="cm-train-btn small" type="submit" disabled={busy || !seconds || !uciInput.trim()}>
                  Gửi
                </button>
              </form>
            )}
          </div>

          <div className="cm-train-side">
            {!source.assessment && (
              <div className="cm-train-card">
                <h3>Đề xuất AI (Trước khi giải)</h3>
                {probPct !== null && (
                  <div className="cm-train-prob">
                    <span className="cm-train-prob-num">{probPct}%</span>
                    <span className="cm-train-muted">xác suất tự giải không gợi ý</span>
                  </div>
                )}
                <p className="cm-train-muted">
                  Lý do chọn bài: <strong>{rec ? REASON_LABELS_VI[rec.reason] ?? rec.reason : "Dự phòng Elo Baseline"}</strong>.
                  Tên đòn chiến thuật: <strong>Ẩn cho đến khi kết thúc</strong>.
                </p>
                {isActive && (
                  <div className="cm-train-btn-row">
                    <button
                      className="cm-train-btn small"
                      disabled={busy || !seconds || Boolean(attempt.hint_count)}
                      onClick={() => void run("hints", { level: 1 })}
                    >
                      Gợi ý chủ đề ({1 - attempt.hint_count}/1)
                    </button>
                    <button
                      className="cm-train-btn small"
                      disabled={busy || !seconds}
                      onClick={() => void run("finish", { reason: "abandoned" })}
                    >
                      Bỏ bài
                    </button>
                  </div>
                )}
                {attempt.hint_content && <div className="cm-train-well">{attempt.hint_content}</div>}
              </div>
            )}

            {source.assessment && isActive && (
              <div className="cm-train-card">
                <h3>Quy tắc bài kiểm tra ({displayIndex} / {sessionTarget})</h3>
                <p className="cm-train-muted">
                  Stockfish, Coach, xác suất dự đoán AI và gợi ý đều bị khóa trong suốt bài đánh giá.
                </p>
                <div className="cm-train-btn-row">
                  <button className="cm-train-btn small" disabled>
                    Gợi ý (Khóa — 409)
                  </button>
                  <button
                    className="cm-train-btn small"
                    disabled={busy || !seconds}
                    onClick={() => void run("finish", { reason: "abandoned" })}
                  >
                    Bỏ qua câu này
                  </button>
                </div>
              </div>
            )}

            <div className="cm-train-card">
              <h3>{source.assessment ? "Trạng thái câu hiện tại" : "Phản hồi sau khi nộp bài"}</h3>
              <p className="cm-train-well" role="status">
                {statusMessage(attempt.status)}
              </p>
              {!isActive && attempt.feedback && (
                <div className="cm-train-muted">
                  <div>
                    Chủ đề: <strong>{attempt.feedback.theme_labels_vi.join(", ")}</strong>
                  </div>
                  <div>
                    Lời giải chuẩn: <span className="cm-train-mono">{attempt.feedback.solution_uci.join(" → ")}</span>
                  </div>
                  {attempt.feedback.rating_delta != null && (
                    <div>
                      Biến thiên Elo nội bộ:{" "}
                      <strong>
                        {attempt.feedback.rating_delta >= 0 ? "+" : ""}
                        {attempt.feedback.rating_delta.toFixed(2)}
                      </strong>
                      {attempt.feedback.rating_after != null ? ` → ${attempt.feedback.rating_after.toFixed(1)}` : ""}
                    </div>
                  )}
                </div>
              )}
              {!isActive && (
                <div className="cm-train-btn-row">
                  <button className="cm-train-btn primary" disabled={busy || Boolean(error)} onClick={() => void run("next")}>
                    {source.assessment ? "Câu tiếp theo" : "Bài tiếp theo"}
                  </button>
                </div>
              )}
            </div>

            {!source.assessment && (
              <div className="cm-train-card">
                <h3>Trợ lý Quick Replies (Không nhập chữ tự do)</h3>
                <div className="cm-train-btn-row">
                  <button
                    className="cm-train-btn small"
                    onClick={() =>
                      setQuickReply(
                        source.mentorSummary
                          ? `Trọng tâm buổi hôm nay: ${source.mentorSummary}. Mục tiêu gợi ý: ${sessionTarget} bài/buổi.`
                          : `Phiên luyện tập hiện tại: hoàn thành ${completedCount}/${sessionTarget} bài trên 3 chủ đề fork, pin, mate.`,
                      )
                    }
                  >
                    Hôm nay học gì?
                  </button>
                  <button
                    className="cm-train-btn small"
                    onClick={() =>
                      setQuickReply(
                        attempt.explanation ??
                          (probPct !== null
                            ? `Bài có xác suất tự giải ước lượng ${probPct}% (${rec ? REASON_LABELS_VI[rec.reason] ?? rec.reason : "baseline"}).`
                            : "Chọn bài theo chính sách phiên hiện tại."),
                      )
                    }
                  >
                    Tại sao giao bài này?
                  </button>
                </div>
                {quickReply && <div className="cm-train-well">{quickReply}</div>}
              </div>
            )}
          </div>
        </div>
      )}

      {!endedSummary && !attempt && (
        <div className="cm-train-card">
          <p className="cm-train-muted">
            {busy ? "Đang chuẩn bị bàn cờ luyện tập..." : "Chưa có lượt làm bài đang mở. Bấm nút bên dưới để bắt đầu."}
          </p>
          <div className="cm-train-btn-row">
            <button className="cm-train-btn primary" disabled={busy || Boolean(error)} onClick={() => void run("next")}>
              {source.assessment ? "Bắt đầu câu đầu tiên" : "Mở bài đầu tiên"}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
