# Tiêu chí nghiệm thu

| Mã | Bằng chứng cần | Owner |
|---|---|---|
| AC1 | Hồ sơ/consent, pretest→practice→dashboard thật | TV1 |
| AC2 | Mở→trả→lưu→next cuối tuần 1; multi-ply và server label | TV2 |
| AC3 | Retry cùng key và 2 tab không nhân đôi | TV2 |
| AC4 | ≥1.000 real hợp lệ, riêng train nếu yêu cầu; audit/provenance/split | TV3 |
| AC5 | Feature cutoff replay và không current hint/time leakage | TV3 |
| AC6 | Baseline/LR/frozen/update report cùng holdout, có CI/giới hạn | TV3 |
| AC7 | Retrain có version/gate/rollback, thiếu model vẫn luyện | TV2 |
| AC8 | Pre/post bài mới tương đương; không kết luận từ practice accuracy | TV1+TV3 |
| AC9 | Máy mới/demo theo README, quyền sử dụng/tài nguyên rõ | TV2 |

Hiện AC sản phẩm chưa được nghiệm thu. Check tài liệu không thay evidence runtime. Khi demo chỉ có synthetic phải ghi rõ chưa chứng minh hiệu quả thật. [Demo](../ml/EVALUATION.md), [DoD](DEFINITION_OF_DONE.md).
