# Đặc tả tính năng

| Chức năng | Input → output | Validation/edge case |
|---|---|---|
| Hồ sơ | display_name, consent → User/Profile | 1–40 ký tự, không yêu cầu tên thật; gán `experiment_group`/`pretest_form`; UC09 xóa hồ sơ cascade + `deletion_tombstones` |
| Đầu vào/Cuối kỳ | assessment_pre / assessment_post → 12 bài | 2 bộ đề đối ứng A/B lưu trong `assessment_sets` (4 fork/4 pin/4 mate mỗi bộ, đối hoán A↔B); dừng Stockfish/Coach, ẩn xác suất/Mentor Card, khóa hint 409 |
| Đề xuất | session_id → Recommendation + Puzzle public | Một attempt active/session; kho cạn 409; phân nhánh `personalized` (80/20 + `|p-0,65|`) vs `fixed` (dải độ khó cố định); ẩn `themes`/lời giải khi `active` |
| Luyện tập & Mentor | Mentor Card, Quick Replies, board | Tự dừng Stockfish/Coach; chỉ hiện xác suất & định hướng trước khi giải; mở khóa phản hồi + biến thiên Beta/Elo khi terminal; không dùng chatbot LLM nhập tự do |
| Nước đi | revision, uci → FEN mới | Bất hợp lệ 422; hợp lệ nhưng sai line kết thúc failed |
| Gợi ý | level 1 → chủ đề | Một gợi ý mỗi lượt; retry cùng key không tăng count; assessment trả 409 |
| Kết thúc | reason=abandoned → Attempt | Solved/failed/timeout do server xác định; đóng phiên (UC06) hiển thị tóm tắt cuối buổi |
| Năng lực | learner_id → Beta theo theme | Khởi tạo Beta(1,1), nêu số quan sát |
| Dashboard | window → ProgressSummary | Chỉ real, không trộn synthetic; Live View 3 chặng, vạch mục tiêu 70%, lọc ≤366 ngày, Pre/Post chưa làm hiển thị `"Chưa làm"` (null) thay vì 0 |
| Retrain & Quản trị ML | trigger → TrainingRun / ModelVersion | Admin, chỉ một job, thiếu mẫu trả rejected; Màn Quản trị ML theo dõi phiên bản, đối chứng Validation Gate và rollback |

Cấp recommendation đồng thời tạo attempt active trong một transaction. started_at là lúc server cấp bài, deadline sau 300.000ms kể cả mất kết nối. Reload phục hồi attempt. Một nước hợp lệ sai line làm failed; nước bất hợp lệ chỉ là validation error. Đủ line thì solved_no_hint hoặc solved_with_hint. Terminal bất biến; replay key cũ trả kết quả cũ, thay payload cùng key trả 409.

solution_uci[0] là nước người học. Sau nước đúng, server áp dụng nước đối thủ kế tiếp rồi trả FEN/revision; lặp đến hết line. MVP chỉ một line chuẩn, không chấp nhận nhánh tương đương; UI thông báo giới hạn, TV2 lọc bài mơ hồ. Không gửi line ra client. MVP chỉ mở level 1 (chủ đề) trong contract v1. Assessment không hint.

Field chuẩn ở [contract](../../contracts/v1.json); [API](../architecture/API_SPECIFICATION.md) quy định transaction và lỗi.

Bảng/luồng trên là phần ChessMentor bổ sung. Giữ chức năng Chessany đã nhập: play/analysis/PGN/FEN/editor/archive/openings, gồm phân tích cả ván. Module mới gắn vào navigation hiện có. [Ba yêu cầu môn học](COURSE_REQUIREMENTS.md).
