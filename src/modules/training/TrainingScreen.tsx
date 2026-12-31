import { useEffect, useRef, useState } from "react";
import { Chess } from "chess.js";
import { ChessgroundBoard } from "../../components/ChessgroundBoard";

interface Ticket {
  id: string;
  puzzle: { fen: string; rating: number };
  explanation?: string;
}

interface Attempt extends Ticket {
  current_fen: string;
  revision: number;
  status: "timeout" | "active" | "solved_no_hint" | "solved_with_hint" | "abandoned" | "failed";
  remaining_seconds?: number;
  hint_count: number;
  hint_content?: string;
  consent_at_start: boolean;
  feedback?: { solution_uci: string[]; theme_labels_vi: string[] };
}

export interface PracticeSource {
  token: string;
  sessionId?: string;
  assessment?: boolean;
  load: (next: boolean) => Promise<Ticket | null>;
}

async function request<T>(path: string, token?: string, body?: object): Promise<T> {
  const response = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: {
      ...(token ? { "X-Profile-Token": token } : {}),
      ...(body ? { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() } : {}),
    },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || data.detail || "Không tải được lượt luyện.");
  return data;
}

/** Bind the board to a session opened by the learner or assessment module. */
export function sessionSource(token: string, sessionId: string, assessment = false): PracticeSource {
  const path = "/api/v1/sessions/" + encodeURIComponent(sessionId);
  type Bundle = { attempt: { id: string }; puzzle: Ticket["puzzle"]; explanation?: string };
  return {
    token, sessionId, assessment,
    async load(next) {
      const bundle = next
        ? await request<Bundle>(path + "/recommendations", token, {})
        : (await request<{ active_attempt: Bundle | null }>(path, token)).active_attempt;
      return bundle && { id: bundle.attempt.id, puzzle: bundle.puzzle, explanation: bundle.explanation };
    },
  };
}

const demo: PracticeSource = {
  token: "tv2-local-demo",
  load: next => request<Ticket | null>("/api/demo/training" + (next ? "/next" : ""), undefined, next ? {} : undefined),
};

export function TrainingScreen({ source = demo }: { source?: PracticeSource }) {
  return <Practice key={source.sessionId + ":" + source.token} source={source} />;
}

function Practice({ source }: { source: PracticeSource }) {
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [promotion, setPromotion] = useState<string | null>(null);
  const [boardVersion, setBoardVersion] = useState(0);
  const [seconds, setSeconds] = useState(0);
  const pending = useRef(false);

  async function refresh(ticket: Ticket) {
    const state = await request<Attempt>("/api/v1/attempts/" + ticket.id, source.token);
    setAttempt({ ...state, puzzle: ticket.puzzle, explanation: ticket.explanation });
    setSeconds(state.remaining_seconds ?? 0);
  }

  async function run(action?: string, payload?: object) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setPromotion(null);
    try {
      if (attempt && action && action !== "next") {
        await request("/api/v1/attempts/" + attempt.id + "/" + action, source.token,
          { ...payload, revision: attempt.revision });
        await refresh(attempt);
      } else {
        const ticket = action === "next" ? await source.load(true) : attempt ?? await source.load(false);
        if (ticket) await refresh(ticket);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Không thể kết nối máy chủ.");
    } finally {
      setBoardVersion(v => v + 1);
      setBusy(false);
      pending.current = false;
    }
  }

  useEffect(() => { void run(); }, []);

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
  }, [attempt, seconds, busy, error]);

  useEffect(() => {
    if (!attempt?.consent_at_start || source.assessment || attempt.status !== "active") return;
    const notify = (event: Event) => {
      void request("/api/v1/attempts/" + attempt.id + "/events", source.token, {
        id: crypto.randomUUID(), event_type: event.type, client_at: new Date().toISOString(),
      }).catch(() => { /* Optional focus events must not block play. */ });
    };
    window.addEventListener("focus", notify);
    window.addEventListener("blur", notify);
    return () => {
      window.removeEventListener("focus", notify);
      window.removeEventListener("blur", notify);
    };
  }, [attempt, source]);

  function submit(uci: string) {
    if (attempt?.status === "active" && seconds) void run("moves", { uci });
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
    void submit(uci);
  }

  return (
    <section>
      {source === demo && <p>Luyện thử với hồ sơ mẫu. Kết quả không dùng để huấn luyện.</p>}
      {attempt && (
        <>
          <p>Độ khó {attempt.puzzle.rating} · {color === "white" ? "Trắng" : "Đen"}</p>
          {attempt.status === "active" && <p>Thời gian còn lại: {seconds} giây</p>}
          {attempt.explanation && !source.assessment && <p>{attempt.explanation}</p>}
          <ChessgroundBoard key={boardVersion} fen={attempt.current_fen} orientation={color}
            movableColor={!busy && seconds > 0 && !promotion && !error && attempt.status === "active" ? color : undefined}
            onMove={onMove} />
          {attempt.status === "active" && (
            <div>
              {!source.assessment && <button disabled={busy || !seconds || !!attempt.hint_count}
                onClick={() => void run("hints", { level: 1 })}>Gợi ý ({1 - attempt.hint_count}/1)</button>}
              <button disabled={busy || !seconds} onClick={() => void run("finish", { reason: "abandoned" })}>Bỏ bài</button>
              {attempt.hint_content && <p>{attempt.hint_content}</p>}
            </div>
          )}
          {attempt.feedback && <p>{attempt.feedback.theme_labels_vi.join(", ")} · Lời giải: {attempt.feedback.solution_uci.join(" → ")}</p>}
          <p role="status">{attempt.status === "solved_with_hint" ? "Giải đúng với gợi ý." :
            attempt.status === "abandoned" ? "Đã bỏ bài." : attempt.status === "solved_no_hint" ? "Giải đúng. Đã lưu lượt luyện." :
            attempt.status === "timeout" ? "Đã hết thời gian. Đã lưu lượt luyện." :
            attempt.status === "failed" ? "Nước đi chưa đúng lời giải. Đã lưu lượt luyện." : "Tìm nước đi tốt nhất."}</p>
        </>
      )}
      {promotion && seconds > 0 && <div aria-label="Chọn quân phong cấp">
        {["q", "r", "b", "n"].map((piece, index) => (
          <button key={piece} onClick={() => void submit(promotion + piece)}>{["Hậu", "Xe", "Tượng", "Mã"][index]}</button>
        ))}
        <button onClick={() => setPromotion(null)}>Hủy</button>
      </div>}
      {error && <p role="alert">{error} <button onClick={() => void run()}>Tải lại lượt</button></p>}
      {(!attempt || attempt.status !== "active") && (
        <button disabled={busy || Boolean(error)} onClick={() => void run("next")}>
          {attempt ? "Bài tiếp theo" : "Mở bài đầu tiên"}
        </button>
      )}
    </section>
  );
}
