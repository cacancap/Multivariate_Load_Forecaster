# Khảo sát nguồn dữ liệu phụ tải và thời tiết tại Việt Nam

Dữ liệu và khai phá · **Ngày khảo sát:** 25/11/2026 · **Cập nhật:** 01/12/2026 (TP.HCM, giấy phép)
**Cho:** cả nhóm và người chấm (đầu ra Giai đoạn 2 của A theo [kế hoạch](../../docs/KE_HOACH_NHOM_5_NGUOI.md)) · **Tái lập phần ghép thử:** Hà Nội `python scripts/vn_survey_check.py` → [ghep_thu.json](ghep_thu.json); TP.HCM `python scripts/vn_hcm_check.py` → [ghep_thu_hcm.json](ghep_thu_hcm.json)

## Kết luận ngắn

> **Cập nhật 08/12/2026, thay cho các nhận định cũ về NSMO bên dưới (kết luận 1, dòng H3, mục 6 và 7):** trang [Hệ thống điện](https://www.nsmo.vn/HeThongDien) của NSMO có biểu đồ **phụ tải riêng từng miền Bắc, Trung, Nam**, 30 phút/điểm, tra được theo ngày. Đã lấy 2024–2025 (đủ 732 ngày) qua JSON công khai của biểu đồ và ghép với thời tiết ERA5: xem [nsmo/EDA_NSMO.md](nsmo/EDA_NSMO.md). NSMO vẫn **không công bố điều khoản dùng lại** và ghi bản quyền, nên dữ liệu chỉ dùng cho học tập, không đưa lên GitHub. Việc **không có phụ tải cấp thành phố** cho Hà Nội và TP.HCM vẫn đúng.

1. **Chưa tìm thấy nguồn phụ tải theo giờ, cấp thành phố, công khai cho Hà Nội hay TP.HCM.** Số liệu phụ tải Hà Nội theo giờ có tồn tại (nhiều bài báo đã dùng), nhưng không được công bố. Gần nhất với bài toán là **NSMO**: trang cho tra cứu **phụ tải hệ thống theo giờ của một ngày bất kỳ** (kèm giá biên thị trường), nhưng ở cấp hệ thống, không phải riêng Hà Nội, và chỉ hiển thị dạng biểu đồ từng ngày, chưa thấy tệp tải xuống.
2. **Thời tiết theo giờ thì sẵn có và đã tải được** cho cả hai thành phố: trạm Nội Bài, trạm Tân Sơn Nhất (Meteostat) và tái phân tích ERA5 (Open-Meteo). Ghép thử một tuần cho **168/168 giờ trùng ở cả Hà Nội và TP.HCM** sau khi đổi về UTC+7. Cả hai nguồn đều theo giấy phép **CC BY 4.0**, được dùng cho mục đích học tập nếu ghi nguồn (mục 6).
3. **TP.HCM:** nguồn phụ tải gần nhất là một bài báo năm 2025 dùng phụ tải **1 hộ gia đình** (30 phút, 23/09/2023 – 06/07/2024), nhưng bài **không công bố dữ liệu**. Ngoài ra không tìm thấy chuỗi phụ tải cấp thành phố.
4. Bộ **HANOI-Res** (49 căn hộ, Mendeley) từng được một danh mục dữ liệu xếp vào loại "phụ tải", nhưng sau khi đọc tệp thật thì **không có cột điện năng nào**. Bộ này chỉ có vi khí hậu trong nhà, trạng thái điều hòa suy ra từ số đo, và thời tiết ngoài trời.
5. Vì vậy, để chạy lại quy trình Tetouan trên dữ liệu Việt Nam, nhóm còn **thiếu chuỗi phụ tải**. Phần thời tiết và cách ghép giờ đã được kiểm chứng.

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
| W1 | **Meteostat trạm 48820 Nội Bài**: `data.meteostat.net/hourly/{năm}/48820.csv.gz` | 1 trạm sân bay, cách trung tâm khoảng 25 km | Nhiệt độ, độ ẩm, gió, áp suất, mưa | °C, %, km/h, hPa | Theo giờ, **giờ UTC** | Đã tải 2020–2021 (17.544 giờ, không thiếu nhiệt độ) | Không cần khóa API. Giấy phép **CC BY 4.0**, phải ghi nguồn (mục 6) | **Đã đọc tệp** |
| W2 | **Open-Meteo Historical (ERA5)**: [archive-api.open-meteo.com](https://open-meteo.com/en/docs/historical-weather-api) | Ô lưới tái phân tích quanh 21,05°N 105,81°E | Nhiệt độ 2 m, độ ẩm, bức xạ… | °C, %, W/m² | Theo giờ, chọn được múi giờ | Từ 1940 đến gần hiện tại | Dữ liệu theo **CC BY 4.0**; API miễn phí chỉ cho mục đích phi thương mại (giáo dục được tính là phi thương mại), không cần khóa | **Đã đọc tệp** (1 tuần mẫu, 168 giờ) |
| W3 | **HANOI-Res / CAMaRSEC**: [Mendeley 10.17632/s9wkdww94w.2](https://doi.org/10.17632/s9wkdww94w.2) | 49 căn hộ Hà Nội và 1 trạm khí tượng tại Đại học Xây dựng Hà Nội | Trong nhà: nhiệt độ, độ ẩm, CO2. Ngoài trời: nhiệt độ, độ ẩm, gió, mưa, GHI. Suy ra: `AC_State`, `Occupancy_State`. **Không có điện năng** | °C, %, ppm, W/m² | 15 phút | 03/06/2020 – 02/06/2021 | CC BY 4.0, ZIP 65 MB, SHA-256 khớp Mendeley | **Đã đọc tệp** |

⚠️ **Bẫy khi dùng HANOI-Res:** các cột `Year/Month/Day/Hour` là "năm tham chiếu" 2021. Ví dụ, số đo ngày 31/12/**2020** được ghi `Year=2021, Month=12, Day=31`. Thời điểm đo thật nằm ở cột `Data_Acquisition_Time`; phải ghép theo cột này.

## 3. TP.HCM (mức khảo sát sơ bộ)

| # | Nguồn | Phạm vi | Loại | Tần suất | Khoảng ngày | Truy cập | Trạng thái |
|---|---|---|---|---|---|---|---|
| H1 | [arXiv 2505.00348](https://arxiv.org/abs/2505.00348): Asghar, Hill, Sengor, Lynch, Phan Quang An, *GMSARN International Journal* 19 (2025). Tác giả liên hệ thuộc ĐH Bách khoa TP.HCM | **1 hộ gia đình** trong một cộng đồng năng lượng (Energy Community) tại TP.HCM, so sánh với 1 hộ ở Dublin (Ireland) | Phụ tải hộ và nhiệt độ ngoài trời (đo cùng hệ thống, nguồn nhiệt độ không nêu rõ) | **30 phút**, bài gộp thành theo giờ | **23/09/2023 – 06/07/2024** (khoảng 9,5 tháng) | **Không có** mục công bố dữ liệu, không có đường dẫn kho dữ liệu; chỉ có thể xin tác giả liên hệ | **Đã đọc toàn văn** (mục 2 "Data description" và 3.1) |
| H2 | Meteostat trạm 48900 Tân Sơn Nhất | 1 trạm sân bay | Thời tiết (như W1), giờ UTC | Theo giờ | Đã tải 2021: 8.760 giờ, không thiếu nhiệt độ | CC BY 4.0, như W1 | **Đã đọc tệp** |
| H4 | **Open-Meteo Historical (ERA5)**, ô lưới 10,75°N 106,75°E (gần Tân Sơn Nhất) | Ô lưới tái phân tích 0,25° | Nhiệt độ 2 m, độ ẩm | Theo giờ, xuất theo giờ Việt Nam (GMT+7) | Đã tải 2021: 8.760 giờ, không thiếu | CC BY 4.0, API miễn phí cho mục đích phi thương mại | **Đã đọc tệp** |
| H3 | EVN TP.HCM, NSMO (miền Nam) | Giống L1, L2 | Phụ tải | n/a | n/a | Giống L1, L2. Theo kết quả N1 (mục 7), tra cứu lịch sử của NSMO **không có bộ lọc miền**, nên nhiều khả năng không tách được miền Nam. EVN TP.HCM chỉ cho xem theo từng hộ khách hàng như L2 | Suy ra từ L1/L2, **chưa xác nhận riêng bằng trình duyệt** |

**Nguồn tham khảo thêm:** Ngo và cộng sự (được trích trong H1, tài liệu [21]) dùng phụ tải **một tòa nhà ở Đà Nẵng**, 30 phút, 2018–2019. Đây không phải TP.HCM và chưa thấy công bố dữ liệu, nên chỉ ghi lại làm đầu mối.

## 4. Ghép thử một tuần

### 4.1 Hà Nội: HANOI-Res (W3) với trạm Nội Bài (W1)

Không có tệp phụ tải nào cho Hà Nội, nên không ghép được cặp phụ tải và thời tiết như kế hoạch dự kiến. Thay vào đó, mình ghép hai nguồn thời tiết **độc lập**: nhiệt độ ngoài trời của HANOI-Res (căn hộ AP1, lấy mốc HH:00) với trạm Nội Bài. Mục đích là kiểm chứng việc khớp giờ.

| Kiểm tra | Kết quả |
|---|---|
| Tuần ghép | 04/01/2021 00:00 – 10/01/2021 23:00 (giờ địa phương), 168 giờ dự kiến |
| **Số giờ trùng** | **168/168** khi đổi Meteostat từ UTC sang UTC+7. Cả kỳ: **8.760/8.760** giờ |
| Độ lệch giờ giúp hai chuỗi khớp nhất | r = 0,849 ở UTC+0, tăng dần đến **0,976 ở UTC+7** và 0,977 ở UTC+8; sai số tuyệt đối trung bình 0,54° (UTC+7) |
| Kiểm tra bằng bức xạ | Tâm của đường GHI mỗi ngày nằm ở **11:49–12:33** theo giờ của tệp, khớp trưa mặt trời ở Hà Nội theo UTC+7 (11:41–12:11). Nếu là UTC+8 thì phải vào khoảng 12:57 |
| Kết luận | HANOI-Res ghi theo **giờ Việt Nam UTC+7** (Việt Nam không dùng giờ mùa hè). Meteostat ghi theo **UTC**, nên phải **cộng 7 giờ** trước khi ghép |

### 4.2 TP.HCM: ERA5 (H4) với trạm Tân Sơn Nhất (H2)

TP.HCM cũng chưa có tệp phụ tải, nên làm phép kiểm tra tương tự: ghép nhiệt độ ERA5 (Open-Meteo, yêu cầu trả theo giờ Việt Nam) với trạm Tân Sơn Nhất (Meteostat, giờ UTC). Tái lập: `python scripts/vn_hcm_check.py` → [ghep_thu_hcm.json](ghep_thu_hcm.json).

| Kiểm tra | Kết quả |
|---|---|
| Tuần ghép | 04/01/2021 00:00 – 10/01/2021 23:00 (giờ địa phương), 168 giờ dự kiến |
| **Số giờ trùng** | **168/168** khi đổi Meteostat sang UTC+7. Cả năm 2021: **8.753/8.760** giờ. 7 giờ thiếu là 00:00–06:00 ngày 01/01, vì cần số đo UTC của ngày 31/12/2020 (chưa tải), không phải do thiếu dữ liệu |
| Độ lệch giờ giúp hai chuỗi khớp nhất | r = −0,268 ở UTC+0, tăng dần đến **0,964 ở UTC+7**, rồi giảm (0,934 ở UTC+8); sai số tuyệt đối trung bình 0,75° (UTC+7) |
| Cả năm ở UTC+7 | r = 0,932, sai số tuyệt đối trung bình 0,93°; ERA5 thấp hơn trạm trung bình 0,51° (ô lưới 0,25° gồm cả vùng ven, không riêng sân bay) |
| Kết luận | Cách ghép giờ đã kiểm chứng ở Hà Nội **dùng được cho TP.HCM**: Meteostat cộng 7 giờ; Open-Meteo yêu cầu `timezone=Asia/Ho_Chi_Minh` là ra thẳng giờ Việt Nam |

## 5. Phần còn thiếu và bước tiếp theo đề xuất

- **Thiếu chuỗi phụ tải theo giờ cấp thành phố.** Có ba hướng, xếp theo khả năng thành công:
  1. **[NSMO](https://www.nsmo.vn/): có tra cứu lịch sử theo ngày, 1 điểm mỗi giờ.** Đây là hướng khả thi nhất. Cần xác nhận phạm vi, đơn vị, ngày xa nhất tra được và cách lấy số (xem mục 7). Lấy thủ công 1 tuần (168 giá trị) là đủ để ghép thử với thời tiết. Muốn lấy cả năm (8.760 giá trị) thì cần một cách xuất dữ liệu, và phải kiểm tra điều khoản sử dụng của trang trước khi thu thập tự động.
  2. Gửi email cho tác giả bài TNU (dữ liệu Hà Nội 2018, theo giờ) xin dữ liệu cho mục đích học tập. Với TP.HCM, đầu mối tương tự là tác giả liên hệ của bài H1 (ĐH Bách khoa TP.HCM), nhưng dữ liệu chỉ là 1 hộ gia đình nên không thay được phụ tải cấp thành phố.
  3. ~~Nhờ giảng viên gửi văn bản xin dữ liệu tới EVN Hà Nội.~~ **Đã loại**: không khả thi trong thời hạn của học phần.
- **Quyết định cho dự án:** dữ liệu Việt Nam **không được đưa vào thực nghiệm** của nhóm. Thực nghiệm chính vẫn là Tetouan. Khảo sát này là đầu ra độc lập, ghi lại hiện trạng nguồn và cách ghép giờ đã kiểm chứng, để dùng khi có được dữ liệu phụ tải.
- **Nguồn thời tiết đã sẵn sàng**: W1, W2 (Hà Nội) và H2, H4 (TP.HCM), cách ghép giờ đã kiểm chứng ở cả hai thành phố.
- **HANOI-Res** có thể dùng cho một bài toán khác (dự báo trạng thái bật điều hòa theo thời tiết), nhưng không thay được dữ liệu phụ tải.

## 6. Hạn chế của khảo sát

- Tìm kiếm chủ yếu qua công cụ web bằng tiếng Anh và tiếng Việt. Trang NSMO chỉ xem được bằng trình duyệt, chưa xác định rõ phạm vi (toàn quốc hay theo miền) của từng chuỗi hiển thị.
- Đã đọc toàn văn bài H1 (không có mục công bố dữ liệu). Chưa đọc toàn văn các bài L3, nên chưa xác minh được tuyên bố công bố dữ liệu của từng bài. Điều này không đổi kết luận, vì không bài nào có đường dẫn dữ liệu công khai trong phần đã đọc.
- H3 (NSMO miền Nam, EVN TP.HCM) mới suy ra từ kết quả kiểm tra L1/L2, chưa mở riêng bằng trình duyệt.

**Giấy phép dữ liệu thời tiết** (kiểm tra ngày 01/12/2026, không phải tư vấn pháp lý):

| Nguồn | Giấy phép | Dùng cho học tập / đưa vào gói nộp | Cách ghi nguồn |
|---|---|---|---|
| Meteostat (W1, H2) | **CC BY 4.0** ([dev.meteostat.net/license](https://dev.meteostat.net/license)) | Được, kể cả phân phối lại, với điều kiện ghi nguồn, dẫn link giấy phép và ghi rõ nếu đã chỉnh sửa. Meteostat lưu ý dữ liệu gốc thuộc các nhà cung cấp (cơ quan khí tượng), cần xem thêm điều khoản của họ | "Source: Meteostat (meteostat.net) and its data providers" |
| Open-Meteo, ERA5 (W2, H4) | Dữ liệu **CC BY 4.0** ([open-meteo.com/en/licence](https://open-meteo.com/en/licence)); API miễn phí **chỉ cho mục đích phi thương mại**, dưới 10.000 lượt gọi/ngày ([điều khoản](https://open-meteo.com/en/terms)) | Được: điều khoản liệt kê "use in educational content" là phi thương mại | "Weather data by Open-Meteo.com" + trích dẫn ERA5: Hersbach và cộng sự (2023), doi:10.24381/cds.adbb2d47. Kèm câu "Generated using Copernicus Climate Change Service information" |
| HANOI-Res (W3) | CC BY 4.0 (Mendeley) | Được, ghi nguồn | Trích DOI 10.17632/s9wkdww94w.2 |

**Khuyến nghị cho gói nộp:** không cần đưa tệp thô vào ZIP, chỉ ghi nguồn như bảng trên. Tuy vậy, **giữ bản thô trên máy**, vì kiểm tra lại ngày 08/12/2026 cho thấy tải lại **không ra đúng tệp cũ**:

| Tệp trong `data/vietnam/raw/` | SHA-256 bản dùng cho kết quả | Tải lại ngày 08/12/2026 |
|---|---|---|
| `hanoi_res.zip` | `26b5cd1df28194d351e96941a844aa5a815d215741adef43c3143b79720484f0` | Bị chặn khi tải tự động (HTTP 403) |
| `meteostat_48820_2020.csv.gz` | `11259d5009e18a9fcfe03b2cd6b3ab1791502a949488a6f355730d0bdd83d9cc` | Nguồn đã cập nhật: nhiệt độ khác 60 giờ, độ ẩm 722 giờ |
| `meteostat_48820_2021.csv.gz` | `bbaa5bd598714c41c3a83a5a4316f72c20f8b053dd24a1f29728e358178a3f79` | Nguồn đã cập nhật: nhiệt độ khác 35 giờ, độ ẩm 612 giờ |
| `meteostat_48900_2021.csv.gz` | `12bba61f2063a6a7d62303e053319448e6ff0f0e7a1fabca34a87bf90a9f8beb` | Nguồn đã cập nhật: nhiệt độ và độ ẩm khác 10 giờ |
| `open_meteo_era5_hcm_2021.json` | `81be7ec8bb74d0e61b396801c5574e45a3fba9f8930075cce91d2c2bcf176be3` | Số liệu giống hệt (chỉ khác thời gian xử lý của máy chủ) |

Script chỉ kiểm tra SHA-256 giữa tệp đã lưu và bản kê (`.manifest.json`) bên cạnh; nếu xóa tệp thì lần tải mới được chấp nhận mà không so với mã cũ.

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
