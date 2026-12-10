# Phần A · Dữ liệu và khai phá

**Thực hiện:** Vũ Đình Đồng

Phần này mô tả cách nhóm thu thập, kiểm toán và làm sạch dữ liệu Tetouan, các quy luật phụ tải rút ra từ khai phá dữ liệu, và kết quả khảo sát nguồn dữ liệu tại Việt Nam. Đầu ra của phần này là đầu vào cho bước tạo đặc trưng (B) và kiểm định (D).

## A.1 Phương pháp

**Nguồn dữ liệu.** Nhóm dùng bộ *Power Consumption of Tetouan City* (UCI ID 849; Salam & El Hibaoui, 2018; DOI 10.24432/C5B034; giấy phép CC BY 4.0). Bộ dữ liệu ghi phụ tải của ba lưới phân phối (Zone 1–3) tại Tetouan, Maroc, cùng năm biến thời tiết (nhiệt độ, độ ẩm, tốc độ gió và hai loại bức xạ khuếch tán), mỗi 10 phút trong năm 2017. Tệp ZIP gốc được tải tự động, lưu nguyên vẹn kèm manifest, và đối chiếu SHA-256 (`3c4bf684…ddbbfe`) với giá trị nhóm ghi nhận. Nhờ vậy mọi bước sau đều truy được về đúng một tệp nguồn.

**Kiểm toán.** Trước khi sửa bất kỳ giá trị nào, dữ liệu thô được kiểm tra trên hai mặt:
- *Thời gian:* mốc không đọc được, trùng, thiếu, lệch lưới 10 phút, và độ đầy đủ của lưới giờ.
- *Giá trị:* thống kê mô tả, giá trị âm hoặc bằng 0, giá trị ngoài miền vật lý, ngoại lai theo IQR, đoạn giá trị đứng yên (dấu hiệu cảm biến kẹt), và bước nhảy 10 phút lớn nhất của từng vùng.

Các bước nhảy bất thường được đối chiếu thủ công với dòng CSV gốc.

**Làm sạch.** Bảy quy tắc được áp dụng theo thứ tự (bảng A.1). Nguyên tắc chung là **không sửa tệp gốc, không nội suy nhãn**: giá trị không hợp lệ được đặt thành rỗng (NaN) kèm lý do, và mỗi hàng giữ số dòng của nó trong CSV gốc (`source_line`) để tra ngược. Nhãn dự báo được định nghĩa là **giá trị đo tại đúng mốc HH:00** của giờ đích, không lấy trung bình giờ, theo quy ước của nhóm.

*Bảng A.1. Quy tắc làm sạch và số lần áp dụng trên dữ liệu thật*

| Mã | Tình huống | Xử lý | Số lần |
|---|---|---|---:|
| R1 | Thời gian không đọc được | Bỏ dòng | 0 |
| R2 | Mốc lệch lưới 10 phút | Bỏ dòng | 0 |
| R3 | Mốc trùng | Giống hệt: giữ 1 bản. Khác nhau: đặt NaN | 0 |
| R4 | Ô trống hoặc không phải số | NaN | 0 |
| R5 | Giá trị vô hạn, tải ≤ 0, thời tiết ngoài miền vật lý | NaN | 0 |
| R6 | Mốc 10 phút bị thiếu | Thêm mốc rỗng, không nội suy | 0 |
| R7 | Sự kiện bất thường đã kiểm chứng | Giữ giá trị, gắn mã sự kiện | 173 mốc |

**Khai phá dữ liệu.** Chỉ dùng **phần phát triển** (80% đầu lưới giờ: 01/01/2017 00:00 – 19/10/2017 03:00, 6.988 giờ) để tránh rò rỉ thông tin từ phần kiểm thử. Mốc này khớp ranh giới G2 trong hợp đồng bàn giao. Cần phân biệt hai mốc: **19/10/2017 03:00** là `target_time` cuối của phần phát triển, còn **18/10/2017 03:00** là `origin_time` cuối được dùng để sinh mẫu train (`train_end`; cộng 24 giờ của bước `horizon = 24` thì ra 19/10 03:00). Tập test bắt đầu từ 19/10/2017 04:00. Các nội dung được phân tích theo thứ tự: toàn cảnh cả kỳ; các chu kỳ ngày, tuần và tháng; quan hệ với thời tiết (nhiệt độ khi cố định khung giờ, và hệ số tương quan Pearson của cả năm biến, tính cả sau khi loại chu kỳ ngày); tự tương quan của tải; và mức giải thích thêm của từng nhóm đặc trưng (R²). Mỗi hình đi kèm nhận xét và giả thuyết để B hoặc D kiểm tra.

**Khảo sát nguồn Việt Nam.** Nhóm tìm nguồn phụ tải và thời tiết cho Hà Nội (sau đó sơ bộ cho TP.HCM). Với mỗi nguồn, nhóm ghi phạm vi đo, đơn vị, tần suất, khoảng ngày, điều kiện truy cập và trạng thái (đã đọc được tệp hay mới thấy mô tả). Những nguồn tải được thì được mở và kiểm tra nội dung thật.

## A.2 Kiểm tra

- **Kiểm thử tự động (8 test, đều đạt):** các test dùng dữ liệu giả có lỗi cài sẵn (thiếu mốc, trùng mốc có giá trị xung đột, tải âm, độ ẩm 140%, ô chữ, thời gian hỏng, mốc lệch lưới). Test xác nhận rằng mỗi lỗi được phát hiện và xử lý đúng quy tắc, nhãn luôn lấy tại mốc HH:00 và không bị nội suy, cờ sự kiện chỉ đánh dấu mà không xóa giá trị, và hàm tra ngược trả đúng dòng gốc.
- **Kiểm tra hợp đồng bàn giao G1:** `python scripts/check_contracts.py --role A --data-dir data/tetouan` đạt (52.416 dòng, 10 cột). Bảng thỏa đủ các điều kiện của hợp đồng: index `observation_time` không có múi giờ, lưới đều 10 phút, duy nhất và tăng dần; đủ 8 cột số đo kiểu số thực, không có ±inf, tải luôn > 0; `source_line` kiểu `Int64` và ≥ 2; `event_id` kiểu chuỗi.
- **Tra ngược trên dữ liệu thật:** ô Zone 1 lúc 13:00 ngày 01/03/2017 tra về dòng 8576 của CSV gốc, giá trị 34.517,10638 khớp tuyệt đối. Con số này cũng trùng với ví dụ bàn giao chung của nhóm.
- **Ranh giới sự kiện bất thường:** không xác định bằng mắt mà đo bằng tỉ trọng Z1/(Z1+Z2) so với ngày thường của tháng 4. Sự kiện được tính từ lúc tỉ trọng vượt khỏi dải chứa 95% độ lệch thông thường (0,041) đến lúc trở về.
- **Tính nhất quán của đồng hồ:** vì bức xạ bám theo giờ mặt trời, nếu đồng hồ dữ liệu có chuyển giờ mùa hè thì "trưa mặt trời" sẽ nhảy 1 giờ. Tâm đường bức xạ trong ngày giữ ổn định quanh 13:00–13:20 suốt năm, và hình dạng tải quanh các ngày nghi chuyển giờ không lệch 60 phút. *Kiểm tra này thuộc kiểm toán nên dùng toàn bộ tệp, và chỉ xét thời điểm, không xét mức tải.*
- **Tái lập:** kết quả Tetouan được tạo lại bằng hai lệnh (`python -m load_forecaster.tetouan_data all` và `python scripts/tetouan_eda.py`); các lệnh cho bộ Việt Nam ở mục 1.5 của [EDA_NSMO.md](../vietnam/nsmo/EDA_NSMO.md). Các số trên hình được tính trực tiếp từ dữ liệu, không ghi tay; số trong bảng A.2–A.9 lấy từ `eda_summary.json` do `tetouan_eda.py` sinh ra, bảng A.11, A.13, A.14, A.16 lấy từ `eda_summary.json` do `vn_nsmo_eda.py` sinh ra, và bảng A.15 từ `alignment_summary.json` do `vn_nsmo_alignment.py` sinh ra.

## A.3 Kết quả

**Đặc điểm của bộ dữ liệu sau làm sạch.** Bảng quan sát gồm 52.416 dòng × 10 cột (tần suất 10 phút, 01/01 – 30/12/2017): 3 cột tải, 5 cột thời tiết và 2 cột truy vết (`source_line`, `event_id`), không còn giá trị thiếu. Bảng A.2 và A.3 tóm tắt tải và thời tiết trên phần phát triển.

*Bảng A.2. Thống kê tải theo giờ (phần phát triển, 6.988 giờ, đơn vị nguồn)*

| Vùng | Trung bình | Độ lệch chuẩn | Nhỏ nhất | Trung vị | Lớn nhất | Hệ số biến thiên | Độ lệch (skew) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Zone 1 | 33.023 | 7.147 | 14.327 | 33.184 | 51.955 | 0,22 | 0,17 |
| Zone 2 | 20.457 | 4.958 | 8.897 | 20.520 | 36.483 | 0,24 | 0,27 |
| Zone 3 | 19.260 | 6.458 | 7.731 | 17.475 | 47.580 | 0,34 | 1,02 |

*Bảng A.3. Thống kê thời tiết (phần phát triển, đơn vị nguồn)*

| Biến | Trung bình | Nhỏ nhất | Lớn nhất |
|---|---:|---:|---:|
| Nhiệt độ | 19,56 | 3,54 | 40,01 |
| Độ ẩm | 67,64 | 11,57 | 93,80 |
| Tốc độ gió | 2,13 | 0,05 | 5,01 |
| Bức xạ tổng | 201,04 | 0,01 | 1.163,00 |
| Bức xạ khuếch tán | 82,04 | 0,04 | 903,00 |

Sáu đặc điểm quan trọng nhất của bộ dữ liệu:

1. **Chu kỳ ngày rất mạnh:** tải giống tải cùng giờ hôm trước (r = 0,93–0,99) và tuần trước (r = 0,93–0,95).
2. **Chu kỳ tuần yếu:** chủ yếu là Chủ nhật giảm ở Zone 1 và 2.
3. **Biến đổi theo mùa,** mạnh nhất ở Zone 3 (tháng cao nhất gấp 2,06 lần tháng thấp nhất).
4. **Nhiệt độ là biến thời tiết quan trọng nhất,** và quan hệ có ngưỡng khoảng 22°.
5. **Zone 3 khó nhất:** phân phối lệch phải, biến động lớn nhất.
6. **Có bất thường cần biết:** chuyển tải 20–21/04, Ramadan, và cột tốc độ gió nghi lỗi.

**Chất lượng dữ liệu.** Tệp sạch về cấu trúc: 52.416 dòng, khoảng cách luôn đúng 10 phút, không thiếu, không trùng, không ô trống, không giá trị âm. Lưới giờ có đủ 8.736 giờ (dữ liệu kết thúc 30/12/2017 23:50, không có ngày 31/12), nên giờ phát hành cuối có đủ 24 giờ đích là 29/12/2017 23:00. UCI để trống đơn vị cho cả 9 biến, nên nhóm giữ nguyên đơn vị nguồn và suy ra ý nghĩa từ hành vi dữ liệu: tải nhiều khả năng tính bằng kW (tổng ba vùng trung bình khoảng 71 MW, hợp với một thành phố khoảng 400 nghìn dân); nhiệt độ là °C, độ ẩm là % độ ẩm tương đối. Cột "general diffuse flows" thực chất có hành vi của **bức xạ tổng trên mặt ngang** (gần 0 ban đêm, cực đại 1.163 W/m² vào tháng 5), còn "diffuse flows" giống bức xạ khuếch tán (tỉ lệ so với bức xạ tổng cao vào tháng nhiều mây, thấp vào mùa hè). Chi tiết ở `TU_DIEN_COT.md` mục 4.

**Bất thường về nội dung.** Quan trọng nhất là một **sự kiện chuyển tải giữa Zone 1 và Zone 2** trong khoảng [20/04/2017 12:10, 21/04/2017 17:00):
- Lúc 12:10, Zone 1 giảm từ 36.160 xuống 16.815; sau đó Zone 2 tăng khoảng 8.500.
- Tổng hai vùng gần như không đổi so với cùng giờ tuần trước.

Đây là thay đổi cấu hình lưới, không phải nhu cầu thật. Sự kiện ảnh hưởng 28 giờ đích của Zone 1 và Zone 2; các giá trị được giữ nguyên và gắn cờ `event_id`. Khoảng này nằm hoàn toàn trong tập train của mọi lượt kiểm định và tập test, nên không ảnh hưởng phép chấm. Sự kiện chỉ tác động đến nhãn train và đặc trưng trễ 24h/168h trong tuần 21–28/04, và việc xử lý thuộc về B (đặc trưng) và C (huấn luyện). Ngoài ra:
- Tốc độ gió **không đáng tin**: số đo gần như chỉ nằm trên hai bậc hẹp (0,069–0,086 và 4,915–4,923), chủ yếu bậc cao trong tháng 7–10. Nhiều khả năng cảm biến lỗi. Cột vẫn được giữ nguyên trong bảng quan sát; việc dùng hay loại cột này làm đặc trưng do B quyết định trong `features.json`.
- Zone 3 có 18 điểm ngoại lai, tập trung trong đợt nóng 23–27/07. Đây là đỉnh thật nên được giữ.

**Quy luật phụ tải (bảng A.4–A.10, hình A.1–A.6).**

*Toàn cảnh.* Zone 3 thay đổi theo mùa mạnh nhất (bảng A.4). Zone 3 lệch phải rõ (bảng A.2).

*Bảng A.4. Tải trung bình và nhiệt độ theo tháng (tháng 10 tính đến 19/10 03:00)*

| Tháng | Zone 1 | Zone 2 | Zone 3 | Nhiệt độ |
|---|---:|---:|---:|---:|
| 01/2017 | 31.021 | 19.380 | 17.741 | 12,7 |
| 02/2017 | 30.917 | 18.758 | 17.319 | 12,6 |
| 03/2017 | 31.091 | 18.428 | 16.917 | 14,6 |
| 04/2017 | 31.148 | 17.617 | 18.600 | 16,4 |
| 05/2017 | 32.310 | 19.930 | 17.602 | 20,3 |
| 06/2017 | 34.560 | 20.654 | 20.396 | 22,1 |
| 07/2017 | 35.785 | 24.128 | 28.171 | 27,2 |
| 08/2017 | 36.399 | 24.636 | 24.650 | 25,7 |
| 09/2017 | 33.362 | 20.162 | 14.910 | 22,6 |
| 10/2017 | 33.725 | 20.725 | 13.663 | 21,3 |

![Hình A.1. Toàn cảnh tải ba vùng và nhiệt độ](eda_1_overview.png)

*Chu kỳ ngày, tuần và tháng.* Cả ba vùng đạt đỉnh buổi tối; khác biệt giữa các ngày trong tuần chủ yếu là Chủ nhật ở Zone 1 và 2.

*Bảng A.5. Chu kỳ ngày và chu kỳ tuần*

| Chỉ số | Zone 1 | Zone 2 | Zone 3 |
|---|---:|---:|---:|
| Giờ đỉnh | 20h | 20h | 20h |
| Giờ đáy | 6h | 6h | 7h |
| Tải đỉnh / tải đáy | 1,93 | 1,92 | 2,26 |
| Thứ 2 – Thứ 6, so với trung bình | +0,9% | +2,5% | −0,5% |
| Thứ 7, so với trung bình | +0,1% | −2,6% | +1,7% |
| Chủ nhật, so với trung bình | −4,8% | −9,7% | +0,7% |

![Hình A.2. Tải theo tháng và giờ trong ngày](eda_2_month_hour.png)

![Hình A.3. Đường tải theo giờ: ngày thường so với cuối tuần](eda_3_weekday_weekend.png)

*Quan hệ với thời tiết.* Tải tăng theo nhiệt độ nhanh hơn hẳn khi trên 22°. Trong năm biến thời tiết, nhiệt độ liên hệ rõ nhất; tốc độ gió có hệ số đáng kể nhưng cột này nghi lỗi.

*Bảng A.6. Quan hệ giữa tải và nhiệt độ*

| Chỉ số | Zone 1 | Zone 2 | Zone 3 |
|---|---:|---:|---:|
| Tải tăng mỗi độ lúc 14:00, dưới 22° | 94 | 75 | 47 |
| Tải tăng mỗi độ lúc 14:00, từ 22° trở lên | 470 | 590 | 1.171 |
| Hệ số tương quan r lúc 04:00 | 0,82 | 0,80 | 0,60 |
| Hệ số tương quan r lúc 14:00 | 0,58 | 0,58 | 0,55 |
| Hệ số tương quan r lúc 20:00 | 0,69 | 0,65 | 0,56 |

![Hình A.4. Tải theo nhiệt độ tại cùng khung giờ](eda_4_load_temperature.png)

*Bảng A.7. Hệ số tương quan Pearson giữa tải và thời tiết (thô; và sau khi loại chu kỳ ngày)*

| Biến | Z1 thô | Z2 thô | Z3 thô | Z1 đã loại | Z2 đã loại | Z3 đã loại |
|---|---:|---:|---:|---:|---:|---:|
| Nhiệt độ | 0,42 | 0,52 | 0,44 | 0,50 | 0,56 | 0,51 |
| Độ ẩm | −0,28 | −0,32 | −0,24 | −0,10 | −0,17 | −0,21 |
| Tốc độ gió | 0,15 | 0,25 | 0,27 | 0,32 | 0,40 | 0,38 |
| Bức xạ tổng | 0,17 | 0,21 | 0,01 | 0,10 | 0,15 | 0,24 |
| Bức xạ khuếch tán | 0,05 | 0,07 | −0,10 | −0,11 | −0,09 | −0,05 |

![Hình A.5. Tương quan giữa tải và thời tiết](eda_5_correlation.png)

*Phụ thuộc theo thời gian.* Hệ số cao nhất ở độ trễ 24 giờ và các bội số của nó.

*Bảng A.8. Hệ số tự tương quan của tải theo độ trễ*

| Độ trễ (giờ) | Zone 1 | Zone 2 | Zone 3 |
|---|---:|---:|---:|
| 1 | 0,91 | 0,93 | 0,94 |
| 2 | 0,72 | 0,79 | 0,83 |
| 3 | 0,50 | 0,61 | 0,70 |
| 6 | −0,04 | 0,16 | 0,38 |
| 12 | −0,40 | −0,10 | 0,12 |
| 24 | 0,96 | 0,93 | 0,99 |
| 48 | 0,95 | 0,90 | 0,98 |
| 168 | 0,95 | 0,93 | 0,95 |

![Hình A.6. Tự tương quan của tải](eda_6_autocorrelation.png)

*Nhóm đặc trưng nào giải thích nhiều nhất.* Thêm lần lượt từng nhóm vào hồi quy tuyến tính trên giờ tròn (bỏ 28 giờ chuyển tải) và đo R² tăng thêm. Thứ tự thêm ảnh hưởng đến phần tăng, nên bảng chỉ cho biết nhóm nào đáng đưa vào; đây là mô tả trong phần phát triển, không phải kết quả dự báo.

*Bảng A.9. R² tăng thêm khi thêm từng nhóm đặc trưng (dòng đầu: R² của riêng giờ trong ngày; dòng cuối kèm R² tích lũy)*

| Thêm lần lượt | Zone 1 | Zone 2 | Zone 3 |
|---|---:|---:|---:|
| Giờ trong ngày | 0,783 | 0,598 | 0,460 |
| Thứ trong tuần | +0,009 | +0,033 | +0,001 |
| Tháng | +0,076 | +0,209 | +0,414 |
| Nhiệt độ (tuyến tính + phần trên 22°) | +0,000 | +0,001 | +0,008 |
| Cờ Ramadan | +0,004 | +0,002 | +0,000 |
| Giờ × tháng | +0,072 | +0,064 | +0,057 |
| Tải trễ 24h và 168h | +0,012 (0,956) | +0,029 (0,935) | +0,040 (0,980) |

Giờ trong ngày là nhóm lớn nhất ở cả ba vùng. "Tháng" giải thích nhiều ở Zone 3 và Zone 2 nhưng chỉ có một năm nên lẫn mùa, nhiệt độ, Ramadan và dân số mùa hè. Nhiệt độ gần như không thêm gì sau khi đã có tháng; nếu thêm ngay sau giờ thì R² tăng 0,056 / 0,138 / 0,210, tức nhiệt độ có thông tin nhưng trùng với mùa. Tải trễ vẫn tăng thêm sau khi có mọi nhóm kia.

*Bảng A.10. Tổng hợp phát hiện khai phá và đề xuất chuyển cho B và D*

| Phát hiện | Bằng chứng | Đề xuất |
|---|---|---|
| Ba vùng cùng hình dạng ngày: đáy 6–7h, đỉnh 20h | Tỉ lệ đỉnh/đáy 1,93 (Z1), 1,92 (Z2), 2,26 (Z3) | Giờ của giờ đích là đặc trưng bắt buộc; báo sai số theo giờ đích |
| Chỉ Chủ nhật giảm rõ; Thứ 7 gần như ngày thường | So với trung bình: Chủ nhật −4,8% (Z1), −9,7% (Z2); Thứ 7 +0,1% (Z1) | Mã hóa thứ trong tuần thay vì cờ "cuối tuần" |
| Tải theo nhiệt độ có ngưỡng khoảng 22° | Lúc 14:00, độ dốc trên ngưỡng gấp 5 lần (Z1: 94 → 470 mỗi độ) đến 25 lần (Z3: 47 → 1.171) | Thêm `max(0, nhiệt độ − 22)` cho mô hình tuyến tính |
| Tải trễ vẫn tăng thêm sau khi có giờ, thứ, tháng và nhiệt độ | Bảng A.9: +0,012 / +0,029 / +0,040 | Tải trễ 24h, 168h; báo riêng giờ tăng mạnh |
| Ramadan làm dịch hình dạng tải | Trong [27/05, 27/06), tải 0–3h cao hơn 27–55%; ranh giới hiện rõ trong dữ liệu | Có thể thử cờ `is_ramadan`. Khoảng này nằm hoàn toàn trong train nên cờ luôn bằng 0 ở val/test, chỉ có tác dụng khử nhiễu khi huấn luyện |
| Tải tự tương quan rất cao theo ngày và tuần | r ở trễ 24h: 0,96 / 0,93 / 0,99; ở trễ 168h: 0,95 / 0,93 / 0,95 | Tải trễ 24h, 168h và tải mới nhất tại giờ phát hành |
| Nhiệt độ liên hệ với tải rõ hơn các biến thời tiết khác | Sau khi loại chu kỳ ngày: r = 0,50 / 0,56 / 0,51; độ ẩm và bức xạ yếu | Ưu tiên nhiệt độ; gió (r = 0,32–0,40) cần thận trọng vì cột nghi lỗi |
| Mức tải đổi theo mùa, Zone 3 mạnh nhất | Zone 3 tháng 10 còn 49% mức đỉnh tháng 7 | Dùng tải trễ gần; đọc kết quả riêng cho Zone 3 |

**Khảo sát nguồn Việt Nam.** Không tìm thấy chuỗi phụ tải theo giờ **cấp thành phố, công khai** cho Hà Nội hay TP.HCM. Phụ tải Hà Nội theo giờ có tồn tại (ít nhất 5 bài báo đã dùng) nhưng không được công bố. Nguồn gần nhất là NSMO, nhưng chỉ có phụ tải cấp quốc gia và miền, không có cấp thành phố (xem phần mở rộng bên dưới). Ở TP.HCM, nguồn gần nhất là một bài báo năm 2025 dùng phụ tải của **một hộ gia đình** (30 phút, 23/09/2023 – 06/07/2024); đọc toàn văn thì bài không công bố dữ liệu. Thời tiết theo giờ thì sẵn có và đã tải được (Meteostat Nội Bài và Tân Sơn Nhất, ERA5 qua Open-Meteo), đều theo giấy phép CC BY 4.0. Bộ HANOI-Res (49 căn hộ) từng được một danh mục xếp vào loại phụ tải, nhưng khi đọc tệp thật thì **không có cột điện năng**. Ghép thử một tuần giữa hai nguồn thời tiết độc lập cho 168/168 giờ trùng **ở cả Hà Nội và TP.HCM**. Độ lệch giờ khớp nhất đều là UTC+7 (r = 0,976 ở Hà Nội, 0,964 ở TP.HCM), xác nhận nguồn địa phương ghi theo giờ Việt Nam còn Meteostat ghi theo UTC. Do đó thực nghiệm của nhóm vẫn dùng Tetouan.

**Mở rộng: phụ tải ba miền Việt Nam.** Sau khảo sát, A phát hiện biểu đồ công khai của NSMO có phụ tải theo miền (Bắc, Trung, Nam) và thu thập bốn năm 2022–2025, ghép với thời tiết ERA5 (mỗi miền lấy trung bình có trọng số dân số của 13–19 tỉnh đại diện; Bắc từ Hà Tĩnh trở ra, Trung từ Quảng Bình đến Khánh Hòa cộng 4 tỉnh Tây Nguyên, Nam là phần còn lại; chi tiết và kiểm tra độ nhạy ở mục 2.1 của EDA_NSMO.md). Mỗi miền có một bảng 35.064 giờ cùng định dạng với Tetouan; chỉ thiếu 1 giờ. Tổng ba miền khớp số hệ thống của NSMO trong 2022–2024, cho thấy cả bốn năm cùng định nghĩa số liệu. Đây là phần tham khảo, **không thay thực nghiệm chính**; giá trị của nó là chuỗi đủ dài (hơn ba năm) để kiểm tra mùa và ngày lễ có lặp lại hay không, điều mà Tetouan (một năm) không làm được. NSMO không công bố điều khoản dùng lại nên dữ liệu không được đưa lên GitHub. Các bảng A.11–A.16 nêu đặc điểm trên phần phát triển (01/01/2022 – 14/03/2025, 28.051 giờ). Phần kiểm thử (từ 14/03/2025 19:00) không được dùng. Đợt cắt điện luân phiên do thiếu điện ở miền Bắc (ba tuần 05–25/06/2023, thấy trong số liệu và khớp tin tức) được gắn cờ và loại khỏi phân tích mùa và ngày thường.

*Thu thập:* phụ tải lấy từ địa chỉ JSON mà biểu đồ trên trang NSMO sử dụng, mỗi lần một ngày (1.462 ngày, nghỉ 1,5 giây giữa hai lần gọi, lưu nguyên phản hồi); thu được đủ 70.129 điểm 30 phút. Thời tiết lấy từ Open-Meteo (ERA5) cho 48 tỉnh. *Xử lý:* lấy giá trị tại `HH:00`, đặt giá trị 0 thành trống (1 giờ), không nội suy, ghép thời tiết theo miền và gắn cờ 2.432 giờ lễ, Tết, bão, thiếu điện hoặc bất thường mà không sửa giá trị. Điểm mạnh và điểm yếu của từng bộ để nhóm chọn: mục cuối của [EDA_TETOUAN.md](EDA_TETOUAN.md) và mục 7 của [EDA_NSMO.md](../vietnam/nsmo/EDA_NSMO.md).

*Bảng A.11. Thống kê tải ba miền (phần phát triển, mọi giờ, MW)*

| Miền | Trung bình | Độ lệch chuẩn | Nhỏ nhất | Trung vị | Lớn nhất | Hệ số biến thiên | Độ lệch (skew) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bắc | 15.174 | 2.986 | 5.471 | 15.158 | 26.240 | 0,20 | 0,03 |
| Trung | 3.151 | 670 | 906 | 3.124 | 5.973 | 0,21 | 0,17 |
| Nam | 14.499 | 2.622 | 5.068 | 14.586 | 22.498 | 0,18 | −0,25 |

*Bảng A.12. So sánh đặc điểm hai bộ dữ liệu*

| Đặc điểm | Tetouan | Ba miền Việt Nam |
|---|---|---|
| Độ dài phần phát triển | 291 ngày (1 năm) | 1.169 ngày (hơn 3 năm) |
| Giờ đỉnh | 20h | 18h (Bắc; 14h vào mùa hè), 17h (Trung), 15h (Nam) |
| Chủ nhật so với trung bình | −4,8% / −9,7% / +0,7% | −7% / −7% / −14% |
| Tự tương quan trễ 24h | 0,93 – 0,99 | 0,80 – 0,91 |
| Tương quan với nhiệt độ (đã loại chu kỳ ngày) | 0,50 – 0,56 | 0,37 – 0,56 |
| Biến động đặc thù | Ramadan, tăng tải mùa hè ở Zone 3 | Tết giảm trung bình 24–42%, mùa hè miền Bắc, thiếu điện 06/2023 |

![Hình A.7. Toàn cảnh phụ tải ba miền](../vietnam/nsmo/eda_1_overview.png)

**Mùa có quy luật lặp lại không.** Bảng A.13 và Hình A.8 so hình dạng 12 tháng của ba năm đủ 2022–2024 (bỏ ngày lễ, bão, bất thường). Miền Bắc lặp lại rõ và bám theo nhiệt độ; miền Nam khá; miền Trung kém đều.

*Bảng A.13. Chu kỳ mùa (chỉ số mùa = tải trung bình tháng chia tải trung bình cả năm)*

| | Bắc | Trung | Nam |
|---|---|---|---|
| Tháng đỉnh (chỉ số trung bình 3 năm) | Tháng 7 (1,15) | Tháng 8 (1,12) | Tháng 4 (1,10) |
| Tháng thấp nhất | Tháng 1 (0,87) | Tháng 1 (0,90) | Tháng 1 (0,91) |
| Tương quan hình dạng 12 tháng giữa hai năm liền kề | 0,85 / 0,89 | 0,83 / 0,35 | 0,54 / 0,80 |
| Tương quan chỉ số tháng với nhiệt độ tháng | 0,95 | 0,80 | 0,96 |
| Giờ đỉnh: đông / xuân / hè / thu | 18h / 18h / 14h / 18h | 17h / 17h / 15h / 16h | 15h cả bốn mùa |

![Hình A.8. Chu kỳ mùa lặp lại theo năm](../vietnam/nsmo/eda_6_seasons.png)

**Ngày lễ và Tết có quy luật không.** Tết lặp lại rất đều giữa bốn năm; các lễ ngắn giảm cùng chiều nhưng độ lớn thay đổi nhiều. Mức chênh được tính so với các ngày thường cùng thứ lân cận (Bảng A.14, Hình A.9).

*Bảng A.14. Chênh của tải trung bình ngày trong kỳ nghỉ so với ngày thường cùng thứ lân cận (trung bình, trong ngoặc là khoảng giữa các năm)*

| Kỳ nghỉ (số năm) | Bắc | Trung | Nam |
|---|---|---|---|
| Tết Nguyên đán (4) | −32,6% (−30,5 đến −34,4) | −23,8% (−19,7 đến −27,5) | −41,5% (−40,1 đến −43,1) |
| Tết Dương lịch (4) | −16,6% (−23,7 đến −10,1) | −12,6% (−22,3 đến +0,7) | −22,8% (−29,1 đến −15,6) |
| Giỗ Tổ Hùng Vương (3) | −15,0% (−26,8 đến −7,3) | −6,3% (−12,7 đến +0,6) | −16,6% (−23,6 đến −12,8) |
| 30/4 – 1/5 (3) | −15,7% (−29,0 đến +1,0) | −9,2% (−20,7 đến +3,8) | −17,4% (−23,5 đến −8,1) |
| Quốc khánh 2/9 (3) | −10,0% (−11,9 đến −8,6) | −13,9% (−20,8 đến −10,2) | −23,2% (−24,5 đến −20,5) |

![Hình A.9. Tải quanh Tết, mỗi năm một đường](../vietnam/nsmo/eda_7_tet.png)

Quanh Tết, tải bắt đầu giảm khoảng 5–7 ngày trước mùng 1, thấp nhất quanh mùng 1–3 (−31% đến −56% tùy miền và năm) và về mức không thấp hơn −10% sau khoảng 7–11 ngày. Mỗi loại lễ chỉ có 3–4 lần quan sát, nên đây là xu hướng chứ chưa phải con số chắc chắn.

**Ghép phụ tải 30 phút với thời tiết theo giờ.** Quy trình không dùng phép nội suy nào: phụ tải lấy tại `HH:00`, thời tiết ERA5 vốn theo giờ. Để trả lời câu hỏi "nội suy có ảnh hưởng không", nhóm đo ba điều trên phần phát triển (script `vn_nsmo_alignment.py`, bảng A.15).

*Bảng A.15. Kiểm tra ghép 30 phút với thời tiết theo giờ (phần phát triển, bỏ giờ gắn cờ)*

| Chỉ số | Bắc | Trung | Nam |
|---|---:|---:|---:|
| Đoán lại điểm HH:30 bằng nội suy tuyến tính hai điểm giờ: sai lệch trung bình (%) | 1,40 | 2,96 | 1,16 |
| Giá trị tức thời tại HH:00 so với trung bình giờ: lệch trung bình (%) | 1,37 | 2,16 | 1,12 |
| Nhiệt độ: sai số khi bỏ một giờ rồi nội suy lại (°C, cận trên; tại HH:30 khoảng một phần tư) | 0,32 | 0,25 | 0,23 |
| Tương quan tải – nhiệt độ khi lệch thời tiết −6 / 0 / +3 giờ | 0,564 / 0,565 / 0,560 | 0,378 / 0,365 / 0,361 | 0,506 / 0,462 / 0,436 |

Giữ bảng theo giờ là hợp lý: nhãn là giá trị thật tại `HH:00`; nếu phải nội suy thời tiết thì sai số nhiệt độ ước lượng dưới 0,1°C và lệch căn một giờ chỉ đổi tương quan khoảng 0,01. Điều không bỏ qua được: phụ tải trong một giờ có bậc nhỏ (chuyển ca, ăn trưa) nên chuỗi theo giờ không dựng lại được điểm 30 phút (sai 1,2–3,0%). Miền Nam và Trung liên hệ mạnh hơn với nhiệt độ sớm hơn vài giờ (gợi ý đặc trưng nhiệt độ trễ, chưa kiểm chứng).

*Bảng A.16. Nhóm đặc trưng giải thích thêm bao nhiêu (R² tăng thêm, phần phát triển, giờ không gắn cờ)*

| Thêm lần lượt | Bắc | Trung | Nam |
|---|---:|---:|---:|
| Xu hướng (năm) | 0,123 | 0,172 | 0,096 |
| Giờ trong ngày | +0,387 | +0,413 | +0,467 |
| Thứ trong tuần | +0,031 | +0,020 | +0,140 |
| Tháng | +0,206 | +0,089 | +0,091 |
| Nhiệt độ (tuyến tính + phần trên 24°C) | +0,048 | +0,025 | +0,017 |
| Giờ × tháng | +0,082 | +0,029 | +0,007 |
| Tải trễ 24h và 168h | +0,046 (0,924) | +0,064 (0,812) | +0,056 (0,874) |

Khác Tetouan, bộ Việt Nam có hơn ba năm nên "tháng" và "giờ × tháng" có thể được đánh giá qua nhiều năm: chúng quan trọng với miền Bắc, còn miền Nam cần thứ trong tuần hơn (Chủ nhật −14,4%). Tải trễ có ích ở cả ba miền.

Đầy đủ 7 hình, bảng R² theo nhóm đặc trưng và nhận xét: [EDA_NSMO.md](../vietnam/nsmo/EDA_NSMO.md).

## A.4 Hạn chế

- **Một năm dữ liệu:** mỗi mùa và mỗi dịp lễ chỉ xuất hiện một lần, nên các quy luật mùa (ngưỡng nhiệt độ, Ramadan, đợt tăng mùa hè của Zone 3) chưa kiểm chứng được tính lặp lại.
- **Siêu dữ liệu nguồn thiếu:** chưa biết đơn vị tải, múi giờ tuyệt đối, và giá trị 10 phút là tức thời hay trung bình. Nhóm chỉ xác nhận được đồng hồ nhất quán; các điểm còn lại được ghi là giả định.
- **Diễn giải sự kiện và tương quan:** "chuyển tải" và "dân số mùa hè" là giả thuyết từ hình dạng dữ liệu, không có xác nhận từ đơn vị vận hành. Quan hệ tải và nhiệt độ bị lẫn với mùa, nên không suy ra nhân quả. Ngưỡng 22° được đọc từ hình và kiểm tra bằng độ dốc hai phía, chưa tối ưu.
- **Tốc độ gió:** cột `wind_speed` có hành vi hai bậc bất thường nhưng vẫn được giữ trong bảng quan sát. Nếu B dùng cột này, kết quả thí nghiệm thời tiết cần được diễn giải thận trọng, vì mô hình có thể học "mùa" qua cột này.
- **Hệ số tương quan:** Pearson chỉ đo quan hệ tuyến tính; tự tương quan cao một phần do chu kỳ ngày, không đồng nghĩa với sai số dự báo thấp.
- **Mốc cắt phần phát triển** dùng quy tắc 80% và đã khớp ranh giới G2 của hợp đồng. Các số liệu khai phá chỉ cần chạy lại nếu `splits.json` chính thức của D đổi mốc. *Trạng thái kiểm tra:* đã đối chiếu với code chia tập của D trên `main` (`src/load_forecaster/tetouan_splits.py`, commit `871c232`). Chạy code này trên `observations.parquet` của A cho `test.eval_start = 2017-10-19 04:00` và 3 fold bắt đầu đánh giá từ 27/07, 24/08, 21/09, **khớp hợp đồng G2 và phần khai phá của A**.
- **Khảo sát Việt Nam:** chưa đọc toàn văn các bài báo dùng phụ tải Hà Nội (mới đọc toàn văn bài TP.HCM). Chưa xác định NSMO công bố số đo tức thời hay trung bình (trên Tetouan, giá trị tại HH:00 lệch khoảng 3% so với trung bình cả giờ). Phần EVN TP.HCM mới suy ra từ kết quả kiểm tra ở Hà Nội. Lịch nghỉ lễ gắn cờ trong dữ liệu ba miền: 2022–2023 đã đối chiếu thông báo của Bộ LĐTB&XH và công văn 8056/VPCP-KGVX (qua báo chí), 2024–2025 chưa. Quy luật mùa và ngày lễ chỉ dựa trên 3–4 lần lặp. Tăng trưởng giữa các năm không đều (miền Nam 2023 +0,7%, miền Trung 2023 +18,0%), chưa phân biệt được nhu cầu thật với thay đổi cách tính của nguồn.

## Sản phẩm bàn giao

| Sản phẩm | Tệp | Người dùng |
|---|---|---|
| Mã thu thập, kiểm toán, làm sạch và test | `src/load_forecaster/tetouan_data.py`, `tests/test_tetouan_data.py` | Cả nhóm |
| **G1** · Bảng quan sát sạch (10 phút, 3 vùng và thời tiết, `source_line`, `event_id`) | `data/tetouan/observations.parquet`. Tệp nằm trong `data/` (gitignore) nên **không có trên GitHub**; tạo lại bằng `python -m load_forecaster.tetouan_data all`. Đạt `check_contracts.py --role A` | B, D, E |
| Lưới giờ hợp lệ, nhãn thiếu (kiểm toán phụ, không phải tệp hợp đồng) | `reports/tetouan/valid_hours.csv`, `missing_labels.csv` | D (tra cứu) |
| Báo cáo kiểm toán, từ điển cột, quy tắc làm sạch | `DATA_AUDIT_TETOUAN.md`, `TU_DIEN_COT.md`, `QUY_TAC_LAM_SACH.md` | B, D |
| Khai phá dữ liệu (6 hình) | `scripts/tetouan_eda.py`, `scripts/eda_common.py`, `EDA_TETOUAN.md`, `eda_*.png` | B, D, cả nhóm |
| Mở rộng: dữ liệu ba miền Việt Nam 2022–2025 và khai phá (7 hình) | `scripts/vn_nsmo_crawl.py`, `vn_weather.py`, `vn_nsmo_dataset.py`, `vn_nsmo_eda.py`, `vn_nsmo_alignment.py`, `reports/vietnam/nsmo/` | Cả nhóm |
| Hướng dẫn lấy cả hai bộ dữ liệu về máy | [HUONG_DAN_LAY_DU_LIEU.md](../HUONG_DAN_LAY_DU_LIEU.md) | Cả nhóm |
| Khảo sát nguồn Việt Nam và ghép thử (Hà Nội, TP.HCM) | `reports/vietnam/KHAO_SAT_NGUON_VIET_NAM.md`, `scripts/vn_survey_check.py`, `scripts/vn_hcm_check.py` | Báo cáo chung |
