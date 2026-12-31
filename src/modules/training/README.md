# Luyện giải bài cờ — bản tuần 1

Tại thư mục gốc, cài và chạy API trong một terminal:

```powershell
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Chạy `npm run dev -- --host 127.0.0.1` ở terminal thứ hai. Mở Vite và chọn **Luyện giải bài cờ** trong menu.

API thử nằm dưới `/api/demo/training`. GET phục hồi lượt gần nhất, POST /next cấp hoặc trả lại lượt đang mở, POST /{id}/moves nhận UCI và revision. Backend giữ lời giải, kiểm luật, tự đi nước đối thủ và ghi trạng thái vào `data/private/week1.sqlite`. Có thể đặt `CHESSMENTOR_DB` trỏ tới file SQLite khác để thử một phiên sạch.

Hồ sơ dùng một luồng thử chung trên máy local, với danh sách puzzle cố định thay cho API của Phong và Cường. Lượt ở đây là dữ liệu thử kỹ thuật. API tích hợp, consent và thu dữ liệu thực hiện cùng nhóm ở mốc tiếp theo.

Kho 100 bài dành cho smoke test lấy từ [Lichess Open Database, CC0](https://database.lichess.org/#puzzles). Importer bỏ nước mở đầu của đối thủ khỏi lời giải và áp dụng nước đó vào FEN hiển thị, kiểm tra mọi nước, lọc fork/pin/mate và thế trùng. Tái tạo mẫu từ bản export hiện tại bằng `python scripts/data/import_puzzles.py`. Kết quả có thể thay đổi khi bản export được cập nhật.

Mỗi lượt có 300 giây. Máy chủ kiểm tra thời hạn khi đọc lượt, gửi nước hoặc yêu cầu bài tiếp theo. Lượt quá hạn được lưu với trạng thái `timeout`.

Chạy `python -m unittest discover -s backend/tests` từ thư mục gốc để kiểm tra kho 100 bài, nước trái luật, tự đáp, gửi lặp, khôi phục, chuyển bài và hết giờ trên SQLite tạm.
