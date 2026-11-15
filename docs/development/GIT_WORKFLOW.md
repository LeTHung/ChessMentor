# Git và chống xung đột

Branch `feat/TV1-T05-training-ui`, commit ngắn chỉ rõ hành vi; mỗi PR một task có output/check/reviewer/ảnh hoặc API fixture. Pull main hằng ngày trước code; PR nhỏ mục tiêu <400 dòng logic, docs có thể lớn nếu nhất quán. Không force-push main. Merge sau owner+reviewer chấp thuận, CI pass và demo gate phase.

Contract change: mở proposal nêu field/enum, consumer, lý do, backward compatibility và migration → TV2 điều phối → TV1/TV3 review → cập nhật contracts/v1.json + fixture + docs đồng PR → mock/client/DB test theo sau. Breaking tăng major/version path, có cửa sổ chuyển; additive optional tăng minor. Không tự đổi shared types để chữa lỗi UI.

File chung: package.json/lockfile và App/nav do TV1 điều phối; schema/migration/API/types do TV2; feature/model manifest do TV3. Trước sửa đăng ký task và thời gian; một người thực hiện phần chung, người khác gửi yêu cầu patch. Zustand store cũ không đụng khi chưa cần, module mới store riêng. Không sửa migration đã merge, thêm migration mới.

Conflict: fetch main, đọc hai ý định, trao đổi owner, sửa từng hunk giữ hành vi cả hai, regenerate lock/client từ nguồn chuẩn, chạy check liên quan; không chọn toàn bộ ours/theirs cho tiện. Không hoàn tác code người khác. Tích hợp luồng P1 cuối tuần 1 rồi mỗi phase, không chờ cuối.

Không commit node_modules, secret, DB thật, dữ liệu cá nhân, model lớn. Manifest/hash/version code vào Git, nội dung dataset/model ở kho riêng có quyền; ghi checksum và hướng dẫn tạo lại. Mock FE dùng fixture từ contract, không tự viết API khác. CI hiện check docs/DSL/fixture; CI schema implementation thêm khi P1 có backend.

Bàn giao TV2→TV1: endpoint/fixture/token/error; TV3→TV2: feature order/schema, artifact/manifest, fallback; TV1→nhóm: E2E/ảnh, request log đã lọc. Cả ba ghi test và hạn chế.
