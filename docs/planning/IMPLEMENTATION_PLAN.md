# Kế hoạch phase

| Phase/tuần | TV1 | TV2 | TV3 | Song song, thứ tự bàn giao | Deliverable/gate/demo |
|---|---|---|---|---|---|
| P0/1 | Wireframe, flow, mock UI | Chốt contract, DB, quyền reuse | Audit nguồn, importer plan, feature | Contract→mock/interface; UI/data độc lập | Consent+fixtures+backlog; demo click mock; cả ba duyệt contract |
| P1/2 | Board luyện + API client | Session/recommendation baseline/move/attempt | Kho 100 puzzle hợp lệ + baseline function | TV3 puzzle→TV2 API→TV1 ghép từ ngày8 | Mở→trả→lưu→bài kế thật; replay không trùng mới qua phase |
| P2/3–4 | Pretest/hint/dashboard, pilot UX | Telemetry/export/audit auth | Features, LR pilot, recruit | UI/thu/pipeline song song sau P1; snapshot→train | Pilot 5 người, consent+count; baseline metrics không giả đủ1k |
| P3/5–6 | Lý do đề xuất, model banner | Admin job, registry/rollback, hỗ trợ thu | Thu đủ, train/gate/evaluate | Export cutoff→ML artifact→registry→UI | ≥1.000 real train nếu giảng viên yêu cầu; demo update/reject có hash |
| P4/7–8 | E2E, usability, slide UX | Backup/setup máy mới, report kiến trúc | Test khóa, CI theo user, report ML | Đánh giá song song hardening; đóng băng trước demo | Báo cáo đủ hạn chế, demo tái lập, toàn bộ DoD |

Gate không đạt thì sửa và giảm scope, không tự tuyên bố qua. Mỗi cuối tuần main tích hợp được và 15 phút demo; mỗi phase có checklist/check log và reviewer. Đường găng [dependency](DEPENDENCY_MAP.md).

Phương án 6 tuần: P0+P1 tuần1–2; P2 tuần3; P3 tuần4–5; P4 tuần6. Bắt đầu tuyển ngày1, giữ dashboard tối thiểu và chỉ 3 themes, bỏ mọi mở rộng.

Phương án 4 tuần: P0 ngày1–3, P1 ngày4–7, P2 tuần2, P3 tuần3, P4 tuần4. Chỉ khả thi nếu tuyển người và dữ liệu sớm, mỗi người ~20h/tuần. Giữ consent/validation/leakage/evaluation; không hạ chất lượng bằng nhân bản mẫu. Không thu đủ thì báo thiếu dữ liệu và xin xác nhận phương án, không hứa đáp ứng mọi tiêu chí trong4 tuần.

[Ba ngày đầu và task](TASK_BREAKDOWN.md), [demo cuối](../ml/EVALUATION.md).
