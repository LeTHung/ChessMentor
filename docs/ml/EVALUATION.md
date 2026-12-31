# Thực nghiệm và demo

## Đánh giá dự đoán

TV3 khóa snapshot/cutoff/seed trước train. Ngoài so sánh chính giữa baseline Elo, model frozen (V1) và model updated (V2), bảng đối chứng ngoại tuyến mở rộng lên 7 phương pháp: Prior Baseline, Elo Baseline, Naïve Bayes (GaussianNB), Decision Tree (`max_depth=5`), kNN (`k=15`), LR V1 (frozen) và LR V2 (updated) trên cùng holdout tương lai, cùng feature builder và cùng danh sách attempt. Report logloss, Brier, reliability 5 bins với count, AUC chỉ khi hai lớp (bổ sung Accuracy, F1 tham khảo). Report theo user/theme/cold-start và bootstrap theo user, không giả mỗi attempt là người độc lập. Lưu ý khi chia theo mốc thời gian toàn cục đồng thời tách rời `position_group`, tỷ lệ validation/test thực tế có thể lệch nhẹ quanh 15%/15% (ví dụ 1.260/288/252 trên 1.800 mẫu) và cần công bố số thực tế. Không tune test cuối. Chỉ gọi cải thiện khi kết quả/độ bất định hỗ trợ; báo trường hợp update tệ hoặc gate reject.

## Đánh giá đề xuất và học tập

30 người (mục tiêu mở rộng 36 người dự phòng hao hụt) phân ngẫu nhiên 15 fixed/15 personalized (hoặc 18/18), stratify mức pretest theo `users.experiment_group` và `users.pretest_form` (`A|B`). Fixed hiệu chuẩn dải độ khó theo `pretest_score` rồi giữ policy cố định không cập nhật; personalized dùng policy-v1 (kế thừa rating/Beta khởi điểm từ pretest nhưng `features-v1` chỉ lấy lịch sử `mode='practice'`). Cùng số buổi/thời lượng/kho đủ bài mới; phân nhóm trước thu. Pre/post mỗi bộ 12 câu (4 fork/4 pin/4 mate) ghép rating ±100 và độ dài lời giải tương đương, hai bộ không trùng position group, đối hoán A/B để giảm hiệu ứng đề. Không hint, không tập lại đề kiểm tra.

Outcome chính: thay đổi điểm post-pre trên bài mới; phụ: duration và hint trong practice, tỷ lệ hoàn thành, mức phù hợp p. Báo median/IQR, kiểm định phi tham số **Mann-Whitney U** cho chênh lệch `posttest - pretest` giữa hai nhóm A/B và khoảng tin cậy chênh lệch; số người nhỏ nên kết quả thăm dò, không tuyên bố nhân quả chắc chắn. Tỷ lệ đúng practice tăng không đủ vì policy thay độ khó. Model chung được cập nhật theo thời gian: ghi version từng attempt và phân tích nhiễu do nhóm/thời gian. Tách bạch tuyệt đối số liệu người học thật với bộ benchmark mô phỏng tái lập (`seed=42`, `source='synthetic'`); nếu chưa đủ người thật phải ghi rõ kết quả mô phỏng chỉ phục vụ kiểm chứng kỹ thuật.

## Demo tái lập cuối kỳ (8–10 phút)

1. Ghi code commit, dataset/model hashes, seed42 và DB demo đã ẩn danh. Reset từ bản sao, không sửa DB gốc hoặc test khóa.
2. Chọn hồ sơ mới; chạy vài câu đầu vào, thấy cold-start baseline và Beta thay đổi. Có thể dùng fixture synthetic cho thao tác nhưng ghi banner rõ nguồn.
3. Mở bài → nước đúng/sai → hint → terminal → query DB chứng minh một attempt/event dù replay cùng key; lấy bài tiếp.
4. Mở hồ sơ thiên yếu pin vs mate, cùng candidate pool: xác suất/lý do/recommendation khác; lưu snapshot trước attempt.
5. Admin chạy cập nhật trên **snapshot lịch sử đã thu trước**, nêu số mẫu thật/thời điểm, xem TrainingRun/hash/metrics. Không hứa tạo 1.000 tương tác trong vài phút.
6. Nếu gate pass, active đổi v1→v2 và xác suất bài cố định đổi; nếu fail, demo reject và rollback giữ bản cũ. Dùng snapshot ứng viên đã kiểm thử trước để có đường pass, không thay nhãn để ép kết quả.
7. Trình bày frozen vs updated trên cùng holdout khóa và pre/post thật có số người/CI. Nếu chưa có dữ liệu: nói rõ demo mới chứng minh pipeline, chưa chứng minh cải thiện.

Quan sát demo: ghi nhận tương tác, profile đổi, trọng số/model version có thể đổi và đề xuất khác. Kết luận cần thực nghiệm: dự đoán tốt hơn, cá nhân hóa hiệu quả hơn, người thật tiến bộ. Ba tiêu chí được nối bằng provenance chứ không bằng tăng depth Stockfish.

## Lịch thực nghiệm trong 4 tuần

Tuần 1 tuyển và hẹn lịch; ngày 8–9 pilot, chốt protocol/split/gate trước thu chính thức. Pretest trước buổi luyện đầu; 4 buổi luyện ngày 10–19, dữ liệu dự phòng chốt muộn nhất ngày 21. Posttest ngày 22–23, phân tích khóa ngày 24–25; rehearsal ngày 27. Khoảng theo dõi ngắn nên chỉ báo hiệu quả thăm dò, chưa đánh giá được độ bền tiến bộ dài hạn.
