# Quy tắc làm sạch 

 Bàn giao dữ liệu để thực hiện phần D (chia tập, chấm điểm), B · **Mã:** `clean_observations()` trong [tetouan_data.py](../../src/load_forecaster/tetouan_data.py) · **Nhật ký:** [cleaning_log.json](cleaning_log.json)

Nguyên tắc: **không sửa dữ liệu gốc, không nội suy nhãn.** Mỗi giá trị bị bỏ đều có lý do ghi lại và có thể tra về dòng gốc.

## 1. Quy tắc và số lần áp dụng trên dữ liệu thật

| Mã | Tình huống | Cách xử lý | Số lần |
|---|---|---|---:|
| R1 | Thời gian không đọc được | Bỏ dòng | 0 |
| R2 | Mốc lệch lưới 10 phút (ví dụ 00:05) | Bỏ dòng | 0 |
| R3 | Mốc trùng, **giá trị giống hệt** | Giữ một bản | 0 |
| R3 | Mốc trùng, **giá trị khác nhau** | Giữ mốc, đặt mọi giá trị = NaN (không biết bản nào đúng) | 0 |
| R4 | Ô trống, không phải số | NaN | 0 |
| R5 | Vô hạn; tải ≤ 0; nhiệt độ ngoài [−10, 50]; độ ẩm ngoài [0, 100]; gió ngoài [0, 50]; bức xạ ngoài [0, 1500] | NaN | 0 |
| R6 | Mốc 10 phút bị thiếu | Thêm mốc với giá trị NaN, `source_line` = `<NA>` | 0 |
| R7 | Sự kiện đã kiểm chứng | **Giữ giá trị**, ghi `event_id` | 173 mốc |

Bộ dữ liệu này sạch về mặt cấu trúc, nên R1–R6 hiện không áp dụng lần nào. Các quy tắc vẫn được cài đặt và kiểm thử bằng dữ liệu giả có lỗi cố ý ([tests/test_tetouan_data.py](../../tests/test_tetouan_data.py)). Nhờ vậy pipeline không âm thầm sai nếu tệp nguồn thay đổi.

## 2. Bàn giao kết quả dữ liệu cho phần D

**Danh sách giờ hợp lệ:** [valid_hours.csv](valid_hours.csv) gồm 8.736 giờ (01/01 00:00 → 30/12 23:00). Hiện cả 8.736 giờ đều có nhãn hợp lệ ở cả ba vùng.

**Nhãn thiếu tách riêng:** [missing_labels.csv](missing_labels.csv) có các cột `target_time, zone, reason`. Hiện tệp **không có dòng nào**. Nếu nguồn thay đổi, D loại các cặp (giờ, vùng) trong tệp này khỏi phép chấm, không điền giá trị.

**Sự kiện cần báo riêng:** `zone12_transfer_20170420`, khoảng [20/04/2017 12:10, 21/04/2017 17:00).
- Ảnh hưởng **28 giờ đích** của Zone 1 và Zone 2 (13:00 ngày 20/04 → 16:00 ngày 21/04). Zone 3 không bị ảnh hưởng.
- Căn cứ: tỉ trọng Z1/(Z1+Z2) lệch tới −0,17 (chiều 20/04) và +0,09 (09:00–15:00 ngày 21/04), trong khi 95% thời gian của tháng 4 lệch dưới 0,041.
- Đề xuất: vẫn chấm như bình thường, đồng thời báo thêm sai số **có và không có** các cửa sổ chứa giờ này.

**Ranh giới dữ liệu:** không có ngày 31/12. Giờ phát hành cuối cùng có đủ 24 giờ đích là **29/12/2017 23:00**.

## 3. Ví dụ tra ngược (D tự kiểm tra lại được)

Ô `zone1_load` lúc **13:00 ngày 01/03/2017**, đúng ví dụ trong [HOP_DONG_BAN_GIAO.md](../../docs/HOP_DONG_BAN_GIAO.md):

| Bước | Kết quả |
|---|---|
| Bảng giờ `valid_hours.csv` | `target_time = 2017-03-01 13:00`, `zone1_load = 34517.10638`, `source_line = 8576` |
| Dòng 8576 của `Tetuan City power consumption.csv` | `3/1/2017 13:00,20.24,57.28,0.085,691.7,39.17,34517.10638,19463.41463,18296.12903` |
| Cột thứ 7 (Zone 1) của dòng gốc | 34517.10638, **khớp** |

Tự tra một mốc bất kỳ:
```python
from load_forecaster.tetouan_data import read_raw_csv, trace_back
import pandas as pd
payload = open("data/tetouan/raw/uci849.zip", "rb").read()
obs = pd.read_parquet("data/tetouan/observations.parquet")
trace_back(payload, obs, "2017-03-01 13:00", "zone1_load")
```
