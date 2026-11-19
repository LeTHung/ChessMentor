# Luồng người dùng

1. Mở web → consent → tạo/chọn hồ sơ → token local → assessment_pre. Không consent: chỉ khám phá, không export vào train.
2. Pretest 12 bài → gửi UCI → server đáp → kết quả → bài tiếp; hết bộ đề đóng phiên và hiện hồ sơ với số mẫu.
3. Practice → cấp recommendation/attempt → trả lời/hint → kết quả → bài tiếp. Thoát gọi abandoned; reload phục hồi board/revision/deadline.
4. Hint tăng 1/2/3: chủ đề/ô quân/nước. Dù giải hết, nhãn không gợi ý bằng 0.
5. Dashboard lọc thời gian/chủ đề: tỷ lệ đúng không hint, median duration/hints, pre/post tách riêng; rỗng hiện hướng dẫn.
6. Mạng lỗi: khóa gửi song song, retry cùng key; 409 reload attempt, 422 giữ board và báo lý do. Model thiếu dùng baseline và hiển thị fallback.
7. Sau đủ buổi làm posttest trên bài mới tương đương. Không tuyên bố cải thiện từ thay đổi độ khó bài luyện.

[Tính năng](FEATURE_SPEC.md), [lỗi](../development/ERROR_HANDLING.md).

Bảng/luồng trên là phần ChessMentor bổ sung. Giữ chức năng Chessany đã nhập: play/analysis/PGN/FEN/editor/archive/openings, gồm phân tích cả ván. Module mới gắn vào navigation hiện có. [Ba yêu cầu môn học](COURSE_REQUIREMENTS.md).
