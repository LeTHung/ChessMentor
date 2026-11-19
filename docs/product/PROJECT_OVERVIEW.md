# Tổng quan

Bài toán: người học cần bài chiến thuật phù hợp năng lực và điểm yếu; hệ thống dự đoán khả năng giải đúng không gợi ý trước khi làm bài. Stakeholder: sinh viên triển khai, giảng viên nghiệm thu và người tham gia có consent.

Kế hoạch chính 4 tuần; dự trù mỗi người khoảng 20 giờ/tuần, chuyên môn chưa biết; phân công đã gắn tên thành viên ở [ownership](../planning/MODULE_OWNERSHIP.md), cân lại sau pilot đầu tuần 2. Web local nhiều hồ sơ giả danh trên một máy, không phải dịch vụ Internet. MVP và ma trận ba tiêu chí + số mẫu nằm ở [README](../../README.md).

Có sẵn trong Chessany: bàn cờ, Stockfish, FEN/PGN, chơi/phân tích, archive. Cần adapter route/API/state riêng. Nhóm tự làm hồ sơ, puzzle, interaction, ML, retrain và dashboard. Đã nhập nguyên nền theo [audit](../architecture/UPSTREAM_AUDIT.md), mở rộng trực tiếp. Không gọi tăng depth Stockfish hoặc lưu lịch sử là học từ tương tác.
