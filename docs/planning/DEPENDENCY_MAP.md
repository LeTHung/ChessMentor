# Dependency và đường găng

```mermaid
flowchart LR
 T01 --> T02 --> T03
 T01 --> T04
 T02 --> T05
 T04 --> T05
 T03 --> T06
 T05 --> T06
 T05 --> T07
 T06 --> T08
 T07 --> T08
 T07 --> T09
 T04 --> T09
 T06 --> T10
 T09 --> T11
 T10 --> T11
 T11 --> T12
 T07 --> T12
 T11 --> T13
 T12 --> T13
 T08 --> T14
 T12 --> T14
 T13 --> T14 --> T15
```

Đường găng: nền Chessany/contract→slice→thu dữ liệu→snapshot→train/registry→đánh giá→demo. Lịch chính 4 tuần: P0 ngày 1–3, P1 ngày 4–7, P2 tuần 2, P3 tuần 3, P4 tuần 4. Tuyển người chạy từ ngày 1, không chờ slice; thu chính thức ngày 10–19 sau pilot và khóa protocol. Scaffold lệnh cập nhật và quy tắc đề xuất bằng fixture trong tuần 2 để không dồn toàn bộ vào ngày 20–21. T03 mock hồ sơ/đánh giá trên nền Chessany và T04 importer độc lập sau contract/kiến trúc; T08 UI và T09 ML song song sau telemetry. Handoff schema trước code; mỗi lần đổi hợp đồng theo PR.

Trên `dev`, nền khối TV2 (`T04/T05/T07`: bộ 3.000 bài `backend/app/puzzles.json`, `schema.sql` 17 bảng, `attempts.py`, `export_training.py`, `TrainingScreen.tsx`) đã được hợp nhất qua PR #4–#5; **TV1** và **TV3** tích hợp trực tiếp dựa trên contract `T02` và `attempts.py` mà không phải chờ hoàn thiện toàn bộ giao diện cuối. Danh sách ID/owner/nghiệm thu chuẩn ở [backlog](TASK_BREAKDOWN.md).
