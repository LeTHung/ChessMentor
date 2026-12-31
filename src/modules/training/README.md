# TV2 - Luyện giải chiến thuật

## Chạy thử trên máy cá nhân

Từ thư mục gốc chạy `python -m pip install -r backend/requirements.txt` rồi `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`. Trong terminal khác chạy `npm ci`, sau đó `npm run dev -- --host 127.0.0.1`. Chọn **Luyện giải bài cờ**.

Bản chạy riêng dùng một hồ sơ mẫu chung, chọn bài theo thứ tự cố định và lưu dữ liệu synthetic vào `data/private/training-v1.sqlite`. Chỉ chạy trên localhost. Không dùng file SQLite của tuần 1 hoặc trỏ bản demo vào dữ liệu người học thật. Lịch sử tuần 1 vẫn nằm trong file cũ.

1. Mở bài, xin gợi ý rồi tải lại. Bàn cờ, gợi ý và thời gian còn lại phải được giữ nguyên.
2. Bỏ bài và nhận bài tiếp theo. Thử bài nhiều nước, kiểm tra nước đáp và kết quả cuối cùng.
3. Đợi hết 300 giây. Máy chủ xác nhận timeout khi nhận yêu cầu tiếp theo. Chỉ tự giải đúng khi chưa dùng gợi ý và chưa hết hạn mới có nhãn 1.
4. Chạy `python -m unittest discover -s backend/tests`, `python scripts/check_audit.py`, `python scripts/check_docs.py` và `npm run build`.

## Ghép với thành viên khác

- TV1 cung cấp mã phiên và token hồ sơ. Dùng `<TrainingScreen source={sessionSource(token, sessionId, isAssessment, { learnerLabel, sessionTarget, mentorSummary })} />`. `GET /api/v1/sessions/{id}` khôi phục `active_attempt`. `POST /api/v1/sessions/{id}/recommendations` trả attempt và puzzle công khai của TV3. Máy chủ quyết định quyền gợi ý theo chế độ phiên.
- Khi tích hợp backend, gọi `init_db()` từ `backend.app.storage` (schema 17 bảng SQLite, WAL, `foreign_keys=ON`, `busy_timeout=10000`, seed `puzzles.json` và 24 bài đối ứng `assessment_sets.json`), gắn `register_error_handlers(app)`, và mount cả `sessions.router` lẫn `attempts.router` (tùy chọn đăng ký `set_attempt_finalizer(fn)` để cập nhật Elo/Beta trong cùng transaction). Không gắn route `/api/demo/training*` vào máy chủ thu dữ liệu.
- Frontend dùng chung API client tại `src/shared/api/client.ts` (re-export kiểu từ `contracts/types.ts`, tái sử dụng `Idempotency-Key` khi retry lỗi mạng/5xx tối đa 3 lần, không retry 4xx).
- `TrainingScreen` tự dừng Stockfish/Coach khi mở, ẩn `themes`/lời giải khi `active`, hiển thị Mentor Card, xác suất dự đoán, Quick Replies (không LLM), hỗ trợ nhập nước bằng bàn phím (UCI), mở khóa phản hồi + lời giải sau terminal và hiển thị tóm tắt cuối buổi khi kết thúc phiên.
- Các yêu cầu ghi dùng `Idempotency-Key` và Pydantic `extra="forbid"`. API chặn nước trái luật (422), revision cũ (409), gợi ý lần hai (409), `level != 1` (422), truy cập sai hồ sơ (403) và gợi ý trong bài kiểm tra (409). Gợi ý mức 1 tự ưu tiên chủ đề có trung bình hậu nghiệm Beta yếu nhất trong bài đa chủ đề. Sự kiện `focus`/`blur` chỉ ghi trong phiên luyện có đồng ý.

## Kho bài và dữ liệu

Kho 3.000 bài từ [Lichess CC0](https://database.lichess.org/#puzzles) có 1.000 bài cho mỗi nhóm chính `fork`, `pin`, `mate`. Tách riêng **24 bài đối ứng A/B** vào `backend/app/assessment_sets.json` (12 Form A + 12 Form B, 4 fork/4 pin/4 mate mỗi bộ, `position_group` không trùng nhau, chênh Elo TB 1,2 điểm). Bản demo luyện tập tự động loại trừ các bài thuộc `assessment_sets`.

- Tạo lại toàn bộ kho và bộ đề A/B: `python scripts/data/import_puzzles.py --count 3000`.
- Chỉ tạo lại `assessment_sets.json` từ `puzzles.json` hiện có: `python scripts/data/import_puzzles.py --assessment-only`.

Chỉ chạy lệnh sau với DB tích hợp, có mốc UTC chốt trước khi xem kết quả. Ví dụ minh họa:

```powershell
python -m scripts.export_training data/private/chessmentor.sqlite pilot01 --validation 2026-10-15T00:00:00Z --test 2026-10-20T00:00:00Z --cutoff 2026-10-25T00:00:00Z
python scripts/audit_dataset.py data/private/pilot01/attempts.jsonl --minimum-train 1000
```

Chỉ xuất lần gặp đầu, nguồn real, phiên practice, có đồng ý lúc bắt đầu và lúc xuất, đã kết thúc trước hoặc đúng cutoff. Dùng snapshot do TV3 lưu khi cấp bài. Kiểm tra thứ tự thời gian, loại nhóm thế cờ xuất hiện ở tập sau và từ chối xuất nếu thiếu một trong ba tập. Kiểm tra cấu trúc khi xuất không thay thế kiểm tra đủ 1.000 mẫu train hoặc rà lịch sử tính đặc trưng. Mỗi lần dùng tên phiên bản mới. Giữ JSONL và manifest trong thư mục riêng, không đưa lên Git.
