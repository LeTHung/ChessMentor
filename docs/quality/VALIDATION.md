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

## Đồng bộ backlog, ownership và đặc tả theo báo cáo cuối kỳ — 31/12/2026

Trên nhánh `docs/sync-tasks-and-spec` (tạo từ `dev` `219c915`), đã rà soát và cập nhật đồng bộ `docs/planning/{TASK_BREAKDOWN,MODULE_OWNERSHIP,IMPLEMENTATION_PLAN}.md`, `docs/product/{PRD,FEATURE_SPEC,COURSE_REQUIREMENTS}.md`, `docs/architecture/{DATABASE_SCHEMA,API_SPECIFICATION,MODULE_DESIGN,UPSTREAM_AUDIT,ARCHITECTURE_DECISIONS}.md`, `docs/ml/{ML_CONTRACT,EVALUATION}.md`, `docs/development/{PROJECT_STRUCTURE,GIT_WORKFLOW,TESTING_STRATEGY}.md`, `docs/quality/ACCEPTANCE_CRITERIA.md` và `src/modules/README.md`.

- **Tác động contract:** Không sửa `contracts/v1.json`, `contracts/types.ts`, `contracts/examples.json` (giữ nguyên 14 entities, 18 routes) và không sửa mã ứng dụng. Ghi rõ quy trình PR riêng nếu chuẩn hóa 4 route helper cục bộ ngoài `v1.json`.
- **Check thực tế:**
  - `python scripts/check_docs.py`: PASS (cây tài liệu, liên kết Markdown, 14 entities, 18 routes, example references và DAG 15 task `T01–T15`).
  - `python scripts/check_audit.py`: PASS.
  - `python scripts/audit_dataset.py --help`: Exit 0.
  - `python -m unittest discover -s backend/tests`: Ran 11 tests in 4.636s — OK.
  - `git diff --check`: Exit 0, không lỗi whitespace.
- **Hạn chế còn lại:** Không chạy lại `npm run build`/browser E2E vì đợt này chỉ sửa tài liệu. Các số liệu lệch trong file báo cáo Word/PDF (1.500 vs 3.000 bài, split 270/270 vs 288/252), việc hợp nhất các nhánh `local/*` vào `dev` và PR contract cho route helper vẫn cần nhóm chốt riêng.
- **Reviewer đề xuất:** TV1 Trần Nhựt Phong (hồ sơ/đánh giá/tiến bộ), TV2 Lê Tiến Hưng (tích hợp/schema/training), TV3 Khổng Phú Cường (ML/quản trị ML/đánh giá). Chưa ghi nhận reviewer đã duyệt.

## Đồng bộ tách phân phối Pretest, single-blind A/B và trạng thái `dev` — 31/12/2026

Trên nhánh `docs/sync-pretest-and-deps` (tạo từ `dev` `f2eb0f2`), bổ sung phần khớp chi tiết giữa Chương 3–4 báo cáo cuối kỳ với đặc tả ML và backlog:

- Chốt quy tắc tách phân phối Pretest trong `docs/ml/{ML_CONTRACT,EVALUATION}.md` và `docs/planning/TASK_BREAKDOWN.md` (`T08`, `T09`): 12 câu `assessment_pre` hiệu chuẩn `rating`/dải `fixed` và `Beta` khởi điểm nhưng bị loại hoàn toàn khỏi lịch sử `prior_*` của `features-v1` và tập `practice` huấn luyện ML; chuẩn hóa cỡ mẫu A/B `30` (`15/15`) và mục tiêu mở rộng `36` (`18/18`).
- Làm rõ trong `docs/architecture/API_SPECIFICATION.md`: giữ `experiment_group` và `pretest_form` ở bảng SQLite `users` (ẩn khỏi `User` public API để giữ tính mù đơn A/B và không phá vỡ `contracts/v1.json` v1.0.0) và nêu vai trò `ProgressSummary` cho `Live View`.
- Cập nhật `docs/planning/DEPENDENCY_MAP.md` phản ánh các thành phần TV2 (`T04/T05/T07`) đã hợp nhất trên `dev`.
- **Tác động contract:** Không sửa `contracts/v1.json`, `contracts/types.ts`, `contracts/examples.json` (giữ nguyên 14 entities, 18 routes).
- **Check thực tế sau chỉnh sửa cuối:**
  - `python scripts/check_docs.py`: PASS (cây tài liệu, liên kết Markdown, 14 entities, 18 routes, fixture và DAG 15 task).
  - `python scripts/check_audit.py`: PASS trên fixture tổng hợp.
  - `python scripts/audit_dataset.py --help`: Exit 0.
  - `git diff --check`: Exit 0, không lỗi whitespace.
- **Hạn chế:** `python -m unittest discover -s backend/tests` lỗi môi trường trên Python máy hiện tại do chưa cài `python-chess` (`ModuleNotFoundError: No module named 'chess'`), không chạy lại `npm run build` vì chỉ cập nhật tài liệu `.md`.
- **Reviewer đề xuất:** TV1 Trần Nhựt Phong, TV2 Lê Tiến Hưng, TV3 Khổng Phú Cường. Chưa ghi nhận reviewer đã duyệt.

## Hoàn thiện toàn bộ phần TV2 (Lê Tiến Hưng) — 31/12/2026

Trên nhánh `feat/TV2-complete-deliverables` (tạo từ `dev` `f2eb0f2`), đã hoàn thiện các đầu việc còn lại của TV2 (`T01, T02, T04, T05, T06, T07`, API client dùng chung `src/shared/api/client.ts` và kiểm thử/đo P95 phần TV2):

- **File sửa / thêm:**
  - Backend & dữ liệu: `backend/app/storage.py`, `backend/app/attempts.py`, `backend/app/sessions.py` (mới), `backend/app/main.py`, `backend/app/assessment_sets.json` (mới — 12 Form A + 12 Form B, 4/4/4 mỗi bộ, TB Elo 1296,8 vs 1297,9, chênh 1,2 Elo, 24 `position_group` không trùng), `scripts/data/import_puzzles.py`.
  - Frontend: `src/shared/api/client.ts` (mới), `src/shared/README.md`, `src/components/Sidebar.tsx` (thêm icon SVG mục `training`), `src/modules/training/TrainingScreen.css` (mới), `src/modules/training/TrainingScreen.tsx`.
  - Kiểm thử & tài liệu: `backend/tests/test_tv2_complete.py` (mới — 10 test case bao phủ TC01, TC02, TC04–TC08, Sessions/UC06, A/B sets, finalizer hook và TC10 đo P95), `src/modules/training/README.md`, `README.md`, `docs/quality/VALIDATION.md`.
- **Tác động contract:** Không sửa `contracts/v1.json`, `contracts/types.ts`, `contracts/examples.json` (giữ nguyên 14 entities, 18 routes) và không sửa mã của TV1/TV3. Ghi chú: `PuzzlePublic.themes` giữ trường trong contract nhưng trả `[]` khi attempt đang `active` để ẩn tên đòn chiến thuật trước khi nộp bài; các route demo `/api/demo/training*` chỉ dùng ở bản chạy riêng TV2.
- **Check thực tế:**
  - `python scripts/data/import_puzzles.py --assessment-only`: `count_A=12`, `count_B=12`, `mean_rating_A=1296.8`, `mean_rating_B=1297.9`, `rating_diff=1.2`, `mean_plies_A=3.5`, `mean_plies_B=3.33`.
  - `python -m unittest discover -s backend/tests -v`: `Ran 21 tests in 8.846s — OK` (11 `test_week1` + 10 `test_tv2_complete`).
  - Đo độ trễ API (50 lượt mỗi tuyến): `GET /api/v1/attempts/{id}` → `median=13.49ms, P95=16.05ms, max=18.16ms`; `GET /api/v1/sessions/{id}` → `median=13.45ms, P95=21.15ms, max=24.62ms` (đạt `< 500ms`).
  - `npm run build` (`tsc -b && vite build`): `✓ 124 modules transformed`, `✓ built in 3.17s` (0 lỗi TypeScript).
  - `python scripts/check_docs.py`: PASS (cây tài liệu, liên kết Markdown, 14 entities, 18 routes, example references).
  - `python scripts/check_audit.py`: PASS.
  - `python scripts/audit_dataset.py --help`: Exit 0.
- **Hạn chế còn lại:** Chưa kiểm trực quan trên trình duyệt thực tế; chưa tích hợp hồ sơ/đánh giá/tiến bộ (TV1) và mô hình/quản trị ML (TV3) vào cùng server `dev`; chưa có dữ liệu người học thật (`source='real'`). `test_tv2_complete.py` kiểm các case TV2; các case toàn hệ thống cần chạy lại sau khi ghép TV1 và TV3.
- **Reviewer đề xuất:** TV1 Trần Nhựt Phong (contract public, `TrainingScreen` props/assessment mode, UI regression), TV3 Khổng Phú Cường (tầng SQLite/idempotency, `set_attempt_finalizer`, ẩn `themes`/lời giải và export/audit). Chưa ghi nhận reviewer đã duyệt.

## Hoàn thiện toàn bộ phần TV3 (Khổng Phú Cường) — 31/12/2026

Thực hiện qua chuỗi 3 PR xếp chồng từ `dev` (`d0bd543`):
- PR #12 (`feat/TV3-T09-features-selector`): `backend/requirements.txt` (thêm `scikit-learn`, `numpy`, `scipy`, `joblib`, `matplotlib`), `backend/app/ml/{__init__,features,predictor,selector}.py`, `backend/tests/test_ml_core.py`.
- PR #13 (`feat/TV3-T11-T12-train-api-admin`): `backend/app/ml/trainer.py`, `backend/app/ml_routes.py`, nối tối thiểu `backend/app/main.py`, `backend/tests/test_ml_api.py`, `src/modules/admin/{AdminMLScreen.tsx,AdminMLScreen.css,MentorRecommendationCard.tsx}`, nối tối thiểu `src/{nav.ts,App.tsx}`.
- PR 3 (`feat/TV3-T13-T14-eval-benchmark-e2e`): `backend/app/ml/evaluator.py`, `scripts/run_benchmark_and_eval.py`, `backend/tests/test_tv3_e2e.py`, `docs/quality/VALIDATION.md`.

- **Tác động contract:** Không sửa `contracts/v1.json`, `contracts/types.ts`, `contracts/examples.json` (giữ nguyên 14 entities, 18 routes) và không sửa `schema.sql`. Ghi rõ 2 route helper cục bộ ngoài `v1.0.0` phục vụ giao diện Quản trị ML (`GET /api/admin/overview`, `POST /api/admin/models/{id}/activate`) để nhóm review trước khi chuẩn hóa nếu cần.
- **Check thực tế (sau chỉnh sửa cuối, dùng `.venv` Python 3.14):**
  - `.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v`: `Ran 33 tests in 9.137s — OK` (`5 test_ml_core` + `3 test_ml_api` + `4 test_tv3_e2e` + `10 test_tv2_complete` + `11 test_week1`).
  - Độ trễ API (50 lượt mỗi tuyến): `GET /api/v1/attempts/{id}` → `median=5.01ms, P95=6.13ms, max=7.25ms`; `GET /api/v1/sessions/{id}` → `median=5.23ms, P95=7.39ms, max=31.16ms`; `GET /api/v1/models/active` → `median=4.51ms, P95=5.32ms, max=6.32ms` (tất cả `< 500ms`).
  - `.\.venv\Scripts\python.exe scripts/run_benchmark_and_eval.py` (**dữ liệu mô phỏng `source='synthetic'`, `seed=42`, chỉ kiểm chứng kỹ thuật pipeline** — đầu ra nằm ở thư mục gitignored `data/private/benchmark_sim_v1/` và `artifacts/benchmark_sim_v1/`):
    - Kiểm tra cấu trúc: `invalid_count=0, passed=true`, split `train=1.260 / val=288 / test=252`.
    - Validation Gate: `V1 accepted` (`Val Log Loss=0.6309, Brier=0.2208, AUC=0.7277`); `V2 accepted` (`+260 mẫu mới, ΔLogLoss=-0.0071, ΔBrier=-0.0033`).
    - Holdout test 7 mô hình (`N=252`): `Prior LL=0.6719`, `Elo LL=0.6079`, `GaussianNB LL=0.6431`, `Decision Tree LL=0.8216`, `kNN LL=0.6141`, `LR V1 LL=0.5762`, `LR V2 LL=0.5859` (CI 95% bootstrap theo người học giao nhau `[0.5329, 0.625]` vs `[0.5457, 0.6299]`).
    - A/B mô phỏng (`18/18`): `Mann-Whitney U=114.5, p=0.1317` (chưa có ý nghĩa thống kê).
    - Đã xuất 3 biểu đồ PNG dưới `artifacts/benchmark_sim_v1/charts/`.
  - `npm run build` (`tsc -b && vite build`): `✓ 126 modules transformed`, `✓ built in 987ms` (chạy trên PR #13; PR 3 không sửa frontend).
  - `.\.venv\Scripts\python.exe scripts/check_docs.py`: PASS.
  - `.\.venv\Scripts\python.exe scripts/check_audit.py`: PASS.
- **Hạn chế còn lại:** Chưa có dữ liệu người học thật (`source='real'`); chưa ghép router hồ sơ/Pre-Post/tiến bộ của TV1 (`/learners*`); `TC03` mới kiểm chứng ràng buộc cascade/tombstone ở tầng SQLite; chưa smoke test trực quan trên trình duyệt; `scikit-learn 1.10.0` có `FutureWarning` về tham số `C` (giữ để tương thích sklearn 1.5–1.10); `npm ci` báo `29 vulnerabilities` từ cây dependency upstream (giữ nguyên lockfile).
- **Reviewer đề xuất:** TV1 Trần Nhựt Phong (giao diện `admin`, `MentorRecommendationCard`, kiểm định `Mann-Whitney U`), TV2 Lê Tiến Hưng (tích hợp `main.py`, `nav.ts`, `App.tsx`, `requirements.txt` và 2 route helper cục bộ). Chưa ghi nhận reviewer đã duyệt.
