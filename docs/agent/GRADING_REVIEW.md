# ChessMentor — Đánh giá theo thang điểm 10 và hướng hoàn thiện

**Kết luận ngày 17/12/2026 tại `dev` (`b89a9e9`)** · ChessMentor có hướng thiết kế phù hợp với cả ba nhóm tiêu chí. Repo hiện **chưa đủ bằng chứng để đạt 10 điểm**. Ưu tiên cao nhất là chạy được một vòng luyện tập hoàn chỉnh, thu tương tác thật và chứng minh dữ liệu mới ảnh hưởng đến dự đoán cùng đề xuất tiếp theo.

Đánh giá dưới đây dựa trên thang điểm người dùng cung cấp, [README](../../README.md), 31 file Markdown trong `docs/` tại thời điểm rà soát, mã nguồn, [đặc tả v1](../../contracts/v1.json) và các kiểm tra ở cuối tài liệu. Điểm là ước tính phục vụ lập kế hoạch. Giảng viên quyết định cách tính phần kế thừa và mức điểm thực tế.

| Hạng mục | Tối đa | Ước tính hiện tại | Lý do chính |
|---|---:|---:|---|
| Thiết kế | 4 | 3–3,5 | Đã đặc tả CSDL, API, thuật toán và luồng người dùng. Cần hoàn thiện lý thuyết và minh họa thiết kế. |
| Chức năng | 3 | 0,5–1 | Chessany có bàn cờ và nhập liệu. Luồng luyện tập của ChessMentor chưa chạy được. |
| Thông minh | 3 | 0–0,5 | Có Coach kế thừa. Chưa có mô hình cá nhân hóa, dữ liệu thật hay kết quả đánh giá. |
| **Tổng trước khi trừ điểm trình bày** | **10** | **3,5–5** | Mức 9–10 là mục tiêu khi có sản phẩm và bằng chứng thực nghiệm. |
| Trình bày | Có thể bị trừ 0,5 | Chưa đánh giá | Cần diễn tập và kiểm tra khả năng giải thích của cả nhóm. |

## 1. Đối chiếu từng tiêu chí với bằng chứng cần có

Các bằng chứng đề xuất dưới đây giúp nhóm tự nghiệm thu. Những chi tiết như tên tài liệu, số người tham gia và thời lượng demo là lựa chọn của nhóm. Xem thêm [ba yêu cầu môn học](../product/COURSE_REQUIREMENTS.md) và [AC1–AC9](../quality/ACCEPTANCE_CRITERIA.md).

### Thiết kế · 4 điểm

| Tiêu chí | Điểm | Bằng chứng hiện có | Việc cần hoàn thiện để bảo vệ điểm |
|---|---:|---|---|
| CSDL và lý thuyết | 1,5 | [Thiết kế SQLite](../architecture/DATABASE_SCHEMA.md) mô tả 16 bảng, khóa, chỉ mục, giao dịch và ràng buộc. [Đặc tả ML](../ml/ML_CONTRACT.md) nêu bài toán và đặc trưng. | Vẽ ERD đầy đủ, giải thích quan hệ và ví dụ truy vấn. Trình bày Elo, Beta, Logistic Regression, cách huấn luyện, đánh giá và chống rò rỉ dữ liệu. Bổ sung nguồn học thuật. |
| Giao diện | 0,5 | [Điều hướng Chessany](../../src/nav.ts) có năm mục chính. [Luồng học viên](../product/USER_FLOWS.md) đã được mô tả bằng văn bản. | Vẽ màn hồ sơ, kiểm tra, luyện tập, đề xuất và tiến bộ. Thể hiện trạng thái đang tải, dữ liệu rỗng, lỗi và khi chưa có mô hình. |
| Phần thông minh | 1 | Đã chọn Logistic Regression L2, 10 đặc trưng, Elo đối chứng và chính sách chọn bài. | Diễn giải từ một dòng dữ liệu đến xác suất, cách xếp bài và lý do chọn. Giải thích giả định, hạn chế và cách kiểm tra ngưỡng 65%. |
| Tương tác ứng dụng và phần thông minh | 1 | [Kiến trúc](../architecture/SYSTEM_ARCHITECTURE.md), [API](../architecture/API_SPECIFICATION.md) và [module](../architecture/MODULE_DESIGN.md) mô tả luồng xử lý và 18 tuyến API. | Minh họa luồng cấp bài, chấm và cập nhật bằng sơ đồ tuần tự. Đối chiếu một yêu cầu trên giao diện với bản ghi CSDL, phiên bản mô hình và phản hồi. |

### Chức năng · 3 điểm

| Tiêu chí | Điểm | Bằng chứng hiện có | Việc cần hoàn thiện để bảo vệ điểm |
|---|---:|---|---|
| Người dùng nhập liệu được | 1 | Nền có thao tác bàn cờ, PGN, trình chỉnh sửa thế cờ và lựa chọn độ khó. | Demo tạo hồ sơ, đồng ý thu thập, đi quân, xin gợi ý, bỏ bài và nhập nước sai luật. Kiểm tra dữ liệu được lưu đúng một lần. |
| Hiện thực giải thuật thông minh | 1 | Có [Coach](../../src/engines/useCoach.ts) và Stockfish kế thừa. ML học từ hành vi mới có đặc tả. | Chạy được tạo đặc trưng, dự đoán, chọn bài, huấn luyện, đánh giá và cập nhật mô hình. Phân biệt mã nhóm viết, thư viện và tính năng kế thừa. |
| Hoạt động đủ chức năng | 1 | [Backlog](../planning/TASK_BREAKDOWN.md) và [kế hoạch kiểm thử](../development/TESTING_STRATEGY.md) đã xác định các trường hợp cần kiểm. | Chạy xuyên suốt hồ sơ → đánh giá đầu vào → luyện → lưu → bài tiếp → đánh giá cuối → tiến bộ. Thử tải lại, gửi lại, hai tab, hết giờ, kho cạn và thiếu mô hình. |

### Thông minh · 3 điểm

| Tiêu chí | Điểm | Bằng chứng hiện có | Việc cần hoàn thiện để bảo vệ điểm |
|---|---:|---|---|
| Mang lại trải nghiệm thông minh | 1 | Có quy tắc ưu tiên chủ đề yếu và độ khó vừa sức. | Trên cùng kho bài, dùng hai hồ sơ có điểm yếu khác nhau. Cho thấy bài nào được chọn, xác suất và lý do. Đo lợi ích qua bài kiểm tra mới tương đương. |
| Cải thiện trí thông minh bằng dữ liệu hiện tại và tương lai | 1 | Có [kế hoạch dữ liệu](../ml/DATA_PLAN.md), thiết kế huấn luyện lại, ngưỡng kích hoạt và khôi phục phiên bản. | Truy vết tương tác → lượt làm bài → tập dữ liệu → lần huấn luyện → phiên bản → đề xuất. So sánh mô hình cũ và mới trên cùng tập kiểm tra tương lai. |
| Thể hiện sự thông minh cho người dùng | 1 | [Đặc tả tính năng](../product/FEATURE_SPEC.md) đã nêu hồ sơ và báo cáo tiến bộ. | Hiển thị giải thích dễ hiểu, xác suất ước tính, số bài đã quan sát và thay đổi theo kỹ năng. Cho người học thấy kết quả vừa rồi ảnh hưởng thế nào đến bài tiếp theo. |

## 2. Thiết kế cần giải thích khi bảo vệ

### Dữ liệu từ người học đến mô hình

Sơ đồ rút gọn sau thể hiện các quan hệ cốt lõi theo thiết kế. Khi triển khai, đối chiếu lại với migration SQLite và bổ sung các bảng hỗ trợ còn lại trong ERD đầy đủ.

```mermaid
erDiagram
    USERS ||--|| LEARNER_PROFILES : has
    USERS ||--o{ TRAINING_SESSIONS : starts
    TRAINING_SESSIONS ||--o{ RECOMMENDATIONS : receives
    PUZZLES ||--o{ RECOMMENDATIONS : selected
    RECOMMENDATIONS ||--|| ATTEMPTS : creates
    ATTEMPTS ||--o{ INTERACTION_EVENTS : records
    ATTEMPTS ||--o{ HINT_EVENTS : includes
    ATTEMPTS ||--o{ MOVE_SUBMISSIONS : includes
    TRAINING_RUNS ||--o{ MODEL_VERSIONS : produces
    MODEL_VERSIONS o|--o{ RECOMMENDATIONS : predicts
```

### Luồng cấp bài và nhận phản hồi dự kiến

```mermaid
sequenceDiagram
    participant U as Người học
    participant UI as ChessMentor
    participant API as FastAPI
    participant DB as SQLite
    participant ML as Module ML
    U->>UI: Yêu cầu bài tiếp theo
    UI->>API: Gửi mã phiên luyện
    API->>DB: Lấy lịch sử đã kết thúc và bài đủ điều kiện
    DB-->>API: Hồ sơ, lịch sử và danh sách bài
    API->>ML: Tính đặc trưng, dự đoán và chọn bài
    ML-->>API: Bài, xác suất, lý do và phiên bản
    API->>DB: Lưu đề xuất, đặc trưng và lượt làm bài cùng giao dịch
    API-->>UI: Trả thế cờ và thông tin công khai
    UI-->>U: Hiện bài tập
    U->>UI: Đi quân hoặc xin gợi ý
    UI->>API: Gửi hành động và phiên bản trạng thái
    API->>DB: Ghi sự kiện, chốt nhãn và cập nhật hồ sơ khi kết thúc
    API-->>UI: Trả trạng thái mới hoặc kết quả
    UI-->>U: Phản hồi và đề nghị luyện tiếp
```

Khi chưa có mô hình, hệ thống dự kiến dùng Elo và thông báo đang dùng phương pháp dự phòng. Máy chủ kiểm tra nước đi và quyết định nhãn. Giao diện làm bài không nhận lời giải. Phần kiểm tra đầu vào và cuối kỳ phải chặn gợi ý, Coach và thông tin có thể làm lộ đáp án.

### Ba cơ chế cần phân biệt

1. **Hồ sơ cá nhân** cập nhật Elo và mức thành thạo Beta sau mỗi lượt đã kết thúc. Với Beta(1,1), người học tự giải đúng 3 trong 10 bài của một chủ đề có ước lượng trung bình bằng `(3+1)/(10+2) ≈ 33,3%`. Giao diện cần phân biệt tỷ lệ quan sát 3/10 với ước lượng này.
2. **Mô hình dự đoán** học trọng số chung từ dữ liệu nhiều người. Mục tiêu là xác suất giải đúng toàn bộ lời giải trong 300 giây mà không cần gợi ý. Nhãn dương chỉ dành cho `solved_no_hint`. Các lượt đã kết thúc khác nhận nhãn 0 theo quy ước hiện hành.
3. **Quy tắc chọn bài** dự kiến dành 80% lượt cho chủ đề yếu, 20% cho chủ đề ít luyện. Trong nhóm ưu tiên, chọn bài có xác suất gần 65%. Cần kiểm tra giả định này qua thử nghiệm ban đầu và giải thích cách xử lý hồ sơ mới.

Công thức dự đoán của Logistic Regression là

$$
P(y=1\mid x)=\frac{1}{1+e^{-(w^T x+b)}}
$$

Trong đó, `x` gồm độ khó, độ dài lời giải, ba cờ chủ đề, số lượt trước đó, tỷ lệ tự giải đúng trước đó, số gợi ý trung bình, thời gian trung vị và mức thành thạo chủ đề. `w` là các trọng số học được và `b` là hệ số chặn. Nhóm cần giải thích chuẩn hóa, vai trò của L2 và cách chọn tham số trên tập xác thực. Chỉ dùng lịch sử có `ended_at < started_at` của lượt đang dự đoán.

**Ví dụ đối chiếu được ngay** · [Dữ liệu mẫu](../../contracts/examples.json) có trình độ 1.200 và bài độ khó 1.000. Công thức Elo cho `1 / (1 + 10^((1000−1200)/400)) ≈ 0,760`, khớp xác suất 0,76 trong ví dụ. Đây là kết quả dự phòng trên dữ liệu giả lập. Chưa có kết quả huấn luyện Logistic Regression.

## 3. Kế hoạch dữ liệu và cách chứng minh cải thiện

**Rủi ro thiếu mẫu cho lần cập nhật thứ hai.** Kế hoạch hiện tại dự kiến 1.050 mẫu huấn luyện. Nếu V1 dùng 1.000 mẫu, còn 50 mẫu mới cho V2, thấp hơn ngưỡng 100 mẫu mới trong [đặc tả ML](../ml/ML_CONTRACT.md#L24). Mốc 1.000 mẫu cần được xác nhận với giảng viên vì thang điểm được cung cấp chưa quy định con số này.

| Chỉ tiêu | Kế hoạch đang ghi trong repo | Phương án dự phòng đề xuất |
|---|---:|---:|
| Người × buổi × bài luyện | 30 × 4 × 15 | 36 × 4 × 15 |
| Tổng lượt thô | 1.800 | 2.160 |
| Lượt hợp lệ mục tiêu | 1.500 | 1.800 |
| Tập huấn luyện tích lũy | 1.050 | 1.260 |
| Trong đó dành cho V1 | 1.000 giả định | 1.000 |
| Phần mới bổ sung cho V2 | 50 | 260 |
| Tập xác thực | 225 | 270 |
| Tập kiểm tra khóa | 225 | 270 |

Đây là dự toán. Phương án 36 người cần cân đối lại số người trong mỗi nhóm thực nghiệm. Nếu chia đều sẽ là 18 người mỗi nhóm thay cho 15. Ghi nhận số thực tham gia và bỏ cuộc.

- Tách kho puzzle khỏi dữ liệu tương tác. Một puzzle công khai không cung cấp kết quả của một người học cụ thể. Chỉ tính lượt thật đã kết thúc, có sự đồng ý và là lần đầu người học gặp nhóm thế cờ đó.
- Khóa trước các mốc thời gian, nhóm thế cờ, cách chia tập và tiêu chí kích hoạt. Nếu cần V1 thực sự hoạt động trước khi thu thêm 100 lượt, phải dành dữ liệu xác thực cho V1 trước giai đoạn thu mới. Lập lịch riêng cho lần cập nhật tiếp theo.
- Nếu chỉ có một tập xác thực cuối giai đoạn thu, có thể so sánh hồi cứu hai mô hình huấn luyện trên hai đoạn lịch sử lồng nhau. Trình bày rõ cách làm này khi báo cáo và phân biệt với bằng chứng cập nhật trực tiếp trên hệ thống.
- Giữ nguyên tập kiểm tra tương lai cho đánh giá cuối. Không lấy mẫu xác thực hoặc kiểm tra bù vào tập huấn luyện. Dữ liệu giả lập chỉ phục vụ kiểm thử và phải ghi rõ nguồn.

### Bảng kết quả cần điền sau thực nghiệm

| Phương pháp | Mẫu huấn luyện dự kiến | Log Loss ↓ | Brier ↓ | AUC ↑ nếu đủ hai lớp | Phiên bản và mã kiểm tra |
|---|---:|---|---|---|---|
| Elo đối chứng | — | Chờ đo | Chờ đo | Chờ đo | Chờ ghi |
| Logistic Regression V1 giữ nguyên | 1.000 | Chờ đo | Chờ đo | Chờ đo | Chờ ghi |
| Logistic Regression V2 cập nhật | 1.260 | Chờ đo | Chờ đo | Chờ đo | Chờ ghi |

So sánh trên cùng các lượt kiểm tra. Báo số mẫu, phân bố lớp và khoảng tin cậy lấy mẫu lại theo người học. Nếu V2 không qua ngưỡng xác thực, giữ mô hình cũ và giải thích quyết định. Chỉ kết luận chất lượng dự đoán tăng khi kết quả đánh giá hỗ trợ.

Đo **tiến bộ người học** riêng theo [kế hoạch thực nghiệm](../ml/EVALUATION.md). Dùng hai bộ đề mới tương đương, mỗi bộ 12 bài gồm 4 fork, 4 pin và 4 mate, không gợi ý. So sánh thay đổi điểm trước và sau giữa nhóm luyện cố định và nhóm cá nhân hóa. Tỷ lệ đúng lúc luyện có thể tăng do hệ thống chọn bài dễ hơn.

## 4. Trải nghiệm cần cho giảng viên thấy

Ví dụ dưới đây chỉ minh họa giao diện. Khi demo, dùng số đo từ hồ sơ được phép sử dụng và ghi rõ nếu đang dùng dữ liệu giả lập.

| Tình huống | Nội dung cần hiển thị |
|---|---|
| Người mới | Mời làm đánh giá đầu vào, nêu rõ khi đang dùng Elo dự phòng. |
| Hai hồ sơ cùng kho bài | Hồ sơ A yếu đòn đôi (fork), hồ sơ B yếu ghim quân (pin). Cố định điều kiện chọn và hạt giống ngẫu nhiên để giải thích sự khác biệt. |
| Đang luyện | Bàn cờ, tiến độ 7/15, thời gian còn lại, khả năng tự giải ước tính và nút gợi ý. Tránh công khai chủ đề nếu đó chính là nội dung gợi ý. |
| Vừa hoàn thành bài | Hiển thị kết quả, giải thích điểm yếu và tác động đến lần chọn bài sau. |
| Xem tiến bộ | Số bài theo chủ đề, mức thành thạo ước tính, điểm trước và sau, thời gian và số gợi ý. |

Ví dụ phản hồi sau bài luyện

> Bạn tự giải đúng 3 trong 10 bài ghim quân gần nhất. ChessMentor sẽ ưu tiên kỹ năng này và điều chỉnh độ khó theo kết quả các bài tiếp theo.

## 5. Các vấn đề cần xử lý trong repo

| Ưu tiên | Phát hiện | Hướng xử lý |
|---|---|---|
| Cao | [PRD dòng 8](../product/PRD.md#L8) yêu cầu ba mức gợi ý. [Đặc tả tính năng](../product/FEATURE_SPEC.md#L17) và [API](../architecture/API_SPECIFICATION.md#L24) chỉ mở một mức trong MVP. | Đồng bộ mô tả MVP với quyết định hiện hành. Phân biệt miền giá trị 1–3 trong contract với mức đang cho dùng. |
| Cao | [Script audit](../../scripts/audit_dataset.py#L35) chấp nhận hai gợi ý và lượt tự giải đúng sau 301 giây trong thử nghiệm giả lập. | Thêm kiểm tra quy tắc MVP, trường hợp sát mốc 300 giây và kiểm thử hồi quy. Xác nhận cách xử lý đúng thời điểm hết giờ ở máy chủ. |
| Cao | Thiếu dữ liệu thật và mã chạy cho FastAPI, SQLite, huấn luyện, cập nhật và giao diện học viên. | Hoàn thành luồng luyện tập tối thiểu trước khi thu thật. Chốt phương án dữ liệu V1/V2 sau pilot. |
| Cao | [Ma trận môn học](../product/COURSE_REQUIREMENTS.md) hiện tập trung ba yêu cầu AI. | Dùng bảng ở mục 1 để theo dõi đủ mười tiêu chí tính điểm cùng khoản trừ trình bày. Gắn bằng chứng sau mỗi lần nghiệm thu. |
| Trung bình | [API](../architecture/API_SPECIFICATION.md#L5), [README module](../../src/modules/README.md) và [cấu trúc dự án](../development/PROJECT_STRUCTURE.md) còn phân công khác [ownership hiện hành](../planning/MODULE_OWNERSHIP.md). | Chốt người phụ trách từng màn hình và API theo chức năng, phân biệt người triển khai với người điều phối file chung. |
| Trung bình | Thiếu ERD đầy đủ, bản phác giao diện, lý thuyết có nguồn và báo cáo đo đạc. | Bổ sung vào tài liệu tương ứng trước bảo vệ. Dùng sơ đồ mục 2 làm bản nháp. |
| Thấp | [README](../../README.md) còn lệnh chuyển thư mục theo đường dẫn ổ E của máy khác. | Dùng đường dẫn tương đối và thử lại trên máy demo. |

Nếu cần tách tài liệu, ưu tiên `architecture/ERD.md`, `architecture/SEQUENCE_DIAGRAMS.md`, `product/UI_DESIGN.md` và `ml/THEORETICAL_BACKGROUND.md` trong `docs/`. Khi có số đo, bổ sung kết quả thực nghiệm và kiểm thử. Nhóm có thể dùng chính tài liệu này để theo dõi điểm và chuẩn bị bảo vệ.

## 6. Kế hoạch bốn tuần và người phụ trách

Theo [phân công](../planning/MODULE_OWNERSHIP.md) và [kế hoạch hiện hành](../planning/IMPLEMENTATION_PLAN.md), mỗi người chịu trách nhiệm cả giao diện, API, phần lưu trữ, kiểm thử và tài liệu của chức năng mình.

| Thành viên | Đầu ra cần bảo vệ | Reviewer |
|---|---|---|
| TV1 — Trần Nhựt Phong | Hồ sơ, đồng ý thu thập, đánh giá đầu vào và cuối kỳ, báo cáo tiến bộ | TV2 |
| TV2 — Lê Tiến Hưng | Kho bài, bàn cờ, chấm nước đi, tương tác, lưu và xuất dữ liệu | TV3, TV1 kiểm API công khai |
| TV3 — Khổng Phú Cường | Dự đoán, chọn bài, giải thích, cập nhật mô hình và đánh giá | TV1, TV2 kiểm dữ liệu |

- [ ] **Tuần 1** · Tuyển người từ ngày đầu. Chạy hồ sơ → mở bài → đi quân → lưu → nhận bài tiếp bằng Elo. Chốt cách thu và lịch kiểm định.
- [ ] **Tuần 2** · Hoàn thành gợi ý, đánh giá đầu vào, báo cáo, xuất dữ liệu và kiểm tra chất lượng. Chạy pilot rồi mới thu chính thức.
- [ ] **Tuần 3** · Theo dõi số mẫu hợp lệ sau lọc, huấn luyện V1, cập nhật V2 khi đủ điều kiện, kiểm tra đề xuất và khôi phục phiên bản.
- [ ] **Tuần 4** · Kiểm tra cuối kỳ, đánh giá trên tập khóa, hoàn thiện báo cáo, thử trên máy mới và diễn tập.

## 7. Kịch bản bảo vệ và khoản trừ trình bày

| Thời gian đề xuất | Nội dung | Phụ trách |
|---|---|---|
| 0–1 phút | Nhu cầu người học, mục tiêu và đóng góp riêng của nhóm | TV1 |
| 1–2 phút | Kiến trúc, ERD và luồng dữ liệu | TV2 |
| 2–3 phút | Một ví dụ đầu vào, xác suất dự đoán và chọn bài | TV3 |
| 3–5 phút | Đi quân, xin gợi ý, chấm bài và truy vết kết quả đã lưu | TV2 |
| 5–6 phút | Hai hồ sơ cùng kho bài nhận đề xuất khác nhau | TV3 |
| 6–8 phút | Cập nhật từ dữ liệu đã thu, so V1/V2, giải thích quyết định kích hoạt hoặc từ chối | TV3 |
| 8–9 phút | Báo cáo tiến bộ và điểm trước, sau | TV1 |
| 9–10 phút | Kết luận, hạn chế và hướng phát triển | TV1 |

Chuẩn bị bản sao CSDL demo đã ẩn danh, bản ghi dự phòng, thông tin phiên bản và số lượng mẫu thật. Không sửa tập kiểm tra để làm đẹp kết quả. Cả nhóm nên trả lời được các câu hỏi sau.

1. Chessany và Stockfish cung cấp gì? Nhóm tự phát triển phần nào?
2. Vì sao chọn Logistic Regression với quy mô dữ liệu này?
3. Một mẫu học được tạo ra từ những hành động nào? Nhãn do ai xác định?
4. Dữ liệu puzzle công khai khác dữ liệu tương tác người học thế nào?
5. Hệ thống xử lý người mới và mô hình bị thiếu ra sao?
6. Vì sao chọn xác suất mục tiêu 65%? Kiểm tra giả định này bằng cách nào?
7. Làm sao tránh dùng gợi ý, thời gian hoặc nhãn tương lai để dự đoán chính bài đang làm?
8. Làm sao phân biệt cập nhật hồ sơ với huấn luyện lại mô hình?
9. Nếu V2 kém hơn V1, hệ thống xử lý thế nào?
10. Bằng chứng nào cho thấy người học thực sự tiến bộ?
11. Khi có thêm 10.000 lượt, nhóm sẽ huấn luyện và đánh giá lại ra sao?

## 8. Kiểm tra thực tế và giới hạn

| Kiểm tra tại thời điểm rà soát | Kết quả |
|---|---|
| Đối chiếu SHA-256 với [manifest Chessany](../upstream/chessany/import-manifest.json) | 150/150 tệp trùng bản nhập, gồm 52 tệp trong `src/`. |
| `python scripts/check_docs.py` | Đạt kiểm tra cây tài liệu, liên kết, 14 entity, 18 tuyến API và tham chiếu dữ liệu mẫu. |
| `python scripts/check_audit.py` | Đạt các ca kiểm thử dữ liệu giả lập sẵn có. |
| `python scripts/audit_dataset.py --help` | Hiển thị hướng dẫn sử dụng. |
| Hai phép thử bổ sung trong bộ nhớ với ngưỡng train tạm đặt bằng 1 | Script chấp nhận `solved_no_hint` sau 301 giây và `solved_with_hint` với 2 gợi ý. Cần bổ sung kiểm tra nghiệp vụ. |
| Build và kiểm thử trình duyệt | Chưa chạy lại trong lần rà soát này. Workspace chưa có `node_modules`. Xem [lịch sử kiểm tra](../quality/VALIDATION.md) cho kết quả trước đó. |
| API, migration, huấn luyện và dữ liệu thật | Chưa có bằng chứng chạy tại phiên bản được đánh giá. Chưa thể kết luận mô hình hoặc người học đã cải thiện. |

**Phạm vi bàn giao** · Tài liệu này phục vụ đánh giá và lập kế hoạch. Giữ nguyên mã ứng dụng, API, schema, enum, đặc trưng và phân công đã chốt. Đề nghị TV1 rà trải nghiệm và đánh giá học tập, TV2 rà CSDL và tích hợp, TV3 rà phương pháp ML cùng kế hoạch dữ liệu. Chưa ghi nhận phê duyệt của reviewer.
