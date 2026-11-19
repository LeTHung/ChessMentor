# Kiểm tra bàn giao

## Đợt nhập nền — 19/11/2026

Đã nhập 150 file tracked từ Chessany commit d98556f588706c3596b29e212bb3cfd978dfaa9d vào ChessMentor. Đối chiếu SHA256 xác nhận cả 150 file đích khớp manifest và nguồn local; không sửa mã ứng dụng upstream. Git nguồn vẫn chỉ có Chay-Chessany.cmd untracked như trước. Repo đích trước task sạch. Không commit/push trong đợt này.

| Check đã thực hiện | Kết quả thực tế |
|---|---|
| npm ci | Exit 0; cài 479 packages, tải 4 file engine, 72 SVG quân và 8 âm thanh bổ sung |
| npm run build | Exit 0; tsc -b và Vite 5.4.21 build 121 modules thành công |
| npm run dev -- --host 127.0.0.1 --port 5174 --strictPort | Vite ready trên 127.0.0.1:5174; cổng riêng để không ảnh hưởng app nguồn |
| HTTP local | 200 cho HTML, src/main.tsx, cả 4 file engine, quân wK cburnett, âm thanh board Move; WASM đúng magic bytes |
| python scripts/check_docs.py | PASS cây/link Markdown, 14 entities, 18 routes, fixture và dependency backlog |
| python scripts/check_audit.py | PASS fixture hợp lệ; reject thiếu train, source/consent/label/hint/time sai, trùng exposure/group, feature không hợp lệ |
| python scripts/audit_dataset.py --help | Exit 0, hiển thị CLI |
| git diff --check | Exit 0, không lỗi whitespace; Git có thông báo chuẩn hóa LF/CRLF |
| Đối chiếu contracts với HEAD | git diff rỗng; v1.json/types.ts/examples.json cùng nội dung sau chuẩn hóa newline Windows |

Máy kiểm dùng Node 24.18.0, npm 12.0.1; .nvmrc upstream giữ 22, chưa chạy riêng Node 22. Check SHA256 ban đầu dùng raw bytes với git show phát hiện CRLF checkout khác LF Git ở contract; kiểm lại nội dung chuẩn hóa newline và git diff xác nhận contract không đổi.

## Giới hạn chưa nghiệm thu

- Trình duyệt tự động trả lỗi “The browser access host is unavailable”; chưa kiểm trực quan, thao tác nước đi, UCI handshake/đối thủ trả nước, navigation hoặc E2E. HTTP 200/build không thay runtime smoke. TV1 thực hiện các case nền play/analysis/PGN/FEN/editor/archive/openings và TV2 review.
- npm ci báo 23 vulnerabilities (6 moderate, 13 high, 4 critical) trong dependency tree upstream; chưa phân tích khả năng khai thác/runtime. Giữ nguyên lockfile để bảo toàn nền; TV1 xử lý nâng cấp trong task riêng, TV2 review regression. npm 12 cũng báo chặn install script esbuild/sharp; build web vẫn thành công, chưa kiểm tác vụ tạo icon/native.
- Chưa build Android/iOS, chưa deploy hoặc bật workflow phát hành upstream. Có Android shell trong mã nguồn không đồng nghĩa mobile đã được nghiệm thu.
- Backend/API/migration, UI học viên/training mới, model học tương tác và retrain chưa triển khai. Chưa có dữ liệu thật, model, frozen-vs-updated hay pre/post; chưa thể tuyên bố đủ ba tiêu chí môn học.
- Fixture audit là dữ liệu kiểm thử, không tính vào mẫu thật. Check docs không thay kiểm API hoặc bằng chứng cải thiện ML.

## File và reviewer bàn giao

Mã nền: src/{components,screens,engines,game,...}, App/nav/store, public/assets/icons/android, package/lock/config và script upstream; danh sách đầy đủ ở [manifest](../upstream/chessany/import-manifest.json). File tích hợp: .gitignore, AGENTS.md, Chay-ChessMentor.cmd, scripts/check_docs.py (bỏ quét dependency/file sinh sau npm ci). Tài liệu: README, audit/kiến trúc/cấu trúc, product/COURSE_REQUIREMENTS, ownership/backlog/lịch/dependency, acceptance/known issues/testing và context guide. Contract v1 không đổi.

Reviewer đề xuất: TV2 Lê Tiến Hưng kiểm import/tích hợp; TV1 Trần Nhựt Phong kiểm UI/build/regression; TV3 Khổng Phú Cường kiểm kế hoạch ML, ba tiêu chí và truy vết dữ liệu. Chưa ghi nhận các thành viên đã review.

## Lịch sử 15/11/2026

Khi repo còn chỉ đặc tả, đã chạy check_docs.py, check_audit.py và audit_dataset.py --help thành công; chưa có app/build/data. Trạng thái đó được thay bằng đợt nhập nền ở trên, không phải kết quả chạy sản phẩm của ngày cũ.

## Kiểm tra trước đẩy GitHub — 19/11/2026

Đã chạy lại npm run build, check_docs.py và check_audit.py thành công. Fetch origin xác nhận main local và origin/main cùng commit trước khi tạo commit mới. Stage 177 file; node_modules, dist, binary engine sinh, logs và dữ liệu private không được đưa vào commit. Kiểm staged whitespace phát hiện một dòng trống có khoảng trắng ở android/build.gradle:4 từ upstream; giữ nguyên để bảo toàn SHA256 snapshot, không ghi staged whitespace check là pass. Reviewer vẫn theo bảng bàn giao ở trên.

## Thiết lập nhánh dev — 19/11/2026

Theo yêu cầu chủ dự án, tạo dev từ main hiện tại và cập nhật AGENTS.md, README.md, Git workflow, context guide, implementation plan và DoD: nhánh công việc → dev; bản hoàn chỉnh đã nghiệm thu và được nhóm duyệt mới dev → main. Đây là commit thiết lập ban đầu trên dev theo yêu cầu; các công việc tiếp theo dùng PR vào dev. Main không nhận thay đổi của đợt thiết lập này.

Đã chạy python scripts/check_docs.py thành công và git diff --check không lỗi. Chỉ sửa quy trình/tài liệu, không đổi contract hoặc mã ứng dụng; không cần chạy lại build cho đợt này. Reviewer đề xuất: TV2 điều phối quy trình, TV1/TV3 xác nhận cách mở PR và gate phát hành. Chưa ghi nhận reviewer đã duyệt; quy tắc trong repo chưa phải cấu hình branch protection bắt buộc trên GitHub.
