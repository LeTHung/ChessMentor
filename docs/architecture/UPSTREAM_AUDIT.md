# Audit nền và quyền sử dụng

Đã đọc local ngày 15/11/2026: README.md, package.json, src/store.ts, src/engines/Engine.ts, registry.ts, scripts/fetch-engines.mjs và danh sách src, commit d98556f588706c3596b29e212bb3cfd978dfaa9d. Giữ nguyên Chay-Chessany.cmd chưa track; không chạy build upstream vì không sửa sản phẩm.

| Thành phần | Quan sát | Xử lý |
|---|---|---|
| Chessany | README ghi application code proprietary to Altor Studio | Không copy vào repo mới; xin quyền sửa/demo/phân phối hoặc tự viết UI |
| chess.js | Local 1.4.0, BSD-2-Clause | Giữ license/notice khi phân phối |
| chessground | Local 9.2.1; upstream GPL-3.0 | Kiểm tra LICENSE phiên bản dùng và nghĩa vụ phân phối frontend |
| Stockfish.js | Script tải 18.0.8; README ghi GPLv3 | Lưu nguồn tương ứng/notices khi phân phối binary; tải install không tự miễn nghĩa vụ |
| React/Vite/TS/Zustand | package.json xác nhận stack | Pin và audit license từng package khi triển khai |
| Piece/sound/font | Có script tải riêng | Chưa audit từng asset, chưa đưa vào deliverable |

Nguồn: [Chessany](https://github.com/altorstudio/chessany), [chessground LICENSE](https://github.com/lichess-org/chessground/blob/master/LICENSE), [Stockfish license](https://github.com/official-stockfish/Stockfish/blob/master/Copying.txt), [Lichess](https://database.lichess.org/#puzzles). Kiểm tra lại bản cụ thể khi phát hành; chưa xác nhận quyền cho toàn bộ ứng dụng.

Ngày 2 TV2 điều phối quyết định: có phép thì route luyện mới, giữ store/engine hiện có; chưa có phép thì frontend React + chess.js tự viết với asset tự tạo. Backend/ML/contracts không đổi. Không để phụ thuộc quyền làm chặn luồng P1.
