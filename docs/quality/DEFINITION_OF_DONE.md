# Definition of Done

Một task done khi owner bàn giao output đúng backlog, reviewer kiểm contract và edge cases, check liên quan chạy có log thật, docs/mock/migration đồng bộ, không secret/data private/license chưa xử lý, merge không mất thay đổi người khác.

Một phase done khi luồng demo phase chạy trên dev, deliverable có người nhận, blocker/rủi ro ghi rõ, gate trong IMPLEMENTATION_PLAN đạt. Không đồng nhất done docs với done sản phẩm.

Release đồ án done khi AC1–AC9 có evidence, máy mới cài theo docs, dataset/model manifest tái lập, báo cáo cả ba có phần riêng, demo rehearsal và backup/rollback sẵn. Nếu chưa đạt số mẫu hoặc chưa có thí nghiệm thì đánh dấu thiếu và xin giảng viên chấp thuận phạm vi; không ghi pass bằng giả định. Bản DoD duy nhất ở docs/quality/ như cây yêu cầu.

Chỉ mở PR dev → main khi bản hoàn chỉnh đạt điều kiện release ở trên và cả nhóm duyệt. Task/phase hoàn thành vẫn tích hợp trên dev; mọi PR công việc có base dev. TV2 điều phối PR phát hành, TV1 review UI/E2E và TV3 review ML/dữ liệu. Xem [Git workflow](../development/GIT_WORKFLOW.md).
