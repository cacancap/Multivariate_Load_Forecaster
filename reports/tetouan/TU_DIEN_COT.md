# Từ điển cột: dữ liệu Tetouan sau làm sạch

**Bàn giao từ:** A · **Cho:** B (tạo đặc trưng), D (kiểm tra nhãn) · **Tạo lại:** `python -m load_forecaster.tetouan_data all`

Quy ước chung:
- Thời gian là **đồng hồ gốc của tệp**, không có múi giờ, không chuyển UTC.
- Đơn vị giữ nguyên như nguồn, vì UCI để trống cột đơn vị (xem [DATA_AUDIT_TETOUAN.md](DATA_AUDIT_TETOUAN.md) mục 5).
- `NaN` nghĩa là không có số đo hợp lệ. A **không nội suy, không điền** bất kỳ giá trị nào.

## 1. `data/tetouan/observations.parquet`: bảng quan sát 10 phút

Mỗi hàng là một mốc 10 phút, đủ lưới từ 01/01/2017 00:00 đến 30/12/2017 23:50 (52.416 hàng). Chỉ số (index) là `observation_time`.

| Cột | Kiểu | Ý nghĩa | Đơn vị | Cột gốc |
|---|---|---|---|---|
| `observation_time` (index) | datetime | Mốc đo | Đồng hồ gốc | `DateTime` (định dạng `%m/%d/%Y %H:%M`) |
| `source_line` | Int64 | Số dòng trong CSV gốc (dòng 1 là tiêu đề). `<NA>` nếu mốc bị thiếu | n/a | n/a |
| `zone1_load` | float | Tải Zone 1 tại mốc đo. **Nhãn chính** | Đơn vị nguồn, nhiều khả năng **kW** (xem mục 4) | `Zone 1 Power Consumption` |
| `zone2_load` | float | Tải Zone 2 | Như Zone 1 | `Zone 2  Power Consumption` (2 dấu cách) |
| `zone3_load` | float | Tải Zone 3 | Như Zone 1 | `Zone 3  Power Consumption` (2 dấu cách) |
| `temperature` | float | Nhiệt độ không khí | Nhiều khả năng °C (mục 4) | `Temperature` |
| `humidity` | float | Độ ẩm tương đối | Nhiều khả năng % (mục 4) | `Humidity` |
| `wind_speed` | float | Tốc độ gió. ⚠️ **Không đáng tin**: giá trị nằm trên hai "bậc" hẹp (khoảng 0,08 và khoảng 4,9), xem mục 4 | Chưa rõ | `Wind Speed` |
| `general_diffuse` | float | Tên gây hiểu nhầm: hành vi giống **bức xạ tổng trên mặt ngang (GHI)** | Nhiều khả năng W/m² (mục 4) | `general diffuse flows` |
| `diffuse` | float | Hành vi giống **bức xạ khuếch tán trên mặt ngang (DHI)**, có số đo không nhất quán | Nhiều khả năng W/m² (mục 4) | `diffuse flows` |
| `event_id` | string | Rỗng nếu bình thường, hoặc mã sự kiện đã biết (ví dụ `zone12_transfer_20170420`). Giá trị **vẫn giữ nguyên** | n/a | n/a |

**Đọc bảng trong Python:**
```python
import pandas as pd
obs = pd.read_parquet("data/tetouan/observations.parquet")
obs.loc["2017-03-01 13:00", "zone1_load"]   # 34517.10638
```

## 2. `reports/tetouan/valid_hours.csv`: lưới giờ cho nhãn

Mỗi hàng là một giờ tròn HH:00, từ 01/01/2017 00:00 đến 30/12/2017 23:00 (8.736 hàng). Nhãn là **giá trị đo đúng tại mốc HH:00**, không phải trung bình cả giờ.

| Cột | Ý nghĩa |
|---|---|
| `target_time` | Giờ tròn, dùng làm giờ đích |
| `source_line` | Dòng CSV gốc của mốc HH:00 |
| `zone{1,2,3}_load` | Nhãn của từng vùng tại giờ đó |
| `zone{1,2,3}_label_ok` | `True` nếu nhãn có giá trị hợp lệ. `False` thì D loại khỏi phép chấm |
| `zone{1,2,3}_event` | `True` nếu giờ đó nằm trong sự kiện đã biết **của chính vùng đó** |
| `weather_ok` | `True` nếu đủ cả 5 cột thời tiết tại mốc HH:00 |

## 3. Lưu ý cho B khi tạo đặc trưng

- Khi tra trễ 1h/24h/168h, dùng **đúng mốc thời gian** (ví dụ `obs.zone1_load.reindex(t - 24h)`), không dịch theo số hàng. Bảng đã đủ lưới nên hai cách hiện cho cùng kết quả, nhưng tra theo thời gian vẫn đúng khi sau này có mốc bị thiếu.
- Đặc trưng trễ của các giờ phát hành có cửa sổ lịch sử chạm vào khoảng 20/04 12:10 – 21/04 17:00 sẽ bị lệch, vì phụ tải lúc đó đã chuyển giữa Zone 1 và Zone 2.
- Thời tiết đến trễ 1 giờ theo kế hoạch nhóm: tại giờ phát hành T chỉ được dùng thời tiết đến T−1h. Phần trễ này do B tạo, bảng của A giữ nguyên thời điểm đo.

## 4. Ý nghĩa số đo và đơn vị

UCI **để trống cột đơn vị cho cả 9 biến** và chỉ mô tả ngắn (ví dụ "general diffuse flows" chỉ được mô tả là "general diffuse flows"). Vì vậy ý nghĩa và đơn vị dưới đây được **suy ra từ hành vi của dữ liệu**, mỗi dòng ghi rõ bằng chứng. Nhóm vẫn giữ nguyên giá trị nguồn, không quy đổi. Mọi số liệu tính trên toàn năm 2017 (`observations.parquet`).

### 4.1 Phụ tải (`zone1_load`, `zone2_load`, `zone3_load`)

| Điều cần biết | Kết luận | Bằng chứng |
|---|---|---|
| Đo gì | Công suất tiêu thụ của **một lưới phân phối** (feeder) tại thời điểm đo, không phải điện năng cộng dồn | Giá trị lên xuống theo giờ trong ngày (đáy 6–7h, đỉnh 20h) chứ không tăng dần |
| Đơn vị | **Nhiều khả năng kW** | Tổng ba vùng trung bình 71.223, tức khoảng 71 MW nếu là kW, tương đương 624 GWh/năm: hợp lý cho một thành phố khoảng 400 nghìn dân. Nếu là W thì cả thành phố chỉ dùng 71 kW, quá nhỏ. Nếu là MW thì thành 71 GW, lớn hơn công suất của cả Maroc |
| Giá trị 10 phút | **Chưa rõ** là tức thời hay trung bình 10 phút | Không có tài liệu. Nhóm quy ước nhãn là giá trị tại mốc HH:00 |
| Ba vùng | Ba lưới phân phối khác nhau cùng thành phố Tetouan | Mô tả UCI. Tên từng lưới (Quads, Boussafou, Smir theo một nghiên cứu 2025) **chưa ghép được** với Zone 1/2/3 |

### 4.2 Thời tiết

| Cột | Ý nghĩa suy ra | Đơn vị suy ra | Bằng chứng | Độ tin cậy cho mô hình |
|---|---|---|---|---|
| `temperature` | Nhiệt độ không khí | °C | Miền 3,2–40,0, hợp với khí hậu Địa Trung Hải; mỗi ngày cao nhất khoảng 14h và thấp nhất khoảng 7h (trung vị), đúng chu kỳ nhiệt ngày | **Tốt** |
| `humidity` | Độ ẩm tương đối | % | Miền 11–95, không vượt 100; tương quan âm với nhiệt độ (r = −0,46), đúng tính chất của độ ẩm tương đối (trưa nóng thì độ ẩm giảm) | **Tốt**; có 13 đoạn đứng yên ≥ 1 giờ khi độ ẩm cao |
| `general_diffuse` | **Tên gây hiểu nhầm**: hành vi giống **bức xạ tổng trên mặt ngang (GHI)**, tức tổng nắng trực tiếp và nắng khuếch tán | W/m² | Ban đêm gần 0 (trung vị 0,06); giữa trưa trung vị 400–890; cực đại theo tháng thấp nhất tháng 12 (708) và cao nhất tháng 5 (1.163), đúng biên độ bức xạ tổng ở vĩ độ khoảng 35,6°B | **Khá**: dùng được, nhưng nhớ là "tổng nắng" chứ không phải "khuếch tán" |
| `diffuse` | Hành vi giống **bức xạ khuếch tán trên mặt ngang (DHI)**: phần ánh sáng bị mây và bầu trời tán xạ | W/m² | Giữa trưa nhỏ hơn nhiều so với `general_diffuse` (trung vị 76–180). Tỉ lệ diffuse/general cao vào các tháng nhiều mây (tháng 1: 0,81; tháng 2: 1,0; tháng 4: 0,82) và thấp vào mùa hè trời quang (0,11–0,17), đúng cách bức xạ khuếch tán vận hành | **Trung bình**: 14% số mốc ban ngày có diffuse > general, điều không thể xảy ra nếu cả hai đo đúng; giá trị cực đại 936 cũng cao bất thường với DHI |
| `wind_speed` | Tốc độ gió | Chưa rõ (có thể m/s) | Phân bố gần như chỉ gồm **hai bậc hẹp**: 5%–50% số đo nằm trong 0,069–0,086, còn 75%–95% nằm trong 4,915–4,923. Tháng 7–10 chủ yếu ở bậc cao (hơn 90% số đo tháng 7–8), các tháng khác chủ yếu ở bậc thấp nhưng vẫn nhảy qua lại nhiều lần. Gió thật ở một thành phố ven biển không thể gần như đứng yên ở 0,08 rồi bật lên đúng 4,9 | **Kém**: nhiều khả năng cảm biến lỗi hoặc ghi sai. **Đề xuất B không dùng**, hoặc chỉ thử trong thí nghiệm riêng |

### 4.3 Hệ quả cho nhóm

- **B (đặc trưng):** dùng `temperature`, `humidity`, `general_diffuse` (gọi là bức xạ tổng); cân nhắc `diffuse`; **không nên dùng `wind_speed`** trong danh sách thời tiết chính.
- **Báo cáo:** khi nhắc đơn vị phải viết "đơn vị nguồn, nhiều khả năng kW / °C / % / W/m² (suy luận từ dữ liệu)", không ghi như thể UCI đã xác nhận.
