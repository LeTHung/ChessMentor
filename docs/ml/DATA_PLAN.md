# Kế hoạch dữ liệu ≥1.000 mẫu

## Đơn vị và nguồn

Một mẫu = một attempt terminal có consent của một người trên một puzzle, gắn feature snapshot tại lúc cấp bài và nhãn y=1 iff solved_no_hint. failed/solved_with_hint/abandoned/timeout đều y=0 theo định nghĩa sản phẩm; báo thêm sensitivity chỉ solved/failed để xem tác động bỏ cuộc do ngoại cảnh. Attempt active không phải mẫu. Bài lặp không nhân bản thêm; chỉ first exposure user×position_group được đưa vào đánh giá/train chính.

A — Nội dung: [Lichess puzzle database](https://database.lichess.org/#puzzles), CC0 theo trang nguồn. CSV.zst gồm PuzzleId,FEN,Moves,Rating,RatingDeviation,Popularity,NbPlays,Themes,GameUrl,OpeningTags. Không có learner ID, timing, hint hay kết quả cá nhân; NbPlays không phải các hàng tương tác có nhãn. Tải thủ công link puzzle CSV.zst trên trang vào data/raw/; TV3 làm importer streaming zstandard, python-chess. Không tải toàn bộ DB vào RAM. Ghim ngày tải, URL thực, SHA256, header, license trong data/manifests/<version>.json.

**FEN Lichess là trước nước mở đầu của đối thủ**: importer áp dụng Moves[0] hợp lệ để có Puzzle.fen, solution_uci=Moves[1:]. Kiểm tra toàn line bằng python-chess; loại line rỗng/bất hợp lệ, rating thiếu, theme ngoài scope, FEN không hợp lệ. Scope fork/pin/mate, giữ nguyên tags nguồn nhưng feature multi-hot ba nhóm; loại nội dung nhạy cảm ở URL/log. Mục tiêu lấy 5.000 dòng, giữ ≥3.000 unique position_group. Group theo 4 trường FEN đầu sau setup, không fullmove/halfmove; gần trùng: cùng game nguồn + vị trí gần nhau (±4 ply khi có thể trích), hoặc cùng board+side; review mẫu thủ công, báo giới hạn chưa phát hiện mọi phép đối xứng.

B — Tương tác thật: mục tiêu 30 người × 4 buổi × 15 bài =1.800 thô trong tuần 2–3 (4 buổi/người, dự kiến ngày 10–19; chỉ thu sau pilot và khóa protocol) (mỗi buổi 25–40 phút, cần pilot đo). Dự phòng 300 lỗi/withdrawal/lặp → ≥1.500 hợp lệ. Pre/post tổng 24 bài/người tách khỏi 60 bài luyện, không cộng vào chỉ tiêu train. Recruit ngay ngày 1–7: Trần Nhựt Phong, Lê Tiến Hưng và Khổng Phú Cường mỗi người mời ~10 người; consent tự nguyện, có quyền dừng, ID giả danh. Không lấy email, IP, nội dung chat. Bảng liên hệ nếu cần do người tổ chức giữ ngoài repo, xóa sau nghiên cứu. Mỗi thành viên hỗ trợ lịch thu, không dồn TV3.

## Split và số lượng

Dùng cutoff toàn cục chốt sau pilot trước xem metrics: ~70/15/15 theo timestamp started_at; mục tiêu 1.050 train,225 validation,225 test từ ≥1.500 mẫu hợp lệ. Đây là dự kiến, không ép tỷ lệ để làm đẹp số. Puzzle group được dành trước cho từng split để bài mới không trùng/gần trùng giữa tập; nếu lọc mất mẫu phải thu bù, không nhân bản. Người cũ xuất hiện nhiều split phù hợp mục tiêu dự đoán tương lai người đã biết; thêm phân tích cold-start theo nhóm người giữ riêng, không giả độc lập mọi attempt. Lịch sử feature ở test có thể dùng attempt thật trước started_at theo protocol online đã khóa, không dùng nhãn tương lai; mô hình không train trên validation/test.

Nếu giảng viên đòi ≥1.000 riêng train thì mục tiêu 1.050 chỉ là buffer nhỏ; audit phải ≥1.000 sau mọi filter. Nếu hụt: tuyển 36 người×4×15=2.160 hoặc thêm buổi có consent, thu bù trước ngày 21 (cuối tuần 3); cắt UI phụ và không kéo quá lịch 4 tuần. Không thể tuyển đủ: báo thiếu mẫu thật, xin chấp thuận rõ phương án dự phòng, không đổi tên puzzle thành interaction.

Dự phòng kỹ thuật: synthetic users có seed và source=synthetic chỉ kiểm pipeline/cold pretraining giới hạn; tách file/split, không tính vào test người thật hoặc bằng chứng tiến bộ. Dữ liệu puzzle công khai chỉ khởi tạo kho và baseline rating, không suy diễn hành vi. Không khẳng định đủ yêu cầu nếu chỉ có synthetic mà giảng viên chưa chấp thuận.

## Export và kiểm đếm

TV2 export JSONL mỗi dòng gồm attempt_id,user_id,puzzle_id,position_group,status,label,source,consent,started_at,ended_at,duration_ms,hint_count,split,features_as_of và features đầy đủ [contract](../../contracts/v1.json). user_id là UUID giả danh; không commit file này. features_as_of=started_at, truy vấn lịch sử `ended_at < started_at`. Thêm dataset_version trong manifest; train run giữ hash manifest, code commit, seed và cutoff. Artifact/data ở data/private,data/processed,artifacts bị ignore; chuyển cho nhóm qua thư mục có quyền hạn, không Git LFS cho dữ liệu cá nhân.

Chạy `python scripts/audit_dataset.py <jsonl> --minimum-train 1000`; script fail nếu nguồn giả, nhãn sai, trùng ID/exposure, duration sai, split leakage hoặc <1.000 train. Script kiểm cấu trúc/số lượng, **không chứng minh feature thực sự được tính không leakage**: TV3 kiểm SQL và replay lịch sử; TV2 kiểm FEN/line lúc import. Lưu output tổng hợp vào báo cáo, không kèm UUID.

Checklist: [ ] consent và nguồn; [ ] terminal/nhãn đúng; [ ] unique/exposure; [ ] line hợp lệ; [ ] cutoff và snapshot; [ ] group disjoint; [ ] count real hợp lệ từng split; [ ] train≥1.000 nếu yêu cầu; [ ] provenance/hash; [ ] báo tỷ lệ loại và missing; [ ] test người thật độc lập synthetic.

Cần xác nhận: “1.000 dataset” là 1.000 bản ghi hay bộ dữ liệu? Tổng hay train? Có bắt buộc thật? Có chấp nhận synthetic cho kỹ thuật? Ai duyệt consent? Không mặc định 1.000 mẫu chứng minh chất lượng.
