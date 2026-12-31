# Nền Chessany đã nhập

Theo yêu cầu chủ dự án ngày 19/11/2026, dùng nguyên nền Chessany local, không xây ứng dụng mới thay thế. Nguồn ../chessany, commit d98556f588706c3596b29e212bb3cfd978dfaa9d; 150 file tracked đã nhập. Mã ứng dụng, cấu hình build, lockfile, Android shell, assets và script tải tài nguyên giữ nguyên byte lúc nhập.

[Manifest](../upstream/chessany/import-manifest.json) ghi đường dẫn/SHA256; [README gốc](../upstream/chessany/README.md) giữ phần nguồn gốc và license. Nhập local không thay notice proprietary upstream hoặc gán mã đó thành mã nhóm tự viết; không tự xác nhận quyền phát hành lại.

| Thành phần | Kết quả đọc mã / tích hợp |
|---|---|
| App.tsx, nav.ts, Sidebar | Navigation Zustand; Analysis Board dùng view play + mode analysis. TV2 điều phối navigation; mỗi thành viên thêm màn hình chức năng mình (TV1: learner/assessment/progress, TV2: training, TV3: admin). |
| ChessgroundBoard.tsx | Board qua props FEN/onMove; TV2 dùng adapter training xử lý promotion/revision. |
| Board.tsx, store.ts | Gắn state game cũ; giữ cho play/analysis, training dùng store riêng. |
| engines/*, useCoach.ts, game/report.ts | UCI worker/native, đánh giá/giải thích nước đi; chưa có học hành vi người dùng. ML mới ở backend. |
| archive.ts, screens, openings.ts | Giữ lưu ván/PGN/FEN/editor/khai cuộc; không tự đưa archive cũ vào dataset có consent. |
| package.json/lockfile | React/Vite/TS/Zustand, chess.js, chessground, Capacitor; giữ bản khóa upstream. |
| Android/native plugin | Giữ shell/plugin; nghiệm thu chính web local, chưa kiểm build Android/iOS. |
| fetch-engines/pieces/sounds | Tải asset lúc cài, không commit binary sinh; kiểm tải asset riêng với build. |

Không chép .git, node_modules, dist, log, tsbuildinfo hay launcher chưa track trỏ cứng về chessany. Launcher mới dùng thư mục hiện tại. README/.gitignore gốc lưu ở docs/upstream/chessany; .gitignore repo hợp nhất bảo vệ dữ liệu và asset sinh. Hai workflow deploy Cloudflare/auto-release APK và .claude/launch.json lưu nguyên ở thư mục tham chiếu, không chạy tự động. CI docs của nhóm được giữ.

Nhóm bổ sung hồ sơ/consent, puzzle server-authoritative, tương tác, feature snapshot, dự đoán, policy, retrain/gate/rollback và thực nghiệm. Không tính chức năng nền là đóng góp ML mới. Review: TV2 tích hợp, TV1 UI, TV3 ranh giới engine/ML. [Kiểm tra](../quality/VALIDATION.md).
