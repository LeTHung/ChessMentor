import { useState } from "react";

export interface MentorRecommendationProps {
  predictedProbability: number;
  reason: "weakness" | "explore" | "assessment" | "fallback";
  modelVersionId: string | null;
  usedFallback?: boolean;
  explanation?: string;
  mentorSummary?: string;
}

const REASON_LABEL: Record<MentorRecommendationProps["reason"], string> = {
  weakness: "Ưu tiên chủ đề yếu (80%)",
  explore: "Khám phá chủ đề ít luyện (20%)",
  assessment: "Bài kiểm tra cố định",
  fallback: "Dự phòng Elo Baseline",
};

/**
 * Reusable TV3 Mentor & Recommendation Card with deterministic Quick Replies.
 * Uses only structured API metadata (no free-text LLM calls, never reveals solution or active theme).
 */
export function MentorRecommendationCard({
  predictedProbability,
  reason,
  modelVersionId,
  usedFallback = modelVersionId === null,
  explanation,
  mentorSummary,
}: MentorRecommendationProps) {
  const [reply, setReply] = useState<string | null>(null);
  const pct = Math.round(predictedProbability * 100);
  const modelLabel = usedFallback || !modelVersionId ? "Elo Baseline (dự phòng)" : `LR ${modelVersionId.slice(0, 8)}`;

  return (
    <div className="cm-admin-card" style={{ padding: 12, gap: 8 }}>
      <div className="cm-admin-header-row">
        <strong className="cm-admin-title" style={{ fontSize: 14 }}>Đề xuất thông minh</strong>
        <span className={usedFallback ? "cm-admin-badge warn" : "cm-admin-badge ok"}>{modelLabel}</span>
      </div>
      <div className="cm-admin-sub">
        {REASON_LABEL[reason]} · Xác suất tự giải ước lượng: <strong>{pct}%</strong> (mục tiêu vừa sức ~65%)
      </div>
      {mentorSummary && <div className="cm-admin-sub">{mentorSummary}</div>}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
        <button
          type="button"
          className="cm-admin-btn"
          onClick={() => setReply(explanation ?? `${REASON_LABEL[reason]} — ước lượng ${pct}% theo ${modelLabel}.`)}
        >
          Tại sao giao bài này?
        </button>
        <button
          type="button"
          className="cm-admin-btn"
          onClick={() =>
            setReply(
              mentorSummary ??
                "Mỗi buổi luyện nên hoàn thành ~15 bài; hệ thống tự đảo trọng tâm khi thứ hạng Beta giữa 3 chủ đề thay đổi.",
            )
          }
        >
          Hôm nay học gì?
        </button>
      </div>
      {reply && (
        <div className="cm-admin-alert" role="status">
          {reply}
        </div>
      )}
    </div>
  );
}
