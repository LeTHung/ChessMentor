# Xử lý lỗi

Error envelope/status chuẩn tại [API](../architecture/API_SPECIFICATION.md), không duy trì enum bản sao. Mỗi request có request_id server, log JSON level/code/path/latency/model_version; không log token, name, solution hoặc payload dữ liệu thật. Bảo toàn stack ở log local chỉ khi đã lọc dữ liệu.

UI: 401 chọn lại profile; 403 không cho thao tác; 404 quay phiên; 409 reload revision hoặc tiếp bài sau terminal; 422 chỉ lỗi input, không đổi board; 429 chờ Retry-After; 503 DB_BUSY cho retry cùng key; 500 thông báo và mã request. Không tự retry 4xx. Network/5xx tối đa 3 lần 0.5/1/2s với cùng key; nếu chưa rõ kết quả GET attempt trước tạo thao tác mới.

Train lỗi ghi run failed/reason, không đổi active; artifact hash sai rollback/baseline. Thiếu catalog trả thông báo nạp bài, không sinh lời giải tùy tiện. Transaction rollback mọi event/profile nếu lưu attempt thất bại.
