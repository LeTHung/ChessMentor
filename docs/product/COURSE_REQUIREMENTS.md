# Ba yêu cầu bắt buộc của môn Hệ thống thông minh

Chủ dự án chốt ngày 19/11/2026: clone nền Chessany local rồi mở rộng. Ba tiêu chí sau là mục tiêu nghiệm thu; hiện mới có nền ứng dụng, chưa có bằng chứng hoàn thành ML.

| Yêu cầu thầy giao | Thiết kế | Bằng chứng | Owner / reviewer |
|---|---|---|---|
| Kết nối người dùng với trí tuệ nhân tạo (học máy) để đạt các mục tiêu có ý nghĩa | Luyện fork/pin/mate; LR dự đoán solve-no-hint; policy chọn bài vừa sức/chủ đề yếu | UI probability/reason/version; pre/post trên bài mới tương đương | TV1 hồ sơ/đánh giá/tiến bộ, TV2 luyện tập/bàn cờ, TV3 predict/policy/quản trị ML; review chéo theo MODULE_OWNERSHIP |
| Một hệ thống trong đó trí thông minh phát triển và cải thiện theo thời gian | Model frozen đối chứng; cập nhật trọng số từ dữ liệu mới, gate trước active và rollback | Snapshot theo thời gian, model hashes, TrainingRun; logloss/Brier frozen vs updated cùng holdout, số mẫu/độ bất định | TV3 cập nhật thủ công, quản lý phiên bản và đánh giá; TV1 review |
| Trí thông minh được cải thiện bằng cách xem cách người dùng tương tác với hệ thống | Server ghi move/hint/terminal/duration, label; features từ lịch sử trước attempt; train dữ liệu có consent | event → attempt → snapshot → dataset → TrainingRun → model → recommendation; kiểm cutoff/source/consent | TV2 telemetry/export, TV3 feature/audit; TV1 review |

## Vòng học phải trình diễn

1. Hồ sơ mới làm pretest; chưa model thì hiện baseline/fallback.
2. Luyện trên board Chessany; server xác nhận kết quả, ghi tương tác, không nhận nhãn tự khai từ client.
3. Lịch sử trước mỗi bài tạo feature snapshot. Hint/thời gian bài hiện tại không là feature đầu vào của chính bài đó.
4. Đủ dữ liệu thì snapshot bất biến và retrain LR; giữ frozen đối chứng, không dùng dữ liệu sau mốc đánh giá để train.
5. Kiểm validation, lưu version/hash/count/metrics. Đạt gate mới active; reject giữ model cũ. Demo xác suất/đề xuất đổi theo profile/model.
6. Báo frozen vs updated trên holdout tương lai khóa, pre/post riêng. Thiếu dữ liệu hoặc model không tốt hơn thì chưa chứng minh cải thiện; ghi số thật, không ép gate.

Stockfish/Coach chưa là model tự học từ tương tác. Cập nhật Beta là hồ sơ; retrain LR mới thay trọng số. Focus/blur chỉ telemetry, không tự thêm vào features-v1. Giữ phân tích cả ván/archive nhưng không tự biến thành nguồn train ngoài contract.

Đợt nhập nền không đổi API/schema/enum/feature trong contracts/v1.json, types.ts, examples.json. Mục tiêu 1.000 mẫu từ kế hoạch cũ cần xác nhận riêng, không phải một trong ba câu thầy giao trên. [ML](../ml/ML_CONTRACT.md), [dữ liệu](../ml/DATA_PLAN.md), [đánh giá](../ml/EVALUATION.md), [nghiệm thu](../quality/ACCEPTANCE_CRITERIA.md).
