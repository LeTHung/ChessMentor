# TV2 - Luyện giải chiến thuật

## Chạy thử trên máy cá nhân

Từ thư mục gốc chạy `python -m pip install -r backend/requirements.txt` rồi `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`. Trong terminal khác chạy `npm ci`, sau đó `npm run dev -- --host 127.0.0.1`. Chọn **Luyện giải bài cờ**.

Bản chạy riêng dùng một hồ sơ mẫu chung, chọn bài theo thứ tự cố định và lưu dữ liệu synthetic vào `data/private/training-v1.sqlite`. Chỉ chạy trên localhost. Không dùng file SQLite của tuần 1 hoặc trỏ bản demo vào dữ liệu người học thật. Lịch sử tuần 1 vẫn nằm trong file cũ.

1. Mở bài, xin gợi ý rồi tải lại. Bàn cờ, gợi ý và thời gian còn lại phải được giữ nguyên.
2. Bỏ bài và nhận bài tiếp theo. Thử bài nhiều nước, kiểm tra nước đáp và kết quả cuối cùng.
3. Đợi hết 300 giây. Máy chủ xác nhận timeout khi nhận yêu cầu tiếp theo. Chỉ tự giải đúng khi chưa dùng gợi ý và chưa hết hạn mới có nhãn 1.
4. Chạy `python -m unittest discover -s backend/tests`, `python scripts/check_audit.py`, `python scripts/check_docs.py` và `npm run build`.

## Ghép với thành viên khác

- TV1 cung cấp mã phiên và token hồ sơ. Dùng `<TrainingScreen source={sessionSource(token, sessionId, isAssessment)} />`. GET /api/v1/sessions/{id} khôi phục active_attempt. POST /api/v1/sessions/{id}/recommendations trả attempt và puzzle công khai của TV3. Máy chủ quyết định quyền gợi ý theo chế độ phiên.
- Khi tích hợp, dùng `app.include_router(router)` và `app.add_exception_handler(ApiError, api_error_handler)` từ backend.app.attempts, thay thế các route attempts trùng chức năng. Không gắn route demo vào máy chủ thu dữ liệu. Đặt CHESSMENTOR_DB theo đường dẫn SQLite dùng chung với schema trong backend/app/db. Phần cập nhật hồ sơ và mô hình thuộc các module khác.
- Các yêu cầu ghi dùng Idempotency-Key. Gửi lại đúng khóa và nội dung để nhận lại phản hồi. API chặn nước trái luật, revision cũ, gợi ý lần hai, truy cập sai hồ sơ và gợi ý trong bài kiểm tra. Sự kiện focus/blur chỉ ghi trong phiên luyện có đồng ý. Dữ liệu nghiệp vụ nước đi, gợi ý và kết quả lưu riêng với dữ liệu xuất nghiên cứu.

## Kho bài và dữ liệu

Kho 3.000 bài từ [Lichess CC0](https://database.lichess.org/#puzzles) có 1.000 bài cho mỗi nhóm chính fork, pin, mate. Một bài có thể có nhiều nhãn. Bộ nhập kiểm tra toàn bộ chuỗi, áp dụng nước dẫn nhập, loại trùng thế và trùng ván. Để tạo lại từ nguồn mới chạy `python scripts/data/import_puzzles.py --count 3000`. Lệnh thay kho và manifest. SHA256 trong manifest tính trên JSON đầu ra với xuống dòng LF. Dùng DB demo mới khi thay kho.

Chỉ chạy lệnh sau với DB tích hợp, có mốc UTC chốt trước khi xem kết quả. Ví dụ minh họa:

```powershell
python -m scripts.export_training data/private/chessmentor.sqlite pilot01 --validation 2026-10-15T00:00:00Z --test 2026-10-20T00:00:00Z --cutoff 2026-10-25T00:00:00Z
python scripts/audit_dataset.py data/private/pilot01/attempts.jsonl --minimum-train 1000
```

Chỉ xuất lần gặp đầu, nguồn real, phiên practice, có đồng ý lúc bắt đầu và lúc xuất, đã kết thúc trước hoặc đúng cutoff. Dùng snapshot do TV3 lưu khi cấp bài. Kiểm tra thứ tự thời gian, loại nhóm thế cờ xuất hiện ở tập sau và từ chối xuất nếu thiếu một trong ba tập. Kiểm tra cấu trúc khi xuất không thay thế kiểm tra đủ 1.000 mẫu train hoặc rà lịch sử tính đặc trưng. Mỗi lần dùng tên phiên bản mới. Giữ JSONL và manifest trong thư mục riêng, không đưa lên Git.
