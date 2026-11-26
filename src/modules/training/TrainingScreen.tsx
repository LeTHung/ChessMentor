import { useEffect, useRef, useState } from "react";
import { Chess } from "chess.js";
import { ChessgroundBoard } from "../../components/ChessgroundBoard";

interface Attempt {
  id: string;
  current_fen: string;
  revision: number;
  status: "active" | "solved_no_hint" | "failed";
  puzzle: { fen: string; rating: number };
}

async function request<T>(path = "", body?: object): Promise<T> {
  const response = await fetch("/api/demo/training" + path, body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(typeof error?.detail === "string" ? error.detail : "Không kết nối được API luyện tập.");
  }
  return response.json();
}

export function TrainingScreen() {
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [promotion, setPromotion] = useState<string | null>(null);
  const [boardVersion, setBoardVersion] = useState(0);
  const pending = useRef(false);

  async function run(action: () => Promise<Attempt | null>) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      setAttempt(await action());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Có lỗi khi gửi yêu cầu.");
    } finally {
      setBoardVersion((version) => version + 1);
      setBusy(false);
      pending.current = false;
    }
  }

  useEffect(() => { void run(() => request<Attempt | null>()); }, []);

  const color = attempt?.puzzle.fen.split(" ")[1] === "b" ? "black" : "white";
  async function submit(uci: string) {
    if (attempt?.status !== "active") return;
    setPromotion(null);
    await run(async () => {
      const result = await request<{ attempt: Attempt }>("/" + attempt.id + "/moves", {
        uci, revision: attempt.revision,
      });
      return result.attempt;
    });
  }

  function onMove(from: string, to: string) {
    if (!attempt || pending.current || promotion) return;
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
      <p>Phiên luyện thử dùng hồ sơ mẫu và danh sách bài cố định.</p>
      {attempt && (
        <>
          <p>Độ khó {attempt.puzzle.rating} · {color === "white" ? "Trắng" : "Đen"}</p>
          <ChessgroundBoard key={boardVersion} fen={attempt.current_fen} orientation={color}
            movableColor={!busy && !promotion && !error && attempt.status === "active" ? color : undefined}
            onMove={onMove} />
          <p role="status">{attempt.status === "solved_no_hint" ? "Giải đúng. Đã lưu lượt luyện." :
            attempt.status === "failed" ? "Nước đi chưa đúng lời giải. Đã lưu lượt luyện." : "Tìm nước đi tốt nhất."}</p>
        </>
      )}
      {promotion && <div aria-label="Chọn quân phong cấp">
        {["q", "r", "b", "n"].map((piece, index) => (
          <button key={piece} onClick={() => void submit(promotion + piece)}>{["Hậu", "Xe", "Tượng", "Mã"][index]}</button>
        ))}
        <button onClick={() => setPromotion(null)}>Hủy</button>
      </div>}
      {error && <p role="alert">{error} <button onClick={() => void run(() => request<Attempt | null>())}>Tải lại lượt</button></p>}
      {(!attempt || attempt.status !== "active") && (
        <button disabled={busy || Boolean(error)} onClick={() => void run(() => request<Attempt>("/next", {}))}>
          {attempt ? "Bài tiếp theo" : "Mở bài đầu tiên"}
        </button>
      )}
    </section>
  );
}
