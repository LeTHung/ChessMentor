import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNav } from "../../nav";
import { Tv1ApiError, tv1Api } from "./api";
import { useLearnerStore } from "./store";
import { THEME_LABELS, betaMean, type User } from "./types";
import "../tv1.css";

export function LearnerScreen() {
  const setView = useNav((s) => s.setView);
  const {
    activeUser,
    activeProfile,
    profileToken,
    deviceToken,
    backendMode,
    setActiveAuth,
    setActiveProfile,
    clearActive,
    setBackendMode,
    setDeviceToken,
  } = useLearnerStore();

  const [learners, setLearners] = useState<User[]>([]);
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [displayName, setDisplayName] = useState("");
  const [consent, setConsent] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<User | null>(null);
  const [tokenDraft, setTokenDraft] = useState(deviceToken);

  useEffect(() => {
    setTokenDraft(deviceToken);
  }, [deviceToken]);

  const loadLearners = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const list = await tv1Api.listLearners(backendMode, deviceToken);
      setLearners(list);
      if (activeUser && profileToken) {
        try {
          const freshProfile = await tv1Api.getProfile(backendMode, profileToken, activeUser.id);
          setActiveProfile(freshProfile);
        } catch (err) {
          if (err instanceof Tv1ApiError && (err.status === 401 || err.status === 404)) {
            clearActive();
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không tải được danh sách hồ sơ.");
    } finally {
      setLoading(false);
    }
  }, [activeUser, backendMode, clearActive, deviceToken, profileToken, setActiveProfile]);

  useEffect(() => {
    void loadLearners();
  }, [loadLearners]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    const trimmed = displayName.trim();
    if (trimmed.length < 1 || trimmed.length > 40) {
      setError("Tên hiển thị phải dài từ 1 đến 40 ký tự.");
      return;
    }
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const res = await tv1Api.createLearner(backendMode, deviceToken, {
        display_name: trimmed,
        consent,
      });
      setActiveAuth(res.user, res.profile, res.profile_token);
      setDisplayName("");
      setConsent(false);
      setNotice(`Đã tạo hồ sơ "${res.user.display_name}".`);
      const list = await tv1Api.listLearners(backendMode, deviceToken);
      setLearners(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không tạo được hồ sơ.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSelect(user: User) {
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      const res = await tv1Api.selectLearner(backendMode, deviceToken, user.id);
      setActiveAuth(res.user, res.profile, res.profile_token);
      setNotice(`Đang sử dụng hồ sơ "${res.user.display_name}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể chọn hồ sơ.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleConfirmDelete() {
    if (!deleteTarget || !activeUser || deleteTarget.id !== activeUser.id || !profileToken) return;
    setSubmitting(true);
    setError("");
    setNotice("");
    try {
      await tv1Api.deleteLearner(backendMode, profileToken, deleteTarget.id);
      clearActive();
      setDeleteTarget(null);
      setNotice("Đã xóa hồ sơ và toàn bộ lịch sử liên quan; mã ẩn danh đã ghi tombstone để loại khỏi lần huấn luyện sau.");
      const list = await tv1Api.listLearners(backendMode, deviceToken);
      setLearners(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể xóa hồ sơ.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="tv1-page">
      <div className={`tv1-banner ${backendMode === "mock" ? "tv1-banner-warn" : ""}`}>
        <div>
          <strong>Nguồn dữ liệu:</strong>{" "}
          {backendMode === "api"
            ? "Backend FastAPI + SQLite (/api/v1)"
            : "Chế độ mô phỏng cục bộ (Mock trong trình duyệt — không ghi vào SQLite)"}
        </div>
        <div className="tv1-actions">
          <button
            type="button"
            className={`tv1-btn tv1-small-btn ${backendMode === "api" ? "tv1-btn-primary" : ""}`}
            onClick={() => setBackendMode("api")}
          >
            API thật (/api/v1)
          </button>
          <button
            type="button"
            className={`tv1-btn tv1-small-btn ${backendMode === "mock" ? "tv1-btn-primary" : ""}`}
            onClick={() => setBackendMode("mock")}
          >
            Dùng Mock cục bộ
          </button>
        </div>
      </div>

      {error && (
        <div className="tv1-banner tv1-banner-err" role="alert">
          <span>⚠ {error}</span>
          {backendMode === "api" && (
            <button
              type="button"
              className="tv1-btn tv1-small-btn"
              onClick={() => setBackendMode("mock")}
            >
              Chuyển sang Mock cục bộ
            </button>
          )}
        </div>
      )}

      {notice && (
        <div className="tv1-banner tv1-banner-ok" role="status">
          <span>✓ {notice}</span>
        </div>
      )}

      <div className="tv1-grid-2">
        <section className="tv1-card">
          <h2 className="tv1-card-title">Danh sách hồ sơ trên thiết bị</h2>
          <p className="tv1-card-sub">
            Mỗi người dùng trên cùng máy tính có một hồ sơ và lịch sử đánh giá độc lập.
          </p>

          {loading ? (
            <p className="tv1-card-sub">Đang tải danh sách hồ sơ…</p>
          ) : learners.length === 0 ? (
            <div className="tv1-banner">
              Chưa có hồ sơ nào trên thiết bị này. Hãy tạo hồ sơ mới ở cột bên cạnh.
            </div>
          ) : (
            <ul className="tv1-profile-list">
              {learners.map((u) => {
                const isActive = activeUser?.id === u.id;
                return (
                  <li key={u.id} className={`tv1-profile-item ${isActive ? "active" : ""}`}>
                    <div>
                      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                        <strong>{u.display_name}</strong>
                        {isActive && <span className="tv1-badge tv1-badge-accent">Đang chọn</span>}
                        <span className={`tv1-badge ${u.consent ? "tv1-badge-accent" : "tv1-badge-warn"}`}>
                          {u.consent ? "Consent: Có" : "Consent: Không"}
                        </span>
                      </div>
                      <div className="tv1-meta">
                        Tạo lúc {new Date(u.created_at).toLocaleString("vi-VN")}
                      </div>
                    </div>
                    <div className="tv1-actions">
                      {!isActive && (
                        <button
                          type="button"
                          className="tv1-btn tv1-small-btn"
                          disabled={submitting}
                          onClick={() => void handleSelect(u)}
                        >
                          Chọn
                        </button>
                      )}
                      {isActive && (
                        <button
                          type="button"
                          className="tv1-btn tv1-btn-danger tv1-small-btn"
                          disabled={submitting}
                          onClick={() => setDeleteTarget(u)}
                        >
                          Xóa hồ sơ
                        </button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="tv1-card">
          <h2 className="tv1-card-title">Tạo hồ sơ học viên mới</h2>
          <p className="tv1-card-sub">
            Dùng tên hiển thị giả danh (1–40 ký tự), không cần nhập tên thật hoặc thông tin cá nhân.
          </p>

          <form onSubmit={(e) => void handleCreate(e)}>
            <div className="tv1-field">
              <label className="tv1-label" htmlFor="tv1-display-name">
                Tên hiển thị (1–40 ký tự)
              </label>
              <input
                id="tv1-display-name"
                type="text"
                className="tv1-input"
                value={displayName}
                maxLength={40}
                placeholder="Ví dụ: NguoiHoc_01"
                onChange={(e) => setDisplayName(e.target.value)}
                required
              />
            </div>

            <label className="tv1-checkbox-row" htmlFor="tv1-consent">
              <input
                id="tv1-consent"
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
              />
              <span>
                Tôi đồng ý cho phép lưu trữ ẩn danh các lượt luyện tập để phục vụ đánh giá và huấn luyện mô hình đề xuất.{" "}
                <em>(Nếu không đồng ý, bạn vẫn dùng được đầy đủ tính năng nhưng dữ liệu sẽ bị loại khỏi tập huấn luyện.)</em>
              </span>
            </label>

            <div className="tv1-actions">
              <button type="submit" className="tv1-btn tv1-btn-primary" disabled={submitting}>
                {submitting ? "Đang xử lý…" : "Tạo hồ sơ & bắt đầu"}
              </button>
            </div>
          </form>
        </section>
      </div>

      {activeUser && activeProfile && (
        <section className="tv1-card">
          <h2 className="tv1-card-title">Hồ sơ đang hoạt động (bàn giao TV2/TV3)</h2>
          <p className="tv1-card-sub">
            ID này được truyền sang mô-đun luyện tập (TV2) và mô-đun đề xuất (TV3) để tách biệt lịch sử từng học viên.
          </p>
          <div className="tv1-grid-4">
            <div className="tv1-kpi">
              <div className="tv1-kpi-label">Tên / Consent</div>
              <div className="tv1-kpi-value" style={{ fontSize: 18 }}>{activeUser.display_name}</div>
              <div className="tv1-kpi-sub">
                {activeUser.consent ? "Cho phép thu thập ẩn danh" : "Chỉ luyện cá nhân"}
              </div>
            </div>
            <div className="tv1-kpi">
              <div className="tv1-kpi-label">Điểm Elo nội bộ</div>
              <div className="tv1-kpi-value">{Math.round(activeProfile.rating)}</div>
              <div className="tv1-kpi-sub">Khởi tạo 1200, cập nhật K=16</div>
            </div>
            <div className="tv1-kpi">
              <div className="tv1-kpi-label">Mức thành thạo Beta</div>
              <div className="tv1-kpi-sub" style={{ marginTop: 8, lineHeight: 1.6 }}>
                {(["fork", "pin", "mate"] as const).map((t) => {
                  const st = activeProfile.theme_stats[t] ?? { alpha: 1, beta: 1, count: 0 };
                  return (
                    <div key={t}>
                      {THEME_LABELS[t].split(" (")[0]}: <strong>{(betaMean(st) * 100).toFixed(1)}%</strong> ({st.count} lượt)
                    </div>
                  );
                })}
              </div>
            </div>
            <div className="tv1-kpi">
              <div className="tv1-kpi-label">Mã hồ sơ (user_id)</div>
              <div className="tv1-mono" style={{ marginTop: 8 }}>{activeUser.id}</div>
            </div>
          </div>
          <hr className="tv1-divider" />
          <div className="tv1-actions">
            <button type="button" className="tv1-btn tv1-btn-primary" onClick={() => setView("assessment")}>
              Làm bài đánh giá Pre/Post
            </button>
            <button type="button" className="tv1-btn" onClick={() => setView("progress")}>
              Xem tiến bộ & chủ đề
            </button>
          </div>
        </section>
      )}

      {deleteTarget && (
        <div className="tv1-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="delete-modal-title">
          <div className="tv1-modal">
            <h3 id="delete-modal-title" className="tv1-card-title">
              Xác nhận xóa hồ sơ “{deleteTarget.display_name}”?
            </h3>
            <p className="tv1-card-sub" style={{ color: "var(--text-2)" }}>
              Hệ thống sẽ xóa dây chuyền toàn bộ hồ sơ năng lực, phiên đánh giá, lượt làm bài và sự kiện liên quan, đồng thời ghi mã ẩn danh vào danh sách loại trừ (<code>deletion_tombstones</code>).
            </p>
            <div className="tv1-banner tv1-banner-warn" style={{ marginBottom: 16 }}>
              Lưu ý: trọng số mô hình đã huấn luyện trước đó không tự quên ngay lập tức; ảnh hưởng dữ liệu chỉ được loại bỏ sau đợt huấn luyện lại kế tiếp từ tập đã lọc.
            </div>
            <div className="tv1-actions" style={{ justifyContent: "flex-end" }}>
              <button
                type="button"
                className="tv1-btn"
                disabled={submitting}
                onClick={() => setDeleteTarget(null)}
              >
                Hủy
              </button>
              <button
                type="button"
                className="tv1-btn tv1-btn-danger"
                disabled={submitting}
                onClick={() => void handleConfirmDelete()}
              >
                {submitting ? "Đang xóa…" : "Xóa vĩnh viễn"}
              </button>
            </div>
          </div>
        </div>
      )}

      {backendMode === "api" && (
        <section className="tv1-card">
          <details>
            <summary style={{ cursor: "pointer", fontWeight: 600, fontSize: 13.5, color: "var(--text-2)" }}>
              Cấu hình mã thiết bị cục bộ (device_token)
            </summary>
            <p className="tv1-meta" style={{ marginTop: 8, marginBottom: 10 }}>
              Sinh mã mới bằng lệnh <code>python -m backend.app.tv1.bootstrap_device</code> (chỉ lưu hash SHA-256 trong SQLite, không ghi log).
            </p>
            <form
              className="tv1-actions"
              onSubmit={(e) => {
                e.preventDefault();
                const cleaned = tokenDraft.trim();
                if (!cleaned) {
                  setError("Mã thiết bị không được để trống.");
                  return;
                }
                setDeviceToken(cleaned);
                setNotice("Đã cập nhật mã thiết bị cục bộ.");
              }}
            >
              <input
                type="password"
                className="tv1-input"
                style={{ maxWidth: 320 }}
                value={tokenDraft}
                onChange={(e) => setTokenDraft(e.target.value)}
                placeholder="Nhập device_token"
                aria-label="Mã thiết bị cục bộ"
              />
              <button type="submit" className="tv1-btn tv1-small-btn">
                Áp dụng
              </button>
            </form>
          </details>
        </section>
      )}
    </div>
  );
}
