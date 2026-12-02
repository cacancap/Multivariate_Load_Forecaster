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

**Khai phá dữ liệu.** Chỉ dùng **phần phát triển** (80% đầu lưới giờ: 01/01/2017 00:00 – 19/10/2017 03:00, 6.988 giờ) để tránh rò rỉ thông tin từ phần kiểm thử. Mốc này khớp ranh giới G2 trong hợp đồng bàn giao. Cần phân biệt hai mốc: **19/10/2017 03:00** là `target_time` cuối của phần phát triển, còn **18/10/2017 03:00** là `origin_time` cuối được dùng để sinh mẫu train (`train_end`; cộng 24 giờ của bước `horizon = 24` thì ra 19/10 03:00). Tập test bắt đầu từ 19/10/2017 04:00. Bốn câu hỏi được phân tích: hình dạng tải theo giờ trong ngày, khác biệt giữa các ngày trong tuần, quan hệ giữa tải và nhiệt độ khi cố định khung giờ, và một cửa sổ 24 giờ có tải tăng nhanh. Mỗi hình ghi phạm vi dữ liệu, một nhận xét và một giả thuyết để B hoặc D kiểm tra.

**Khảo sát nguồn Việt Nam.** Nhóm tìm nguồn phụ tải và thời tiết cho Hà Nội (sau đó sơ bộ cho TP.HCM). Với mỗi nguồn, nhóm ghi phạm vi đo, đơn vị, tần suất, khoảng ngày, điều kiện truy cập và trạng thái (đã đọc được tệp hay mới thấy mô tả). Những nguồn tải được thì được mở và kiểm tra nội dung thật.

## A.2 Kiểm tra

- **Kiểm thử tự động (8 test, đều đạt):** các test dùng dữ liệu giả có lỗi cài sẵn (thiếu mốc, trùng mốc có giá trị xung đột, tải âm, độ ẩm 140%, ô chữ, thời gian hỏng, mốc lệch lưới). Test xác nhận rằng mỗi lỗi được phát hiện và xử lý đúng quy tắc, nhãn luôn lấy tại mốc HH:00 và không bị nội suy, cờ sự kiện chỉ đánh dấu mà không xóa giá trị, và hàm tra ngược trả đúng dòng gốc.
- **Kiểm tra hợp đồng bàn giao G1:** `python scripts/check_contracts.py --role A --data-dir data/tetouan` đạt (52.416 dòng, 10 cột). Bảng thỏa đủ các điều kiện của hợp đồng: index `observation_time` không có múi giờ, lưới đều 10 phút, duy nhất và tăng dần; đủ 8 cột số đo kiểu số thực, không có ±inf, tải luôn > 0; `source_line` kiểu `Int64` và ≥ 2; `event_id` kiểu chuỗi.
- **Tra ngược trên dữ liệu thật:** ô Zone 1 lúc 13:00 ngày 01/03/2017 tra về dòng 8576 của CSV gốc, giá trị 34.517,10638 khớp tuyệt đối. Con số này cũng trùng với ví dụ bàn giao chung của nhóm.
- **Ranh giới sự kiện bất thường:** không xác định bằng mắt mà đo bằng tỉ trọng Z1/(Z1+Z2) so với ngày thường của tháng 4. Sự kiện được tính từ lúc tỉ trọng vượt khỏi dải chứa 95% độ lệch thông thường (0,041) đến lúc trở về.
- **Tính nhất quán của đồng hồ:** vì bức xạ bám theo giờ mặt trời, nếu đồng hồ dữ liệu có chuyển giờ mùa hè thì "trưa mặt trời" sẽ nhảy 1 giờ. Tâm đường bức xạ trong ngày giữ ổn định quanh 13:00–13:20 suốt năm, và hình dạng tải quanh các ngày nghi chuyển giờ không lệch 60 phút. *Kiểm tra này thuộc kiểm toán nên dùng toàn bộ tệp, và chỉ xét thời điểm, không xét mức tải.*
- **Tái lập:** toàn bộ kết quả được tạo lại bằng hai lệnh (`python -m load_forecaster.tetouan_data all` và `python scripts/tetouan_eda.py`). Các số trên hình được tính trực tiếp từ dữ liệu, không ghi tay.

## A.3 Kết quả

**Chất lượng dữ liệu.** Tệp sạch về cấu trúc: 52.416 dòng, khoảng cách luôn đúng 10 phút, không thiếu, không trùng, không ô trống, không giá trị âm. Lưới giờ có đủ 8.736 giờ (dữ liệu kết thúc 30/12/2017 23:50, không có ngày 31/12), nên giờ phát hành cuối có đủ 24 giờ đích là 29/12/2017 23:00. UCI để trống đơn vị cho cả 9 biến, nên nhóm giữ nguyên đơn vị nguồn và suy ra ý nghĩa từ hành vi dữ liệu: tải nhiều khả năng tính bằng kW (tổng ba vùng trung bình khoảng 71 MW, hợp với một thành phố khoảng 400 nghìn dân); nhiệt độ là °C, độ ẩm là % độ ẩm tương đối. Cột "general diffuse flows" thực chất có hành vi của **bức xạ tổng trên mặt ngang** (gần 0 ban đêm, cực đại 1.163 W/m² vào tháng 5), còn "diffuse flows" giống bức xạ khuếch tán (tỉ lệ so với bức xạ tổng cao vào tháng nhiều mây, thấp vào mùa hè). Chi tiết ở `TU_DIEN_COT.md` mục 4.

**Bất thường về nội dung.** Quan trọng nhất là một **sự kiện chuyển tải giữa Zone 1 và Zone 2** trong khoảng [20/04/2017 12:10, 21/04/2017 17:00):
- Lúc 12:10, Zone 1 giảm từ 36.160 xuống 16.815; sau đó Zone 2 tăng khoảng 8.500.
- Tổng hai vùng gần như không đổi so với cùng giờ tuần trước.

Đây là thay đổi cấu hình lưới, không phải nhu cầu thật. Sự kiện ảnh hưởng 28 giờ đích của Zone 1 và Zone 2; các giá trị được giữ nguyên và gắn cờ `event_id`. Khoảng này nằm hoàn toàn trong tập train của mọi lượt kiểm định và tập test, nên không ảnh hưởng phép chấm. Sự kiện chỉ tác động đến nhãn train và đặc trưng trễ 24h/168h trong tuần 21–28/04, và việc xử lý thuộc về B (đặc trưng) và C (huấn luyện). Ngoài ra:
- Tốc độ gió **không đáng tin**: số đo gần như chỉ nằm trên hai bậc hẹp (0,069–0,086 và 4,915–4,923), chủ yếu bậc cao trong tháng 7–10. Nhiều khả năng cảm biến lỗi. Cột vẫn được giữ nguyên trong bảng quan sát; việc dùng hay loại cột này làm đặc trưng do B quyết định trong `features.json`.
- Zone 3 có 18 điểm ngoại lai, tập trung trong đợt nóng 23–27/07. Đây là đỉnh thật nên được giữ.

**Quy luật phụ tải (bảng A.2, hình A.1–A.4).**

*Bảng A.2. Phát hiện khai phá và đề xuất chuyển cho B và D*

| Phát hiện | Bằng chứng | Đề xuất |
|---|---|---|
| Ba vùng cùng hình dạng ngày: đáy 6–7h, đỉnh 20h | Tỉ lệ đỉnh/đáy 1,93 (Z1), 1,92 (Z2), 2,26 (Z3) | Giờ của giờ đích là đặc trưng bắt buộc; báo sai số theo giờ đích |
| Chỉ Chủ nhật giảm rõ; Thứ 7 gần như ngày thường | So với trung bình: Chủ nhật −4,8% (Z1), −9,7% (Z2); Thứ 7 +0,1% (Z1) | Mã hóa thứ trong tuần thay vì cờ "cuối tuần" |
| Tải theo nhiệt độ có ngưỡng khoảng 22° | Lúc 14:00, độ dốc trên ngưỡng gấp 5 lần (Z1: 94 → 470 mỗi độ) đến 25 lần (Z3: 47 → 1.171) | Thêm `max(0, nhiệt độ − 22)` cho mô hình tuyến tính |
| Dốc tối lặp lại hằng ngày; đối chứng ngày trước sai nhiều khi chuyển từ Chủ nhật sang Thứ 2 | 26/03: tăng 12.280 trong 1 giờ, hôm trước cũng tăng 10.674; sai số lớn nhất của đối chứng 6.177 lúc 08:00 Thứ 2 | Tải trễ 168 giờ; báo riêng giờ tăng mạnh |
| Ramadan làm dịch hình dạng tải | Trong [27/05, 27/06), tải 0–3h cao hơn 27–55%; ranh giới hiện rõ trong dữ liệu | Có thể thử cờ `is_ramadan`. Khoảng này nằm hoàn toàn trong train nên cờ luôn bằng 0 ở val/test, chỉ có tác dụng khử nhiễu khi huấn luyện |

![Hình A.1. Đường tải điển hình theo giờ của ba vùng](eda_1_daily_profile.png)

![Hình A.2. Tải ngày thường so với cuối tuần](eda_2_weekday_weekend.png)

![Hình A.3. Tải theo nhiệt độ tại cùng khung giờ](eda_3_load_temperature.png)

![Hình A.4. Cửa sổ 24 giờ có tải tăng nhanh nhất](eda_4_ramp_window.png)

**Khảo sát nguồn Việt Nam.** Không tìm thấy chuỗi phụ tải theo giờ **cấp thành phố, công khai** cho Hà Nội hay TP.HCM. Phụ tải Hà Nội theo giờ có tồn tại (ít nhất 5 bài báo đã dùng) nhưng không được công bố. Nguồn gần nhất là NSMO: phụ tải hệ thống theo giờ, khá đầy đủ từ 01/01/2021, kèm giá biên. Tuy nhiên NSMO chỉ hiển thị dạng dashboard từng ngày, không có tệp tải xuống và không công bố điều khoản sử dụng, nên nhóm không thu thập. Ở TP.HCM, nguồn gần nhất là một bài báo năm 2025 dùng phụ tải của **một hộ gia đình** (30 phút, 23/09/2023 – 06/07/2024); đọc toàn văn thì bài không công bố dữ liệu. Thời tiết theo giờ thì sẵn có và đã tải được (Meteostat Nội Bài và Tân Sơn Nhất, ERA5 qua Open-Meteo), đều theo giấy phép CC BY 4.0. Bộ HANOI-Res (49 căn hộ) từng được một danh mục xếp vào loại phụ tải, nhưng khi đọc tệp thật thì **không có cột điện năng**. Ghép thử một tuần giữa hai nguồn thời tiết độc lập cho 168/168 giờ trùng **ở cả Hà Nội và TP.HCM**. Độ lệch giờ khớp nhất đều là UTC+7 (r = 0,976 ở Hà Nội, 0,964 ở TP.HCM), xác nhận nguồn địa phương ghi theo giờ Việt Nam còn Meteostat ghi theo UTC. Do đó thực nghiệm của nhóm vẫn dùng Tetouan.

## A.4 Hạn chế

- **Một năm dữ liệu:** mỗi mùa và mỗi dịp lễ chỉ xuất hiện một lần, nên các quy luật mùa (ngưỡng nhiệt độ, Ramadan, đợt tăng mùa hè của Zone 3) chưa kiểm chứng được tính lặp lại.
- **Siêu dữ liệu nguồn thiếu:** chưa biết đơn vị tải, múi giờ tuyệt đối, và giá trị 10 phút là tức thời hay trung bình. Nhóm chỉ xác nhận được đồng hồ nhất quán; các điểm còn lại được ghi là giả định.
- **Diễn giải sự kiện và tương quan:** "chuyển tải" và "dân số mùa hè" là giả thuyết từ hình dạng dữ liệu, không có xác nhận từ đơn vị vận hành. Quan hệ tải và nhiệt độ bị lẫn với mùa, nên không suy ra nhân quả. Ngưỡng 22° được đọc từ hình và kiểm tra bằng độ dốc hai phía, chưa tối ưu.
- **Tốc độ gió:** cột `wind_speed` có hành vi hai bậc bất thường nhưng vẫn được giữ trong bảng quan sát. Nếu B dùng cột này, kết quả thí nghiệm thời tiết cần được diễn giải thận trọng, vì mô hình có thể học "mùa" qua cột này.
- **Mốc cắt phần phát triển** dùng quy tắc 80% và đã khớp ranh giới G2 của hợp đồng. Các số liệu khai phá chỉ cần chạy lại nếu `splits.json` chính thức của D đổi mốc. *Trạng thái kiểm tra:* tại thời điểm viết, `data/tetouan/splits.json` thật của D chưa có trong repo (chỉ có bản giả `data/tetouan_mock/splits.json`, ngày tháng khác hẳn), nên mốc `eval_start = 2017-10-19 04:00` mới khớp **hợp đồng G2**, chưa đối chiếu với tệp thật. Khi D đẩy tệp, kiểm tra `test.eval_start`; nếu khác thì chạy `python scripts/tetouan_eda.py --dev-end "<mốc của D>"`.
- **Khảo sát Việt Nam:** chưa đọc toàn văn các bài báo dùng phụ tải Hà Nội (mới đọc toàn văn bài TP.HCM). Chưa xác định NSMO công bố số đo tức thời hay trung bình giờ. Phần NSMO miền Nam và EVN TP.HCM mới suy ra từ kết quả kiểm tra ở Hà Nội.

## Sản phẩm bàn giao

| Sản phẩm | Tệp | Người dùng |
|---|---|---|
| Mã thu thập, kiểm toán, làm sạch và test | `src/load_forecaster/tetouan_data.py`, `tests/test_tetouan_data.py` | Cả nhóm |
| **G1** · Bảng quan sát sạch (10 phút, 3 vùng và thời tiết, `source_line`, `event_id`) | `data/tetouan/observations.parquet`. Tệp nằm trong `data/` (gitignore) nên **không có trên GitHub**; tạo lại bằng `python -m load_forecaster.tetouan_data all`. Đạt `check_contracts.py --role A` | B, D, E |
| Lưới giờ hợp lệ, nhãn thiếu (kiểm toán phụ, không phải tệp hợp đồng) | `reports/tetouan/valid_hours.csv`, `missing_labels.csv` | D (tra cứu) |
| Báo cáo kiểm toán, từ điển cột, quy tắc làm sạch | `DATA_AUDIT_TETOUAN.md`, `TU_DIEN_COT.md`, `QUY_TAC_LAM_SACH.md` | B, D |
| Khai phá dữ liệu (4 hình) | `scripts/tetouan_eda.py`, `EDA_TETOUAN.md`, `eda_*.png` | B, D, cả nhóm |
| Khảo sát nguồn Việt Nam và ghép thử (Hà Nội, TP.HCM) | `reports/vietnam/KHAO_SAT_NGUON_VIET_NAM.md`, `scripts/vn_survey_check.py`, `scripts/vn_hcm_check.py` | Báo cáo chung |
