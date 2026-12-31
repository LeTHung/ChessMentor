import { useCallback, useEffect, useState } from "react";
import { useNav } from "../../nav";
import { Tv1ApiError, tv1Api } from "../learner/api";
import { useLearnerStore } from "../learner/store";
import { THEME_LABELS, betaMean, type ProgressSummary } from "../learner/types";
import "../tv1.css";

const PRESETS = [
  { label: "7 ngày", days: 7 },
  { label: "30 ngày", days: 30 },
  { label: "90 ngày", days: 90 },
  { label: "366 ngày", days: 366 },
] as const;

function toDateInput(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function formatScore(score: number | null): string {
  if (score === null) return "Chưa làm";
  return `${Math.round(score * 12)} / 12 (${(score * 100).toFixed(1)}%)`;
}

export function ProgressScreen() {
  const setView = useNav((s) => s.setView);
  const { activeUser, activeProfile, profileToken, backendMode, clearActive } = useLearnerStore();

  const [fromDate, setFromDate] = useState(() => toDateInput(new Date(Date.now() - 30 * 86_400_000)));
  const [toDate, setToDate] = useState(() => toDateInput(new Date()));
  const [summary, setSummary] = useState<ProgressSummary | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const fetchProgress = useCallback(
    async (fDate: string, tDate: string) => {
      if (!activeUser || !profileToken) return;
      const fromIso = `${fDate}T00:00:00.000Z`;
      const toIso = `${tDate}T23:59:59.999Z`;
      const diffDays = (Date.parse(toIso) - Date.parse(fromIso)) / 86_400_000;
      if (Number.isNaN(diffDays) || diffDays < 0) {
        setError("Ngày bắt đầu không được lớn hơn ngày kết thúc.");
        return;
      }
      if (diffDays > 366) {
        setError("Khoảng lọc tối đa là 366 ngày.");
        return;
      }

      setLoading(true);
      setError("");
      try {
        const res = await tv1Api.getProgress(backendMode, profileToken, activeUser.id, fromIso, toIso);
        setSummary(res);
      } catch (err) {
        if (err instanceof Tv1ApiError && err.status === 401) clearActive();
        setError(err instanceof Error ? err.message : "Không tải được báo cáo tiến bộ.");
      } finally {
        setLoading(false);
      }
    },
    [activeUser, backendMode, clearActive, profileToken],
  );

  useEffect(() => {
    if (activeUser && profileToken) {
      void fetchProgress(fromDate, toDate);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeUser?.id, profileToken, backendMode]);

  function applyPreset(days: number) {
    const end = new Date();
    const start = new Date(end.getTime() - (days - 1) * 86_400_000);
    const f = toDateInput(start);
    const t = toDateInput(end);
    setFromDate(f);
    setToDate(t);
    void fetchProgress(f, t);
  }

  if (!activeUser || !profileToken) {
    return (
      <div className="tv1-page">
        <div className="tv1-card">
          <h2 className="tv1-card-title">Chưa chọn hồ sơ học viên</h2>
          <p className="tv1-card-sub">
            Vui lòng tạo hoặc chọn hồ sơ để xem thống kê mức thành thạo Beta theo chủ đề và đối chiếu Pretest / Posttest.
          </p>
          <button type="button" className="tv1-btn tv1-btn-primary" onClick={() => setView("learner")}>
            Đi tới Hồ sơ học viên
          </button>
        </div>
      </div>
    );
  }

  const stats = summary?.theme_stats ?? activeProfile?.theme_stats ?? {
    fork: { alpha: 1, beta: 1, count: 0 },
    pin: { alpha: 1, beta: 1, count: 0 },
    mate: { alpha: 1, beta: 1, count: 0 },
  };
  const themes = (["fork", "pin", "mate"] as const).map((key) => {
    const st = stats[key] ?? { alpha: 1, beta: 1, count: 0 };
    return { key, label: THEME_LABELS[key], stat: st, mean: betaMean(st) };
  });
  const weakest = [...themes].sort((a, b) => a.mean - b.mean || a.stat.count - b.stat.count)[0];
  const hasPre = summary?.pretest_score !== null && summary?.pretest_score !== undefined;
  const hasPost = summary?.posttest_score !== null && summary?.posttest_score !== undefined;
  const deltaPts =
    hasPre && hasPost && summary
      ? Math.round(summary.posttest_score! * 12) - Math.round(summary.pretest_score! * 12)
      : null;

  return (
    <div className="tv1-page">
      <div className="tv1-banner">
        <div>
          <strong>Hồ sơ:</strong> {activeUser.display_name} ·{" "}
          Elo nội bộ: <strong>{Math.round(activeProfile?.rating ?? 1200)}</strong>
        </div>
        <div className="tv1-actions">
          {PRESETS.map((p) => (
            <button
              key={p.days}
              type="button"
              className="tv1-btn tv1-small-btn"
              onClick={() => applyPreset(p.days)}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <section className="tv1-card">
        <div className="tv1-actions" style={{ alignItems: "flex-end" }}>
          <div className="tv1-field" style={{ marginBottom: 0, minWidth: 165 }}>
            <label className="tv1-label" htmlFor="prog-from">Từ ngày (UTC)</label>
            <input
              id="prog-from"
              type="date"
              className="tv1-input"
              value={fromDate}
              onChange={(e) => setFromDate(e.target.value)}
            />
          </div>
          <div className="tv1-field" style={{ marginBottom: 0, minWidth: 165 }}>
            <label className="tv1-label" htmlFor="prog-to">Đến ngày (UTC)</label>
            <input
              id="prog-to"
              type="date"
              className="tv1-input"
              value={toDate}
              onChange={(e) => setToDate(e.target.value)}
            />
          </div>
          <button
            type="button"
            className="tv1-btn tv1-btn-primary"
            disabled={loading}
            onClick={() => void fetchProgress(fromDate, toDate)}
          >
            {loading ? "Đang lọc…" : "Áp dụng bộ lọc"}
          </button>
        </div>
      </section>

      {error && (
        <div className="tv1-banner tv1-banner-err" role="alert">
          <span>⚠ {error}</span>
        </div>
      )}

      {/* Live View 3-stage adaptive roadmap */}
      <section className="tv1-card">
        <h2 className="tv1-card-title">Lộ trình thích nghi (Live View)</h2>
        <p className="tv1-card-sub">
          Tính động trực tiếp từ điểm Beta từng chủ đề, Elo và kết quả Pre/Post (không lưu bảng Roadmap cứng).
        </p>
        <div className="tv1-roadmap" style={{ marginBottom: 14 }}>
          <div className={`tv1-stage ${!hasPre ? "current" : ""}`}>
            <strong>{hasPre ? "✓" : "1."} Đầu vào (Pretest 12 câu)</strong>
            <div className="tv1-meta">{formatScore(summary?.pretest_score ?? null)}</div>
          </div>
          <div className={`tv1-stage ${hasPre && !hasPost ? "current" : ""}`}>
            <strong>2. Luyện thích nghi (Practice)</strong>
            <div className="tv1-meta">
              Ưu tiên: {weakest.label.split(" (")[0]} ({(weakest.mean * 100).toFixed(1)}% · n={weakest.stat.count})
            </div>
          </div>
          <div className={`tv1-stage ${hasPost ? "current" : ""}`}>
            <strong>{hasPost ? "✓" : "3."} Cuối kỳ (Posttest 12 câu)</strong>
            <div className="tv1-meta">{formatScore(summary?.posttest_score ?? null)}</div>
          </div>
        </div>

        <div className="tv1-banner tv1-banner-ok">
          <div>
            <strong>Mentor Card:</strong>{" "}
            {!hasPre
              ? "Hãy hoàn thành bài kiểm tra đầu vào (Pretest 12 câu) để xác lập điểm xuất phát."
              : `Chủ đề nên ưu tiên tiếp theo: ${weakest.label} — ước lượng Beta ${(weakest.mean * 100).toFixed(1)}% / mục tiêu 70% (${weakest.stat.count} quan sát).`}
            {weakest.stat.count < 5 && (
              <span> <em>(Số quan sát còn ít — độ tin cậy thống kê chưa cao.)</em></span>
            )}
          </div>
          <button type="button" className="tv1-btn tv1-small-btn" onClick={() => setView("assessment")}>
            {!hasPre ? "Làm Pretest" : !hasPost ? "Làm Posttest" : "Xem bài kiểm tra"}
          </button>
        </div>
      </section>

      {/* Practice KPIs — strictly separated from Pre/Post; null is NEVER coerced to 0 */}
      <section className="tv1-card">
        <h2 className="tv1-card-title">Thống kê luyện tập (chỉ dữ liệu thật, tách riêng Pre/Post)</h2>
        <p className="tv1-card-sub">
          Chỉ tổng hợp các lượt <code>mode = practice</code>, <code>source = real</code> đã kết thúc trong khoảng lọc. Khi chưa có lượt, hiển thị “Chưa có dữ liệu” thay vì số 0.
        </p>
        <div className="tv1-grid-4">
          <div className="tv1-kpi">
            <div className="tv1-kpi-label">Số lượt luyện</div>
            <div className="tv1-kpi-value">{summary ? summary.attempt_count : "—"}</div>
            <div className="tv1-kpi-sub">lượt hợp lệ</div>
          </div>
          <div className="tv1-kpi">
            <div className="tv1-kpi-label">Tự giải không gợi ý</div>
            <div className="tv1-kpi-value">
              {summary?.no_hint_success_rate !== null && summary?.no_hint_success_rate !== undefined
                ? `${(summary.no_hint_success_rate * 100).toFixed(1)}%`
                : "Chưa có dữ liệu"}
            </div>
            <div className="tv1-kpi-sub">label = 1 (solved_no_hint)</div>
          </div>
          <div className="tv1-kpi">
            <div className="tv1-kpi-label">Thời gian trung vị</div>
            <div className="tv1-kpi-value">
              {summary?.median_duration_ms !== null && summary?.median_duration_ms !== undefined
                ? `${(summary.median_duration_ms / 1000).toFixed(1)}s`
                : "Chưa có dữ liệu"}
            </div>
            <div className="tv1-kpi-sub">median duration_ms</div>
          </div>
          <div className="tv1-kpi">
            <div className="tv1-kpi-label">Gợi ý trung bình</div>
            <div className="tv1-kpi-value">
              {summary?.mean_hints !== null && summary?.mean_hints !== undefined
                ? summary.mean_hints.toFixed(2)
                : "Chưa có dữ liệu"}
            </div>
            <div className="tv1-kpi-sub">gợi ý / lượt</div>
          </div>
        </div>
      </section>

      <div className="tv1-grid-2">
        {/* Theme Beta mastery */}
        <section className="tv1-card">
          <h2 className="tv1-card-title">Mức thành thạo theo chủ đề (Beta)</h2>
          <p className="tv1-card-sub">
            Trung bình hậu nghiệm Beta(1, 1): <code>m = (s + 1) / (n + 2)</code>. Vạch nét đứt đánh dấu mục tiêu sư phạm 70%.
          </p>
          {themes.map(({ key, label, stat, mean }) => (
            <div key={key} className="tv1-theme-row">
              <div className="tv1-theme-top">
                <strong>{label}</strong>
                <span>
                  <strong>{(mean * 100).toFixed(1)}%</strong> · n = {stat.count} lượt{" "}
                  <span className="tv1-meta">(α={stat.alpha}, β={stat.beta})</span>
                </span>
              </div>
              <div className="tv1-progress-track">
                <div className="tv1-progress-fill" style={{ width: `${Math.min(100, mean * 100)}%` }} />
                <div className="tv1-target-line" aria-hidden="true" />
              </div>
            </div>
          ))}
          <div className="tv1-target-caption">
            Vạch nét đứt dọc = mục tiêu 70%. Độ khó các bài khác nhau nên luôn đối chiếu kèm số lượt quan sát (n).
          </div>
        </section>

        {/* Pretest vs Posttest table */}
        <section className="tv1-card">
          <h2 className="tv1-card-title">Đối chiếu Kiểm tra Đầu vào &amp; Cuối kỳ</h2>
          <p className="tv1-card-sub">
            Hai bộ đề A/B cân bằng (4 Đòn đôi, 4 Ghim quân, 4 Chiếu hết), không gợi ý, tách biệt hoàn toàn khỏi tỷ lệ đúng trong lúc luyện.
          </p>
          <table className="tv1-table">
            <thead>
              <tr>
                <th>Bài kiểm tra</th>
                <th>Kết quả</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Pretest (Đầu vào — 12 câu)</td>
                <td><strong>{formatScore(summary?.pretest_score ?? null)}</strong></td>
              </tr>
              <tr>
                <td>Posttest (Cuối kỳ — 12 câu)</td>
                <td><strong>{formatScore(summary?.posttest_score ?? null)}</strong></td>
              </tr>
              <tr>
                <td>Chênh lệch (Post − Pre)</td>
                <td>
                  <strong>
                    {deltaPts !== null
                      ? `${deltaPts >= 0 ? "+" : ""}${deltaPts} câu`
                      : "Chưa đủ dữ liệu"}
                  </strong>
                </td>
              </tr>
            </tbody>
          </table>
          <div className="tv1-meta" style={{ marginTop: 12 }}>
            Lưu ý: không suy luận tiến bộ chỉ từ tỷ lệ đúng trong lúc luyện tập vì chính sách chọn bài thay đổi độ khó theo năng lực.
          </div>
        </section>
      </div>
    </div>
  );
}
