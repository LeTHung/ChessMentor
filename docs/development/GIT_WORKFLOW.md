# Git và chống xung đột

## Nhánh và đích merge — áp dụng từ 19/11/2026

Luồng bắt buộc: `feat/*`, `fix/*`, `docs/*` → PR vào **dev** → kiểm thử/nghiệm thu bản hoàn chỉnh → PR **dev → main**.

- **dev** là nhánh tích hợp chung. Mọi công việc mới tạo nhánh từ dev mới nhất; tất cả PR công việc chọn base là dev. Không merge nhánh công việc trực tiếp vào main và không push trực tiếp vào main.
- **main** giữ bản ổn định. Chỉ nhận PR từ dev khi bản đồ án hoàn chỉnh đáp ứng AC/DoD, các check liên quan và demo máy mới đạt, tài liệu/báo cáo đồng bộ, hạn chế có bằng chứng và cả nhóm duyệt phát hành. Không tự merge dev vào main sau mỗi task hoặc mỗi tuần.
- Không force-push dev/main. Mọi merge task cần owner + reviewer chấp thuận, CI pass và gate liên quan đạt; ưu tiên PR nhỏ <400 dòng logic, docs có thể lớn nếu nhất quán.
- TV2 điều phối tích hợp dev và PR phát hành; TV1 review UI/E2E, TV3 review dữ liệu/ML. Lịch demo từng phase chạy trên dev.

## Bắt đầu một task

Ví dụ task T06 của TV2 (đổi tên nhánh theo task thực tế):

```powershell
git fetch origin
git switch dev
git pull --ff-only origin dev
git switch -c feat/TV2-T06-training-ui
```

Commit ngắn chỉ rõ hành vi; mỗi PR một task có output/check/reviewer/ảnh hoặc API fixture. Push nhánh công việc rồi mở PR với **base: dev**, **compare: nhánh công việc**:

```powershell
git push -u origin feat/TV2-T06-training-ui
```

Hằng ngày fetch origin và merge origin/dev vào nhánh công việc để nhận thay đổi chung; xử lý conflict, chạy check rồi mới push. Chỉ switch/pull khi thay đổi local đã được lưu an toàn. Không dùng reset/force-push để bỏ code người khác.

## Review, contract và bàn giao

Contract change: mở proposal nêu field/enum, consumer, lý do, backward compatibility và migration → TV2 điều phối → TV1/TV3 review → cập nhật contracts/v1.json + fixture + docs đồng PR → mock/client/DB test theo sau. Breaking tăng major/version path, có cửa sổ chuyển; additive optional tăng minor. Không tự đổi shared types để chữa lỗi UI.

File chung: schema/migration, tầng API/types dùng chung, App/nav và package.json/lockfile do TV2 điều phối (người sở hữu chức năng vẫn viết thay đổi phần mình, TV1 review UI/regression); feature/model manifest do TV3 điều phối. Trước sửa đăng ký task và thời gian; một người thực hiện phần chung, người khác gửi yêu cầu patch. Zustand store cũ không đụng khi chưa cần, module mới store riêng. Không sửa migration đã merge, thêm migration mới.

Conflict: fetch origin và tích hợp origin/dev, đọc hai ý định, trao đổi owner, sửa từng hunk giữ hành vi cả hai, regenerate lock/client từ nguồn chuẩn, chạy check liên quan; không chọn toàn bộ ours/theirs cho tiện. Không hoàn tác code người khác. Tích hợp luồng P1 cuối tuần 1 rồi mỗi phase, không chờ cuối.

Không commit node_modules, secret, DB thật, dữ liệu cá nhân, model lớn. Manifest/hash/version code vào Git, nội dung dataset/model ở kho riêng có quyền; ghi checksum và hướng dẫn tạo lại. Mock FE dùng fixture từ contract, không tự viết API khác. CI hiện check docs/DSL/fixture; CI schema implementation thêm khi P1 có backend.

Bàn giao TV2→TV1: endpoint/fixture/token/error; TV3→TV2: feature order/schema, artifact/manifest, fallback; TV1→nhóm: E2E/ảnh, request log đã lọc. Cả ba ghi test và hạn chế.
