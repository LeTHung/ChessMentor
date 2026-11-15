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

Đường găng: quyền/contract→slice→thu dữ liệu→snapshot→train/registry→đánh giá→demo. Tuyển người chạy từ P0, không chờ slice. T03 UI mock và T04 importer độc lập sau contract/kiến trúc; T08 UI và T09 ML song song sau telemetry. Handoff schema trước code; mỗi lần đổi hợp đồng theo PR.

Không để TV3 đợi backend xong toàn bộ: fixture T02 + 100 puzzle T04 đủ viết feature/model skeleton; không để TV1 chờ ML: API baseline T05. Danh sách ID/owner/nghiệm thu chuẩn ở [backlog](TASK_BREAKDOWN.md).
