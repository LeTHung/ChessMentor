# Kiểm tra bàn giao

Ngày 15/11/2026. Repo chỉ đặc tả, không có ứng dụng hoặc dữ liệu thật.

Đã chạy thành công `python scripts/check_docs.py`: cây bắt buộc, liên kết Markdown, 14 entity, 18 route và tham chiếu fixture. Đã chạy `python scripts/check_audit.py`: nhận fixture hợp lệ và từ chối thiếu train, synthetic, thiếu consent, sai nhãn/hint/thời gian, trùng exposure/group và feature âm. `python scripts/audit_dataset.py --help` chạy thành công.

Fixture kiểm thử do script tạo, không phải dữ liệu thật. Chưa chạy build/API/E2E/huấn luyện hoặc audit dataset thật vì chưa triển khai/thu dữ liệu. CI dùng hai script đầu; không gọi đây là kiểm thử sản phẩm/API implementation.
