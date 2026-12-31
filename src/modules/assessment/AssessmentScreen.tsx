import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Chess } from "chess.js";
import { ChessgroundBoard } from "../../components/ChessgroundBoard";
import { getEngine } from "../../engines/registry";
import { useNav } from "../../nav";
import { useStore } from "../../store";
import { Tv1ApiError, tv1Api } from "../learner/api";
import { useLearnerStore } from "../learner/store";
import {
  THEME_LABELS,
  type ActiveAttemptBundle,
  type Attempt,
  type PuzzlePublic,
  type SessionDetailResponse,
} from "../learner/types";

function extractActiveBundle(detail: SessionDetailResponse): { attempt: Attempt; puzzle: PuzzlePublic } | null {
  const raw = detail.active_attempt;
  if (!raw) return null;
  if ("attempt" in raw && "puzzle" in raw) {
    const bundle = raw as ActiveAttemptBundle;
    return { attempt: bundle.attempt, puzzle: bundle.puzzle };
  }
  if (detail.active_puzzle) {
    return { attempt: raw as Attempt, puzzle: detail.active_puzzle };
  }
  return null;
}
import "../tv1.css";

const SESSION_KEY_PREFIX = "chessmentor.tv1.activeSession.";
const DEADLINE_MS = 300_000;

function formatClock(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

export function AssessmentScreen() {
  const setView = useNav((s) => s.setView);
  const { activeUser, profileToken, backendMode, setActiveProfile, clearActive } = useLearnerStore();

  const [session, setSession] = useState<SessionDetailResponse | null>(null);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [puzzle, setPuzzle] = useState<PuzzlePublic | null>(null);
  const [secondsLeft, setSecondsLeft] = useState(300);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [promotion, setPromotion] = useState<string | null>(null);
  const [uciInput, setUciInput] = useState("");
  const [lastMove, setLastMove] = useState<[string, string] | null>(null);
  const [terminalThemes, setTerminalThemes] = useState<string[] | null>(null);
  const [boardVersion, setBoardVersion] = useState(0);
  const [completedAll, setCompletedAll] = useState(false);
  const [sessionSummary, setSessionSummary] = useState<{ pretest: number | null; posttest: number | null } | null>(null);
  const pendingRef = useRef(false);

  const storageKey = activeUser ? `${SESSION_KEY_PREFIX}${backendMode}.${activeUser.id}` : null;

  // Pause Stockfish/Coach immediately when entering assessment mode
  useEffect(() => {
    try {
      getEngine(useStore.getState().engineId).stop();
    } catch {
      /* engine may not be ready */
    }
  }, []);

  const refreshProfileAndScores = useCallback(async () => {
    if (!activeUser || !profileToken) return;
    try {
      const [profile, prog] = await Promise.all([
        tv1Api.getProfile(backendMode, profileToken, activeUser.id),
        tv1Api.getProgress(backendMode, profileToken, activeUser.id),
      ]);
      setActiveProfile(profile);
      setSessionSummary({ pretest: prog.pretest_score, posttest: prog.posttest_score });
    } catch {
      /* ignore transient refresh error */
    }
  }, [activeUser, backendMode, profileToken, setActiveProfile]);

  const recoverSession = useCallback(
    async (sessionId: string) => {
      if (!profileToken) return;
      setBusy(true);
      setError("");
      try {
        const detail = await tv1Api.getSession(backendMode, profileToken, sessionId);
        setSession(detail);
        if (detail.status === "completed") {
          setAttempt(null);
          setPuzzle(null);
          setCompletedAll(true);
          if (storageKey) sessionStorage.removeItem(storageKey);
          await refreshProfileAndScores();
        } else {
          const recovered = extractActiveBundle(detail);
          if (recovered) {
            setAttempt(recovered.attempt);
            setPuzzle(recovered.puzzle);
            setTerminalThemes(null);
            setCompletedAll(false);
            setStatusMsg("Đã khôi phục câu hỏi đang làm dở theo đồng hồ máy chủ.");
          } else {
            setAttempt(null);
            setPuzzle(null);
            setCompletedAll(detail.completed_count >= 12);
          }
        }
        setBoardVersion((v) => v + 1);
      } catch (err) {
        if (err instanceof Tv1ApiError && err.status === 401) {
          clearActive();
        } else if (err instanceof Tv1ApiError && err.status === 404) {
          if (storageKey) sessionStorage.removeItem(storageKey);
        } else {
          setError(err instanceof Error ? err.message : "Không thể khôi phục phiên đánh giá.");
        }
      } finally {
        setBusy(false);
      }
    },
    [backendMode, clearActive, profileToken, refreshProfileAndScores, storageKey],
  );

  useEffect(() => {
    void refreshProfileAndScores();
    if (storageKey) {
      const savedId = sessionStorage.getItem(storageKey);
      if (savedId) void recoverSession(savedId);
    }
  }, [recoverSession, refreshProfileAndScores, storageKey]);

  // Countdown driven strictly by server started_at + 300,000 ms
  useEffect(() => {
    if (!attempt || attempt.status !== "active" || !session || !profileToken) return;
    let cancelled = false;
    let timer: number | undefined;
    const tick = async () => {
      const left = Math.max(0, Math.ceil((Date.parse(attempt.started_at) + DEADLINE_MS - Date.now()) / 1000));
      setSecondsLeft(left);
      if (left === 0 && !pendingRef.current) {
        try {
          const detail = await tv1Api.getSession(backendMode, profileToken, session.id);
          if (cancelled) return;
          setSession(detail);
          if (!detail.active_attempt) {
            setAttempt({ ...attempt, status: "timeout", label: 0 });
            setStatusMsg("Hết thời gian 300 giây. Câu này đã được chốt kết quả (timeout).");
            await refreshProfileAndScores();
            return;
          }
        } catch {
          if (cancelled) return;
        }
      }
      timer = window.setTimeout(() => void tick(), 1000);
    };
    void tick();
    return () => {
      cancelled = true;
      if (timer !== undefined) window.clearTimeout(timer);
    };
  }, [attempt, backendMode, profileToken, refreshProfileAndScores, session]);

  async function handleStart(mode: "assessment_pre" | "assessment_post") {
    if (!profileToken || pendingRef.current) return;
    try {
      getEngine(useStore.getState().engineId).stop();
    } catch {
      /* ignore */
    }
    pendingRef.current = true;
    setBusy(true);
    setError("");
    setStatusMsg("");
    setCompletedAll(false);
    setLastMove(null);
    setTerminalThemes(null);
    setPromotion(null);
    try {
      const created = await tv1Api.createSession(backendMode, profileToken, mode);
      if (storageKey) sessionStorage.setItem(storageKey, created.id);
      const bundle = await tv1Api.recommendNext(backendMode, profileToken, created.id);
      const detail = await tv1Api.getSession(backendMode, profileToken, created.id);
      setSession(detail);
      setAttempt(bundle.attempt);
      setPuzzle(bundle.puzzle);
      setStatusMsg("Tìm nước đi tốt nhất. Chế độ kiểm tra đã khóa gợi ý và Stockfish/Coach.");
      setBoardVersion((v) => v + 1);
    } catch (err) {
      if (err instanceof Tv1ApiError && err.status === 401) clearActive();
      setError(err instanceof Error ? err.message : "Không thể bắt đầu bài kiểm tra.");
    } finally {
      setBusy(false);
      pendingRef.current = false;
    }
  }

  async function handleNextQuestion() {
    if (!session || !profileToken || pendingRef.current) return;
    pendingRef.current = true;
    setBusy(true);
    setError("");
    setPromotion(null);
    setLastMove(null);
    setTerminalThemes(null);
    setUciInput("");
    try {
      const bundle = await tv1Api.recommendNext(backendMode, profileToken, session.id);
      const detail = await tv1Api.getSession(backendMode, profileToken, session.id);
      setSession(detail);
      setAttempt(bundle.attempt);
      setPuzzle(bundle.puzzle);
      setStatusMsg("Tìm nước đi tốt nhất cho câu tiếp theo.");
      setBoardVersion((v) => v + 1);
    } catch (err) {
      if (err instanceof Tv1ApiError && err.code === "CATALOG_EXHAUSTED") {
        try {
          await tv1Api.endSession(backendMode, profileToken, session.id);
        } catch {
          /* ignore */
        }
        setCompletedAll(true);
        setAttempt(null);
        setPuzzle(null);
        if (storageKey) sessionStorage.removeItem(storageKey);
        await refreshProfileAndScores();
      } else if (err instanceof Tv1ApiError && err.status === 409) {
        await recoverSession(session.id);
      } else {
        setError(err instanceof Error ? err.message : "Không thể lấy câu hỏi tiếp theo.");
      }
    } finally {
      setBusy(false);
      pendingRef.current = false;
    }
  }

  async function submitUci(uci: string) {
    if (!attempt || attempt.status !== "active" || !profileToken || !session || pendingRef.current) return;
    pendingRef.current = true;
    setBusy(true);
    setError("");
    setPromotion(null);
    try {
      const res = await tv1Api.submitMove(backendMode, profileToken, attempt.id, uci, attempt.revision);
      setAttempt(res.attempt);
      setUciInput("");
      if (res.terminal_themes) {
        setTerminalThemes(res.terminal_themes);
      }
      if (res.opponent_uci) {
        setLastMove([res.opponent_uci.slice(0, 2), res.opponent_uci.slice(2, 4)]);
      } else if (res.accepted) {
        setLastMove([uci.slice(0, 2), uci.slice(2, 4)]);
      }

      if (res.attempt.status === "solved_no_hint") {
        setStatusMsg(`Chính xác (${res.last_san ?? uci})! Đã hoàn thành câu hỏi.`);
        await refreshProfileAndScores();
        const detail = await tv1Api.getSession(backendMode, profileToken, session.id);
        setSession(detail);
      } else if (res.attempt.status === "failed") {
        setStatusMsg(`Nước đi (${res.last_san ?? uci}) hợp lệ nhưng không khớp phương án chuẩn của bài.`);
        await refreshProfileAndScores();
        const detail = await tv1Api.getSession(backendMode, profileToken, session.id);
        setSession(detail);
      } else if (res.attempt.status === "timeout") {
        setStatusMsg("Đã hết thời gian 300 giây. Kết quả câu này đã được chốt (timeout).");
        await refreshProfileAndScores();
        const detail = await tv1Api.getSession(backendMode, profileToken, session.id);
        setSession(detail);
      } else {
        setStatusMsg(`Đúng (${res.last_san ?? uci})! Đối thủ đã đáp trả — hãy đi nước tiếp theo.`);
      }
      setBoardVersion((v) => v + 1);
    } catch (err) {
      if (err instanceof Tv1ApiError && err.status === 422) {
        setError(`⚠ ${err.message} (Bàn cờ giữ nguyên — hãy chọn nước hợp lệ.)`);
        setBoardVersion((v) => v + 1);
      } else if (err instanceof Tv1ApiError && err.status === 409) {
        setError("⚠ Trạng thái câu hỏi đã thay đổi. Đang tải lại từ máy chủ…");
        await recoverSession(session.id);
      } else if (err instanceof Tv1ApiError && err.status === 401) {
        clearActive();
      } else {
        setError(err instanceof Error ? err.message : "Không gửi được nước đi.");
      }
    } finally {
      setBusy(false);
      pendingRef.current = false;
    }
  }

  function handleBoardMove(from: string, to: string) {
    if (!attempt || attempt.status !== "active" || busy || pendingRef.current || promotion || secondsLeft <= 0) {
      return;
    }
    const baseUci = `${from}${to}`;
    const board = new Chess(attempt.current_fen);
    const needsPromo = board
      .moves({ verbose: true })
      .some((m) => m.from === from && m.to === to && Boolean(m.promotion));
    if (needsPromo) {
      setPromotion(baseUci);
      setBoardVersion((v) => v + 1);
      return;
    }
    void submitUci(baseUci);
  }

  function handleKeyboardSubmit(e: FormEvent) {
    e.preventDefault();
    const cleaned = uciInput.trim().toLowerCase();
    if (!/^[a-h][1-8][a-h][1-8][qrbn]?$/.test(cleaned)) {
      setError("Nhập nước đi theo định dạng UCI 4–5 ký tự (ví dụ: e2e4 hoặc e7e8q).");
      return;
    }
    void submitUci(cleaned);
  }

  async function handleSkip() {
    if (!attempt || attempt.status !== "active" || !profileToken || !session || pendingRef.current) return;
    pendingRef.current = true;
    setBusy(true);
    setError("");
    try {
      const finished = await tv1Api.finishAttempt(backendMode, profileToken, attempt.id, attempt.revision);
      setAttempt(finished);
      setStatusMsg("Đã bỏ qua câu này (ghi nhận trạng thái abandoned, nhãn 0).");
      await refreshProfileAndScores();
      const detail = await tv1Api.getSession(backendMode, profileToken, session.id);
      setSession(detail);
    } catch (err) {
      if (err instanceof Tv1ApiError && err.status === 409) {
        await recoverSession(session.id);
      } else {
        setError(err instanceof Error ? err.message : "Không thể bỏ qua câu hỏi.");
      }
    } finally {
      setBusy(false);
      pendingRef.current = false;
    }
  }

  async function handleEndSessionEarly() {
    if (!session || !profileToken || pendingRef.current) return;
    pendingRef.current = true;
    setBusy(true);
    setError("");
    try {
      await tv1Api.endSession(backendMode, profileToken, session.id);
      if (storageKey) sessionStorage.removeItem(storageKey);
      setSession(null);
      setAttempt(null);
      setPuzzle(null);
      setCompletedAll(false);
      setStatusMsg("Đã kết thúc phiên kiểm tra.");
      await refreshProfileAndScores();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể kết thúc phiên.");
    } finally {
      setBusy(false);
      pendingRef.current = false;
    }
  }

  if (!activeUser || !profileToken) {
    return (
      <div className="tv1-page">
        <div className="tv1-card">
          <h2 className="tv1-card-title">Chưa chọn hồ sơ học viên</h2>
          <p className="tv1-card-sub">
            Vui lòng tạo hoặc chọn một hồ sơ trước khi làm bài đánh giá Pretest / Posttest 12 câu.
          </p>
          <button type="button" className="tv1-btn tv1-btn-primary" onClick={() => setView("learner")}>
            Đi tới Hồ sơ học viên
          </button>
        </div>
      </div>
    );
  }

  const sideToMove = puzzle?.fen.split(" ")[1] === "b" ? "black" : "white";
  const currentNum = session ? Math.min(12, session.completed_count + (attempt?.status === "active" ? 1 : 0)) : 0;
  const isTerminal = attempt !== null && attempt.status !== "active";

  return (
    <div className="tv1-page">
      <div className="tv1-banner">
        <div>
          <strong>Hồ sơ:</strong> {activeUser.display_name} ·{" "}
          <span className="tv1-badge tv1-badge-warn">Chế độ thi: Stockfish &amp; Gợi ý đã khóa</span>
        </div>
        <span className="tv1-badge">
          {backendMode === "api" ? "SQLite (/api/v1)" : "Mock cục bộ"}
        </span>
      </div>

      {error && (
        <div className="tv1-banner tv1-banner-err" role="alert">
          <span>{error}</span>
          {session && (
            <button
              type="button"
              className="tv1-btn tv1-small-btn"
              disabled={busy}
              onClick={() => void recoverSession(session.id)}
            >
              Tải lại trạng thái
            </button>
          )}
        </div>
      )}

      {!attempt && !completedAll && (
        <div className="tv1-grid-2">
          <section className="tv1-card">
            <h2 className="tv1-card-title">Đánh giá đầu vào (Pretest)</h2>
            <p className="tv1-card-sub">
              12 câu cân bằng (4 Đòn đôi · 4 Ghim quân · 4 Chiếu hết), không gợi ý, hạn 300 giây/câu. Bộ đề A/B được gán đối hoán theo hồ sơ và tách biệt khỏi thống kê luyện tập.
            </p>
            <div className="tv1-meta" style={{ marginBottom: 14 }}>
              Điểm hiện tại:{" "}
              <strong>
                {sessionSummary?.pretest !== null && sessionSummary?.pretest !== undefined
                  ? `${Math.round(sessionSummary.pretest * 12)}/12 (${(sessionSummary.pretest * 100).toFixed(1)}%)`
                  : "Chưa làm"}
              </strong>
            </div>
            <button
              type="button"
              className="tv1-btn tv1-btn-primary"
              disabled={busy}
              onClick={() => void handleStart("assessment_pre")}
            >
              Bắt đầu Pretest (12 câu)
            </button>
          </section>

          <section className="tv1-card">
            <h2 className="tv1-card-title">Đánh giá cuối kỳ (Posttest)</h2>
            <p className="tv1-card-sub">
              12 câu thuộc bộ đề đối ứng (nếu Pretest là bộ A thì Posttest tự động cấp bộ B, không trùng thế cờ) để đo mức tiến bộ sau quá trình luyện tập.
            </p>
            <div className="tv1-meta" style={{ marginBottom: 14 }}>
              Điểm hiện tại:{" "}
              <strong>
                {sessionSummary?.posttest !== null && sessionSummary?.posttest !== undefined
                  ? `${Math.round(sessionSummary.posttest * 12)}/12 (${(sessionSummary.posttest * 100).toFixed(1)}%)`
                  : "Chưa làm"}
              </strong>
            </div>
            <button
              type="button"
              className="tv1-btn tv1-btn-primary"
              disabled={busy}
              onClick={() => void handleStart("assessment_post")}
            >
              Bắt đầu Posttest (12 câu)
            </button>
          </section>
        </div>
      )}

      {completedAll && (
        <section className="tv1-card">
          <h2 className="tv1-card-title">Đã hoàn thành bài kiểm tra 12 câu</h2>
          <p className="tv1-card-sub">
            Kết quả đánh giá được lưu tách riêng khỏi các phiên luyện tập (practice).
          </p>
          <div className="tv1-grid-2" style={{ marginBottom: 16 }}>
            <div className="tv1-kpi">
              <div className="tv1-kpi-label">Điểm Pretest</div>
              <div className="tv1-kpi-value">
                {sessionSummary?.pretest !== null && sessionSummary?.pretest !== undefined
                  ? `${Math.round(sessionSummary.pretest * 12)} / 12`
                  : "Chưa làm"}
              </div>
              <div className="tv1-kpi-sub">
                {sessionSummary?.pretest !== null && sessionSummary?.pretest !== undefined
                  ? `${(sessionSummary.pretest * 100).toFixed(1)}%`
                  : "Chưa có dữ liệu"}
              </div>
            </div>
            <div className="tv1-kpi">
              <div className="tv1-kpi-label">Điểm Posttest</div>
              <div className="tv1-kpi-value">
                {sessionSummary?.posttest !== null && sessionSummary?.posttest !== undefined
                  ? `${Math.round(sessionSummary.posttest * 12)} / 12`
                  : "Chưa làm"}
              </div>
              <div className="tv1-kpi-sub">
                {sessionSummary?.posttest !== null && sessionSummary?.posttest !== undefined
                  ? `${(sessionSummary.posttest * 100).toFixed(1)}%`
                  : "Chưa có dữ liệu"}
              </div>
            </div>
          </div>
          {session?.theme_breakdown && (
            <table className="tv1-table" style={{ marginBottom: 16 }}>
              <thead>
                <tr>
                  <th>Chủ đề chiến thuật</th>
                  <th>Số câu đúng / tổng</th>
                </tr>
              </thead>
              <tbody>
                {(["fork", "pin", "mate"] as const).map((t) => {
                  const row = session.theme_breakdown?.[t] ?? { solved: 0, total: 0 };
                  return (
                    <tr key={t}>
                      <td>{THEME_LABELS[t]}</td>
                      <td><strong>{row.solved} / {row.total}</strong></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
          <div className="tv1-actions">
            <button type="button" className="tv1-btn tv1-btn-primary" onClick={() => setView("progress")}>
              Xem báo cáo tiến bộ
            </button>
            <button type="button" className="tv1-btn" onClick={() => setCompletedAll(false)}>
              Quay lại chọn bài kiểm tra
            </button>
          </div>
        </section>
      )}

      {attempt && puzzle && session && (
        <section className="tv1-card">
          <div className="tv1-assess-header">
            <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
              <strong>
                {session.mode === "assessment_pre" ? "Pretest" : "Posttest"}
                {session.form_code ? ` — Bộ đề ${session.form_code}` : ""}
              </strong>
              <span className="tv1-badge tv1-badge-accent">Câu {currentNum} / 12</span>
              <span className="tv1-badge">
                Lượt: {sideToMove === "white" ? "Trắng đi" : "Đen đi"}
              </span>
            </div>
            <div className={`tv1-timer ${secondsLeft <= 30 && attempt.status === "active" ? "low" : ""}`}>
              Hạn: {attempt.status === "active" ? formatClock(secondsLeft) : "Đã chốt"}
            </div>
          </div>

          <div className="tv1-progress-track" style={{ marginBottom: 16 }}>
            <div
              className="tv1-progress-fill"
              style={{ width: `${Math.min(100, (session.completed_count / 12) * 100)}%` }}
            />
          </div>

          <div className="tv1-assess-layout">
            <ChessgroundBoard
              key={boardVersion}
              fen={attempt.current_fen}
              orientation={sideToMove}
              lastMove={lastMove}
              movableColor={
                !busy && !promotion && attempt.status === "active" && secondsLeft > 0
                  ? sideToMove
                  : undefined
              }
              onMove={handleBoardMove}
            />

            <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
              <div className="tv1-kpi">
                <div className="tv1-kpi-label">Trạng thái câu hỏi</div>
                <div style={{ marginTop: 8, fontSize: 14.5, lineHeight: 1.5 }} role="status">
                  {statusMsg || "Tìm nước đi tốt nhất."}
                </div>
                {isTerminal && (
                  <div className="tv1-meta" style={{ marginTop: 8 }}>
                    Kết quả: <strong>{attempt.status}</strong> · Nhãn: <strong>{attempt.label}</strong>
                    {terminalThemes && terminalThemes.length > 0 && (
                      <>
                        {" "}· Chủ đề bài:{" "}
                        <strong>{terminalThemes.map((t) => THEME_LABELS[t] ?? t).join(", ")}</strong>
                      </>
                    )}
                  </div>
                )}
              </div>

              <div className="tv1-kpi">
                <div className="tv1-kpi-label">Quy tắc bài kiểm tra</div>
                <ul style={{ margin: "8px 0 0", paddingLeft: 18, fontSize: 13.5, color: "var(--text-2)", lineHeight: 1.6 }}>
                  <li>Không hiển thị xác suất AI hoặc tên đòn chiến thuật khi đang làm.</li>
                  <li>Nước đi trái luật sẽ giữ nguyên bàn cờ (HTTP 422).</li>
                  <li>Tải lại trang sẽ khôi phục đúng thế cờ và đồng hồ máy chủ.</li>
                </ul>
              </div>

              {promotion && attempt.status === "active" && (
                <div className="tv1-kpi" aria-label="Chọn quân phong cấp">
                  <div className="tv1-kpi-label">Chọn quân phong cấp</div>
                  <div className="tv1-actions" style={{ marginTop: 8 }}>
                    {(
                      [
                        ["q", "Hậu"],
                        ["r", "Xe"],
                        ["b", "Tượng"],
                        ["n", "Mã"],
                      ] as const
                    ).map(([code, label]) => (
                      <button
                        key={code}
                        type="button"
                        className="tv1-btn tv1-btn-primary tv1-small-btn"
                        disabled={busy}
                        onClick={() => void submitUci(promotion + code)}
                      >
                        {label}
                      </button>
                    ))}
                    <button
                      type="button"
                      className="tv1-btn tv1-small-btn"
                      onClick={() => setPromotion(null)}
                    >
                      Hủy
                    </button>
                  </div>
                </div>
              )}

              {attempt.status === "active" && (
                <form onSubmit={handleKeyboardSubmit}>
                  <label className="tv1-label" htmlFor="tv1-uci-input">
                    Nhập nước đi bằng bàn phím (UCI)
                  </label>
                  <div className="tv1-actions" style={{ marginTop: 6 }}>
                    <input
                      id="tv1-uci-input"
                      type="text"
                      className="tv1-input"
                      style={{ maxWidth: 160 }}
                      placeholder="vd: d1d8"
                      value={uciInput}
                      disabled={busy}
                      onChange={(e) => setUciInput(e.target.value)}
                    />
                    <button type="submit" className="tv1-btn" disabled={busy || !uciInput.trim()}>
                      Gửi nước
                    </button>
                  </div>
                </form>
              )}

              <div className="tv1-actions">
                <button
                  type="button"
                  className="tv1-btn"
                  disabled
                  title="Backend chặn POST /attempts/{id}/hints với mã 409 trong bài kiểm tra"
                >
                  Gợi ý đã khóa (409)
                </button>
                {attempt.status === "active" ? (
                  <button
                    type="button"
                    className="tv1-btn tv1-btn-danger"
                    disabled={busy}
                    onClick={() => void handleSkip()}
                  >
                    Bỏ câu này
                  </button>
                ) : (
                  <button
                    type="button"
                    className="tv1-btn tv1-btn-primary"
                    disabled={busy}
                    onClick={() => void handleNextQuestion()}
                  >
                    {session.completed_count >= 12 ? "Xem tổng kết 12 câu" : "Câu tiếp theo →"}
                  </button>
                )}
                <button
                  type="button"
                  className="tv1-btn"
                  disabled={busy}
                  onClick={() => void handleEndSessionEarly()}
                >
                  Dừng phiên
                </button>
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
