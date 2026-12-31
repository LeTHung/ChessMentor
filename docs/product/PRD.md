# Yêu cầu sản phẩm

| ID | Ưu tiên và user story | Nghiệm thu |
|---|---|---|
| FR1 | Must: chọn hồ sơ để giữ lịch sử | ID giả danh và token local |
| FR2 | Must: biết năng lực đầu vào | 12 bài pretest cân bằng 3 chủ đề |
| FR3 | Must: luyện bài nhiều nước | Server kiểm tra, tự đáp đối thủ |
| FR4 | Must: xin trợ giúp | MVP mở một mức gợi ý chủ đề (`level=1`), khóa ở bài kiểm tra, không tính là tự giải đúng (miền `1..3` trong contract giữ cho mở rộng sau MVP) |
| FR5 | Must: ghi nhận hành vi | Event idempotent và timestamp server |
| FR6 | Must: nhận bài vừa sức | Probability + version hoặc fallback rõ; Mentor Card & Quick Replies đọc API (không chatbot LLM tự do); tự dừng Stockfish/Coach khi luyện/kiểm tra |
| FR7 | Must: học từ dữ liệu mới | TrainingRun, Validation Gate, rollback và Màn Quản trị ML |
| FR8 | Must: xem tiến bộ | Live View 3 chặng, vạch mục tiêu 70%, số mẫu, chủ đề, pre/post tách riêng (giữ `"Chưa làm"` thay vì 0) |
| FR9 | Must: đồng ý thu thập | Consent trước export; UC09 xóa hồ sơ cascade, ghi `deletion_tombstones` và loại khỏi lần train sau |
| EX1 | Could: chatbot Việt, sinh puzzle, đối thủ cá nhân hóa | Chỉ sau MVP |

Ghi chú ánh xạ: trong báo cáo cuối kỳ, FR1–FR7 (+ NỀN) gộp lại từ FR1–FR9 ở bảng trên (FR1+FR9 → Hồ sơ & quyền dữ liệu; FR4+FR5 → Gợi ý & tương tác).

NFR: Windows local; API p95 mục tiêu <500ms ngoài train, cần đo máy demo; retrain không chặn HTTP; SQLite transaction; retry không nhân đôi; seed tái lập. UI có loading/error, lựa chọn ô bằng bàn phím và không chỉ dùng màu để báo sai.

Thành công kỹ thuật: P1 end-to-end, audit đủ mẫu, không leakage. Chất lượng ML phải qua [gate](../ml/ML_CONTRACT.md). Tiến bộ người học cần [đánh giá](../ml/EVALUATION.md), không suy từ tỷ lệ đúng của bài hệ thống tự chọn.

Bảng/luồng trên là phần ChessMentor bổ sung. Giữ chức năng Chessany đã nhập: play/analysis/PGN/FEN/editor/archive/openings, gồm phân tích cả ván. Module mới gắn vào navigation hiện có. [Ba yêu cầu môn học](COURSE_REQUIREMENTS.md).
