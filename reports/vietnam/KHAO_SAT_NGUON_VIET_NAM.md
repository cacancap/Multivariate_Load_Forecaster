# Khảo sát nguồn dữ liệu phụ tải và thời tiết tại Việt Nam

**Người thực hiện:** A · Dữ liệu và khai phá · **Ngày khảo sát:** 25/11/2026
**Cho:** cả nhóm và người chấm (đầu ra độc lập của A theo [kế hoạch](../../docs/KE_HOACH_NHOM_5_NGUOI.md)) · **Tái lập phần ghép thử:** `python scripts/vn_survey_check.py` → [ghep_thu.json](ghep_thu.json)

## Kết luận ngắn

1. **Chưa tìm thấy nguồn phụ tải theo giờ, cấp thành phố, công khai cho Hà Nội hay TP.HCM.** Số liệu phụ tải Hà Nội theo giờ có tồn tại (nhiều bài báo đã dùng), nhưng không được công bố. Gần nhất với bài toán là **NSMO**: trang cho tra cứu **phụ tải hệ thống theo giờ của một ngày bất kỳ** (kèm giá biên thị trường), nhưng ở cấp hệ thống, không phải riêng Hà Nội, và chỉ hiển thị dạng biểu đồ từng ngày, chưa thấy tệp tải xuống.
2. **Thời tiết theo giờ thì sẵn có và đã tải được**: trạm Nội Bài, trạm Tân Sơn Nhất (Meteostat) và tái phân tích ERA5 (Open-Meteo).
3. Bộ **HANOI-Res** (49 căn hộ, Mendeley) từng được một danh mục dữ liệu xếp vào loại "phụ tải", nhưng sau khi đọc tệp thật thì **không có cột điện năng nào**. Bộ này chỉ có vi khí hậu trong nhà, trạng thái điều hòa suy ra từ số đo, và thời tiết ngoài trời.
4. Vì vậy, để chạy lại quy trình Tetouan trên dữ liệu Việt Nam, nhóm còn **thiếu chuỗi phụ tải**. Phần thời tiết và cách ghép giờ đã được kiểm chứng.

Quy ước trạng thái: **Đã đọc tệp** nghĩa là đã tải và mở được dữ liệu thật. **Mới thấy mô tả** nghĩa là chỉ đọc trang giới thiệu hoặc tóm tắt. **Chưa truy cập được** nghĩa là trang lỗi hoặc cần quyền.

## 1. Hà Nội: nguồn phụ tải

| # | Nguồn / đầu mối | Phạm vi đo | Loại | Đơn vị | Tần suất | Khoảng ngày | Điều kiện truy cập | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| L1 | **NSMO**: Công ty Vận hành hệ thống điện và thị trường điện Quốc gia, [nsmo.vn](https://www.nsmo.vn/) | Thời gian thực: theo miền. Lịch sử: **khả năng là toàn quốc** (không có bộ lọc miền/tỉnh). **Không phải riêng Hà Nội** | Phụ tải và **giá biên** thị trường điện | MW, đ/kWh | Trang chủ: **khoảng 30 phút**, thời gian thực. **Tra cứu theo ngày: 1 điểm mỗi giờ** | Trang chủ: hôm nay và hôm qua. **Tra cứu lịch sử: chọn ngày/tháng/năm** → biểu đồ 24 giờ của ngày đó. Có dữ liệu trước 2021 nhưng thiếu nhiều; **khá đầy đủ từ 01/01/2021** | Xem công khai trên web, chỉ dạng biểu đồ; **không có nút tải xuống**; **không thấy điều khoản sử dụng**; công cụ đọc tự động báo lỗi chứng chỉ TLS | **Đã xem bằng trình duyệt**, chưa tải được tệp |
| L2 | **EVN Hà Nội**: [evnhanoi.vn](https://evnhanoi.vn), ứng dụng EVNHANOI | Từng hộ khách hàng (chỉ xem của chính mình) | Phụ tải (sản lượng tiêu thụ) | kWh | Theo kỳ hóa đơn hoặc ngày | n/a | Cần tài khoản khách hàng; **không có dữ liệu cấp thành phố công khai** | Mới thấy mô tả |
| L3 | **Các bài báo dùng phụ tải Hà Nội theo giờ**: [TNU (dữ liệu 2018)](https://jst.tnu.edu.vn/jst/article/download/9923/pdf); [TNU, ELM](https://vjol.vista.gov.vn/tnu/en/article/view/99987); [IEEE Access 2022, TFT](https://doaj.org/article/a9a4bf0f6dae4f19b2353b32e31fbbd6); [IJEEP 2023, SARIMA 2019–2021](https://econpapers.repec.org/RePEc:eco:journ2:2023-03-20); [Prophet 2017–2020](https://www.scribd.com/document/954180357/Short-Term-Electricity-Load-Forecasting-of-Hanoi-City-Based-on-Prophet-Model) | Toàn thành phố Hà Nội | Phụ tải | MW | Theo giờ (bài TNU: 8.760 điểm năm 2018) | 2017–2021 tùy bài | **Không công khai**: trang TNU ghi "Download data is not yet available"; đầu mối là tác giả | Mới thấy mô tả |
| L4 | **Ember**: [dữ liệu điện theo tháng](https://ember-energy.org/data/monthly-electricity-data/) | **Toàn quốc** | Sản lượng phát điện theo loại nguồn | TWh | Tháng | 01/2019 – 09/2026 | Tải tự do, ghi nguồn | **Đã đọc tệp** (1.302 dòng cho "Viet Nam") |

## 2. Hà Nội: nguồn thời tiết

| # | Nguồn | Phạm vi đo | Biến | Đơn vị | Tần suất | Khoảng ngày | Điều kiện truy cập | Trạng thái |
|---|---|---|---|---|---|---|---|---|
| W1 | **Meteostat trạm 48820 Nội Bài**: `data.meteostat.net/hourly/{năm}/48820.csv.gz` | 1 trạm sân bay, cách trung tâm khoảng 25 km | Nhiệt độ, độ ẩm, gió, áp suất, mưa | °C, %, km/h, hPa | Theo giờ, **giờ UTC** | Đã tải 2020–2021 (17.544 giờ, không thiếu nhiệt độ) | Không cần khóa API, tuân theo điều khoản Meteostat (cần kiểm tra giấy phép trước khi công bố) | **Đã đọc tệp** |
| W2 | **Open-Meteo Historical (ERA5)**: [archive-api.open-meteo.com](https://open-meteo.com/en/docs/historical-weather-api) | Ô lưới tái phân tích quanh 21,05°N 105,81°E | Nhiệt độ 2 m, độ ẩm, bức xạ… | °C, %, W/m² | Theo giờ, chọn được múi giờ | Từ 1940 đến gần hiện tại | Miễn phí cho mục đích phi thương mại, không cần khóa | **Đã đọc tệp** (1 tuần mẫu, 168 giờ) |
| W3 | **HANOI-Res / CAMaRSEC**: [Mendeley 10.17632/s9wkdww94w.2](https://doi.org/10.17632/s9wkdww94w.2) | 49 căn hộ Hà Nội và 1 trạm khí tượng tại Đại học Xây dựng Hà Nội | Trong nhà: nhiệt độ, độ ẩm, CO2. Ngoài trời: nhiệt độ, độ ẩm, gió, mưa, GHI. Suy ra: `AC_State`, `Occupancy_State`. **Không có điện năng** | °C, %, ppm, W/m² | 15 phút | 03/06/2020 – 02/06/2021 | CC BY 4.0, ZIP 65 MB, SHA-256 khớp Mendeley | **Đã đọc tệp** |

⚠️ **Bẫy khi dùng HANOI-Res:** các cột `Year/Month/Day/Hour` là "năm tham chiếu" 2021. Ví dụ, số đo ngày 31/12/**2020** được ghi `Year=2021, Month=12, Day=31`. Thời điểm đo thật nằm ở cột `Data_Acquisition_Time`; phải ghép theo cột này.

## 3. TP.HCM (mức khảo sát sơ bộ)

| # | Nguồn | Phạm vi | Loại | Tần suất | Khoảng ngày | Truy cập | Trạng thái |
|---|---|---|---|---|---|---|---|
| H1 | [arXiv 2505.00348](https://arxiv.org/abs/2505.00348), Asghar và cộng sự, 2025 | 1 hộ gia đình ở TP.HCM, so sánh với Ireland | Phụ tải hộ và nhiệt độ | Kết quả tìm kiếm cho biết đo 30 phút, gộp thành theo giờ | Khoảng 9 tháng (theo tóm tắt) | Chưa thấy tuyên bố công bố dữ liệu | Mới thấy mô tả; cần đọc mục dữ liệu trong toàn văn |
| H2 | Meteostat trạm 48900 Tân Sơn Nhất | 1 trạm sân bay | Thời tiết (như W1), giờ UTC | Theo giờ | Đã tải 2021: 8.760 giờ, không thiếu nhiệt độ và độ ẩm | Như W1 | **Đã đọc tệp** |
| H3 | EVN TP.HCM, NSMO (miền Nam) | Giống L1, L2 | Phụ tải | n/a | n/a | Giống L1, L2 | Chưa kiểm tra riêng |

## 4. Ghép thử một tuần

Không có tệp phụ tải nào cho Hà Nội, nên không ghép được cặp phụ tải và thời tiết như kế hoạch dự kiến. Thay vào đó, mình ghép hai nguồn thời tiết **độc lập**: nhiệt độ ngoài trời của HANOI-Res (căn hộ AP1, lấy mốc HH:00) với trạm Nội Bài. Mục đích là kiểm chứng việc khớp giờ.

| Kiểm tra | Kết quả |
|---|---|
| Tuần ghép | 04/01/2021 00:00 – 10/01/2021 23:00 (giờ địa phương), 168 giờ dự kiến |
| **Số giờ trùng** | **168/168** khi đổi Meteostat từ UTC sang UTC+7. Cả kỳ: **8.760/8.760** giờ |
| Độ lệch giờ giúp hai chuỗi khớp nhất | r = 0,849 ở UTC+0, tăng dần đến **0,976 ở UTC+7** và 0,977 ở UTC+8; sai số tuyệt đối trung bình 0,54° (UTC+7) |
| Kiểm tra bằng bức xạ | Tâm của đường GHI mỗi ngày nằm ở **11:49–12:33** theo giờ của tệp, khớp trưa mặt trời ở Hà Nội theo UTC+7 (11:41–12:11). Nếu là UTC+8 thì phải vào khoảng 12:57 |
| Kết luận | HANOI-Res ghi theo **giờ Việt Nam UTC+7** (Việt Nam không dùng giờ mùa hè). Meteostat ghi theo **UTC**, nên phải **cộng 7 giờ** trước khi ghép |

## 5. Phần còn thiếu và bước tiếp theo đề xuất

- **Thiếu chuỗi phụ tải theo giờ cấp thành phố.** Có ba hướng, xếp theo khả năng thành công:
  1. **[NSMO](https://www.nsmo.vn/): có tra cứu lịch sử theo ngày, 1 điểm mỗi giờ.** Đây là hướng khả thi nhất. Cần xác nhận phạm vi, đơn vị, ngày xa nhất tra được và cách lấy số (xem mục 7). Lấy thủ công 1 tuần (168 giá trị) là đủ để ghép thử với thời tiết. Muốn lấy cả năm (8.760 giá trị) thì cần một cách xuất dữ liệu, và phải kiểm tra điều khoản sử dụng của trang trước khi thu thập tự động.
  2. Gửi email cho tác giả bài TNU (dữ liệu Hà Nội 2018, theo giờ) xin dữ liệu cho mục đích học tập.
  3. ~~Nhờ giảng viên gửi văn bản xin dữ liệu tới EVN Hà Nội.~~ **Đã loại**: không khả thi trong thời hạn của học phần.
- **Quyết định cho dự án:** dữ liệu Việt Nam **không được đưa vào thực nghiệm** của nhóm. Thực nghiệm chính vẫn là Tetouan. Khảo sát này là đầu ra độc lập, ghi lại hiện trạng nguồn và cách ghép giờ đã kiểm chứng, để dùng khi có được dữ liệu phụ tải.
- **Nguồn thời tiết đã sẵn sàng**: W1, W2 (Hà Nội) và H2 (TP.HCM).
- **HANOI-Res** có thể dùng cho một bài toán khác (dự báo trạng thái bật điều hòa theo thời tiết), nhưng không thay được dữ liệu phụ tải.

## 6. Hạn chế của khảo sát

- Tìm kiếm chủ yếu qua công cụ web bằng tiếng Anh và tiếng Việt. Trang NSMO chỉ xem được bằng trình duyệt, chưa xác định rõ phạm vi (toàn quốc hay theo miền) của từng chuỗi hiển thị.
- Chưa đọc toàn văn bài H1 và các bài L3, nên chưa xác minh được tuyên bố công bố dữ liệu của từng bài. Điều này không đổi kết luận, vì không bài nào có đường dẫn dữ liệu công khai trong phần đã đọc.
- Giấy phép của Meteostat và Open-Meteo cần kiểm tra lại trước khi đưa dữ liệu vào gói nộp.

## 7. Việc cần xác minh trên NSMO

| # | Câu hỏi | Cách kiểm tra | Kết quả |
|---|---|---|---|
| N1 | Phụ tải là **toàn quốc** hay **từng miền**? | Đọc tiêu đề và chú thích biểu đồ |Dữ liệu hiện tại chạy theo thời gian thực thì từng miền còn dữ liệu quá khứ thì khả năng là toàn quốc vì ko thấy bộ lọc chia theo miền hay tỉnh |
| N2 | Đơn vị phụ tải và giá biên? | Nhãn trục, chú thích (thường MW và đ/kWh) | Đơn vị thì đúng là MW và đ/kWh |
| N3 | **Ngày xa nhất** tra được? | Thử 01/01/2024, 01/01/2022, 01/01/2020 | Đã thử: tra được cả **trước 01/01/2021 nhưng dữ liệu không đầy đủ**; **từ 01/01/2021 trở đi khá đầy đủ** → nếu dùng, lấy mốc từ 01/01/2021 |
| N4 | Giá trị mỗi giờ là **tức thời** hay **trung bình** giờ? Giờ "13" là đầu hay cuối giờ? | Chú thích, hoặc so điểm 22h với Pmax báo chí đưa tin |Chỉ hiện đồ thị nên tôi ko chắc đó là tức thời hay trung bình nhưng khả năng cao là trung bình|
| N5 | Có **nút tải xuống** (Excel/CSV/ảnh) không? | Tìm biểu tượng ☰ hoặc ⤓ ở góc biểu đồ | Ko có nút tải dữ liệu |
| N6 | Điều khoản sử dụng dữ liệu? | Chân trang web | tôi không thấy điều khoản sử dụng, khả năng là ko được sử dụng vì chỉ có dashboard dữ liệu hiện lên thì khá khó |

**Kết luận mục 7:** NSMO có phụ tải lịch sử theo giờ (MW, khả năng toàn quốc) kèm giá biên (đ/kWh), nhưng chỉ xem được dưới dạng biểu đồ từng ngày, không có tệp tải xuống và không công bố điều khoản sử dụng. Vì quyền sử dụng chưa rõ, nhóm **không thu thập tự động**. Nếu cần, chỉ chép tay một mẫu nhỏ (1 tuần) cho mục đích học tập và ghi rõ nguồn. Muốn lấy một năm (8.760 giờ) thì phải chép tay 365 biểu đồ hoặc xin NSMO cấp dữ liệu, cả hai đều vượt khả năng trong thời hạn học phần. Chưa xác định được giá trị mỗi giờ là tức thời hay trung bình (N4), nên nếu dùng phải ghi là giả định.

**Ghép thử một tuần với NSMO (nếu ghi được số liệu):** chép 168 giá trị phụ tải của tuần 04–10/01/2021 (hoặc tuần bất kỳ có trong Meteostat 2020–2021) vào `data/vietnam/nsmo_week.csv` theo mẫu dưới đây (các con số trong mẫu **chỉ minh họa định dạng, không phải số liệu thật**), rồi ghép với trạm Nội Bài (cộng 7 giờ cho Meteostat).

```
date,hour,load_mw,marginal_price
2021-01-04,1,25000,1200
2021-01-04,2,24000,1150
```
