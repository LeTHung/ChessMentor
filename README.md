# ChessMentor — phát triển trực tiếp trên Chessany

**Dùng nguyên nền mã nguồn Chessany local, bổ sung khả năng học từ tương tác người dùng.** Ngày 19/11/2026 đã nhập 150 file được Git quản lý từ `../chessany`, commit `d98556f588706c3596b29e212bb3cfd978dfaa9d`. Giữ UI, bàn cờ, engine, chơi/phân tích, PGN/FEN, archive, openings và Android shell. Không xây lại ứng dụng từ đầu.

**Trạng thái TV2** Đã hoàn thiện phần TV2 (Lê Tiến Hưng): schema SQLite 17 bảng (WAL, FK, `busy_timeout`), kho 3.000 bài Lichess CC0 + 24 bài đối ứng A/B (`assessment_sets.json`), API `/api/v1/sessions*` & `/api/v1/attempts*` (`extra="forbid"`, idempotency, khóa `revision`, ẩn `themes`/lời giải khi `active`, gợi ý mức 1 ưu tiên chủ đề yếu, timeout 300s, hook `set_attempt_finalizer`), `src/shared/api/client.ts`, UI luyện tập (tự dừng Stockfish/Coach, Mentor Card, Quick Replies, nhập UCI bằng bàn phím, tóm tắt cuối buổi), export JSONL, `audit_dataset.py` và bộ test kiểm chứng TV2 (kèm đo độ trễ P95). Bản chạy riêng vẫn dùng hồ sơ mẫu; chưa tích hợp hồ sơ/đánh giá/tiến bộ của TV1, mô hình đề xuất/quản trị ML của TV3 và chưa có kết quả thực nghiệm với người học thật.

Thử chức năng **Luyện giải bài cờ** của TV2 theo [hướng dẫn chạy](src/modules/training/README.md).

## 1. Chuẩn bị

- Node.js 22 theo `.nvmrc`, kèm npm. Máy kiểm trước đó dùng Node 24.18.0/npm 12.0.1 và build thành công; chưa kiểm riêng Node 22.
- Trình duyệt hiện đại hỗ trợ WebAssembly, ví dụ Chrome hoặc Edge.
- Internet ở lần cài đầu để tải thư viện, Stockfish, bộ quân và âm thanh.
- Python 3.11+ chỉ cần nếu chạy script kiểm tài liệu/dataset; **không cần Python, database, tài khoản hoặc API key để chạy ứng dụng nền hiện tại**.

Kiểm tra Node/npm trong PowerShell:

```powershell
node --version
npm --version
```

## 2. Cài đặt và chạy lần đầu trên Windows

Mở PowerShell và vào đúng thư mục dự án:

```powershell
cd "ChessMentor"
npm ci
npm run dev -- --host 127.0.0.1
```

Nếu đặt dự án ở vị trí khác, thay đường dẫn ở lệnh `cd`. Thư mục đúng phải có `package.json` và `package-lock.json`.

`npm ci` cài dependency theo lockfile và chạy postinstall tải tài nguyên. Chờ hoàn tất trước khi chạy dev; lần đầu có thể mất vài phút. Mở URL ở dòng `Local` của terminal, thường là **http://127.0.0.1:5173/**. Giữ cửa sổ terminal mở trong lúc sử dụng.

Giao diện hiện vẫn có tên **Chessany** vì dự án giữ nguyên nền đã nhập. Đây là ứng dụng đang chạy từ thư mục ChessMentor. Không cần chạy đồng thời thư mục chessany gốc.

**Dừng server:** nhấn `Ctrl+C` trong terminal; nếu Windows hỏi kết thúc batch job thì xác nhận `Y`.

### Những lần chạy sau

```powershell
cd "E:\DocumentPTIT\Nam4Ki1\HTThongMinh\duan\ChessMentor"
npm run dev -- --host 127.0.0.1
```

Hoặc nhấp đúp [Chay-ChessMentor.cmd](Chay-ChessMentor.cmd), rồi tự mở URL terminal hiển thị. File này chỉ khởi động dev server, không tự cài dependency hay mở trình duyệt. Không cần chạy lại `npm ci` mỗi lần; chạy lại khi vừa lấy dự án về hoặc dependency/lockfile thay đổi.

Nếu cổng 5173 đang dùng, chọn cổng khác:

```powershell
npm run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

Khi đó mở **http://127.0.0.1:5174/**. Với lệnh mặc định, Vite có thể tự chọn cổng kế tiếp; luôn dùng URL thực tế được in ra.

## 3. Cách sử dụng

Mở menu bên trái để chuyển chức năng; nếu menu đang thu gọn, bấm nút menu ở đầu trang. Các tên nút dưới đây theo mã giao diện hiện tại.

### Chơi với máy — Play Chess

1. Chọn **Play Chess** trong menu.
2. Chọn mức **Difficulty**; bật/tắt **Coach** nếu muốn được nhắc lỗi khi chơi.
3. Bấm **Play as White** hoặc **Play as Black** để bắt đầu.
4. Kéo quân tới ô đích, hoặc nhấp quân rồi nhấp ô đích. Chờ Stockfish trả nước.
5. Dùng **Undo** để lùi nước, **Flip** để xoay bàn cờ, **Resign** để đầu hàng hoặc **New game** để về thiết lập ván mới.
6. Khi Coach tạm dừng để giải thích, chọn **Continue** để tiếp tục hoặc **Take back** để đi lại. Dùng nút lưu trong danh sách nước đi để đưa ván vào kho.

Sau khi kết thúc, có thể chọn **Rematch**, **Switch sides** hoặc **Analyze this game**.

### Phân tích ván — Analyze Game

1. Chọn **Analyze Game** → tab **PGN**.
2. Dán nội dung PGN rồi bấm **Load PGN**, hoặc chọn **Choose PGN file**. Muốn thử nhanh, bấm **Example** để nạp ván mẫu có sẵn.
3. Dùng nút `‹` / `›` hoặc danh sách nước đi để xem từng vị trí và đánh giá của engine.
4. Chạy **Quick analysis** để phân tích nhanh hoặc **Deep analysis** để phân tích sâu hơn; thời gian tùy máy và độ dài ván.
5. Xem **Report** / **Open full report** khi có kết quả. Ván phân tích được ghi vào archive khi báo cáo hoàn tất.

PGN là văn bản mô tả cả ván và các nước đi; FEN mô tả một vị trí bàn cờ. Tab **Lichess** và **Chess.com** lấy ván từ dịch vụ ngoài nên cần Internet; có thể dùng PGN/file/Example để thử mà không phụ thuộc các dịch vụ này.

### Tạo thế cờ — Board Editor và Analysis Board

1. Chọn **Board Editor**, chọn quân trên bảng quân rồi đặt vào ô muốn chỉnh.
2. Chọn bên đến lượt; dùng **Start position** để về thế xuất phát hoặc **Clear** để xóa các quân.
3. Khi vị trí hợp lệ, bấm **Analyze** để mở bàn phân tích tự do, hoặc **Play from here** để chuyển sang chơi từ vị trí đó.

**Analysis Board** được mở qua nút **Analyze** từ Editor/Openings; hiện không phải mục menu độc lập. Ở chế độ này có thể đi cả hai bên và xem các biến engine gợi ý.

### Xem ván đã lưu — Games Archive

Chọn **Games Archive** để xem các ván đã lưu. Bấm **Analyze** để mở lại hoặc **Delete** để xóa ván. Nếu kho rỗng, hãy lưu một ván từ Play Chess hoặc hoàn tất báo cáo trong Analyze Game trước.

Kho ván lưu trong **localStorage của trình duyệt**, chưa có đồng bộ tài khoản/backend. Đổi trình duyệt, đổi host/cổng (ví dụ localhost sang 127.0.0.1 hoặc 5173 sang 5174) sẽ dùng kho riêng. Xóa dữ liệu trang hoặc dùng chế độ riêng tư có thể làm mất ván đã lưu; giữ bản PGN riêng cho ván quan trọng.

### Khai cuộc và tùy chỉnh

- **Openings:** chọn khai cuộc, xem các nước rồi bấm **Analyze** hoặc **Play from here**.
- **Settings:** điều chỉnh giao diện, bàn cờ, bộ quân, âm thanh và các tùy chọn được hiển thị.

Luồng thử nhanh: **Play Chess → đi vài nước → lưu ván → Games Archive → Analyze**. Có thể thử riêng **Analyze Game → Example → Quick analysis** và **Board Editor → Analyze** để kiểm tra các chức năng nền.

## 4. Build và xem bản build

```powershell
npm run build
npm run preview -- --host 127.0.0.1
```

`build` kiểm TypeScript và tạo thư mục `dist/`; `preview` phục vụ bản build, thường tại **http://127.0.0.1:4173/**. Mở URL terminal in ra. Sau khi sửa mã, build lại trước khi preview. Không mở trực tiếp `dist/index.html` bằng nhấp đúp; dùng server để tải module/engine đúng cách.

Bản preview là môi trường kiểm tra local. Android shell được giữ trong repo nhưng hướng dẫn này chỉ áp dụng web; chưa nghiệm thu build Android/iOS.

## 5. Lỗi thường gặp

| Hiện tượng                                 | Cách xử lý                                                                                          |
| ------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| Không nhận lệnh node/npm                   | Cài Node.js, mở lại terminal rồi kiểm `node --version` và `npm --version`.                          |
| PowerShell báo npm.ps1 không được chạy     | Dùng `npm.cmd ci` / `npm.cmd run dev -- --host 127.0.0.1`, hoặc chạy lệnh npm trong Command Prompt. |
| Không tìm thấy package.json                | `cd` vào đúng thư mục ChessMentor trước khi chạy npm.                                               |
| Không mở được trang                        | Kiểm terminal còn chạy, dùng đúng URL/cổng Vite in ra; không đóng terminal khi đang dùng app.       |
| Cổng bị chiếm                              | Chạy với `--port 5174 --strictPort` như trên, hoặc chọn cổng trống khác.                            |
| Engine không sẵn sàng, thiếu quân/âm thanh | Kiểm Internet, chạy lại các lệnh tải bên dưới rồi tải lại trang.                                    |
| Không thấy ván đã lưu                      | Dùng đúng trình duyệt và cùng host/cổng đã lưu; xem lưu ý localStorage.                             |
| Không có màn training/dashboard học viên   | Các module ChessMentor mới chưa triển khai; hiện chỉ có chức năng nền Chessany.                     |

Tải lại tài nguyên bị thiếu:

```powershell
npm run engines:fetch
npm run pieces:fetch
npm run sounds:fetch
```

Kiểm log tải từng file: script engine có thể chỉ cảnh báo lỗi tải mà không làm lệnh cài thất bại. `npm run build` thành công cũng chưa chứng minh engine hoạt động trong trình duyệt.

Lần cài đã kiểm báo 23 vulnerabilities ở dependency tree upstream; nhóm chưa nâng cấp lockfile. Không dùng `npm audit fix --force` như một bước cài bắt buộc vì có thể thay dependency gây lỗi nền; xử lý nâng cấp qua task/review riêng. Chi tiết kiểm tra và giới hạn tại [VALIDATION](docs/quality/VALIDATION.md).

## 6. Kiểm tra tài liệu và phần đang phát triển

Các lệnh sau dùng Python, chạy tại thư mục gốc:

```powershell
python scripts/check_docs.py
python scripts/check_audit.py
python scripts/audit_dataset.py --help
```

Hai lệnh đầu kiểm đặc tả/fixture, không chứng minh API hoặc ML đã hoạt động. Khi có dữ liệu tương tác thật mới chạy audit với đường dẫn dataset tương ứng; không cần dataset để chơi/phân tích hiện tại.

**Chưa triển khai:** hồ sơ/consent học viên, assessment, puzzle training, dashboard tiến bộ, FastAPI/SQLite, telemetry và mô hình học từ tương tác/retrain. Vì vậy chưa có bước đăng nhập, tạo database, cấu hình `.env` hay chạy backend trong hướng dẫn sử dụng hiện tại. Mỗi người làm giao diện, API và kiểm thử cho chức năng mình. Phạm vi là MVP huấn luyện viên 4 tuần.

## Ba yêu cầu của thầy là tiêu chí bắt buộc

| Yêu cầu                                                      | Phần nhóm bổ sung trên Chessany                                                                | Bằng chứng nghiệm thu                                                                 |
| ------------------------------------------------------------ | ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Kết nối người dùng với AI/học máy để đạt mục tiêu có ý nghĩa | Dự đoán xác suất giải đúng không gợi ý; chọn bài vừa sức theo điểm yếu để luyện chiến thuật    | UI có xác suất/lý do; so pre/post trên bài mới tương đương                            |
| Trí thông minh phát triển, cải thiện theo thời gian          | Huấn luyện lại Logistic Regression từ dữ liệu mới; kiểm định trước kích hoạt, có rollback      | Model v1/v2, dataset hash, TrainingRun; frozen vs updated trên cùng holdout tương lai |
| Trí thông minh cải thiện bằng cách quan sát tương tác        | Ghi nước đi, kết quả, gợi ý, thời lượng; tạo nhãn server và lịch sử trước attempt làm features | Truy vết interaction → attempt → snapshot → training run → model → recommendation     |

Stockfish/Coach có sẵn hỗ trợ chơi và phân tích; riêng chúng chưa chứng minh hệ thống học từ người dùng. Lưu lịch sử hoặc tăng depth chưa đủ. Phần học và bằng chứng ba tiêu chí phải được nhóm triển khai, không đánh dấu hoàn thành chỉ vì đã nhập nền. Xem [ma trận môn học](docs/product/COURSE_REQUIREMENTS.md).

## Quy trình làm việc nhóm

Nhánh tích hợp là **dev**. Tạo nhánh công việc từ dev mới nhất và mở mọi PR công việc vào **dev**. Chỉ mở PR **dev → main** khi bản hoàn chỉnh đã được kiểm thử, nghiệm thu và cả nhóm duyệt. main giữ bản ổn định; không push trực tiếp vào main.

```powershell
git fetch origin
git switch dev
git pull --ff-only origin dev
git switch -c feat/TV2-T06-training-ui
```

Tên nhánh trên là ví dụ; thay theo thành viên/task. Khi mở PR trên GitHub, kiểm tra **base: dev**. Xem đầy đủ [quy tắc Git và review](docs/development/GIT_WORKFLOW.md).

## Phân công lại — 4 tuần

| Thành viên            | Trách nhiệm trên nền đã nhập                                                                         | Reviewer                                     |
| --------------------- | ---------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| TV1 — Trần Nhựt Phong | Đánh giá và tiến bộ: hồ sơ, pre/posttest, báo cáo tiến bộ | TV2 — Lê Tiến Hưng                           |
| TV2 — Lê Tiến Hưng    | Luyện giải bài: kho puzzle, bàn cờ, một gợi ý, lưu và export lượt | TV3 — Khổng Phú Cường; TV1 review API public |
| TV3 — Khổng Phú Cường | Đề xuất: baseline, Logistic Regression, cập nhật thủ công và đánh giá mô hình | TV1 — Trần Nhựt Phong; TV2 review dữ liệu    |

P0 ngày 1–3: kiểm nền/contract/adapter; P1 ngày 4–7: mở bài → trả lời → lưu attempt → bài tiếp; P2 tuần 2: pilot/thu thật/baseline; P3 tuần 3: retrain và cá nhân hóa; P4 tuần 4: đánh giá khóa/demo/báo cáo. Dự trù 20 giờ/người/tuần, mỗi người tuyển khoảng 10 người. [Backlog](docs/planning/TASK_BREAKDOWN.md) ghi đầu ra và nghiệm thu.

Mục tiêu dữ liệu: 30 người × 4 buổi × 15 bài = 1.800 attempt thô, ≥1.500 hợp lệ; dự kiến train/validation/test 1.050/225/225. Chưa có dữ liệu. Kho ≥3.000 puzzle hợp lệ không thay thế tương tác có nhãn; số mẫu cần xác nhận riêng với thầy.

## Nguồn nền

[README gốc](docs/upstream/chessany/README.md) và notices giữ nguyên; [manifest](docs/upstream/chessany/import-manifest.json) ghi SHA256/đường dẫn từng file nhập. Nhập snapshot vào repo ChessMentor hiện tại, giữ lịch sử `.git` và tài liệu nhóm. Không sao chép node_modules/dist/log/file sinh hoặc launcher trỏ cứng repo cũ. Workflow deploy/release và cấu hình launcher upstream lưu nguyên ở docs/upstream/chessany/, không tự kích hoạt. Chi tiết [audit nền](docs/architecture/UPSTREAM_AUDIT.md).

## Tài liệu

- [Tổng quan](docs/product/PROJECT_OVERVIEW.md), [PRD](docs/product/PRD.md), [tính năng](docs/product/FEATURE_SPEC.md), [luồng](docs/product/USER_FLOWS.md).
- [Kiến trúc](docs/architecture/SYSTEM_ARCHITECTURE.md), [module](docs/architecture/MODULE_DESIGN.md), [DB](docs/architecture/DATABASE_SCHEMA.md), [API](docs/architecture/API_SPECIFICATION.md), [ADR](docs/architecture/ARCHITECTURE_DECISIONS.md), [audit nền](docs/architecture/UPSTREAM_AUDIT.md).
- [Kế hoạch](docs/planning/IMPLEMENTATION_PLAN.md), [backlog và ba ngày đầu](docs/planning/TASK_BREAKDOWN.md), [ownership](docs/planning/MODULE_OWNERSHIP.md), [dependency](docs/planning/DEPENDENCY_MAP.md).
- [Dữ liệu](docs/ml/DATA_PLAN.md), [ML](docs/ml/ML_CONTRACT.md), [đánh giá/demo](docs/ml/EVALUATION.md), [contract chuẩn](contracts/v1.json).
- [Nghiệm thu](docs/quality/ACCEPTANCE_CRITERIA.md), [DoD](docs/quality/DEFINITION_OF_DONE.md), [rủi ro/câu hỏi](docs/quality/KNOWN_ISSUES.md), [kiểm tra thực tế](docs/quality/VALIDATION.md).
- [Cấu trúc](docs/development/PROJECT_STRUCTURE.md), [coding](docs/development/CODING_STANDARDS.md), [lỗi](docs/development/ERROR_HANDLING.md), [test](docs/development/TESTING_STRATEGY.md), [Git](docs/development/GIT_WORKFLOW.md).
- [Agent workflow](docs/agent/WORKFLOW.md), [review](docs/agent/CODE_REVIEW.md), [context](docs/agent/CONTEXT_GUIDE.md). Đọc AGENTS.md trước khi sửa.
