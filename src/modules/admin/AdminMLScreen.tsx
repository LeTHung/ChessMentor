import { type FormEvent, useCallback, useState } from "react";
import { apiFetch, ChessMentorApiError, type ModelPublic, type TrainingRun } from "../../shared/api/client";
import "./AdminMLScreen.css";

interface GateMetrics {
  delta_log_loss?: number | null;
  delta_brier?: number | null;
  active_val_log_loss?: number | null;
  active_val_brier?: number | null;
}

interface RunMetrics {
  best_c?: number;
  source_mode?: string;
  train_count?: number;
  validation?: {
    log_loss?: number;
    brier?: number;
    roc_auc?: number | null;
  };
  gate?: GateMetrics;
}

interface ModelRow extends ModelPublic {
  metrics?: RunMetrics | null;
}

interface RunRow extends Omit<TrainingRun, "metrics"> {
  metrics?: RunMetrics | null;
}

interface SnapshotSummary {
  version: string;
  cutoff_at: string;
  manifest_sha256: string;
  source_counts: Record<string, unknown>;
}

interface AdminOverview {
  active_model: ModelRow | null;
  fallback: boolean;
  models: ModelRow[];
  training_runs: RunRow[];
  snapshots: SnapshotSummary[];
  attempt_counts: {
    real_practice_terminal: number;
    synthetic_terminal: number;
  };
}

function fmtNum(v: number | null | undefined, digits = 4): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return v.toFixed(digits);
}

function badgeClass(status: string): string {
  if (status === "active" || status === "accepted") return "cm-admin-badge ok";
  if (status === "rejected" || status === "failed") return "cm-admin-badge err";
  return "cm-admin-badge warn";
}

function nowUtcIso(): string {
  return new Date().toISOString();
}

export function AdminMLScreen() {
  const [adminToken, setAdminToken] = useState("");
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [datasetVersion, setDatasetVersion] = useState("");
  const [cutoffAt, setCutoffAt] = useState(nowUtcIso);
  const [seed, setSeed] = useState("42");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadOverview = useCallback(async (tokenOverride?: string) => {
    const tok = (tokenOverride ?? adminToken).trim();
    if (!tok) {
      setError("Vui lòng nhập mã quản trị (Admin Token).");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const data = await apiFetch<AdminOverview>("/api/admin/overview", {
        auth: "admin",
        token: tok,
      });
      setOverview(data);
      setDatasetVersion((prev) => prev || data.snapshots[0]?.version || "");
    } catch (err) {
      setError(err instanceof ChessMentorApiError ? `${err.code}: ${err.message}` : "Không tải được trạng thái mô hình.");
    } finally {
      setBusy(false);
    }
  }, [adminToken]);

  async function handleStartRun(e: FormEvent) {
    e.preventDefault();
    const tok = adminToken.trim();
    if (!tok || !datasetVersion.trim()) {
      setError("Cần nhập Admin Token và chọn phiên bản snapshot dữ liệu.");
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const parsedSeed = Number.parseInt(seed, 10);
      const run = await apiFetch<RunRow>("/api/v1/admin/training-runs", {
        method: "POST",
        auth: "admin",
        token: tok,
        body: {
          dataset_version: datasetVersion.trim(),
          cutoff_at: cutoffAt.trim(),
          seed: Number.isFinite(parsedSeed) ? parsedSeed : 42,
        },
      });
      setNotice(`Đã gửi tác vụ huấn luyện ${run.id.slice(0, 8)} (trạng thái ban đầu: ${run.status}).`);
      await loadOverview(tok);
    } catch (err) {
      setError(err instanceof ChessMentorApiError ? `${err.code}: ${err.message}` : "Không khởi chạy được huấn luyện.");
    } finally {
      setBusy(false);
    }
  }

  async function handleActivate(modelId: string, label: string) {
    const tok = adminToken.trim();
    if (!tok) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await apiFetch(`/api/admin/models/${encodeURIComponent(modelId)}/activate`, {
        method: "POST",
        auth: "admin",
        token: tok,
        body: { model_id: modelId },
      });
      setNotice(`Đã chuyển phiên bản active: ${label}.`);
      await loadOverview(tok);
    } catch (err) {
      setError(err instanceof ChessMentorApiError ? `${err.code}: ${err.message}` : "Không thể chuyển phiên bản mô hình.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="cm-admin-page">
      <section className="cm-admin-card">
        <div className="cm-admin-header-row">
          <div>
            <h2 className="cm-admin-title">Quản trị Mô hình ML &amp; Cổng kiểm duyệt (UC10)</h2>
            <p className="cm-admin-sub">
              Kiểm soát Logistic Regression L2 (features-v1), đối chiếu Validation Gate (ΔLogLoss ≤ −0,005; ΔBrier ≤ +0,005) và khôi phục an toàn.
            </p>
          </div>
          {overview && (
            <span className={overview.fallback ? "cm-admin-badge warn" : "cm-admin-badge ok"}>
              {overview.fallback ? "Đang dùng Elo Fallback" : "Đang phục vụ Logistic Regression"}
            </span>
          )}
        </div>

        <form
          className="cm-admin-form"
          onSubmit={(e) => {
            e.preventDefault();
            void loadOverview();
          }}
        >
          <div className="cm-admin-field">
            <label htmlFor="cm-admin-token">Admin Token (không lưu vào log)</label>
            <input
              id="cm-admin-token"
              type="password"
              value={adminToken}
              onChange={(e) => setAdminToken(e.target.value)}
              placeholder="Nhập CHESSMENTOR_ADMIN_TOKEN"
              autoComplete="off"
            />
          </div>
          <button type="submit" className="cm-admin-btn primary" disabled={busy}>
            {busy ? "Đang tải..." : "Kết nối & Tải trạng thái"}
          </button>
        </form>

        {error && <div className="cm-admin-alert err" role="alert">{error}</div>}
        {notice && <div className="cm-admin-alert ok" role="status">{notice}</div>}
      </section>

      {overview && (
        <>
          <section className="cm-admin-card">
            <h3 className="cm-admin-title">Trạng thái phục vụ hiện tại</h3>
            <div className="cm-admin-grid">
              <div className="cm-admin-stat">
                <div className="cm-admin-stat-label">Mô hình active</div>
                <div className="cm-admin-stat-val">
                  {overview.active_model ? overview.active_model.id.slice(0, 12) : "Chưa có (Elo)"}
                </div>
              </div>
              <div className="cm-admin-stat">
                <div className="cm-admin-stat-label">SHA-256 Artifact</div>
                <div className="cm-admin-stat-val">
                  {overview.active_model ? overview.active_model.artifact_sha256.slice(0, 14) + "…" : "—"}
                </div>
              </div>
              <div className="cm-admin-stat">
                <div className="cm-admin-stat-label">Lượt thật hợp lệ (practice)</div>
                <div className="cm-admin-stat-val">{overview.attempt_counts.real_practice_terminal}</div>
              </div>
              <div className="cm-admin-stat">
                <div className="cm-admin-stat-label">Lượt mô phỏng (tách riêng)</div>
                <div className="cm-admin-stat-val">{overview.attempt_counts.synthetic_terminal}</div>
              </div>
            </div>
            <div className="cm-admin-header-row">
              <span className="cm-admin-sub">
                Lưu ý: giữ ít nhất 2 phiên bản hợp lệ để rollback nguyên tử; dữ liệu synthetic không được gộp vào tập đánh giá thật.
              </span>
              <button
                type="button"
                className="cm-admin-btn"
                disabled={busy || overview.models.filter((m) => m.status === "retired").length === 0}
                onClick={() => void handleActivate("rollback", "phiên bản hợp lệ trước")}
              >
                Khôi phục (Rollback) bản trước
              </button>
            </div>
          </section>

          <section className="cm-admin-card">
            <h3 className="cm-admin-title">Khởi chạy huấn luyện mới (HTTP 202)</h3>
            <form className="cm-admin-form" onSubmit={(e) => void handleStartRun(e)}>
              <div className="cm-admin-field">
                <label htmlFor="cm-admin-ds">Phiên bản snapshot dữ liệu</label>
                {overview.snapshots.length > 0 ? (
                  <select
                    id="cm-admin-ds"
                    value={datasetVersion}
                    onChange={(e) => setDatasetVersion(e.target.value)}
                  >
                    {overview.snapshots.map((s) => (
                      <option key={s.version} value={s.version}>
                        {s.version}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    id="cm-admin-ds"
                    value={datasetVersion}
                    onChange={(e) => setDatasetVersion(e.target.value)}
                    placeholder="Chưa có snapshot trong DB"
                  />
                )}
              </div>
              <div className="cm-admin-field">
                <label htmlFor="cm-admin-cutoff">Mốc cắt UTC (cutoff_at)</label>
                <input
                  id="cm-admin-cutoff"
                  value={cutoffAt}
                  onChange={(e) => setCutoffAt(e.target.value)}
                  placeholder="2026-12-31T15:00:00Z"
                />
              </div>
              <div className="cm-admin-field" style={{ maxWidth: 120, minWidth: 100 }}>
                <label htmlFor="cm-admin-seed">Seed</label>
                <input
                  id="cm-admin-seed"
                  type="number"
                  value={seed}
                  onChange={(e) => setSeed(e.target.value)}
                />
              </div>
              <button type="submit" className="cm-admin-btn primary" disabled={busy}>
                Chạy huấn luyện ứng viên
              </button>
            </form>
          </section>

          <section className="cm-admin-card">
            <h3 className="cm-admin-title">Danh sách phiên bản mô hình &amp; Validation Gate</h3>
            {overview.models.length === 0 ? (
              <p className="cm-admin-sub">Chưa có phiên bản mô hình nào vượt ngưỡng. Hệ thống tự động dùng Elo Baseline.</p>
            ) : (
              <div className="cm-admin-table-wrap">
                <table className="cm-admin-table">
                  <thead>
                    <tr>
                      <th>Mã phiên bản</th>
                      <th>Dataset</th>
                      <th>Trạng thái</th>
                      <th>C tối ưu</th>
                      <th>Val Log Loss</th>
                      <th>Val Brier</th>
                      <th>ΔLogLoss</th>
                      <th>Hành động</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.models.map((m) => (
                      <tr key={m.id}>
                        <td>{m.id.slice(0, 10)}</td>
                        <td>{m.dataset_version}</td>
                        <td><span className={badgeClass(m.status)}>{m.status}</span></td>
                        <td>{m.metrics?.best_c ?? "—"}</td>
                        <td>{fmtNum(m.metrics?.validation?.log_loss)}</td>
                        <td>{fmtNum(m.metrics?.validation?.brier)}</td>
                        <td>{fmtNum(m.metrics?.gate?.delta_log_loss)}</td>
                        <td>
                          {m.status !== "active" ? (
                            <button
                              type="button"
                              className="cm-admin-btn"
                              disabled={busy}
                              onClick={() => void handleActivate(m.id, m.id.slice(0, 10))}
                            >
                              Kích hoạt
                            </button>
                          ) : (
                            <span className="cm-admin-sub">Đang chạy</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="cm-admin-card">
            <h3 className="cm-admin-title">Nhật ký các lần huấn luyện (Training Runs)</h3>
            {overview.training_runs.length === 0 ? (
              <p className="cm-admin-sub">Chưa có lần chạy huấn luyện nào.</p>
            ) : (
              <div className="cm-admin-table-wrap">
                <table className="cm-admin-table">
                  <thead>
                    <tr>
                      <th>Run ID</th>
                      <th>Dataset</th>
                      <th>Seed</th>
                      <th>Trạng thái</th>
                      <th>Lý do / Kết quả</th>
                      <th>Thời điểm</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview.training_runs.map((r) => (
                      <tr key={r.id}>
                        <td>{r.id.slice(0, 10)}</td>
                        <td>{r.dataset_version}</td>
                        <td>{r.seed}</td>
                        <td><span className={badgeClass(r.status)}>{r.status}</span></td>
                        <td>{r.reason ?? "—"}</td>
                        <td>{r.created_at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
