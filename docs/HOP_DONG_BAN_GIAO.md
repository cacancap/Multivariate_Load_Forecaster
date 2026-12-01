# Hợp đồng bàn giao đầu vào – đầu ra (Giai đoạn 1 · Tetouan)

Tài liệu này khóa định dạng **6 giao diện cốt lõi (G1–G6)** để 5 thành viên A–E làm việc song song và ghép code trơn tru trên `main`.

> **Nguyên tắc 1 chủ sở hữu:** Mỗi tệp bàn giao chỉ có **đúng một người tạo**. Các thành viên còn lại chỉ đọc hoặc gọi hàm theo đúng hợp đồng, không tự sửa tệp của người khác.

---

## 1. Ví dụ chuẩn một hàng dữ liệu thật (Zone 1)

- Giờ phát hành (`origin_time`): `2017-03-01 12:00:00`
- Giờ đích (`target_time`, `horizon = 1`): `2017-03-01 13:00:00`
- Thời tiết trễ 1 giờ (`2017-03-01 11:00:00`): `temperature = 16.86`
- Giá trị thực đo tại giờ đích (`y_true`, dòng `source_line = 8576` trong CSV gốc): `34517.10638`
- Đối chứng ngày trước (`day_lag`, đo lúc `2017-02-28 13:00:00`): `35188.47458`
- Sai số tuyệt đối của đối chứng ở hàng này: `|35188.47458 - 34517.10638| = 671.36820`

---

## 2. Bản đồ 6 giao diện cốt lõi (Giai đoạn 1)

| Mã | Tệp bàn giao | Chủ sở hữu | Người đọc & mục đích sử dụng |
|---|---|---|---|
| **G1** | `data/tetouan/observations.parquet` | **A** | • **B** đọc để tạo `samples_<zone>.parquet` và hàm `build_features(obs, origins, zone)`.<br>• **D** đọc để đối chiếu nhãn thực tại đúng mốc `HH:00`.<br>• **E** đọc để lấy lịch sử đầu vào cho demo và vẽ đường thực đo 24 giờ. |
| **G2** | `data/tetouan/splits.json` | **D** | • **A** đọc để khóa ranh giới phần phát triển khi vẽ EDA (không đụng tập kiểm thử).<br>• **C** đọc để chia tập huấn luyện, 3 fold kiểm định mở rộng và tập kiểm thử cuối.<br>*(B không cần đọc `splits.json` vì B tạo mẫu trên toàn bộ lưới giờ nhân quả trước khi chia tập.)* |
| **G3** | `data/tetouan/samples_<zone>.parquet` + `data/tetouan/features.json`<br>*(kèm hàm `build_features(obs, origins, zone)`)* | **B** | • **C** đọc `samples_<zone>.parquet` và `features.json` để huấn luyện cấu hình `base` và `base + weather`.<br>• **D** đọc `day_lag`, `week_lag`, `y_true` để tính đối chứng và đối chiếu khóa khi chấm.<br>• **E** gọi `build_features()` để tạo đầu vào 24 bước tại thời điểm phát hành demo. |
| **G4** | `outputs/tetouan/<run>/predictions.parquet`<br>*(kèm `models/<zone>/<model>-h<h>.joblib` và `predict_saved(model_dir, features_df, zone, model)`)* | **C** | • **D** đọc `predictions.parquet` để ghép nhãn thực, lọc tập cặp giờ chung và chấm điểm.<br>• **E** gọi `predict_saved()` cùng bộ mô hình đã lưu để tạo dự báo 24 giờ khi demo. |
| **G5** | `outputs/tetouan/<run>/scores.csv` | **D** | • **B** đọc để đánh giá tác động có/không thời tiết.<br>• **E** đọc để kiểm tra nhất quán số liệu hiển thị trên demo và tổng hợp vào báo cáo. |
| **G6** | `outputs/tetouan/<run>/forecast.csv`<br>*(tạo bằng cách gọi `build_features()` của B + `predict_saved()` của C)* | **E** | • **Cả nhóm (A–E)** dùng để vẽ biểu đồ 24 giờ và minh họa trực tiếp khi bảo vệ. |

---

## 3. Đặc tả chi tiết từng giao diện

### G1 · `data/tetouan/observations.parquet` *(Chủ sở hữu: A)*
- **Index**: `observation_time` — `DatetimeIndex` **naive** (không timezone), lưới đều 10 phút, duy nhất, tăng dần (`(idx == idx.floor("10min")).all()`).
- **8 cột số đo bắt buộc** (kiểu số thực `float`, không chứa `±inf`; giá trị tải khác null phải `> 0`):
  - `zone1_load`, `zone2_load`, `zone3_load`
  - `temperature`, `humidity`, `wind_speed`, `general_diffuse`, `diffuse`
- **2 cột siêu dữ liệu (tùy chọn, khuyến nghị giữ theo `origin/EDA`)**:
  - `source_line`: kiểu số nguyên cho phép thiếu (**nullable integer**, ví dụ `Int64`), cho phép `<NA>` ở mốc chèn thiếu, mọi giá trị hiện hữu phải `>= 2`.
  - `event_id`: kiểu chuỗi (`string` hoặc `object`), **cho phép chuỗi rỗng `""` hoặc `NaN`/`None`**.
  - **Cảnh báo:** `source_line` và `event_id` là siêu dữ liệu kiểm toán, **tuyệt đối không** đưa vào tập đặc trưng huấn luyện của B/C.

### G2 · `data/tetouan/splits.json` *(Chủ sở hữu: D)*
- **Cấu trúc JSON**: `{"folds": [block_1, block_2, block_3], "test": block_test}`.
- Mỗi `block` gồm 4 khóa ISO timestamp theo đồng hồ nguồn: `train_start`, `train_end`, `eval_start`, `eval_end`.
- **Quy ước ranh giới 80/20 chuẩn (Tetouan 2017)**:
  - `train_end` là **`origin_time` cuối cùng** được phép dùng để sinh mẫu huấn luyện (`2017-10-18T03:00:00` cho tập test).
  - `target_time` cuối cùng của phần phát triển là **`2017-10-19T03:00:00`** (ứng với `origin_time = 2017-10-18T03:00:00` ở bước `horizon = 24`).
  - `eval_start` của tập kiểm thử là **`2017-10-19T04:00:00`**.
- **Ràng buộc chống rò rỉ (Embargo ≥ 24 giờ)**: Mọi block bắt buộc thỏa `train_start <= train_end`, `eval_start <= eval_end`, và `train_end + 24h < eval_start` (đảm bảo mọi nhãn `target_time` của tập train đều nằm **trước** `eval_start`).

### G3 · `data/tetouan/samples_<zone>.parquet` & `data/tetouan/features.json` *(Chủ sở hữu: B)*
- **Tách theo vùng**: `samples_zone1.parquet` (thực nghiệm chính), `samples_zone2.parquet`, `samples_zone3.parquet` (mở rộng Giai đoạn 2).
- **Khóa chính (duy nhất)**: `(zone, origin_time, target_time, horizon)` với `zone` bằng `"zone1" | "zone2" | "zone3"`, `horizon ∈ 1..24`, và `target_time == origin_time + horizon * 1h`.
- **Cột bắt buộc**:
  - Khóa & nhãn: `zone`, `origin_time`, `target_time`, `horizon`, `y_true`
  - Cột phục vụ đối chứng của D: `day_lag` (tải tại `target_time - 24h`), `week_lag` (tải tại `target_time - 168h`)
  - Toàn bộ cột đặc trưng khai báo trong `features.json`
- **`features.json`**: `{"base": [...], "weather": [...]}` — hai danh sách **không rỗng**, **không giao nhau**, và không chứa cột khóa/nhãn/siêu dữ liệu (`zone`, `origin_time`, `target_time`, `horizon`, `y_true`, `source_line`, `event_id`).
- **Hàm dùng chung bắt buộc**: `build_features(obs: pd.DataFrame, origins, zone: str = "zone1") -> pd.DataFrame` — dùng chung cho cả lúc tạo bảng huấn luyện và lúc **E** suy luận demo tại một `origin_time` bất kỳ.

### G4 · `outputs/tetouan/<run>/predictions.parquet` *(Chủ sở hữu: C)*
- **Khóa chính (duy nhất)**: `(zone, split, fold, model, origin_time, target_time, horizon)`.
- **Cột bắt buộc**: `zone`, `split` (`"validation"` hoặc `"test"`), `fold` (số nguyên `1..3` cho validation, `0` cho test), `model`, `origin_time`, `target_time`, `horizon` (`1..24`), `y_true` (hữu hạn), `y_pred` (hữu hạn).
- **Ràng buộc thời gian**: `target_time == origin_time + horizon * 1h`.
- **Mô hình đã lưu & hàm nạp**: lưu tại `models/<zone>/<model>-h<h>.joblib` (gồm `estimator`, `columns`, `zone`, `model`, `horizon`, `latest_train_target`) kèm hàm `predict_saved(model_dir, features_df, zone, model)` để **E** gọi lại khi demo.

### G5 · `outputs/tetouan/<run>/scores.csv` *(Chủ sở hữu: D)*
- **Khóa chính (duy nhất)**: `(zone, split, fold, model, slice, horizon)`.
- **Cột bắt buộc**: `zone`, `split`, `fold`, `model`, `slice` (`"overall"`, `"horizon"`, v.v.), `horizon` (`0` cho tổng hợp, `1..24` cho từng bước), `n`, `mae`, `rmse`, `mape_percent`, `expected_n`, `coverage` (`0 <= coverage <= 1`).
- **Nguyên tắc chấm công bằng**: mọi mô hình và đối chứng (`day_prior`, `week_prior`) trong cùng `(zone, split, fold)` phải được chấm trên **cùng tập cặp `(origin_time, target_time, horizon)` hợp lệ**.

### G6 · `outputs/tetouan/<run>/forecast.csv` *(Chủ sở hữu: E)*
- **Cách tạo**: **E** gọi `build_features(obs, [origin], zone)` của **B** và `predict_saved(model_dir, features_df, zone, model)` của **C**; tuyệt đối không tự tính lại đặc trưng hay nạp trực tiếp cột tương lai.
- **Cột bắt buộc**: `zone`, `origin_time`, `target_time`, `horizon`, `model`, `y_pred` (tất cả hữu hạn).
- **Ràng buộc**: mỗi nhóm `(zone, model, origin_time)` phải có **đủ đúng 24 bước liên tiếp `1..24`** và `target_time == origin_time + horizon * 1h`.

---

## 4. Điểm cần chỉnh trên nhánh `origin/EDA` của A trước khi merge vào `main`

Qua đối chiếu thực tế sản phẩm của **A** trên `origin/EDA` với mốc chia thời gian `splits.json` (`validation`: `27/07 → 19/10`, `test`: `19/10 → 30/12`), nhóm thống nhất **4 điều chỉnh sau** trước khi merge nhánh A vào `main`:

| # | Phát hiện trên `origin/EDA` | Thực tế kiểm chứng | Cách xử lý thống nhất |
|---|---|---|---|
| **1** | Phiếu `TRAO_DOI_THONG_TIN_PHAN_B_D.md` (mục `D4`) và `QUY_TAC_LAM_SACH.md` đề nghị **D** chấm thêm bản bỏ 28 giờ sự kiện chuyển tải Z1↔Z2 (`20–21/04/2017`). | Khoảng `20–21/04/2017` nằm **100% trong tập `train`** của cả 3 fold validation lẫn tập test — không có mẫu `eval` nào chạm 28 giờ này. | Giữ nguyên giá trị và cờ `event_id = "zone12_transfer_20170420"` trong `observations.parquet`. Chuyển lưu ý xử lý sự kiện này sang **B và C** (ảnh hưởng nhãn train và lag 24h/168h tuần `21–28/04`), **không yêu cầu D chấm lọc**. |
| **2** | `EDA_TETOUAN.md` và mục `D6` đề nghị **D** báo riêng sai số trong tháng Ramadan (`27/05–26/06/2017`). | Toàn bộ tháng Ramadan nằm **100% trong tập `train`** (trước `27/07`), không xuất hiện trong validation hay test. | **Bỏ yêu cầu D chấm riêng tháng Ramadan.** Nếu **B/C** thử cờ `is_ramadan`, cần ghi rõ cờ này luôn bằng `0` ở val/test nên chỉ có tác dụng hấp thụ tải đêm dị biệt trong tập train (*de-bias*). |
| **3** | Mốc kết thúc phần phát triển ghi là `2017-10-19 03:00`. | An toàn với tập test (`eval_start = 2017-10-19 04:00`), vì `target_time` cuối của train là `19/10 03:00` ứng với `origin_time` cuối `18/10 03:00`. | Ghi rõ trong báo cáo A sự phân biệt giữa **`origin_time` cuối train (`18/10 03:00`)** và **`target_time` cuối phát triển (`19/10 03:00`)** để B/C/D không lệch nhau 24 giờ. |
| **4** | Cột `wind_speed` có hành vi 2 bậc hẹp (~0,08 và ~4,9); có `valid_hours.csv` làm bảng phụ. | Cấu trúc `observations.parquet` đa vùng của A rất tốt và sạch. | **Giữ nguyên** `observations.parquet` của A (gồm cả `wind_speed`, `source_line`, `event_id`). Việc dùng hay loại `wind_speed` do **B** quyết định trong `features.json`. `valid_hours.csv` là đầu ra kiểm toán phụ của A, không chặn luồng chính Giai đoạn 1. |

---

## 5. Bộ kiểm tra hợp đồng & mở rộng Giai đoạn 2

- **Kiểm tra hợp đồng Giai đoạn 1**: trước khi tạo PR vào `main`, mỗi thành viên chạy:
  ```powershell
  python scripts/check_contracts.py --role <A|B|C|D|E> --data-dir data/tetouan --run-dir outputs/tetouan/<run>
  ```
  *(Khi code song song chưa có dữ liệu thật, dùng `--data-dir data/tetouan_mock --run-dir data/tetouan_mock`.)*
- **Mở rộng Giai đoạn 2** (chỉ triển khai sau khi luồng chính Zone 1 đã chạy thông và qua kiểm tra hợp đồng): mở rộng Zone 2–3, đánh giá giờ đỉnh & ramp Q95, chỉ số đuôi (`wape_percent`, `p95_ae`, `mbe_signed`, `skill_vs_day_prior`, độ ổn định 3 fold), kiểm tra sức chống nhiễu (`HuberRegressor`, nhiễu cảm biến đầu vào, ngoại lai tập train), `feature_importance` và `case_studies` minh họa. Chi tiết xem trong [KE_HOACH_NHOM_5_NGUOI.md](file:///d:/SourceCodes/Python_SourceCodes/Multivariate_Load_Forecaster/docs/KE_HOACH_NHOM_5_NGUOI.md).
