# Contract học máy

## Chốt bài toán

Dự đoán trước attempt xác suất hoàn thành đúng toàn line không gợi ý trong 300s. y=1 iff solved_no_hint. Đơn vị terminal attempt first exposure. Logistic Regression L2, scikit-learn Pipeline(StandardScaler + LogisticRegression), class_weight=None, random_state=42. Ít tham số, hợp quy mô đồ án và xác suất dễ kiểm định; không mô tả đầy đủ trình tự học, chủ đề phức tạp hoặc quan hệ nhân quả. Không đưa user_id vào feature.

| Feature features-v1 | Kiểu/nguồn | Biết lúc nào | Missing |
|---|---|---|---|
| puzzle_rating | float, puzzle | trước cấp bài | loại puzzle thiếu |
| solution_plies | int>=1, line | trước cấp bài, server-only | loại puzzle |
| theme_fork/pin/mate | int0/1, tags | trước cấp bài | 0; thiếu mọi theme thì loại |
| prior_count | int, history terminal | trước started_at | 0 |
| prior_no_hint_rate | float, (success+1)/(n+2) | chỉ ended_at<started_at | 0.5 |
| prior_mean_hints | float, history | như trên | 0 |
| prior_median_duration_ms | float, history | như trên | 60000 |
| theme_mastery | float, mean Beta means của themes bài | như trên | 0.5 |

Label từ kết quả server sau ended_at, **không feature**. Metadata attempt_id/user_id/puzzle_id/source/split/version/timestamp chỉ để provenance, không đưa vào model. Thời gian, hint, số nước sai của attempt hiện tại chỉ dùng nhãn/report và lịch sử cho bài sau. Rating learner ở profile phục vụ baseline, không feature features-v1 để tránh không đồng nhất cách tính.

Baseline: p=1/(1+10^((puzzle_rating-learner_rating)/400)); cold rating=1200, update rating K=16 sau terminal với label; benchmark thêm tỷ lệ lớp train cố định. Đầu vào 12 bài cập nhật rating (đồng thời gán dải độ khó cố định cho nhóm `fixed`) và Beta khởi điểm, nhưng toàn bộ lượt `assessment_pre`/`assessment_post` tách hoàn toàn khỏi lịch sử `prior_*` của `features-v1` và tập huấn luyện ML `mode='practice'` để quy tắc cấm gợi ý không làm lệch `prior_mean_hints`; model chung chưa có vẫn chạy baseline. Clamp p vào [1e-6,1-1e-6] khi tính logloss.

Ba thay đổi khác nhau: (1) mỗi terminal cập nhật Beta(alpha+=y,beta+=1-y) cho từng theme và rating, đây là hồ sơ thống kê; (2) retrain Logistic Regression thay trọng số chung; (3) policy-v1 cố định quy tắc chọn bài nhưng output đổi theo profile/model. Không gọi cả ba là cùng “mô hình tự học”.

Retrain cuối ngày qua CLI/admin hoặc cuối buổi demo, ≥100 real mới kể từ active, train≥1.000 và đủ hai lớp mỗi tập; trước đủ ngưỡng chỉ tạo baseline/ứng viên pilot, không gọi model nghiệm thu. Một job, snapshot bất biến. Train 3 giá trị C={0.1,1,10} chọn trên validation logloss; test khóa chỉ dùng một lần đánh giá cuối. Không fit scaler trên validation/test.

Gate đề xuất cần nhóm chốt sau pilot: ≥100 validation, ≥20 mỗi lớp; logloss ứng viên thấp hơn active ≥0.005, Brier không tệ hơn quá0.005. Nếu không đủ bằng chứng hoặc metric xấu: rejected, giữ active. Không bảo đảm mỗi retrain sẽ cải thiện. Mọi run ghi metrics, sample counts, code hash, dataset/feature/policy versions, seed. Repeated validation gây overfit: giới hạn lịch run và tách test cuối không dùng chọn model. Ở pha đánh giá ngoại tuyến, nhóm đối chứng thêm các mô hình cổ điển (Naïve Bayes, Decision Tree `max_depth=5`, kNN `k=15`) trên cùng tập `features-v1`, trong khi Logistic Regression L2 vẫn là mô hình phục vụ chính.

Lưu pipeline joblib, manifest JSON và SHA256 trong artifacts/<model_id>/; chỉ load artifact nhóm tạo, không nhận pickle upload. Registry model_versions DB, active pointer atomic; startup kiểm schema/hash, lỗi rollback version trước hoặc baseline. Giữ ít nhất hai bản đã qua gate. Crash train không đổi active.

## Chọn bài

Lọc đúng 3 themes, loại bài user từng làm trong 7 ngày và group đã thấy; ưu tiên bài chưa từng thấy. Với nhánh cá nhân hóa (`users.experiment_group='personalized'`), 80% chọn theme mastery thấp nhất rồi bài có |p-0.65| nhỏ nhất; 20% khám phá chủ đề ít luyện, random seed lưu cùng run/session metadata. Tie theo puzzle_id để tái lập. Chưa model dùng baseline. Kho cạn trả CATALOG_EXHAUSTED, không âm thầm bỏ rule ở test. Assessment dùng đề cố định tương đương, không policy cá nhân hóa.

Nhánh đối chứng (`users.experiment_group='fixed'`): người học vẫn luyện trên cùng giao diện và kho bài nhưng nhận bài theo dải độ khó cố định hiệu chuẩn từ Pretest, không áp dụng phân bổ 80/20 hay dịch chuyển độ khó theo tốc độ/gợi ý. Cơ chế này tạo đối chứng công bằng cho thực nghiệm A/B.

Interface TV2–TV3 tại [MODULE_DESIGN](../architecture/MODULE_DESIGN.md); DB/API không thêm ML service. Model version từ recommendation đóng băng cho attempt dù active đổi giữa chừng.
