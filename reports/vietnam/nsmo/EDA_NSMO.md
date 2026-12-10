# Dữ liệu phụ tải ba miền Việt Nam (NSMO): thu thập, xử lý và khai phá

Đây là phần mở rộng, nhóm có thể cân nhắc sử dụng. Bộ dữ liệu Việt Nam dài 4 năm (2022–2025) nên trả lời được câu hỏi mà Tetouan (1 năm) không trả lời được: **mùa và ngày lễ có quy luật lặp lại giữa các năm hay không**.

## 1. Thu thập dữ liệu

### 1.1 Nguồn và quyền sử dụng

| Dữ liệu | Nguồn | Dạng gốc | Quyền sử dụng |
|---|---|---|---|
| Phụ tải ba miền | [NSMO, trang Hệ thống điện](https://www.nsmo.vn/HeThongDien) (đơn vị vận hành hệ thống điện và thị trường điện quốc gia) | JSON của biểu đồ trên trang, 30 phút/điểm, MW | NSMO ghi bản quyền thuộc về đơn vị, **không công bố điều khoản dùng lại** |
| Thời tiết | [Open-Meteo](https://open-meteo.com/), mô hình tái phân tích ERA5 | JSON, theo giờ | CC BY 4.0 |


### 1.2 Cách lấy phụ tải ([vn_nsmo_crawl.py](../../../scripts/vn_nsmo_crawl.py))

Trang web vẽ biểu đồ bằng cách gọi một địa chỉ trả JSON. Script gọi đúng địa chỉ đó, mỗi lần một ngày:

```
https://www.nsmo.vn/api/services/app/Pages/GetChartPhuTaiVM?day=dd/mm/yyyy
```

- Mỗi phản hồi có 48 điểm, từ 00:30 của ngày hỏi đến 00:00 ngày hôm sau. Mỗi điểm gồm thời gian và công suất miền Bắc, Trung, Nam, toàn hệ thống (`congSuatMB`, `congSuatMT`, `congSuatMN`, `congSuatHT`).
- Đây là API nội bộ của trang, **không có tài liệu công bố**, nên NSMO có thể đổi cấu trúc hoặc sửa số liệu cũ.
- Script nghỉ 1,5 giây giữa hai lần gọi, dừng nếu máy chủ từ chối (401, 403, 429) hoặc lỗi 5 lần liên tiếp, và lưu nguyên phản hồi của từng ngày vào `data/vietnam/nsmo/raw/YYYY-MM-DD.json`. Chạy lại chỉ tải những ngày còn thiếu.
- Lấy 1.462 ngày (31/12/2021 – 31/12/2025; ngày đầu để có mốc 00:00 ngày 01/01/2022), ngày 08–10/12/2026. Cả lần crawl mất khoảng một giờ.

### 1.3 Cách lấy thời tiết ([vn_weather.py](../../../scripts/vn_weather.py))

- Gọi API lưu trữ của Open-Meteo (`models=era5`, giờ Việt Nam) cho 48 điểm, mỗi điểm là một tỉnh lỵ (danh sách ở mục 2.1).
- Năm biến: nhiệt độ 2 m, độ ẩm tương đối, tốc độ gió 10 m, bức xạ sóng ngắn (tổng) và bức xạ khuếch tán.
- Phản hồi gốc lưu ở `data/vietnam/weather/raw/`. Sau khi gộp, mỗi miền có 35.088 giờ, không ô trống.

### 1.4 Kết quả kiểm tra dữ liệu thu về

| Kiểm tra | Kết quả |
|---|---|
| Số điểm 30 phút | 70.129 / 70.129, không thiếu, không trùng mốc |
| Ngày không có dữ liệu | 0 (ngày 02/03/2022 lỗi kết nối ở lần đầu, tải lại thành công) |
| Giá trị bằng 0 hoặc âm (miền Bắc, điểm 30 phút) | 3 |
| Bước nhảy hơn 25% giữa hai điểm liền nhau (miền Bắc) | 8 |
| Tổng ba miền so với số hệ thống | Khớp tuyệt đối trong 2022–2024; 8 điểm ngày 04/08/2025 lệch 900 MW |
| Tỷ trọng ba miền (2022 → 2025) | Bắc 45,6% → 47,4%, Trung 9,0% → 9,6%, Nam 45,3% → 42,9% |

Tổng khớp và tỷ trọng đổi chậm cho thấy bốn năm dùng cùng một định nghĩa số liệu. Các kiểm tra này chỉ chứng minh dữ liệu được chép đúng và nhất quán, **không chứng minh con số của NSMO đúng với công suất thực**.

*Tự kiểm chứng:* mở trang NSMO, nhấn F12, thẻ Network, tìm lời gọi `GetChartPhuTaiVM` và so mảng `phuTais` với tệp cùng ngày trong `data/vietnam/nsmo/raw/`.

### 1.5 Tái tạo

```
python scripts/vn_nsmo_crawl.py --start 2022-01-01 --end 2025-12-31
python scripts/vn_weather.py --start 2022-01-01 --end 2026-01-01
python scripts/vn_nsmo_dataset.py
python scripts/vn_nsmo_eda.py
python scripts/vn_nsmo_alignment.py   # mục 4.3: kiểm tra ghép 30 phút với thời tiết theo giờ
```

## 2. Xử lý và làm sạch

Mã: [vn_nsmo_dataset.py](../../../scripts/vn_nsmo_dataset.py). Nhật ký từng lần chạy: [cleaning_log.json](cleaning_log.json). Nguyên tắc: **không nội suy, không sửa giá trị đo; chỗ nghi ngờ thì gắn cờ để người dùng quyết định**.

| Bước | Việc làm | Kết quả trên dữ liệu thật |
|---|---|---|
| 1. Lưới giờ | Tạo lưới đều từ 01/01/2022 00:00 đến 31/12/2025 23:00 | 35.064 giờ |
| 2. Chọn giá trị phụ tải | Lấy giá trị tại mốc `HH:00`, bỏ điểm `HH:30` (không lấy trung bình; ảnh hưởng đo ở mục 4.3) | Không giờ nào thiếu trong nguồn |
| 3. Giá trị không hợp lệ | Tải ≤ 0 đặt thành trống | 1 giờ (03/06/2025 20:00), ở cả ba miền |
| 4. Gộp thời tiết theo miền | Trung bình có trọng số các tỉnh đại diện (mục 2.1) | 3 chuỗi, 5 biến, không ô trống |
| 5. Ghép | Nối phụ tải và thời tiết theo giờ | 3 bảng, mỗi bảng 35.064 dòng × 9 cột |
| 6. Gắn cờ `event_id` | Ngày lễ, bão, bất thường (bảng dưới); giá trị giữ nguyên | 2.432 giờ có cờ |
| 7. Kiểm tra hợp đồng | `check_contracts.py --role A` | Cả ba bảng PASS |

**Các giờ được gắn cờ:**

| Loại | Số giờ | Căn cứ |
|---|---:|---|
| Tết Nguyên đán 2022–2025 | 720 | Lịch nghỉ của cán bộ, công chức |
| Lễ khác (Tết Dương lịch, Giỗ Tổ, 30/4–1/5, 2/9) | 1.104 | Như trên; 2022–2023 đã đối chiếu thông báo chính thức qua báo chí, 2024–2025 chưa |
| Thiếu điện miền Bắc 05–25/06/2023 | 504 | Thấy trong số liệu, khớp tin tức về cắt điện luân phiên |
| Bão Yagi 07–08/09/2024 | 48 | Tải miền Bắc giảm sâu |
| Bất thường chưa rõ nguyên nhân (2025) | 56 | 11/07 03h, 22/07, 04/08 (tổng lệch 900 MW), 10/08 08–15h (miền Trung gần 0) |

**Bảng sạch:** `data/vietnam/{mien_bac,mien_trung,mien_nam}/observations.parquet`.

| Cột | Ý nghĩa |
|---|---|
| `observation_time` (chỉ mục) | Giờ Việt Nam, không kèm múi giờ |
| `zone1_load`, `zone2_load`, `zone3_load` | Phụ tải miền **Bắc, Trung, Nam** (MW) |
| `temperature`, `humidity`, `wind_speed` | °C, %, m/s, tại mốc giờ |
| `general_diffuse`, `diffuse` | Bức xạ tổng và khuếch tán (W/m²), trung bình giờ trước đó |
| `event_id` | Cờ ngày lễ, bão, bất thường. **Không dùng trực tiếp làm đặc trưng số** |

Ba bảng có cùng phụ tải, chỉ khác thời tiết: dự báo `zone1` dùng bảng `mien_bac`, `zone2` dùng `mien_trung`, `zone3` dùng `mien_nam`.

**Cách dùng:** lấy dữ liệu về máy theo [HUONG_DAN_LAY_DU_LIEU.md](../../HUONG_DAN_LAY_DU_LIEU.md), rồi đọc bảng:

```python
import pandas as pd
bac = pd.read_parquet("data/vietnam/mien_bac/observations.parquet")
bac.loc["2024-07-01 14:00", ["zone1_load", "temperature", "event_id"]]
```

### 2.1 Thời tiết: phạm vi từng miền và cách lấy trung bình

Phạm vi theo nhóm: **Bắc** từ Hà Tĩnh trở ra; **Trung** từ Quảng Bình đến Khánh Hòa cộng 4 tỉnh Tây Nguyên (Kon Tum, Gia Lai, Đắk Lắk, Đắk Nông); **Nam** là phần còn lại (Ninh Thuận, Bình Thuận, Lâm Đồng, Đông Nam Bộ, Đồng bằng sông Cửu Long). Mỗi tỉnh lấy một điểm ở tỉnh lỵ (ERA5), rồi trung bình có trọng số bằng dân số tỉnh (khoảng 2022, làm tròn).

| Miền | Số điểm | Các tỉnh |
|---|---:|---|
| Bắc | 16 | Hà Nội, Hải Phòng, Quảng Ninh, Bắc Ninh, Hải Dương, Hưng Yên, Thái Bình, Nam Định, Thái Nguyên, Bắc Giang, Phú Thọ, Vĩnh Phúc, Sơn La, Thanh Hóa, Nghệ An, Hà Tĩnh |
| Trung | 13 | Quảng Bình, Quảng Trị, Thừa Thiên Huế, Đà Nẵng, Quảng Nam, Quảng Ngãi, Bình Định, Phú Yên, Khánh Hòa, Kon Tum, Gia Lai, Đắk Lắk, Đắk Nông |
| Nam | 19 | TP. Hồ Chí Minh, Bình Dương, Đồng Nai, Bà Rịa - Vũng Tàu, Tây Ninh, Bình Phước, Long An, Tiền Giang, Bến Tre, Vĩnh Long, Đồng Tháp, An Giang, Cần Thơ, Kiên Giang, Sóc Trăng, Cà Mau, Lâm Đồng, Bình Thuận, Ninh Thuận |

Kiểm tra độ nhạy (so với bản trước chỉ dùng 5 điểm đại diện mỗi miền, trung bình cộng):

| | Bắc | Trung | Nam |
|---|---:|---:|---:|
| Nhiệt độ trung bình, bản 5 điểm → bản này (°C) | 25,0 → 24,9 | 26,6 → 26,1 | 27,9 → 27,6 |
| Chênh nhiệt độ hai bản: độ lệch chuẩn / p95 của giá trị tuyệt đối (°C) | 0,21 / 0,45 | 0,41 / 1,06 | 0,19 / 0,58 |
| Tương quan hai chuỗi nhiệt độ | 0,999 | 0,991 | 0,997 |
| Tương quan tải – nhiệt độ (phần phát triển): bản cũ → mới | 0,564 → 0,568 | 0,523 → 0,536 | 0,613 → 0,616 |
| Trọng số dân số so với trung bình đều: chênh p95 (°C) | 0,23 | 0,22 | 0,52 |

- Hai cách chọn điểm cho chuỗi rất giống nhau. Miền Trung lệch nhiều nhất (thấp hơn khoảng 0,5°C) vì có thêm các tỉnh Tây Nguyên mát hơn (trung bình Gia Lai 23,4°C, Đắk Nông 24,2°C so với 26–27°C ở ven biển). Các kết luận về đặc trưng ở mục 4 không đổi, chỉ vài số liệu lệch ở chữ số thập phân.
- Chọn trọng số dân số hay trung bình đều ít khác nhau (p95 dưới 0,6°C). Trọng số chỉ là ước lượng thô; nếu có điện năng theo tỉnh thì nên thay.
- Miền Nam có Lâm Đồng (Đà Lạt, trung bình 19,1°C vì ở cao nguyên), kéo trung bình xuống khoảng 0,3°C (trọng số của Lâm Đồng khoảng 3,6%).
- Bảng tương quan tải – nhiệt độ chỉ để kiểm tra, **không dùng để chọn lại điểm** theo hướng cho tương quan cao hơn.

## 3. Đặc điểm của bộ dữ liệu sau làm sạch

| Mục | Giá trị (mỗi bảng) |
|---|---|
| Kích thước | 35.064 dòng × 9 cột, theo giờ, 01/01/2022 – 31/12/2025 |
| Giá trị thiếu | 1 giờ ở cả ba miền (03/06/2025 20:00) |
| Giờ gắn cờ lễ, bão, bất thường | 2.432 (kể cả đợt thiếu điện 2023) |

**Tải theo giờ** (phần phát triển, mọi giờ, MW):

| Miền | Trung bình | Độ lệch chuẩn | Nhỏ nhất | Trung vị | Lớn nhất | Hệ số biến thiên | Độ lệch (skew) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bắc | 15.174 | 2.986 | 5.471 | 15.158 | 26.240 | 0,20 | 0,03 |
| Trung | 3.151 | 670 | 906 | 3.124 | 5.973 | 0,21 | 0,17 |
| Nam | 14.499 | 2.622 | 5.068 | 14.586 | 22.498 | 0,18 | −0,25 |

**Thời tiết** (phần phát triển; trung bình, trong ngoặc là nhỏ nhất – lớn nhất):

| Biến | Bắc | Trung | Nam |
|---|---|---|---|
| Nhiệt độ (°C) | 24,6 (8,8 – 38,8) | 26,0 (16,7 – 35,3) | 27,6 (20,0 – 36,1) |
| Độ ẩm (%) | 80 (29 – 99) | 81 (52 – 96) | 81 (41 – 99) |
| Gió (m/s) | 2,4 (0,3 – 10,8) | 2,8 (0,6 – 8,6) | 2,2 (0,3 – 6,5) |
| Bức xạ tổng (W/m²) | 161 (0 – 997) | 197 (0 – 1.012) | 211 (0 – 1.019) |
| Bức xạ khuếch tán (W/m²) | 69 (0 – 410) | 69 (0 – 399) | 71 (0 – 410) |

## 4. Khai phá để gợi ý đặc trưng 

Phần phát triển: 01/01/2022 00:00 – 14/03/2025 18:00 (80% đầu, 28.051 giờ). Từ 14/03/2025 19:00 dành cho kiểm thử, không dùng để vẽ hay rút nhận xét; vì vậy các lễ Hùng Vương, 30/4 và 2/9 của 2025 không nằm trong phân tích. Chỉ giữ bảy hình trả lời trực tiếp câu hỏi "nên đưa đặc trưng nào vào mô hình"; các phép đo còn lại (phân phối, tháng × giờ, cửa sổ tăng nhanh) đã bỏ vì thông tin trùng hoặc đã nằm trong bảng. Hình 2–4 bỏ giờ gắn cờ; Hình 1 giữ mọi giờ; Hình 5 vẽ cả hai cách; Hình 6 chỉ lấy ngày thường và năm đủ (2022–2024); Hình 7 và bảng ngày lễ dùng tải trung bình ngày.

### 4.1 Nhóm đặc trưng nào giải thích được nhiều nhất

Với mỗi miền, thêm lần lượt từng nhóm vào một hồi quy tuyến tính (giờ không gắn cờ) và xem R² tăng thêm bao nhiêu. Thứ tự thêm ảnh hưởng phần tăng, nên bảng cho biết **nhóm nào đáng đưa vào**, không phải xếp hạng tuyệt đối.

| Thêm lần lượt | Bắc (tăng thêm / tích lũy) | Trung | Nam |
|---|---:|---:|---:|
| Xu hướng (năm) | 0,123 / 0,123 | 0,172 / 0,172 | 0,096 / 0,096 |
| Giờ trong ngày | +0,387 / 0,510 | +0,413 / 0,585 | +0,467 / 0,564 |
| Thứ trong tuần | +0,031 / 0,542 | +0,020 / 0,605 | **+0,140** / 0,704 |
| Tháng | **+0,206** / 0,748 | +0,089 / 0,694 | +0,091 / 0,795 |
| Nhiệt độ (tuyến tính + phần trên 24°C) | +0,048 / 0,795 | +0,025 / 0,720 | +0,017 / 0,811 |
| Giờ × tháng | **+0,082** / 0,878 | +0,029 / 0,748 | +0,007 / 0,818 |
| Tải trễ 24h và 168h | +0,046 / 0,924 | +0,064 / 0,812 | +0,056 / 0,874 |

- **Giờ trong ngày** luôn là nhóm lớn nhất (39–47%) ở cả ba miền: bắt buộc có.
- **Miền Bắc** hưởng lợi rõ từ tháng (+0,21) và giờ × tháng (+0,08), tức mùa và tương tác mùa × giờ đáng đưa vào. Nhiệt độ chỉ tăng thêm 0,05 vì phần lớn tác động của nhiệt độ đã nằm trong tháng.
- **Miền Nam** cần thứ trong tuần (+0,14) hơn nhiều so với hai miền còn lại; giờ × tháng gần như vô ích (+0,007).
- **Miền Trung** mọi nhóm đều tăng ít hơn; tải trễ là nhóm bổ sung lớn thứ hai (+0,06), hợp với việc mùa kém đều giữa các năm.
- **Tải trễ vẫn tăng thêm 4,6–6,4%** sau khi đã có giờ, thứ, tháng và nhiệt độ, nên nên có ở cả ba miền.
- Đây là mô tả trong mẫu phát triển bằng mô hình tuyến tính. Chưa phải kết quả dự báo trên tập kiểm thử, và mối quan hệ phi tuyến (ngưỡng 24°C, Tết) chưa được tính.

### 4.2 Chu kỳ ngày và thứ trong tuần (bảng)

| | Bắc | Trung | Nam |
|---|---:|---:|---:|
| Giờ đỉnh | 18h | 17h | 15h |
| Giờ đáy | 4h | 3h | 4h |
| Đỉnh / đáy | 1,50 | 1,52 | 1,41 |
| Thứ 2 | −0,6% | −0,7% | −0,5% |
| Thứ 3 – Thứ 6 | +1,9% đến +2,4% | +1,5% đến +2,1% | +3,4% đến +3,9% |
| Thứ 7 | −1,2% | −0,4% | −0,7% |
| **Chủ nhật** | **−7,3%** | **−6,7%** | **−14,4%** |

(chênh so với trung bình chung, bỏ ngày gắn cờ.) Chủ nhật là điểm khác biệt duy nhất lớn; Thứ 7 gần như ngày thường. Nên mã hóa thứ trong tuần (hoặc ít nhất cờ Chủ nhật) và đặc biệt cần cho miền Nam.

### 4.3 Ghép phụ tải 30 phút với thời tiết theo giờ có ổn không

Bảng sạch lấy phụ tải tại mốc `HH:00` và thời tiết theo giờ, **không có phép nội suy nào trong quy trình**: phụ tải không nội suy (điểm HH:30 bị bỏ), thời tiết ERA5 vốn theo giờ nên lấy nguyên (chỉ trung bình không gian giữa các tỉnh). Dù vậy có ba câu hỏi chính đáng, đo bằng [vn_nsmo_alignment.py](../../../scripts/vn_nsmo_alignment.py) trên phần phát triển, bỏ giờ gắn cờ; kết quả đầy đủ ở [alignment_summary.json](alignment_summary.json).

**(a) Bỏ điểm HH:30 làm mất gì?** Dùng nội suy tuyến tính hai điểm giờ kề nhau để đoán lại điểm HH:30 thật, rồi đo sai lệch (MAPE). Cũng đo mức "tức thời" lệch bao nhiêu so với "trung bình giờ" (trung bình hai điểm HH−30 và HH:00).

| | Bắc | Trung | Nam |
|---|---:|---:|---:|
| Nội suy HH:30: sai lệch trung bình (%) | 1,40 | 2,96 | 1,16 |
| Nội suy HH:30: p95 / p99 (%) | 4,2 / 6,8 | 8,6 / 15,5 | 3,1 / 4,7 |
| Nội suy HH:30: sai lệch trung bình (MW) | 219 | 93 | 174 |
| Tức thời so với trung bình giờ: trung bình / p95 (%) | 1,37 / 3,9 | 2,16 / 6,2 | 1,12 / 3,4 |
| Đối chứng ngày trước (MAPE %): tức thời → trung bình giờ | 5,65 → 5,56 | 8,56 → 8,18 | 7,77 → 7,70 |

- Phụ tải trong một giờ **không trơn**: sai số tập trung ở các giờ chuyển ca và ăn trưa (Bắc 6–10h và 18–19h; Trung 7h và 11–12h; Nam 11–13h), sai số có dấu đổi chiều theo giờ, tức đường tải có bậc nhỏ trong giờ chứ không phải nhiễu ngẫu nhiên. Ban đêm sai số chỉ 0,6% (Bắc, Nam). Sai số giảm nhẹ qua các năm (Bắc 1,62% → 1,35%, Trung 3,30% → 2,75%).
- Sai số nội suy bằng khoảng 15–35% sai số của đối chứng ngày trước, nên **không thể coi chuỗi theo giờ là đủ để dựng lại điểm 30 phút**. Điều này không ảnh hưởng nhãn: nhãn là giá trị thật tại `HH:00`, khớp hợp đồng.
- "Tức thời" và "trung bình giờ" lệch trung bình 1,1–2,2%; chọn trung bình giờ làm cho đối chứng ngày trước tốt hơn 0,07–0,38 điểm MAPE vì chuỗi mượt hơn, miền Trung nhiều nhất. Chưa rõ NSMO công bố số tức thời hay trung bình (mục 6), nên báo cáo giữ nguyên `HH:00`.

**(b) Nếu phải nội suy thời tiết theo giờ để có điểm HH:30, sai bao nhiêu?** Không có thời tiết 30 phút thật để so, nên đo cận trên: bỏ một giờ rồi đoán lại từ giờ trước và giờ sau (hai điểm cách nhau 2 giờ). Với hàm trơn sai số nội suy tỷ lệ bình phương độ dài đoạn, nên sai số tại HH:30 (đoạn 1 giờ) vào khoảng **một phần tư** số dưới đây (ước lượng, chưa kiểm bằng dữ liệu thật).

| Sai số tuyệt đối trung bình (p95) khi bỏ một giờ | Bắc | Trung | Nam |
|---|---:|---:|---:|
| Nhiệt độ (°C) | 0,32 (1,13) | 0,25 (0,79) | 0,23 (0,71) |
| Thay đổi trung bình giữa hai giờ liền kề (°C), để so | 0,46 | 0,43 | 0,52 |
| Độ ẩm (%) | 1,4 (4,8) | 0,9 (3,1) | 1,0 (3,1) |
| Bức xạ tổng ban ngày 6–18h (W/m²) | 28 | 28 | 36 |

Nhiệt độ ước lượng sai khoảng 0,06–0,08°C tại HH:30, nhỏ hơn nhiều so với chênh lệch p95 0,45–1,06°C giữa hai cách chọn điểm đại diện (mục 2.1). Bức xạ sai nhiều nhất lúc mặt trời mọc và lặn.

**(c) Thời tiết theo giờ có căn đúng thời điểm với phụ tải không?** Tương quan (đã loại chu kỳ ngày) giữa phụ tải `HH:00` và nhiệt độ ở `HH:00 + k` giờ (k âm: thời tiết sớm hơn):

| Nhiệt độ | k = −6 | −3 | 0 | +3 |
|---|---:|---:|---:|---:|
| Bắc | 0,564 | 0,567 | 0,565 | 0,560 |
| Trung | 0,378 | 0,374 | 0,365 | 0,361 |
| Nam | 0,506 | 0,493 | 0,462 | 0,436 |

- Dịch một giờ làm tương quan đổi khoảng 0,01 hoặc ít hơn, nên **sai lệch căn giờ nhỏ không đáng lo**. Bức xạ tổng của Bắc cao nhất ở k = 0 đến +1 (0,256), cho thấy bức xạ (trung bình giờ trước đó) vẫn căn đúng quanh thời điểm của tải, không cần dịch.
- Miền Nam và Trung liên hệ với nhiệt độ **sớm hơn vài giờ** mạnh hơn nhiệt độ cùng giờ (Nam 0,462 → 0,506 khi lùi 6 giờ): tải điều hòa phản ứng chậm theo nhiệt. Đây là gợi ý cho đặc trưng nhiệt độ trễ 3–6 giờ ở miền Nam, chưa kiểm chứng bằng mô hình.
- Nếu làm bảng 30 phút, ghép thời tiết theo "giờ trước", "giờ sau" hay nội suy tuyến tính cho tương quan với tải HH:30 chênh nhau không quá 0,012 (ví dụ Bắc, nhiệt độ: 0,566 / 0,564 / 0,566). Nội suy tuyến tính không cải thiện đáng kể so với lấy giờ trước.

**Kết luận cho câu hỏi của giáo viên:** giữ bảng theo giờ là hợp lý. Việc ghép không nội suy nào, và nếu có thì sai số nhiệt độ ước lượng dưới 0,1°C; căn lệch một giờ ít ảnh hưởng đến tương quan. Phần thông tin bị mất khi bỏ điểm HH:30 là thật nhưng không ảnh hưởng nhãn `HH:00`.

### Hình 1 · Toàn cảnh
![Toàn cảnh](eda_1_overview.png)

- Tết là biến động lớn nhất (chi tiết ở Hình 7).
- Bão Yagi (07–08/09/2024) làm tải miền Bắc giảm sâu.
- Ba tuần 05–25/06/2023 miền Bắc thấp bất thường (15.400–16.000 MW dù nhiệt độ khoảng 30°C), khớp với đợt cắt điện luân phiên do thiếu điện được báo chí đưa tin. Giai đoạn này được gắn cờ `suspect_load_shedding_north`, nên số liệu ở đây là tải bị cắt giảm chứ không phải nhu cầu thật.
- Tăng trưởng không đều giữa các năm và các miền (so ngày thường, bỏ Tết và lễ):

| | Bắc | Trung | Nam |
|---|---:|---:|---:|
| 2023 so với 2022 | +7,0% | +18,0% | +0,7% |
| 2024 so với 2023 | +9,7% | +4,3% | +10,6% |
| 01/01–13/03/2025 so với cùng kỳ 2024 | +7,0% | +0,7% | +3,8% |

Chưa rõ nguyên nhân mức tăng thấp của miền Nam năm 2023 và mức tăng cao của miền Trung (nhu cầu thật, sản xuất yếu đầu 2023, hay thay đổi cách tính của nguồn); cờ thiếu điện dùng chung cho cả ba bảng nên ba tuần đó cũng bị loại khỏi tính toán của Trung và Nam.

**Gợi ý đặc trưng:** do tăng trưởng không đều, dùng tải trễ gần hoặc chuẩn hóa theo mức tải gần nhất thay vì đặc trưng thời gian tuyệt đối; cờ bất thường dùng để loại mẫu huấn luyện, không phải đặc trưng.

### Hình 2 · Đường tải theo giờ: ngày thường và cuối tuần
![Theo giờ và thứ](eda_2_hourly_by_day_type.png)

- Hình dạng ngày: đáy lúc 3–4h; đỉnh Bắc 18h, Trung 17h, Nam 15h; đỉnh/đáy 1,50 / 1,52 / 1,41. Đường ngày thường (nét liền) chính là đường tải điển hình.
- Đường ngày thường có nhiều đỉnh phụ và một chỗ lõm lúc 12h (nghỉ trưa) ở cả ba miền; sin/cos bậc thấp không mô tả được, nên cân nhắc mã hóa từng giờ.
- Chủ nhật thấp hơn ngày thường ở mọi giờ, nhất là miền Nam (−14,4%); Thứ 7 gần trùng ngày thường. Số liệu từng thứ ở bảng 4.2.

**Gợi ý đặc trưng:** giờ trong ngày bắt buộc (giải thích 39–47% biến thiên, 4.1); mã hóa từng thứ hoặc ít nhất cờ Chủ nhật; miền Nam cần đặc biệt.

### Hình 3 · Tải theo nhiệt độ
![Theo nhiệt độ](eda_3_load_temperature.png)

- Miền Bắc phụ thuộc nhiệt độ rõ nhất và có **ngưỡng**: lúc 14h, dưới 24°C tải gần như không đổi (49 MW mỗi độ), từ 24°C tăng 613 MW mỗi độ. Tương quan 0,72 lúc 04h và 0,69 lúc 14h.
- Miền Trung tương quan 0,35–0,46; độ dốc không tăng khi vượt 24°C (123 và 103 MW mỗi độ), tức không thấy ngưỡng rõ như miền Bắc.
- Miền Nam tương quan 0,38 lúc 14h nhưng 0,57–0,63 lúc 04h và 20h. Lúc 14h không có ngày nào dưới 24°C nên không đo được độ dốc phía dưới.
- Các cụm điểm thấp tách khỏi đám chính (nhất là miền Nam lúc 14h) nhiều khả năng là Chủ nhật; chưa tách riêng để kiểm chứng.

**Gợi ý đặc trưng:** nhiệt độ cho mọi miền, thêm `max(0, nhiệt độ − 24)` cho miền Bắc; cho nhiệt độ tương tác với giờ (độ mạnh khác nhau theo khung giờ).

### Hình 4 · Tương quan tải và thời tiết
![Tương quan](eda_4_correlation.png)

- Sau khi loại chu kỳ ngày, nhiệt độ vẫn liên hệ rõ nhất: 0,56 (Bắc), 0,37 (Trung), 0,46 (Nam).
- Độ ẩm gần như hết tương quan sau khi loại chu kỳ ngày ở Bắc (−0,03) và Nam (−0,09), tức phần lớn liên hệ thô là do cùng đổi theo giờ. Miền Trung còn −0,16.
- Bức xạ tổng và khuếch tán gần trùng thông tin (r = 0,86 ở miền Bắc); bức xạ khuếch tán gần như không thêm gì sau khi loại chu kỳ ngày (−0,02 đến 0,15).

**Gợi ý đặc trưng:** giữ nhiệt độ; độ ẩm, gió, bức xạ là ứng viên yếu, nên thử bỏ lần lượt; chỉ giữ một trong hai biến bức xạ.

### Hình 5 · Tự tương quan
![Tự tương quan](eda_5_autocorrelation.png)

| Miền | 24h (mọi giờ) | 168h (mọi giờ) | 24h (ngày thường) | 168h (ngày thường) |
|---|---:|---:|---:|---:|
| Bắc | 0,91 | 0,78 | 0,92 | 0,84 |
| Trung | 0,85 | 0,77 | 0,85 | 0,80 |
| Nam | 0,80 | 0,77 | 0,77 | **0,91** |

- Miền Bắc và Trung: tải hôm trước giống hơn tải tuần trước.
- Miền Nam ngược lại khi bỏ ngày lễ: tuần trước giống hơn hẳn, nhiều khả năng vì Chủ nhật giảm mạnh. Ngày lễ làm yếu độ trễ 168h.

**Gợi ý đặc trưng:** đưa cả tải trễ 24h và 168h (cùng giờ), cộng một vài trễ gần cho bước đầu của chân trời dự báo.

### Hình 6 · Chu kỳ mùa có lặp lại giữa các năm không
![Chu kỳ mùa](eda_6_seasons.png)

Hàng trên là chỉ số mùa (tải trung bình tháng chia tải trung bình cả năm, bỏ ngày lễ, bão, bất thường), mỗi năm một đường; hàng dưới là nhiệt độ trung bình tháng. Chỉ vẽ ba năm đủ 2022–2024.

| | Bắc | Trung | Nam |
|---|---|---|---|
| Tháng đỉnh (chỉ số trung bình 3 năm) | Tháng 7 (1,15) | Tháng 8 (1,12) | Tháng 4 (1,10) |
| Tháng thấp nhất | Tháng 1 (0,87) | Tháng 1 (0,90) | Tháng 1 (0,91) |
| Tương quan hình dạng 12 tháng, 2022↔2023 / 2023↔2024 | 0,85 / 0,89 | 0,83 / 0,35 | 0,54 / 0,80 |
| Chênh lớn nhất giữa các năm của chỉ số một tháng | 0,09 | 0,19 | 0,13 |
| Tương quan chỉ số tháng với nhiệt độ tháng | 0,95 | 0,80 | 0,96 |
| Giờ đỉnh: đông / xuân / hè / thu | 18h / 18h / **14h** / 18h | 17h / 17h / 15h / 16h | 15h ở cả bốn mùa |

- **Miền Bắc có quy luật mùa rõ và lặp lại:** đỉnh vào tháng 6–8, thấp nhất tháng 1–2, ba năm gần như chồng nhau, bám theo nhiệt độ. Giờ đỉnh chuyển từ chiều tối (18h) sang giữa trưa (14h) vào mùa hè, tức tương tác giữa mùa và giờ.
- **Miền Nam** đỉnh vào tháng 4 (trước mùa mưa) rồi phẳng; ba năm giống nhau vừa phải. Giờ đỉnh không đổi theo mùa.
- **Miền Trung** kém đều: tương quan giữa các năm chỉ 0,35–0,83, và tháng 8/2023 cao bất thường (chỉ số 1,19 so với 1,08 các năm khác); chưa rõ nguyên nhân.
- Cẩn thận: chỉ có 3 lần quan sát mỗi tháng, nên "lặp lại" ở đây là mẫu nhỏ.

**Gợi ý đặc trưng:** tháng hoặc ngày trong năm (dạng sin/cos) cho cả ba miền (khác Tetouan, chỉ có 1 năm); thêm tương tác mùa × giờ cho miền Bắc.

### Hình 7 · Tải quanh Tết
![Tải quanh Tết](eda_7_tet.png)

Mỗi đường là một năm, căn theo mùng 1 Tết (ngày 0), tính chênh so với các ngày thường cùng thứ cách Tết 15–35 ngày (cả hai phía) để triệt tiêu xu hướng mùa.

| | Bắc | Trung | Nam |
|---|---|---|---|
| Trung bình cả kỳ nghỉ Tết (4 năm) | −32,6% | −23,8% | −41,5% |
| Khoảng giữa các năm | −30,5% đến −34,4% | −19,7% đến −27,5% | −40,1% đến −43,1% |
| Ngày thấp nhất | −37,5% đến −43,8% | −31,1% đến −42,5% | −48,4% đến −56,4% |
| Hồi phục đến mức không thấp hơn −10% (ngày so với mùng 1) | ngày 7–9 | ngày 8–11 | ngày 8–10 |

- **Tết là quy luật mạnh nhất và đều nhất**: bốn năm có đường cong gần chồng khít, giảm từ khoảng 5–7 ngày trước mùng 1, đáy quanh mùng 1–3, hồi phục sau khoảng một tuần rưỡi.
- Miền Nam giảm sâu nhất (gần một nửa), miền Trung nông nhất.
- Tết 2025 giảm sâu hơn hẳn các năm trước ở miền Trung và Nam (ngày thấp nhất −42,5% và −56,4%); chưa rõ nguyên nhân.

**Gợi ý đặc trưng:** cờ Tết cộng "số ngày so với mùng 1". Tải trễ 168h có hại ở tuần ngay sau Tết.

### Các kỳ nghỉ lễ khác
Chênh của tải trung bình ngày trong kỳ nghỉ so với các ngày thường cùng thứ trong ±28 ngày (bỏ ngày gắn cờ). Số năm: Tết Dương lịch 4, các lễ còn lại 3 (2022–2024).

| Kỳ nghỉ | Bắc | Trung | Nam |
|---|---|---|---|
| Tết Dương lịch | −16,6% (−23,7 đến −10,1) | −12,6% (−22,3 đến +0,7) | −22,8% (−29,1 đến −15,6) |
| Giỗ Tổ Hùng Vương | −15,0% (−26,8 đến −7,3) | −6,3% (−12,7 đến +0,6) | −16,6% (−23,6 đến −12,8) |
| 30/4 – 1/5 | −15,7% (−29,0 đến +1,0) | −9,2% (−20,7 đến +3,8) | −17,4% (−23,5 đến −8,1) |
| Quốc khánh 2/9 | −10,0% (−11,9 đến −8,6) | −13,9% (−20,8 đến −10,2) | −23,2% (−24,5 đến −20,5) |

- Các lễ ngắn **giảm cùng chiều nhưng độ lớn thay đổi nhiều giữa các năm**; riêng Quốc khánh 2/9 khá ổn định.
- Ví dụ 30/4 ở miền Bắc: −19%, −29%, +1% trong ba năm. Năm 2024 gần bằng 0 có thể do đợt nắng nóng đầu tháng 5/2024 bù lại mức giảm (chưa kiểm chứng).
- Mẫu nhỏ (3–4 lần mỗi loại), nên đây là xu hướng, không phải con số chắc chắn.

**Gợi ý đặc trưng:** cờ nghỉ lễ, có thể tương tác với nhiệt độ.

### Mốc tham chiếu: hai đối chứng đơn giản (MAPE, phần phát triển)

| Miền | Ngày trước | Tuần trước |
|---|---:|---:|
| Bắc | 6,11% | 9,46% |
| Trung | 8,82% | 11,29% |
| Nam | 8,07% | 8,21% |

Đây là mốc để so với mô hình sau này, tính trên mọi giờ của phần phát triển. Không so trực tiếp được với con số trên tập kiểm thử.

## 5. Tóm tắt gợi ý đặc trưng

| Đặc trưng | Bắc | Trung | Nam | Căn cứ |
|---|:-:|:-:|:-:|---|
| Giờ trong ngày | ✔ | ✔ | ✔ | Hình 2, 4.1 (39–47%) |
| Thứ trong tuần (từng thứ) | ✔ | ✔ | ✔✔ | Hình 2, 4.1 (Nam +0,14) |
| Tháng / ngày trong năm | ✔✔ | ✔ | ✔ | Hình 6, 4.1 (Bắc +0,21) |
| Giờ × tháng | ✔✔ | ◦ | ✗ | 4.1, Hình 6 |
| Nhiệt độ + `max(0, T − 24)` | ✔✔ | ✔ | ✔ | Hình 3–4 |
| Độ ẩm, gió, bức xạ | ◦ | ◦ | ◦ | Hình 4 (yếu, thử bỏ) |
| Tải trễ 24h và 168h | ✔ | ✔ | ✔ | Hình 5, 4.1 |
| Cờ Tết + số ngày so với mùng 1 | ✔✔ | ✔ | ✔✔ | Hình 7 |
| Nhiệt độ trễ 3–6 giờ | ◦ | ◦ | ✔ | 4.3 (Nam: 0,462 → 0,506; Bắc không đổi) |
| Cờ lễ ngắn | ✔ | ✔ | ✔ | Bảng lễ (độ lớn không đều) |
| Xu hướng tuyệt đối theo thời gian | ✗ | ✗ | ✗ | Hình 1 (tăng trưởng không đều) |

✔✔ rất nên, ✔ nên, ◦ ứng viên yếu, ✗ không nên. Các gợi ý này chưa được kiểm chứng bằng mô hình huấn luyện; nhóm có thể dùng chúng để chọn thứ tự thử nghiệm.

## 6. Hạn chế

- Sai số nội suy thời tiết ở mục 4.3(b) chỉ là cận trên (bỏ một giờ) rồi quy về HH:30 bằng hệ số 1/4 cho hàm trơn; không có thời tiết 30 phút thật để kiểm. ERA5 vốn là sản phẩm mô hình theo giờ nên bản thân đã làm trơn biến động ngắn.
- Chưa rõ mỗi giá trị 30 phút là tức thời hay trung bình. Trên Tetouan (đo 10 phút), giá trị tại HH:00 lệch khoảng 3% so với trung bình cả giờ.
- Đợt thiếu điện miền Bắc 06/2023 được gắn cờ theo dữ liệu (ba tuần 05–25/06/2023) và đối chiếu tin tức. Có thể đợt cắt điện bắt đầu sớm hơn nhưng không thấy rõ trong số liệu. Cờ dùng chung ba bảng.
- Nguyên nhân các điểm bị gắn cờ `suspect_*` và ngày 22/07/2025 chưa được xác nhận. Miền Trung tụt gần 0 giữa trưa 10/08/2025 (nằm trong phần kiểm thử); điện mặt trời mái nhà chỉ là một giả thuyết.
- Lịch nghỉ lễ 2022–2023 đã đối chiếu thông báo của Bộ LĐTB&XH và công văn 8056/VPCP-KGVX (nguồn báo chí); lịch 2024–2025 vẫn chưa đối chiếu nguồn chính thức. Kỳ nghỉ gắn cờ là lịch của cán bộ, công chức; doanh nghiệp có thể nghỉ khác.
- Quy luật mùa và ngày lễ dựa trên 3–4 lần lặp, là mẫu nhỏ.
- Tăng trưởng không đều giữa các năm và miền (Nam 2023 chỉ +0,7%, Trung 2023 +18,0%), chưa phân biệt được nhu cầu thật với thay đổi cách tính của nguồn.
- Thời tiết là tái phân tích ERA5 (ô lưới khoảng 25–30 km), không phải số đo trạm. Mỗi tỉnh chỉ lấy một điểm ở tỉnh lỵ, trọng số là dân số làm tròn nhập tay (chưa đối chiếu bảng của Tổng cục Thống kê), không phải điện năng tiêu thụ thật. Chênh nhiệt độ giữa điểm nóng nhất và lạnh nhất trung bình: Bắc 4,4°C, Trung 6,2°C, Nam 10,3°C (do Đà Lạt).
- ERA5 công bố trễ vài ngày, nên không dùng được để dự báo vận hành thật.

## 7. Cân nhắc khi chọn bộ dữ liệu này

| Điểm mạnh | Điểm yếu |
|---|---|
| Bốn năm: kiểm tra được mùa và ngày lễ có lặp lại | Không có điều khoản dùng lại; không đưa được lên GitHub |
| Dữ liệu Việt Nam, đơn vị rõ (MW), ba miền khác nhau rõ rệt | API không có tài liệu, nguồn có thể đổi; mỗi người phải tự crawl (khoảng một giờ) hoặc xin bản của A |
| Phần kiểm thử dài (14/03 – 31/12/2025, 7.013 giờ), trải qua xuân đến đông | Phần kiểm thử không có Tết; có 296 giờ gắn cờ, trong đó vài bất thường chưa rõ nguyên nhân |
| Gấp khoảng 4 lần số giờ huấn luyện so với Tetouan | Nhiều thứ phải xử lý hơn: lễ, Tết, thiếu điện 2023, tăng trưởng không đều |
| | Chưa rõ số liệu là tức thời hay trung bình; thời tiết là tái phân tích, ERA5 công bố trễ vài ngày |
| | Kế hoạch và code của nhóm hiện viết cho Tetouan |

Để so sánh với Tetouan: mục "Cân nhắc khi chọn bộ dữ liệu này" của [EDA_TETOUAN.md](../../tetouan/EDA_TETOUAN.md).
