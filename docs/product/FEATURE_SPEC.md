# Đặc tả tính năng

| Chức năng | Input → output | Validation/edge case |
|---|---|---|
| Hồ sơ | display_name, consent → User/Profile | 1–40 ký tự, không yêu cầu tên thật |
| Đầu vào | assessment_pre → 12 bài | 4 bài/chủ đề fork,pin,mate; không hint |
| Đề xuất | session_id → Recommendation + Puzzle public | Một attempt active/session; kho cạn 409 |
| Nước đi | revision, uci → FEN mới | Bất hợp lệ 422; hợp lệ nhưng sai line kết thúc failed |
| Gợi ý | level 1 → chủ đề | Một gợi ý mỗi lượt; retry cùng key không tăng count |
| Kết thúc | reason=abandoned → Attempt | Solved/failed/timeout do server xác định |
| Năng lực | learner_id → Beta theo theme | Khởi tạo Beta(1,1), nêu số quan sát |
| Dashboard | window → ProgressSummary | Chỉ real, không trộn synthetic |
| Retrain | trigger → TrainingRun | Admin, chỉ một job, thiếu mẫu trả rejected |

Cấp recommendation đồng thời tạo attempt active trong một transaction. started_at là lúc server cấp bài, deadline sau 300.000ms kể cả mất kết nối. Reload phục hồi attempt. Một nước hợp lệ sai line làm failed; nước bất hợp lệ chỉ là validation error. Đủ line thì solved_no_hint hoặc solved_with_hint. Terminal bất biến; replay key cũ trả kết quả cũ, thay payload cùng key trả 409.

solution_uci[0] là nước người học. Sau nước đúng, server áp dụng nước đối thủ kế tiếp rồi trả FEN/revision; lặp đến hết line. MVP chỉ một line chuẩn, không chấp nhận nhánh tương đương; UI thông báo giới hạn, TV2 lọc bài mơ hồ. Không gửi line ra client. MVP chỉ mở level 1 (chủ đề) trong contract v1. Assessment không hint.

Field chuẩn ở [contract](../../contracts/v1.json); [API](../architecture/API_SPECIFICATION.md) quy định transaction và lỗi.

Bảng/luồng trên là phần ChessMentor bổ sung. Giữ chức năng Chessany đã nhập: play/analysis/PGN/FEN/editor/archive/openings, gồm phân tích cả ván. Module mới gắn vào navigation hiện có. [Ba yêu cầu môn học](COURSE_REQUIREMENTS.md).
