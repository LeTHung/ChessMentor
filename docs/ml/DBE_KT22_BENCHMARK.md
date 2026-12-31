# Kiểm chứng bổ sung trên dữ liệu người học thật `DBE-KT22`

> **Tách bạch miền dữ liệu:** `DBE-KT22` là dữ liệu sinh viên giải bài tập môn **Cơ sở dữ liệu (ANU, 2019–2022)**, **không phải** dữ liệu người chơi cờ vua ChessMentor. Tài liệu này chỉ dùng để kiểm chứng độc lập rằng pipeline `Logistic Regression L2` + đặc trưng hành vi (`prior_no_hint_rate`, `prior_mean_hints`, `prior_median_duration_ms`, `theme_mastery`) + `Validation Gate` hoạt động hiệu quả trên dữ liệu học thật có gợi ý và thời gian. Không thay thế dữ liệu `source="real"` cờ vua, không đưa CSV/JSONL thô vào Git, và không sửa [contracts/v1.json](../../contracts/v1.json).

## 1. Nguồn gốc & tái lập

- **Bài báo & DOI gốc:** `arXiv:2208.12651v3` — [ADA Dataverse `doi:10.26193/6DZWOH`](https://dataverse.ada.edu.au/dataset.xhtml?persistentId=doi:10.26193/6DZWOH) (đã duyệt đạo đức ANU `HREC 2017/543`).
- **Mirror sử dụng:** `Unggi/dbe-kt22_raw_data` trên Hugging Face (commit `be0a892587b7758f0741afa5f3863fe2790b36f3`, do server ADA Dataverse tạm `503` lúc tải ngày 31/12/2026).
- **SHA256 4 file gốc** (đặt cục bộ trong `data/private/dbe_kt22/raw/`, bị `.gitignore`):
  - `Transaction.csv` (`161.953` dòng): `c5f554ed776bce9ce9a556b21afcab894e963bf8ea5adae94668a98282c13af6`
  - `Questions.csv`: `de82e5f851f6488622572208df300b41d2a878bcaf5d9e515b27de72bd577c3b`
  - `KCs.csv`: `30af2574cc68460ba8d9518fc2ec243b2494ff14b5dff9659e4de87dc3c2b510`
  - `Question_KC_Relationships.csv`: `e9726b6d87d30c352874abf0f9e1be9c066048dbbcf399e946e2eeb59d7065f3`
- **Lệnh tái lập:**

```bash
python scripts/prepare_dbe_kt22.py --data-dir data/private/dbe_kt22 --seed 42
```

Script sinh `attempts.jsonl`, `manifest.json` và `eval_summary.json` ngay trong `data/private/dbe_kt22/` (ngoài Git).

## 2. Phễu lọc & chia tập chống rò rỉ (`seed = 42`)

- **Tổng dòng gốc `Transaction.csv`:** `161.953`.
- **Đã loại:** `is_hidden = 3.564`, thời gian âm (`end_time < start_time`) `= 2`, lặp `(student_id, question_id)` `= 351`, câu hỏi giao nhau giữa các tập thời gian `= 73.897`.
- **Còn lại:** **`84.139` mẫu sạch** (`source = "external_real_dbe_kt22"`), nhãn `label = 1` chỉ khi làm đúng, không dùng gợi ý và `< 300s`:
  - `train`: `76.879` (`148` câu; `label=1`: `54.857`, `label=0`: `22.022`)
  - `validation`: `3.409` (`31` câu; `label=1`: `2.582`, `label=0`: `827`)
  - `test`: `3.851` (`33` câu; `label=1`: `2.750`, `label=0`: `1.101`)
- **Mốc thời gian cắt UTC:** `train/val = 2021-08-11T10:38:22.406000Z`, `val/test = 2021-11-06T02:32:53.447000Z`.
- **Phân bố `status`:** `solved_no_hint = 60.189`, `failed = 18.506`, `timeout (>= 300s) = 3.880`, `solved_with_hint = 1.564`.
- **Đặc trưng tương đương (7 đặc trưng nhân quả `ended_at < started_at`):** `question_difficulty`, `kc_count`, `prior_count`, `prior_no_hint_rate`, `prior_mean_hints`, `prior_median_duration_ms`, `theme_mastery` (không có `FEN`, `solution_plies`, `puzzle_rating` Elo hay `fork/pin/mate` do khác miền).

## 3. Kết quả kiểm chứng ngoại tuyến (tập `test` `N = 3.851`)

| Mô hình | LogLoss ↓ | Brier ↓ | AUC ↑ |
| :--- | :---: | :---: | :---: |
| `Prior_Rate` | `0.598440` | `0.204161` | `0.500000` |
| `Difficulty_Baseline` | `0.581647` | `0.196948` | `0.604125` |
| `GaussianNB` | `1.038456` | `0.336194` | `0.664508` |
| `kNN_k15` | `0.722143` | `0.215957` | `0.596747` |
| `DecisionTree_d5` | `0.565568` | `0.189840` | `0.667680` |
| `LogReg_V1_60pct` | `0.557685` | `0.188109` | `0.682950` |
| **`LogReg_V2_100pct_C10.0`** | **`0.556659`** | **`0.187660`** | **`0.684803`** |

- **Kiểm định `Validation Gate` (`V1 60% train → V2 100% train`):**
  - `V1`: `LogLoss = 0.505089`, `Brier = 0.165144`, `AUC = 0.709561`
  - `V2 (C = 10.0)`: `LogLoss = 0.504654`, `Brier = 0.164952`, `AUC = 0.710065`
  - `delta_log_loss = -0.000435`, `delta_brier = -0.000192` → **`gate_accepted = false`** (từ chối cập nhật do chưa đạt ngưỡng cải thiện `0.005`, minh họa đúng cơ chế bảo vệ mô hình khi `V1` đã bão hòa ở ~46K mẫu).
- **Trọng số chuẩn hóa `Logistic Regression` (`V2`):** `prior_no_hint_rate = +0.34829`, `theme_mastery = +0.29968`, `prior_count = -0.28438`, `question_difficulty = -0.18180`, `prior_median_duration_ms = +0.08747`, `kc_count = -0.05960`, `prior_mean_hints = -0.05351`.

## 4. Hạn chế

- Khác miền với cờ vua (`relational_databases` ≠ `chess`), thiếu `Pretest`/`Posttest` A/B và không kiểm định được [audit_dataset.py](../../scripts/audit_dataset.py) cờ vua.
- Một số dòng gốc năm 2019 có `start_time == end_time` (`duration_ms = 0`); script giữ nguyên trung thực không chỉnh sửa.
- Số dòng của mirror Hugging Face là `161.953` (ít hơn con số `167.222` ghi tại Bảng 1 bài báo gốc).
- Mọi kết quả sản phẩm ChessMentor vẫn phải đối chiếu riêng cùng `benchmark_sim_v1` (`synthetic`) và dữ liệu cờ vua người thật thu trực tiếp từ app khi triển khai.
