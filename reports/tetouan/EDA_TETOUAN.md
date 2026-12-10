# Dữ liệu Tetouan: thu thập, xử lý và khai phá

**Dành cho:** phần B (chọn đặc trưng), phần D (thiết kế phép chấm) và cả nhóm khi bảo vệ.  
**Tái lập:** `python scripts/tetouan_eda.py [--dev-end "<giờ test đầu tiên do D chốt>"]` → 6 hình `eda_*.png` và [eda_summary.json](eda_summary.json)

**Phạm vi:** chỉ phần phát triển, từ **01/01/2017 00:00 đến 19/10/2017 03:00** (6.988 giờ tròn, 80% đầu lưới giờ). Phần kiểm thử không được dùng cho các hình và quy luật (ngoại lệ duy nhất là kiểm toán đồng hồ ở phần "Phát hiện bổ sung"). Mốc này khớp với ranh giới G2 trong [HOP_DONG_BAN_GIAO.md](../../docs/HOP_DONG_BAN_GIAO.md) (test bắt đầu `eval_start = 2017-10-19 04:00`).

> **Phân biệt hai mốc:** `19/10/2017 03:00` là **`target_time` cuối cùng** của phần phát triển (giờ đo cuối cùng mà EDA được nhìn). **`origin_time` cuối cùng** được dùng để sinh mẫu train là **`18/10/2017 03:00`** (= 19/10 03:00 − 24 giờ, ứng với `horizon = 24`). B/C/D dùng `train_end = 18/10 03:00` khi lọc mẫu theo `origin_time`.

Mọi số liệu đều lấy giá trị tại mốc HH:00 (giống nhãn), đơn vị tải là đơn vị nguồn.

## Thu thập dữ liệu

| Mục | Giá trị |
|---|---|
| Bộ dữ liệu | Power Consumption of Tetouan City, UCI ID 849 (Salam & El Hibaoui, 2018) |
| Phạm vi | Ba lưới phân phối (Zone 1–3) của thành phố Tetouan, bắc Maroc; năm 2017 |
| DOI · Giấy phép | [10.24432/C5B034](https://doi.org/10.24432/C5B034) · CC BY 4.0 (được dùng lại khi ghi nguồn) |
| Cách lấy | Tải [tệp ZIP chính thức](https://archive.ics.uci.edu/static/public/849/power%2Bconsumption%2Bof%2Btetouan%2Bcity.zip), lưu nguyên tại `data/tetouan/raw/uci849.zip` |
| Kiểm tra tệp | SHA-256 của ZIP: `3c4bf684161180937043a9fb65701a83d44b740b0d42f0492b6e7aec57ddbbfe` |
| Nội dung | Một tệp CSV, mỗi dòng một mốc 10 phút: thời gian, 5 biến thời tiết, tải 3 vùng. Thời tiết đã có sẵn trong tệp, không phải ghép thêm |

Tái tạo toàn bộ (tải, kiểm toán, làm sạch): `python -m load_forecaster.tetouan_data all`.

## Xử lý và làm sạch

**Kiểm toán trước khi sửa** (chi tiết: [DATA_AUDIT_TETOUAN.md](DATA_AUDIT_TETOUAN.md)): 52.416 dòng, mọi khoảng cách đúng 10 phút, không thiếu mốc, không trùng, không ô trống, không giá trị âm hoặc ngoài miền vật lý. Không có ngày 31/12.

**Quy tắc làm sạch** (chi tiết: [QUY_TAC_LAM_SACH.md](QUY_TAC_LAM_SACH.md); nhật ký: [cleaning_log.json](cleaning_log.json)). Nguyên tắc: không sửa dữ liệu gốc, không nội suy nhãn.

| Mã | Tình huống | Cách xử lý | Số lần áp dụng |
|---|---|---|---:|
| R1, R2 | Thời gian không đọc được, hoặc lệch lưới 10 phút | Bỏ dòng | 0 |
| R3 | Mốc trùng | Giống hệt thì giữ một; khác nhau thì để trống | 0 |
| R4, R5 | Ô trống, không phải số, ngoài miền vật lý | Để trống | 0 |
| R6 | Thiếu mốc 10 phút | Thêm mốc với giá trị trống | 0 |
| R7 | Sự kiện đã kiểm chứng | **Giữ giá trị**, gắn `event_id` | 173 mốc |

R1–R6 không áp dụng lần nào vì nguồn sạch, nhưng vẫn được kiểm thử bằng dữ liệu giả có lỗi cố ý.

**Bất thường phát hiện được** (giữ nguyên giá trị):
1. Chuyển tải giữa Zone 1 và Zone 2 trong 20/04 12:10 – 21/04 17:00 (gắn cờ, 28 giờ đích).
2. Zone 3 đạt đỉnh rất cao trong đợt nóng 23–27/07 (giữ, nhiều khả năng là tiêu thụ thật).
3. Tốc độ gió chỉ dao động quanh hai mức, đổi theo mùa (nghi lỗi cảm biến).
4. Độ ẩm đứng yên vài đoạn ngắn (ảnh hưởng nhỏ).

**Đầu ra:** `data/tetouan/observations.parquet`, gồm 52.416 dòng × 10 cột (3 tải, 5 thời tiết, `source_line` để tra về dòng gốc, `event_id`). Mô hình dùng 8.736 giá trị tại mốc `HH:00`.

**Cách dùng:** lấy dữ liệu về máy theo [HUONG_DAN_LAY_DU_LIEU.md](../HUONG_DAN_LAY_DU_LIEU.md); ý nghĩa từng cột và cách đọc bảng ở [TU_DIEN_COT.md](TU_DIEN_COT.md).

## Đặc điểm của bộ dữ liệu sau làm sạch

**Cấu trúc** (cả tệp `data/tetouan/observations.parquet`):

| Mục | Giá trị |
|---|---|
| Kích thước | 52.416 dòng × 10 cột |
| Tần suất, khoảng thời gian | 10 phút, 01/01/2017 00:00 – 30/12/2017 23:50 |
| Số giờ tròn (mốc `HH:00`) | 8.736 |
| Cột tải | `zone1_load`, `zone2_load`, `zone3_load` (đơn vị nguồn) |
| Cột thời tiết | `temperature`, `humidity`, `wind_speed`, `general_diffuse`, `diffuse` |
| Cột truy vết | `source_line`, `event_id` |
| Giá trị thiếu sau làm sạch | 0 |
| Mốc 10 phút gắn cờ sự kiện | 173 (chuyển tải 20–21/04) |

**Tải theo giờ** (phần phát triển, 6.988 giờ):

| Vùng | Trung bình | Độ lệch chuẩn | Nhỏ nhất | Trung vị | Lớn nhất | Hệ số biến thiên | Độ lệch (skew) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Zone 1 | 33.023 | 7.147 | 14.327 | 33.184 | 51.955 | 0,22 | 0,17 |
| Zone 2 | 20.457 | 4.958 | 8.897 | 20.520 | 36.483 | 0,24 | 0,27 |
| Zone 3 | 19.260 | 6.458 | 7.731 | 17.475 | 47.580 | 0,34 | 1,02 |

**Thời tiết** (phần phát triển):

| Biến | Trung bình | Nhỏ nhất | Lớn nhất | Ghi chú |
|---|---:|---:|---:|---|
| Nhiệt độ | 19,6 | 3,5 | 40,0 | Nhiều khả năng là °C |
| Độ ẩm | 67,6 | 11,6 | 93,8 | Nhiều khả năng là % |
| Tốc độ gió | 2,13 | 0,05 | 5,01 | Chỉ dao động quanh hai mức, nghi lỗi cảm biến |
| Bức xạ tổng (`general_diffuse`) | 201 | 0 | 1.163 | Gần 0 ban đêm |
| Bức xạ khuếch tán (`diffuse`) | 82 | 0 | 903 | Gần 0 ban đêm |

## Nhóm đặc trưng nào giải thích được nhiều nhất

Với mỗi vùng, thêm lần lượt từng nhóm vào một hồi quy tuyến tính (giờ tròn, bỏ 28 giờ chuyển tải 20–21/04) và xem R² tăng thêm bao nhiêu. Thứ tự thêm ảnh hưởng đến phần tăng, nên bảng cho biết nhóm nào đáng đưa vào, không phải xếp hạng tuyệt đối.

| Thêm lần lượt | Zone 1 (tăng thêm / tích lũy) | Zone 2 | Zone 3 |
|---|---:|---:|---:|
| Giờ trong ngày | 0,783 / 0,783 | 0,598 / 0,598 | 0,460 / 0,460 |
| Thứ trong tuần | +0,009 / 0,792 | +0,033 / 0,631 | +0,001 / 0,460 |
| Tháng | +0,076 / 0,868 | +0,209 / 0,840 | **+0,414** / 0,875 |
| Nhiệt độ (tuyến tính + phần trên 22°) | +0,000 / 0,868 | +0,001 / 0,840 | +0,008 / 0,882 |
| Cờ Ramadan (27/05–26/06) | +0,004 / 0,872 | +0,002 / 0,842 | +0,000 / 0,882 |
| Giờ × tháng | +0,072 / 0,944 | +0,064 / 0,906 | +0,057 / 0,939 |
| Tải trễ 24h và 168h | +0,012 / 0,956 | +0,029 / 0,935 | +0,040 / 0,980 |

- **Giờ trong ngày** là nhóm lớn nhất ở cả ba vùng (46–78%): bắt buộc có.
- **Tháng** giải thích nhiều ở Zone 3 (+0,41) và Zone 2 (+0,21), nhưng chỉ có **một năm**: "tháng" ở đây lẫn mùa, nhiệt độ, Ramadan và dân số mùa hè, không tách được và không biết có lặp lại ở năm khác. Vì vậy nó cho biết cần thông tin mức tải gần đây, chưa chứng minh quy luật mùa.
- **Nhiệt độ gần như không thêm gì sau khi đã có tháng** (+0,000 đến +0,008), vì nhiệt độ và tháng cùng đổi theo mùa. Nếu thêm nhiệt độ ngay sau giờ (bỏ tháng), R² tăng thêm 0,056 (Zone 1), 0,138 (Zone 2), 0,210 (Zone 3). Nghĩa là nhiệt độ có thông tin, nhưng nó trùng với mùa.
- **Thứ trong tuần** nhỏ (≤ 0,033), đáng kể nhất ở Zone 2; Zone 3 gần như không có.
- **Giờ × tháng** tăng thêm 0,06–0,07 ở cả ba vùng: giờ đỉnh và độ cao đổi theo mùa.
- **Tải trễ vẫn tăng thêm** 0,012–0,040 sau khi có mọi nhóm kia, lớn nhất ở Zone 3.
- Chỉ là mô tả trong mẫu phát triển, mô hình tuyến tính; chưa phải kết quả dự báo trên tập kiểm thử và chưa tính quan hệ phi tuyến.

## Tóm tắt cho B và D

| # | Phát hiện | Đề xuất cho B (đặc trưng) | Đề xuất cho D (chấm điểm) |
|---|---|---|---|
| 1 | Ba vùng cùng hình dạng ngày: đáy 6–7h, đỉnh 20h; giờ trong ngày giải thích 46–78% biến thiên | Giờ của giờ đích (sin/cos) là bắt buộc | Báo sai số theo giờ đích, chú ý 18–21h |
| 2 | Chỉ **Chủ nhật** giảm rõ (Z2 −9,7%); Thứ 7 gần như ngày thường; Zone 3 không có hiệu ứng cuối tuần | Mã hóa thứ trong tuần thay vì cờ "cuối tuần" | So đối chứng ngày trước với tuần trước vào CN và Thứ 2 |
| 3 | Tải theo nhiệt độ **có ngưỡng ~22°**: lúc 14:00 dốc gấp 5 (Z1) đến 25 lần (Z3) khi trên ngưỡng | Thử `max(0, nhiệt độ − 22)` cho Ridge | Thí nghiệm có/không thời tiết nên tách theo vùng |
| 4 | Tải trễ vẫn tăng thêm sau khi có giờ, thứ, tháng, nhiệt độ | Tải trễ 168h, thứ trong tuần | Báo riêng giờ tăng mạnh |
| 5 | **Ramadan + Eid (27/05–26/06)** làm tải lúc 0–3h tăng 27–55% | Có thể thử cờ `is_ramadan`; cờ luôn bằng 0 ở val/test nên chỉ giúp khử nhiễu tải đêm dị biệt trong train | Không cần: tháng Ramadan nằm hoàn toàn trong train (trước 27/07) |
| 6 | Đồng hồ của tệp nhất quán cả năm, không có bước nhảy DST | Không cần xử lý DST | n/a |
| 7 | Tự tương quan rất cao ở trễ 24h (0,93–0,99) và 168h (0,93–0,95) | Tải cùng giờ hôm trước và tuần trước; tải mới nhất tại giờ phát hành | Hai đối chứng ngày trước, tuần trước là mốc khó vượt |
| 8 | Nhiệt độ là biến thời tiết liên hệ rõ nhất (r = 0,50–0,56 sau khi loại chu kỳ ngày), nhưng trùng với mùa | Ưu tiên nhiệt độ; thận trọng với gió | Đọc kết quả có/không thời tiết theo từng vùng |
| 9 | Zone 3 lệch phải (skew 1,02), tháng cao nhất gấp 2,06 lần tháng thấp nhất; "tháng" giải thích +0,41 R² | Cần tải trễ gần để bám mức theo mùa | Xem riêng Zone 3 và các giờ tải rất cao |

Sáu hình dưới đây chỉ giữ những phép đo dẫn tới quyết định về đặc trưng. Đường tải theo giờ nằm trong Hình 3 (nét liền là ngày thường, tức đường tải điển hình); số đỉnh/đáy ở bảng sau.

| | Zone 1 | Zone 2 | Zone 3 |
|---|---:|---:|---:|
| Giờ đỉnh | 20h | 20h | 20h |
| Giờ đáy | 6h | 6h | 7h |
| Đỉnh / đáy | 1,93 | 1,92 | 2,26 |

## Hình 1: Toàn cảnh

![Hình 1](eda_1_overview.png)

- **Nhận xét:** Zone 1 và 2 cao nhất tháng 8. Zone 3 tăng mạnh từ tháng 6, đạt đỉnh tháng 7 rồi giảm còn 49% mức đỉnh vào tháng 10, trong khi nhiệt độ trung bình vẫn trên 20°. Đợt Ramadan và ngày chuyển tải 20/04 được đánh dấu trên hình.
- **Giả thuyết:** mức tải đổi theo mùa nên mô hình cần tải trễ gần để bám mức hiện tại. Một năm dữ liệu chưa đủ để học quy luật mùa.

## Hình 2: Tháng và giờ trong ngày

![Hình 2](eda_2_month_hour.png)

- **Nhận xét:** đỉnh tối có ở mọi tháng, nhưng giờ bắt đầu và độ cao đổi theo mùa. Tỉ số tháng cao nhất / thấp nhất là 1,18 (Z1), 1,40 (Z2), 2,06 (Z3). Tải đêm tăng rõ trong tháng 6 (Ramadan).
- **Giả thuyết:** đặc trưng giờ cần đi cùng thông tin mùa (tải trễ gần), nhất là cho Zone 3; bảng R² cho thấy giờ × tháng tăng thêm 0,06–0,07.

## Hình 3: Đường tải theo giờ, ngày thường và cuối tuần

![Hình 3](eda_3_weekday_weekend.png)

- **Nhận xét:** so với trung bình cả kỳ, Chủ nhật thay đổi −4,8% (Z1), −9,7% (Z2), +0,7% (Z3). Thứ 7 chỉ +0,1% (Z1), −2,6% (Z2). Chênh lệch nằm ở buổi sáng – trưa; đỉnh tối gần như không đổi. Zone 3 không có hiệu ứng cuối tuần, có thể do khác loại phụ tải (khu dân cư hoặc du lịch so với khu làm việc).
- **Giả thuyết:** một cờ nhị phân "cuối tuần" (T7+CN) sẽ kém hơn mã hóa thứ trong tuần. Đối chứng tuần trước sẽ tốt hơn đối chứng ngày trước vào Chủ nhật và Thứ 2. *D kiểm tra bằng sai số của hai đối chứng tách theo thứ.*

## Hình 4: Tải theo nhiệt độ ở cùng khung giờ

![Hình 4](eda_4_load_temperature.png)

Cố định giờ (04:00, 14:00, 20:00) để chu kỳ ngày không làm nhiễu quan hệ với nhiệt độ.

- **Nhận xét:** quan hệ **có ngưỡng**. Lúc 14:00, mỗi độ tăng thêm làm tải tăng:

  | Vùng | Dưới 22° | Từ 22° trở lên |
  |---|---:|---:|
  | Zone 1 | 94 | 470 |
  | Zone 2 | 75 | 590 |
  | Zone 3 | 47 | 1.171 |

  Mùa cũng gây nhiễu: Zone 3 tháng 7 trung bình 28.171 ở 27°, nhưng tháng 9 chỉ 14.910 dù vẫn 23°.
- **Giả thuyết:** Ridge dùng nhiệt độ thô không bắt được ngưỡng; thêm `max(0, nhiệt độ − 22)` sẽ giúp, còn Random Forest tự học được ngưỡng. Thời tiết có thể giúp Zone 3 nhiều nhất, nhưng đợt tăng tháng 7–8 của Zone 3 có thể do dân số mùa hè (Tetouan gần biển) chứ không chỉ do nhiệt. *B/D kiểm tra bằng thí nghiệm có/không thời tiết, tách theo vùng.*

## Hình 5: Tương quan tải và thời tiết

![Hình 5](eda_5_correlation.png)

"Đã loại chu kỳ ngày" nghĩa là trừ trung bình theo giờ của từng biến trước khi tính, để hai biến cùng tăng giảm theo giờ không làm tương quan trông mạnh hơn thực tế.

- **Nhận xét:** nhiệt độ liên hệ rõ nhất (r = 0,50 / 0,56 / 0,51). Gió có r = 0,32–0,40 nhưng cột này nghi lỗi và đổi mức theo mùa. Độ ẩm và bức xạ yếu. Giữa các biến thời tiết, nhiệt độ liên hệ vừa phải với gió (0,51), độ ẩm (−0,47) và bức xạ tổng (0,45).
- **Giả thuyết:** lợi ích của thời tiết chủ yếu đến từ nhiệt độ. Pearson chỉ đo quan hệ tuyến tính, nên hệ số thấp không có nghĩa là biến vô dụng (xem ngưỡng ở Hình 4).

## Hình 6: Tự tương quan

![Hình 6](eda_6_autocorrelation.png)

| Độ trễ | 1h | 24h | 168h |
|---|---:|---:|---:|
| Zone 1 | 0,91 | 0,96 | 0,95 |
| Zone 2 | 0,93 | 0,93 | 0,93 |
| Zone 3 | 0,94 | 0,99 | 0,95 |

- **Nhận xét:** đỉnh lặp lại đều mỗi 24 giờ, cho thấy chu kỳ ngày rất mạnh.
- **Giả thuyết:** tải cùng giờ hôm trước và tuần trước là đặc trưng mạnh. **Lưu ý cho B:** trễ 1h tính từ giờ đích chỉ dùng được cho `horizon = 1`; với horizon xa hơn phải dùng tải mới nhất đã biết tại giờ phát hành.

## Phát hiện bổ sung

**Ramadan và Eid 2017.** Tỉ lệ tải đêm (1–3h) so với tải chiều (16–17h) của Zone 1 nhảy từ khoảng 0,77 lên 1,04 **đúng ngày 27/05**, rồi về lại khoảng 0,9 **từ ngày 27/06** (ngày 26/06, lễ Eid, vẫn cao). Trong khoảng [27/05, 27/06), tải lúc 0–3h cao hơn ngoài khoảng 27–55%, còn 8–12h thấp hơn 6–10%. Ranh giới được kiểm chứng bằng dữ liệu, khớp với lịch Ramadan 2017.

*Phạm vi ảnh hưởng:* toàn bộ khoảng này nằm **trong tập `train`** của cả 3 fold validation (từ 27/07) và tập test (từ 19/10), nên không ảnh hưởng trực tiếp đến phép chấm của D. Nếu B/C thử cờ `is_ramadan`, cần ghi rõ cờ này **luôn bằng 0 trên val/test**. Tác dụng duy nhất của cờ là giúp mô hình không học lệch theo tải đêm dị biệt trong train (*de-bias*), không phải để dự báo Ramadan.

**Đồng hồ của tệp nhất quán cả năm.** *Đây là kiểm tra thuộc kiểm toán dữ liệu, giống kiểm tra mốc thiếu, nên dùng toàn bộ tệp kể cả phần kiểm thử. Kiểm tra chỉ xét thời điểm, không rút ra mức tải hay quy luật nào để dùng cho mô hình.* Bức xạ bám theo giờ mặt trời, nên nếu đồng hồ có chuyển giờ mùa hè thì thời điểm "trưa mặt trời" sẽ nhảy 1 giờ. Tâm của đường bức xạ `general_diffuse` mỗi ngày giữ quanh 13:00–13:20 suốt năm, không có bước nhảy bền vững nào. Hình dạng tải ngày thường trong hai tuần trước và sau 26/03, 29/10 khớp nhau nhất ở độ lệch 0–10 phút, không phải 60 phút. Kết luận: không cần xử lý DST trong tệp này. Múi giờ tuyệt đối vẫn chưa xác nhận.

## Hạn chế

- Dữ liệu chỉ có 1 năm, nên mỗi mùa và mỗi dịp lễ chỉ xuất hiện một lần. Các quy luật theo mùa chưa thể kiểm chứng lặp lại.
- Ngưỡng 22° được đọc từ hình rồi kiểm tra bằng độ dốc hai phía, chưa tối ưu hóa.
- Tương quan với nhiệt độ bị lẫn với mùa, nên không suy ra quan hệ nhân quả.
- Các số liệu phụ thuộc mốc cắt phần phát triển. Mốc hiện tại đã khớp G2 trong hợp đồng; nếu `splits.json` chính thức của D đổi `eval_start` của test, chạy lại `python scripts/tetouan_eda.py --dev-end "<eval_start mới>"`.

## Cân nhắc khi chọn bộ dữ liệu này

| Điểm mạnh | Điểm yếu |
|---|---|
| Công khai, giấy phép CC BY 4.0, có DOI để trích dẫn | Chỉ một năm: mỗi mùa và mỗi dịp lễ xuất hiện một lần |
| Ai cũng tải lại được trong khoảng một phút, kiểm bằng SHA-256 | Phần kiểm thử ngắn (19/10 – 30/12/2017, 1.748 giờ), chỉ có thu và đầu đông |
| Sạch: không thiếu, không trùng; thời tiết đi kèm | UCI không công bố đơn vị và múi giờ |
| Hợp đồng, cách chia tập và code của nhóm đã viết cho bộ này | Cột gió nghi lỗi; không biết thời tiết đo ở trạm nào |
| | Dữ liệu của Maroc, không phản ánh Việt Nam |

Để so sánh với bộ Việt Nam: mục 7 của [EDA_NSMO.md](../vietnam/nsmo/EDA_NSMO.md).
