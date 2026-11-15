# Rủi ro và câu hỏi cần chốt

## Năm rủi ro chính

| Rủi ro | Dấu hiệu | Owner/giảm thiểu |
|---|---|---|
| Quyền Chessany/asset chưa rõ | Không có phép reuse bằng văn bản | TV2 chốt ngày2; frontend tự viết, không copy mã |
| Thiếu tương tác thật/ít đa dạng | Pilot bỏ buổi, count sau lọc thấp | Cả ba tuyển30–36 người, thu bù; báo giới hạn, không nhân bản |
| Leakage hoặc split trùng | Metrics quá tốt, FEN/group xuất hiện chéo | TV3 audit group/time, replay feature; TV2 review |
| Ghép trễ/đổi contract | UI mock lệch API | TV2 contract PR, P1 cuối tuần 1, CI và handoff mỗi phase |
| Không đủ bằng chứng cải thiện | Updated tệ, CI rộng, pre/post thiên lệch | TV3 gate reject, báo null result; TV1 kiểm đề tương đương |

## Chưa triển khai/giới hạn

Repo chỉ docs/DSL/fixture và script audit; không app, DB migration, OpenAPI runtime hoặc model thật. Một line lời giải có thể từ chối nước tốt tương đương. Auth local không dùng Internet. Audit script không tự chứng minh SQL cutoff hoặc hợp lệ FEN. Pattern dedup gần trùng chưa bắt mọi đối xứng. Không có giấy phép phát hành chung cho tài liệu mới được tự chọn thay chủ repo; quyền upstream hoàn toàn riêng.

## Cần giảng viên/nhóm xác nhận

1. “1.000 dataset” là mẫu hay bộ? Tổng hay riêng train? Có bắt buộc real, được dùng synthetic ở phần nào?
2. Có chấp nhận mục tiêu LR dự đoán solve-no-hint + retrain, thay vì ML đánh cờ không? Cách minh chứng ba tiêu chí?
3. Nhóm có xin được quyền Chessany? Nếu không, đồng ý frontend tự viết và bỏ asset chưa audit?
4. Thời hạn đã chốt 4 tuần; nhóm cần cân đối dự trù khoảng 20h/người/tuần và khả năng tuyển 30 người từ tuần 1. Ngày bắt đầu/ngày nộp cụ thể chưa được cung cấp.
5. Ai duyệt consent, thời hạn lưu dữ liệu (đề xuất xóa90 ngày sau chấm), quyền rút/xóa và quy định với người chưa thành niên?
6. Chốt ngưỡng gate, chủ đề fork/pin/mate, thời gian300s và thiết kế pre/post sau pilot trước mở test.

Các giả định là đề xuất cần xác nhận, không phải quyết định đã được giảng viên phê duyệt.
