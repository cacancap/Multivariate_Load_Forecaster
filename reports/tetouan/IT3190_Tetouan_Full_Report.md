# BÁO CÁO ĐỒ ÁN MÔN HỌC IT3190
## DỰ BÁO PHỤ TẢI ĐIỆN ĐA BƯỚC 24 GIỜ TẠI THÀNH PHỐ TETOUAN (ZONE 1, ZONE 2, ZONE 3)

*Kiểm toán dữ liệu, khai phá EDA, chia tập chuỗi thời gian có embargo và dự báo trực tiếp từng bước*

---

**ĐẠI HỌC BÁCH KHOA HÀ NỘI**  
**TRƯỜNG CÔNG NGHỆ THÔNG TIN VÀ TRUYỀN THÔNG**  
*Môn học: Nhập môn Học máy và Khai phá dữ liệu (IT3190)*

| Thông tin | Chi tiết |
| :--- | :--- |
| **Giảng viên hướng dẫn** | [Điền họ tên Giảng viên hướng dẫn] |
| **Nhóm thực hiện** | Nhóm 5 thành viên (Vai trò A – E) |
| **Thành viên A (Dữ liệu & EDA)** | [Điền họ tên – MSSV] |
| **Thành viên B (Tạo mẫu & Đặc trưng)** | [Điền họ tên – MSSV] |
| **Thành viên C (Huấn luyện mô hình)** | [Điền họ tên – MSSV] |
| **Thành viên D (Chia tập & Đánh giá)** | [Điền họ tên – MSSV] |
| **Thành viên E (Tích hợp & Demo)** | [Điền họ tên – MSSV] |

*Hà Nội, tháng 12 năm 2026*

---

## Tóm tắt điều hành (Executive Summary)

Đồ án xây dựng hệ thống dự báo phụ tải điện đa bước cho **24 giờ tiếp theo** tại thành phố Tetouan (Maroc) trên cả 3 khu vực phân phối (**Zone 1, Zone 2, Zone 3**) với quy trình kiểm soát rò rỉ dữ liệu nghiêm ngặt từ khâu kiểm toán dữ liệu đến đánh giá trên tập kiểm thử độc lập và triển khai Demo 24 giờ.

Dữ liệu nguồn *Power Consumption of Tetouan City* (UCI ID 849) gồm **52.416** bản ghi chu kỳ 10 phút từ `01/01/2017 00:00` đến `30/12/2017 23:50` (**8.736** giờ tròn `HH:00`) đã được kiểm toán và làm sạch theo 7 quy tắc minh bạch (`R1–R7`), giữ nguyên giá trị gốc, kiểm chứng đồng hồ nhất quán không DST và gắn cờ sự kiện chuyển tải Z1↔Z2 ngày 20–21/04/2017. Khai phá dữ liệu (EDA) trên 80% tập phát triển chỉ ra chu kỳ ngày rõ nét (đáy 6–7h, đỉnh 20h), hiệu ứng Chủ nhật tách biệt với Thứ 7, ngưỡng phi tuyến nhiệt độ $\sim 22^\circ\text{C}$, tải đêm tăng 27–55% trong tháng Ramadan và hiện tượng nhảy 2 bậc bất thường của cảm biến tốc độ gió (`wind_speed`).

Hệ thống áp dụng chia tập 2 tầng (80% phát triển / 20% kiểm thử kết hợp 3 fold kiểm định mở rộng × 28 ngày) với khoảng đệm **embargo ≥ 24 giờ**, đảm bảo giả định thời tiết trễ 1 giờ ($\le T - 1\text{h}$), chuẩn hóa chỉ `fit` trong tập huấn luyện và học trực tiếp 24 mô hình ($h = 1 \dots 24$) cho `Ridge`, `Ridge` bỏ thời tiết, `Random Forest` và `SVR`. Trên tập kiểm thử độc lập (**41.376** cặp giờ chung mỗi vùng, độ phủ **98,63%**), mô hình **Ridge** được lựa chọn trước trên validation đạt **MAPE = 3,273% (Zone 1)**, **4,012% (Zone 2)** và **5,416% (Zone 3)**, vượt cả hai đối chứng ngây thơ cùng giờ hôm trước (3,461%, 5,378%, 5,697%) và tuần trước (3,851%, 4,809%, 9,997%). Kiểm chứng độc lập xác nhận tính bất biến nhân quả hoàn toàn trên đủ 24 bước và sai số tải lại mô hình nhỏ hơn $10^{-10}$.

---

## Mục lục

1. [Bài toán, phạm vi và mục đích](#1-bài-toán-phạm-vi-và-mục-đích)
2. [Thu thập dữ liệu thô và làm sạch](#2-thu-thập-dữ-liệu-thô-và-làm-sạch)
3. [Khai phá dữ liệu (EDA) và phân tích chọn lọc thuộc tính](#3-khai-phá-dữ-liệu-eda-và-phân-tích-chọn-lọc-thuộc-tính)
4. [Chia tập huấn luyện, kiểm định và kiểm thử cho chuỗi thời gian](#4-chia-tập-huấn-luyện-kiểm-định-và-kiểm-thử-cho-chuỗi-thời-gian)
5. [Thiết kế đặc trưng đầu vào, mô hình hóa và tinh chỉnh tham số](#5-thiết-kế-đặc-trưng-đầu-vào-mô-hình-hóa-và-tinh-chỉnh-tham-số)
6. [Thang đo đánh giá và kết quả thực nghiệm](#6-thang-đo-đánh-giá-và-kết-quả-thực-nghiệm)
7. [Kết luận, hạn chế và hướng phát triển](#7-kết-luận-hạn-chế-và-hướng-phát-triển)

---

## 1. Bài toán, phạm vi và mục đích

### 1.1. Bối cảnh và mục đích thực tế

Trong vận hành hệ thống điện đô thị, nhu cầu tiêu thụ điện biến thiên liên tục theo giờ trong ngày, ngày trong tuần và điều kiện khí tượng. Dự báo chính xác phụ tải cho cửa sổ 24 giờ tiếp theo phục vụ trực tiếp ba mục tiêu vận hành:

- **Lập kế hoạch huy động nguồn và dự phòng quay:** Giảm rủi ro thiếu công suất cục bộ vào giờ cao điểm buổi tối và hạn chế lãng phí nguồn phát vào giờ thấp điểm rạng sáng.
- **Cảnh báo sớm giờ đỉnh và giờ tăng tải mạnh (ramp hours):** Giúp đơn vị điều độ chủ động chuẩn bị trước các khung giờ nhu cầu vọt lên đột biến trong vòng 1 giờ.
- **Đo lường vai trò thực chất của biến thời tiết:** Kiểm chứng định lượng xem việc bổ sung các biến thời tiết quan sát có thực sự cải thiện độ chính xác dự báo 24 giờ so với mô hình chỉ dùng lịch sử phụ tải và lịch hay không.

### 1.2. Phát biểu bài toán và giả định nhân quả

Tại mỗi mốc giờ tròn phát hành (*origin time*) $T$ (ví dụ $T = 12{:}00$ hôm nay), hệ thống cần dự báo đồng thời **24 giá trị phụ tải** tại các giờ đích (*target time*) $T + h$ với bước dự báo (*horizon*) $h \in \{1, 2, \dots, 24\}$:

$$\hat{y}_{T+1}, \; \hat{y}_{T+2}, \; \dots, \; \hat{y}_{T+24}$$

trong đó nhãn chuẩn $y_{T+h}$ là giá trị đo được tại đúng mốc giờ tròn `HH:00` (không lấy trung bình cả giờ). Để bám sát thực tế vận hành và loại bỏ hoàn toàn nguy cơ rò rỉ dữ liệu tương lai (*data leakage*), hệ thống áp đặt 3 ràng buộc nhân quả:

1. Tại thời điểm phát hành $T$, số đo phụ tải quá khứ và hiện tại $y_t$ đã sẵn có với mọi $t \le T$.
2. Số đo thời tiết quan sát đến **chậm 1 giờ**, tức tại giờ phát hành $T$ chỉ được truy xuất dữ liệu thời tiết tại các mốc $t \le T - 1\text{ giờ}$.
3. Không sử dụng dự báo thời tiết tương lai và **tuyệt đối không nội suy** nhãn $y_{T+h}$ bị thiếu.

### 1.3. Phạm vi nghiên cứu và câu hỏi trọng tâm

Thực nghiệm được triển khai đầy đủ trên cả **3 khu vực phân phối điện của thành phố Tetouan (Zone 1, Zone 2, Zone 3)**, trong đó Zone 1 đóng vai trò hệ chuẩn phân tích chi tiết theo từng bước dự báo và ca minh họa, còn Zone 2 và Zone 3 kiểm chứng khả năng tổng quát hóa đa vùng trên cùng giao thức chia tập thời gian. Ba câu hỏi nghiên cứu trọng tâm xuyên suốt báo cáo là:

1. Mô hình học máy có vượt qua hai đối chứng cơ sở (cùng giờ hôm trước `day_prior` và cùng giờ tuần trước `week_prior`) một cách ổn định trên cả 3 khu vực hay không?
2. Việc đưa dữ liệu thời tiết quan sát trễ 1 giờ vào mô hình giúp cải thiện hay làm tăng sai số dự báo trên từng khu vực?
3. Sai số của mô hình biểu hiện ra sao tại các khung giờ khó nhất: giờ đỉnh cửa sổ 24 giờ và giờ tăng tải mạnh ($\ge Q_{95}$)?

---

## 2. Thu thập dữ liệu thô và làm sạch

### 2.1. Nguồn dữ liệu thực nghiệm và lý do lựa chọn

Nghiên cứu sử dụng duy nhất bộ dữ liệu **Power Consumption of Tetouan City** từ kho dữ liệu học máy UCI (ID 849, Salam & El Hibaoui, 2018, giấy phép CC BY 4.0). Tệp nguồn được lưu trữ nguyên bản kèm mã kiểm tra toàn vẹn SHA-256:

```text
3c4bf684161180937043a9fb65701a83d44b740b0d42f0492b6e7aec57ddbbfe
```

- **Địa điểm thực tế:** Thành phố Tetouan (miền bắc Maroc), ghi nhận trên **3 lưới phân phối điện** (`Zone 1`, `Zone 2`, `Zone 3`).
- **Khoảng thời gian và tần suất:** Từ `01/01/2017 00:00` đến `30/12/2017 23:50` với chu kỳ **10 phút/bản ghi** (lưu ý dữ liệu gốc không có ngày 31/12/2017). Tổng cộng có **52.416 dòng** 10 phút và trích xuất được đúng **8.736 mốc giờ tròn** `HH:00`. Giờ phát hành cuối cùng có đủ 24 nhãn tương lai là `29/12/2017 23:00`.
- **Khảo sát nguồn dữ liệu Việt Nam (lý do chọn Tetouan):** Trước khi chốt tập dữ liệu chuẩn, nhóm đã khảo sát các nguồn công khai tại Hà Nội và TP.HCM. Kết quả cho thấy dữ liệu thời tiết theo giờ (Meteostat tại Nội Bài/Tân Sơn Nhất và ERA5 qua Open-Meteo, CC BY 4.0) sẵn có và ghép thử 1 tuần khớp 168/168 giờ tại múi giờ UTC+7 ($r = 0{,}976$ ở Hà Nội, $r = 0{,}964$ ở TP.HCM). Tuy nhiên, hiện **chưa có chuỗi phụ tải theo giờ cấp thành phố nào tại Việt Nam được công bố mở kèm tệp tải xuống hợp lệ** (NSMO chỉ hiển thị dashboard theo ngày, bộ HANOI-Res không chứa cột điện năng, còn bài báo TP.HCM 2025 chỉ đo 1 hộ gia đình và không công bố dữ liệu). Vì vậy, Tetouan là lựa chọn tối ưu đảm bảo tính minh bạch và khả năng tái lập.

### 2.2. Kiểm toán chất lượng dữ liệu thô

Bảng 1 tóm tắt phân bố của 8 biến số đo sau khi chuẩn hóa tên cột (sửa lỗi khoảng trắng kép ở tiêu đề gốc `Zone 2  Power Consumption` và `Zone 3  Power Consumption`). Toàn bộ 52.416 dòng đều có đủ giá trị số hợp lệ, không khuyết mốc và không có giá trị âm.

**Bảng 1: Thống kê mô tả các biến trong bộ dữ liệu Tetouan ($N = 52.416$ mốc 10 phút)**

| Cột chuẩn | Nhóm | Min | Q1 | Trung vị | Q3 | Max | Ghi chú đơn vị |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `zone1_load` | Tải (chính) | 13.895,7 | 26.310,7 | 32.265,9 | 37.309,0 | 52.204,4 | Nguồn (nhiều khả năng kW) |
| `zone2_load` | Tải vùng 2 | 8.560,1 | 16.980,8 | 20.823,2 | 24.713,7 | 37.408,9 | Như Zone 1 |
| `zone3_load` | Tải vùng 3 | 5.935,2 | 13.129,3 | 16.415,1 | 21.624,1 | 47.598,3 | Như Zone 1 |
| `temperature` | Thời tiết | 3,25 | 14,41 | 18,78 | 22,89 | 40,01 | Suy luận °C |
| `humidity` | Thời tiết | 11,34 | 58,31 | 69,86 | 81,40 | 94,80 | Suy luận % |
| `wind_speed` | Thời tiết | 0,050 | 0,078 | 0,086 | 4,915 | 6,483 | Bất thường 2 bậc |
| `general_diffuse` | Bức xạ | 0,004 | 0,062 | 5,036 | 319,6 | 1.163,0 | Giống GHI (W/m²) |
| `diffuse` | Bức xạ | 0,011 | 0,122 | 4,456 | 101,0 | 936,0 | Giống DHI (W/m²) |

Ba kiểm chứng quan trọng trong quá trình kiểm toán:

- **Tương quan giữa 3 lưới phân phối:** Zone 1 và Zone 2 có tương quan cao nhất ($r = 0{,}8345$); Zone 1 và Zone 3 đạt $r = 0{,}7507$; Zone 2 và Zone 3 đạt $r = 0{,}5709$.
- **Tính nhất quán của đồng hồ (không DST):** Do UCI không ghi rõ múi giờ và quy ước giờ mùa hè (DST), nhóm kiểm tra tâm đường bức xạ mặt trời `general_diffuse` trong suốt 12 tháng. Tâm bức xạ duy trì ổn định quanh 13:00–13:20 cả năm, còn đường tải quanh ngày chuyển giờ 26/03 và 29/10 khớp nhất tại độ lệch 0–10 phút thay vì 60 phút. Như vậy đồng hồ của tệp nhất quán cả năm, không cần điều chỉnh DST.
- **Giả định mở:** UCI để trống cột đơn vị (*Units*) và chưa xác định giá trị 10 phút là tức thời hay trung bình khoảng đo, nên nhóm giữ nguyên đơn vị và đồng hồ gốc của tệp.

### 2.3. Quy tắc làm sạch R1–R7 và kết quả xử lý

Nhóm áp dụng nguyên tắc **không sửa dữ liệu gốc, không nội suy nhãn**; mọi bản ghi đều lưu kèm số dòng CSV gốc (`source_line` ≥ 2) và mã sự kiện (`event_id`). Bảng 2 trình bày 7 quy tắc làm sạch trong hàm `clean_observations()`.

**Bảng 2: Bộ quy tắc làm sạch R1–R7 và số lần kích hoạt trên dữ liệu Tetouan thật**

| Mã | Tình huống kiểm tra | Quy tắc xử lý | Số lần (thật) |
| :---: | :--- | :--- | ---: |
| `R1` | Thời gian không đọc được | Bỏ dòng | 0 |
| `R2` | Mốc lệch lưới 10 phút (vd: `00:05`) | Bỏ dòng | 0 |
| `R3` | Mốc trùng giờ | Giống hệt → giữ 1; xung đột → `NaN` | 0 |
| `R4` | Ô trống hoặc chứa ký tự chữ | Đặt thành `NaN` | 0 |
| `R5` | Vô hạn hoặc ngoài miền vật lý (tải ≤ 0, nhiệt ngoài $[-10, 50]$, ẩm ngoài $[0, 100]$, gió ngoài $[0, 50]$, bức xạ ngoài $[0, 1500]$) | Đặt thành `NaN` | 0 |
| `R6` | Mốc 10 phút bị thiếu trên lưới đều | Chèn mốc rỗng (`NaN`, `source_line = <NA>`) | 0 |
| `R7` | Sự kiện bất thường đã kiểm chứng | **Giữ nguyên giá trị**, gắn cờ `event_id` | **173 mốc** |

Mặc dù tệp gốc không dính lỗi cấu trúc (`R1–R6 = 0`), toàn bộ quy tắc đều được kiểm thử tự động qua **8 bài unit test** trên dữ liệu giả có cài lỗi cố ý. Riêng **173 mốc của R7** đánh dấu sự kiện `zone12_transfer_20170420` trong khoảng `20/04/2017 12:10` → `21/04/2017 17:00` (28 giờ đích): lúc 12:10 ngày 20/04, Zone 1 giảm đột ngột từ 36.160 xuống 16.815 trong khi Zone 2 tăng bù từ ~21.500 lên ~30.000 với tổng tải hai vùng gần như giữ nguyên — phản ánh thao tác chuyển tải kỹ thuật giữa hai lưới chứ không phải thay đổi nhu cầu thực. Đầu ra sạch `observations.parquet` (52.416 dòng × 10 cột + index `observation_time`) được bàn giao thống nhất cho toàn bộ pipeline sau.

---

## 3. Khai phá dữ liệu (EDA) và phân tích chọn lọc thuộc tính

> [!NOTE]
> **Nguyên tắc chống rò rỉ khi khai phá:** Toàn bộ phân tích và biểu đồ EDA dưới đây chỉ được thực hiện trên **80% phần phát triển** đầu năm (`01/01/2017 00:00` đến `19/10/2017 03:00`, gồm 6.988 giờ tròn), tuyệt đối không quan sát 20% dữ liệu kiểm thử cuối năm. Chi tiết cơ chế chia tập được trình bày tại Phần 4.

### 3.1. Bốn phân tích trực quan và phát hiện quy luật

#### 1. Hình dạng đường phụ tải theo giờ trong ngày

![Đường phụ tải trung bình theo giờ trong ngày của 3 vùng (phần phát triển)](eda/eda_hourly_zones.png)
*Hình 1: Đường phụ tải trung bình theo giờ trong ngày của 3 vùng (phần phát triển).*

Cả ba khu vực đều chia sẻ nhịp điệu ngày rõ rệt: thấp nhất vào lúc **6–7h sáng**, tăng dốc gắt nhất trong khung **18h→20h** và đạt cực đại vào lúc **20h tối**. Tỉ lệ đỉnh/đáy của Zone 1, Zone 2 và Zone 3 lần lượt là 1,93, 1,92 và 2,26 (Zone 3 nhọn nhất). Do tải biến thiên nhanh vào buổi tối, các đặc trưng biểu diễn giờ đích (`hour_sin`, `hour_cos`) đóng vai trò then chốt và khung giờ 18–21h là vùng chịu áp lực sai số lớn nhất.

#### 2. Khác biệt giữa ngày thường và cuối tuần

![So sánh đường tải theo thứ trong tuần trên phần phát triển](eda/eda_weekday_weekend.png)
*Hình 2: So sánh đường tải theo thứ trong tuần trên phần phát triển.*

So với mức trung bình cả kỳ, chỉ riêng **Chủ nhật** giảm rõ vào buổi sáng và trưa: Zone 1 giảm −4,8%, Zone 2 giảm mạnh −9,7%, còn Zone 3 hầu như không đổi (+0,7%, phù hợp đặc trưng khu dân cư/du lịch). Trong khi đó, **Thứ 7** gần như giữ nguyên hành vi ngày thường (Zone 1 +0,1%, Zone 2 −2,6%). Nếu gộp chung Thứ 7 và Chủ nhật vào một cờ nhị phân `is_weekend` sẽ làm méo ngày Thứ 7; do đó cần mã hóa đầy đủ thứ trong tuần (`weekday_sin`, `weekday_cos`) hoặc tách riêng cờ `is_sunday`.

#### 3. Mối quan hệ phi tuyến giữa Tải điện và Nhiệt độ

![Quan hệ giữa phụ tải và nhiệt độ khi cố định khung giờ](eda/eda_temp_load.png)
*Hình 3: Quan hệ giữa phụ tải và nhiệt độ khi cố định khung giờ (04:00, 14:00, 20:00).*

Khi cố định giờ đo để tách nhiễu chu kỳ ngày, quan hệ giữa nhiệt độ và phụ tải bộc lộ **ngưỡng đổi dốc quanh ~22°C**. Tại mốc 14:00, tốc độ tăng tải theo mỗi độ tăng thêm trước và sau ngưỡng 22°C chênh lệch rất mạnh:

- **Zone 1:** tăng 94 đơn vị/°C khi dưới 22°C ⟶ vọt lên **470 đơn vị/°C** từ 22°C trở lên (gấp 5,0 lần).
- **Zone 2:** 75 ⟶ **590 đơn vị/°C** (gấp 7,9 lần).
- **Zone 3:** 47 ⟶ **1.171 đơn vị/°C** (gấp 24,9 lần, cộng hưởng với đợt nắng nóng cực đại 23–27/07).

Hiện tượng ngưỡng phi tuyến này dự báo trước rằng mô hình tuyến tính bậc 1 như `Ridge` sẽ gặp khó khăn nếu chỉ đưa trực tiếp giá trị thô của nhiệt độ vào hồi quy.

#### 4. Cửa sổ 24 giờ tăng tải nhanh nhất và hiện tượng Ramadan

![Cửa sổ 24 giờ có bước tăng tải 1 giờ lớn nhất trên Zone 1](eda/eda_ramp_window.png)
*Hình 4: Cửa sổ 24 giờ có bước tăng tải 1 giờ lớn nhất trên Zone 1 (phát hành 12:00 ngày 26/03/2017).*

Loại trừ sự kiện chuyển tải 20–21/04, cửa sổ có bước nhảy 1 giờ lớn nhất của Zone 1 là giờ phát hành **12:00 Chủ nhật 26/03/2017**: tải tăng +12.280 trong khung 18:00→19:00. Đối chứng ngày trước bắt kịp dốc tối (do tối 25/03 cũng tăng +10.674), nhưng lại **sai nặng nhất vào 08:00 sáng Thứ Hai 27/03** (thấp hơn thực đo 6.177) vì mang mức tải thấp sáng Chủ nhật áp sang sáng Thứ Hai. Đây là bằng chứng trực quan khẳng định tầm quan trọng của tải trễ 168 giờ (`week_lag`) và đặc trưng thứ trong tuần.

Bên cạnh đó, EDA cũng ghi nhận dấu ấn mùa vụ **tháng Ramadan và lễ Eid (27/05–26/06/2017)**: tỉ trọng tải đêm (1–3h) so với tải chiều (16–17h) tăng từ 0,77 lên 1,04, đẩy phụ tải lúc 0–3h sáng tăng 27–55%. Cả sự kiện chuyển tải 20–21/04 lẫn tháng Ramadan đều nằm trọn trong tập huấn luyện (trước 27/07), không chạm vào các tập kiểm định hay kiểm thử.

### 3.2. Phân tích thuộc tính thừa, nhiễu và quyết định xử lý

Dựa trên kiểm toán dữ liệu và EDA, các thuộc tính có vấn đề được đánh giá rõ ràng trước khi đưa vào tạo mẫu:

1. **Cột siêu dữ liệu (`source_line`, `event_id`):** Bắt buộc loại bỏ khỏi tập đầu vào mô hình vì chỉ phục vụ kiểm toán truy vết; đưa vào mô hình sẽ gây rò rỉ thông tin nhân tạo.
2. **Bất thường 2 chế độ của biến `wind_speed`:** Mặc dù được giữ trong bảng sạch `observations.parquet`, biến `wind_speed` bộc lộ 4 rủi ro lớn nếu dùng làm đặc trưng dự báo:
   - *Phân bố nhảy bậc nhân tạo:* Trung vị theo tháng giữ quanh **0,08** ở tháng 1–6 và tháng 11–12, nhưng nhảy vọt gần 60 lần lên **4,91** suốt tháng 7–10 (kèm 6 đoạn cảm biến đứng yên ≥ 1 giờ và thiếu đơn vị gốc), mang dáng dấp thay đổi cảm biến/hiệu chuẩn hơn là tốc độ gió tự nhiên.
   - *Tương quan giả theo mùa:* Khoảng thời gian bậc cao (4,91) trùng khớp mùa nắng nóng tháng 7–10, dễ khiến mô hình học nhầm `wind_speed` làm biến đánh dấu mùa hè và làm sai lệch đánh giá tác động thời tiết.
   - *Dịch chuyển phân phối giữa Validation và Test:* Cả 3 fold validation (27/07–19/10) nằm trọn trong vùng bậc cao (~4,91), còn phần lớn tập test (tháng 11–12) rơi về bậc thấp (~0,08).
   - *Tính thay thế vật lý:* Bốn biến thời tiết còn lại (`temperature`, `humidity`, `general_diffuse`, `diffuse`) đã đại diện trực tiếp cho yếu tố nhiệt và bức xạ.
3. **Rủi ro ngoại suy của `year_sin`, `year_cos` trên dữ liệu 1 năm:** Do dữ liệu chỉ phủ năm 2017 và tập train kết thúc vào ngày 18/10, khoảng thời gian 19/10–30/12 trong tập test chưa từng xuất hiện ở tập huấn luyện. Các biến sin/cos theo ngày trong năm giúp cung cấp tọa độ thời gian theo mùa nhưng có thể khiến mô hình phi tuyến ngoại suy kém hơn mô hình tuyến tính điều chuẩn L2 ở cuối năm — hiện tượng này được kiểm chứng rõ trong kết quả thực nghiệm tại Phần 6.

---

## 4. Chia tập huấn luyện, kiểm định và kiểm thử cho chuỗi thời gian

### 4.1. Vì sao không chia ngẫu nhiên đối với chuỗi thời gian?

Trong các bài toán bảng độc lập, chia ngẫu nhiên 80/20 là tiêu chuẩn phổ biến. Ngược lại, chuỗi phụ tải điện có độ tự tương quan rất lớn giữa các giờ kế tiếp. Nếu xáo trộn ngẫu nhiên các giờ phát hành, mô hình sẽ học được số đo tải lúc 14:00 trong tập huấn luyện rồi quay lại dự đoán giờ 13:00 cùng ngày trong tập kiểm thử. Sự rò rỉ tương lai này làm sai số thực nghiệm thấp giả tạo nhưng thất bại khi dự báo thời gian thực. Do đó, mọi phân chia phải giữ nguyên **trục thời gian một chiều từ quá khứ đến tương lai**.

### 4.2. Thiết kế hai tầng và cơ chế Embargo ≥ 24 giờ

Trên lưới liên tục 8.736 giờ tròn `HH:00` (`01/01/2017 00:00` → `30/12/2017 23:00`), hệ thống áp dụng quy trình chia tập 2 tầng:

1. **Tầng 1 (80% Phát triển / 20% Kiểm thử cuối):** Lấy 6.988 giờ đầu làm tập phát triển (EDA, chọn đặc trưng, tinh chỉnh siêu tham số và chọn mô hình) và khóa kín 1.748 giờ cuối ($\approx 73$ ngày, bắt đầu từ `19/10/2017 04:00`) làm tập kiểm thử độc lập chỉ chấm một lần.
2. **Tầng 2 (3 fold kiểm định mở rộng – Expanding Window CV):** Bên trong phần phát triển, tạo 3 lượt kiểm định trượt tiến về phía trước bằng `TimeSeriesSplit`, mỗi tập validation dài đúng **28 ngày (672 giờ)**, còn tập train mở rộng dần từ mốc `01/01/2017 00:00`. Việc đánh giá trên 3 cửa sổ liên tiếp giúp lựa chọn mô hình bền vững theo thời gian thay vì may rủi theo 1 đoạn cắt duy nhất.
3. **Khoảng đệm an toàn (Embargo ≥ 24 giờ):** Một mẫu huấn luyện có giờ phát hành tại `train_end` mang theo nhãn tương lai xa nhất ($h=24$) ở mốc $\text{train\_end} + 24\text{h}$. Để nhãn huấn luyện không chồng lấn sang đầu tập đánh giá, hệ thống ép buộc điều kiện:

$$\text{train\_end} + 24\text{ giờ} < \text{eval\_start}$$

Cụ thể tại tập Test: `origin_time` cuối cùng của tập huấn luyện là `18/10/2017 03:00` (nhãn xa nhất ở $h=24$ là `19/10/2017 03:00`), còn giờ phát hành đầu tiên của tập kiểm thử là `19/10/2017 04:00` — cách biệt hoàn toàn, không trùng dù chỉ 1 mốc giờ đích.

### 4.3. Ranh giới thời gian chính xác của các khối chia tập

Bảng 3 liệt kê chính xác mốc thời gian của 3 fold Validation và tập Test. Khi chấm điểm từng khối, bộ đánh giá chỉ xét các cặp dự báo có $\text{target\_time} \le \text{eval\_end}$ để đảm bảo nhãn đánh giá không tràn qua ranh giới kết thúc khối.

**Bảng 3: Ranh giới thời gian chính xác của 3 fold Validation và tập Test (Tetouan 2017)**

| Khối | Tập Train (`origin_time`) | Số giờ Train | Tập Đánh giá (`eval_start` → `eval_end`) | Số giờ Eval |
| :--- | :--- | ---: | :--- | ---: |
| Fold 1 (Val) | `01/01 00:00` → `26/07 03:00` | 4.948 | `27/07 04:00` → `24/08 03:00` | 672 (28 ngày) |
| Fold 2 (Val) | `01/01 00:00` → `23/08 03:00` | 5.620 | `24/08 04:00` → `21/09 03:00` | 672 (28 ngày) |
| Fold 3 (Val) | `01/01 00:00` → `20/09 03:00` | 6.292 | `21/09 04:00` → `19/10 03:00` | 672 (28 ngày) |
| Test (Cuối) | `01/01 00:00` → `18/10 03:00` | 6.964 | `19/10 04:00` → `30/12 23:00` | 1.748 (≈ 73 ngày) |

---

## 5. Thiết kế đặc trưng đầu vào, mô hình hóa và tinh chỉnh tham số

### 5.1. Xây dựng bộ đặc trưng nhân quả (`features.json`)

Từ bảng quan sát 10 phút `observations.parquet`, hàm tạo mẫu dùng chung `build_features(obs, origins, zone)` biến đổi chuỗi thời gian thành bảng đặc trưng cho từng cặp $(T, h)$ với $h \in \{1..24\}$. Mọi phép lấy độ trễ đều tra theo **mốc thời gian (`reindex`)** thay vì dịch chỉ số hàng, đảm bảo chính xác tuyệt đối ngay cả khi dữ liệu có mốc thiếu. Bảng 4 mô tả đầy đủ 20 đặc trưng nhân quả chia thành 2 nhóm: `base` (15 đặc trưng tải quá khứ & lịch) và `weather` (5 đặc trưng thời tiết trễ 1 giờ).

**Bảng 4: Danh sách 20 đặc trưng nhân quả chuẩn hóa cho cấu hình đầy đủ và cấu hình bỏ thời tiết**

| Nhóm | Tên đặc trưng | Ý nghĩa và ràng buộc nhân quả |
| :--- | :--- | :--- |
| `base` | `load_now`, `load_lag1h`, `load_lag2h` | Phụ tải của vùng tại $T$, $T-1\text{h}$ và $T-2\text{h}$ |
| `base` | `load_lag24h`, `load_lag168h` | Phụ tải cùng giờ phát hành hôm trước ($T-24\text{h}$) và tuần trước ($T-168\text{h}$) |
| `base` | `load_mean24h`, `load_max24h` | Trung bình và cực đại phụ tải trong 24 giờ gần nhất $[T-23\text{h}, T]$ |
| `base` | `day_lag`, `week_lag` | Tải tại $(T+h-24\text{h})$ và $(T+h-168\text{h})$; luôn $\le T$ với mọi $h \in 1..24$; đồng thời làm mốc tính đối chứng |
| `base` | `hour_sin`, `hour_cos` | Mã hóa chu kỳ giờ trong ngày của `target_time` |
| `base` | `weekday_sin`, `weekday_cos` | Mã hóa chu kỳ thứ trong tuần của `target_time` |
| `base` | `year_sin`, `year_cos` | Mã hóa chu kỳ ngày trong năm của `target_time` |
| `weather` | `temperature_lag1h`, `humidity_lag1h` | Nhiệt độ và độ ẩm quan sát tại $T-1\text{h}$ (độ trễ 1 giờ) |
| `weather` | `wind_speed_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` | Tốc độ gió và hai thành phần bức xạ quan sát tại $T-1\text{h}$ |

### 5.2. Chiến lược dự báo trực tiếp và thiết kế đầu vào riêng từng mô hình

Hệ thống áp dụng chiến lược **dự báo trực tiếp từng bước (*Direct Multi-step Forecasting*)**: với mỗi thuật toán, huấn luyện **24 mô hình riêng biệt** cho $h = 1, 2, \dots, 24$. Cách tiếp cận này tránh hiện tượng sai số tích lũy qua từng bước như dự báo cuốn chiếu (*recursive*), cho phép mỗi bước $h$ tự học trọng số tối ưu (ví dụ $h=1$ bám sát `load_now`, còn $h=24$ bám sát `day_lag` và `week_lag`).

Vì đặc tính toán học của các họ thuật toán khác nhau, nhóm thiết kế **luồng đầu vào và tiền xử lý riêng cho từng mô hình**, tuân thủ nguyên tắc **mọi bộ chuẩn hóa (`StandardScaler`) chỉ được `fit` trên tập `train` của từng fold và từng horizon**:

- **Họ tuyến tính `Ridge` (`ridge` và `ridge_no_weather`):**
  - *Đầu vào riêng:* `ridge` nhận đủ 20 cột ($\text{base} + \text{weather}$); `ridge_no_weather` chỉ nhận 15 cột `base` nhằm cô lập hoàn toàn ảnh hưởng của dữ liệu thời tiết.
  - *Chuẩn hóa:* Bọc trong `Pipeline(StandardScaler() -> Ridge)`. Vì thành phần phạt L2 ($\alpha \|\mathbf{w}\|_2^2$) phụ thuộc vào độ lớn trọng số, chuẩn hóa $\mathbf{X}$ về trung bình 0, độ lệch chuẩn 1 giúp điều chuẩn công bằng giữa biến tải (hàng chục nghìn) và biến sin/cos (trong $[-1, 1]$).
- **Máy vector hỗ trợ `SVR` (Kernel RBF):**
  - *Đầu vào riêng:* Dùng đủ 20 cột ($\text{base} + \text{weather}$).
  - *Chuẩn hóa kép $\mathbf{X}$ và $y$:* Kernel RBF đo khoảng cách Euclidean trong không gian đặc trưng, còn biên không nhạy $\epsilon$ tính trực tiếp trên biến mục tiêu $y$ (dao động hàng chục nghìn). Do đó mô hình được bọc trong `TransformedTargetRegressor` để chuẩn hóa `StandardScaler()` cho **cả $\mathbf{X}$ lẫn $y$** chỉ trên tập train.
- **Rừng ngẫu nhiên `Random Forest`:**
  - *Đầu vào riêng:* Dùng đủ 20 cột ($\text{base} + \text{weather}$) ở **thang đo gốc không qua `StandardScaler`**, vì cây quyết định chia ngưỡng theo từng biến đơn lẻ và bất biến với phép co giãn tuyến tính.
- **Hai đối chứng cơ sở (`day_prior`, `week_prior`):** Không qua huấn luyện; xuất trực tiếp giá trị `day_lag` (tải cùng giờ hôm trước) và `week_lag` (tải cùng giờ tuần trước).

### 5.3. Tinh chỉnh tham số và lựa chọn mô hình trên Validation

Trên 3 fold validation của phần phát triển (với hạt giống cố định `seed = 42`), nhóm quét lưới siêu tham số cho từng thuật toán và từng khu vực:

- **Ridge:** $\alpha \in \{0{,}1,\; 1{,}0,\; 10{,}0,\; 100{,}0\}$.
- **Random Forest:** `n_estimators = 24`, `max_depth` $\in \{8, 14\}$, `min_samples_leaf` $\in \{2, 6\}$, `max_features = 0.7`, `max_samples = 0.8`.
- **SVR (RBF):** $(C, \epsilon, \gamma) \in \{(1{,}0;\; 0{,}1;\; \text{scale}),\; (3{,}0;\; 0{,}05;\; 0{,}03),\; (5{,}0;\; 0{,}08;\; 0{,}05)\}$.

Bảng 5 tổng hợp cấu hình tối ưu của từng mô hình và kết quả MAPE trung bình 3 fold validation trên cả 3 khu vực. Vì `Ridge` đạt độ chính xác hàng đầu (tốt nhất ở Zone 2, Zone 3 và bám sát 0,016 điểm % với Random Forest ở Zone 1) trong khi thời gian huấn luyện chỉ ~0,4 giây (nhanh hơn 25–250 lần so với Random Forest và SVR), **`Ridge` được lựa chọn làm mô hình chính thức cho cả 3 vùng** trước khi mở khóa tập Test.

**Bảng 5: Cấu hình tham số tối ưu và MAPE trung bình trên 3 fold Validation cho 3 vùng**

| Vùng | Mô hình | Tham số tốt nhất trên Validation | Val MAPE (%) | Thời gian (s) |
| :--- | :--- | :--- | ---: | ---: |
| Zone 1 | `ridge` (chọn) | $\alpha = 100{,}0$ | 3,540 | 0,42 |
| Zone 1 | `ridge_no_weather` | $\alpha = 100{,}0$ | 3,535 | 0,40 |
| Zone 1 | `random_forest` | `n_estimators=24, max_depth=8, min_samples_leaf=2` | 3,524 | 11,90 |
| Zone 1 | `svr` | $C=1{,}0,\; \epsilon=0{,}1,\; \gamma=\text{scale}$ | 4,229 | 62,01 |
| Zone 2 | `ridge` (chọn) | $\alpha = 100{,}0$ | **5,516** | 0,43 |
| Zone 2 | `ridge_no_weather` | $\alpha = 100{,}0$ | 5,547 | 0,37 |
| Zone 2 | `random_forest` | `n_estimators=24, max_depth=14, min_samples_leaf=6` | 5,714 | 13,12 |
| Zone 2 | `svr` | $C=1{,}0,\; \epsilon=0{,}1,\; \gamma=\text{scale}$ | 5,720 | 66,16 |
| Zone 3 | `ridge` (chọn) | $\alpha = 0{,}1$ | 5,519 | 0,46 |
| Zone 3 | `ridge_no_weather` | $\alpha = 0{,}1$ | **5,491** | 0,43 |
| Zone 3 | `random_forest` | `n_estimators=24, max_depth=8, min_samples_leaf=6` | 6,150 | 11,05 |
| Zone 3 | `svr` | $C=3{,}0,\; \epsilon=0{,}05,\; \gamma=0{,}03$ | 12,175 | 113,98 |

---

## 6. Thang đo đánh giá và kết quả thực nghiệm

### 6.1. Hệ thống thang đo đánh giá và ý nghĩa

Toàn bộ mô hình và hai đối chứng được chấm công bằng trên **cùng tập cặp giờ chung (*common pairs*)** — tức chỉ tính điểm trên các cặp $(T, h)$ mà tất cả mô hình đều có giá trị hợp lệ hữu hạn, ngăn chặn việc bỏ qua các giờ khó để làm đẹp điểm. Hệ thống sử dụng 2 nhóm thang đo:

1. **Nhóm thang đo toàn cục (Overall & theo Horizon):**
   - **MAE** $= \frac{1}{N}\sum |\hat{y}_i - y_i|$: sai số tuyệt đối trung bình theo đơn vị công suất nguồn, phản ánh độ lệch trung bình mỗi giờ.
   - **RMSE** $= \sqrt{\frac{1}{N}\sum (\hat{y}_i - y_i)^2}$: căn sai số bình phương trung bình; do bình phương sai số nên phạt rất nặng các ca lệch lớn bất thường.
   - **MAPE (%)** $= \frac{100\%}{N}\sum \frac{|\hat{y}_i - y_i|}{y_i}$: sai số phần trăm tuyệt đối trung bình, giúp so sánh công bằng giữa các vùng có quy mô tải khác nhau (an toàn vì mọi $y_i > 0$).
   - **Mean Signed Error (MSE/MBE)** $= \frac{1}{N}\sum (\hat{y}_i - y_i)$ và **Under-prediction rate**: cho biết mô hình có xu hướng dự báo thừa ($> 0$) hay thiếu ($< 0$) và tỷ lệ số giờ dự báo thấp hơn thực tế.
   - **Coverage:** tỷ lệ cặp giờ chung được chấm trên tổng số cặp theo lịch trình, chứng minh độ bao phủ đầy đủ của kết quả.
2. **Nhóm thang đo giờ quan trọng (Critical Hours):**
   - **Giờ đỉnh cửa sổ 24h (*Peak Hour*):** Với mỗi cửa sổ phát hành $T$ đủ 24 bước, đánh giá sai số tuyệt đối tại đúng đỉnh thực tế (`Peak MAE`), thiên lệch có dấu tại đỉnh, tỷ lệ thiếu đỉnh và độ lệch giờ đỉnh trung bình (`Peak Timing Error`, tính bằng giờ).
   - **Giờ tăng tải mạnh (*Ramp Hour* $\ge Q_{95}$):** Xác định ngưỡng phân vị thứ 95 của mức tăng phụ tải dương trong 1 giờ ($\Delta y_t = y_t - y_{t-1} > 0$) **tính riêng trên tập huấn luyện** (ngưỡng trên Test: Zone 1 = 8.772,34; Zone 2 = 5.007,76; Zone 3 = 6.278,87), rồi chấm `MAE`, sai số có dấu và tỷ lệ dự báo thiếu trên các giờ vượt ngưỡng thuộc tập đánh giá.

### 6.2. Kết quả tổng thể trên tập Kiểm thử độc lập (Zone 1, Zone 2, Zone 3)

Trên tập kiểm thử (`19/10/2017 04:00` → `30/12/2017 23:00`), tổng số cặp kỳ vọng là 41.952 (1.748 giờ × 24). Sau khi áp dụng ràng buộc biên $\text{target\_time} \le \text{eval\_end}$, cả 3 khu vực đều đạt đúng **41.376 cặp giờ chung** (1.724 cửa sổ đủ 24 giờ, **coverage = 98,63%**). Bảng 6 và Hình 5 tổng hợp kết quả toàn diện trên tập Test.

**Bảng 6: Kết quả đánh giá tổng thể trên tập Test cho cả 3 vùng ($N = 41.376$, Coverage = 98,63%)**

| Vùng | Mô hình / Đối chứng | MAE | RMSE | MAPE (%) | Sai lệch (MSE) | Thiếu (%) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| Zone 1 | `ridge_no_weather` | **913,84** | **1.199,30** | **3,261** | +543,89 | 25,1 |
| Zone 1 | `ridge` (chọn) | 919,85 | 1.207,37 | 3,273 | +529,57 | 26,3 |
| Zone 1 | `random_forest` | 1.038,65 | 1.385,18 | 3,677 | +645,44 | 28,5 |
| Zone 1 | `svr` | 1.515,68 | 1.914,57 | 5,433 | +1.340,11 | 14,8 |
| Zone 1 | `day_prior` (đối chứng) | 1.000,02 | 1.482,68 | 3,461 | +69,92 | 45,5 |
| Zone 1 | `week_prior` (đối chứng) | 1.114,41 | 1.556,00 | 3,851 | +454,13 | 40,1 |
| Zone 2 | `ridge_no_weather` | **888,33** | **1.205,30** | **3,904** | −345,03 | 62,2 |
| Zone 2 | `random_forest` | 912,42 | 1.269,67 | 3,938 | −314,41 | 61,0 |
| Zone 2 | `ridge` (chọn) | 913,23 | 1.232,98 | 4,012 | −364,29 | 62,5 |
| Zone 2 | `svr` | 1.797,55 | 2.307,54 | 7,196 | −1.594,93 | 84,7 |
| Zone 2 | `day_prior` (đối chứng) | 1.182,04 | 1.773,20 | 5,378 | −35,86 | 50,2 |
| Zone 2 | `week_prior` (đối chứng) | 1.096,44 | 1.568,36 | 4,809 | −280,03 | 55,1 |
| Zone 3 | `ridge_no_weather` | **652,70** | 1.128,58 | **5,407** | −77,16 | 56,9 |
| Zone 3 | `ridge` (chọn) | 653,63 | **1.125,61** | 5,416 | −86,52 | 57,3 |
| Zone 3 | `random_forest` | 922,45 | 1.358,89 | 8,511 | +407,17 | 32,0 |
| Zone 3 | `svr` | 1.792,38 | 2.157,10 | 16,090 | +1.405,14 | 14,4 |
| Zone 3 | `day_prior` (đối chứng) | 683,46 | 1.229,27 | 5,697 | +33,66 | 50,3 |
| Zone 3 | `week_prior` (đối chứng) | 1.200,25 | 1.972,81 | 9,997 | +210,08 | 41,5 |

![So sánh MAPE trên tập Test giữa các mô hình và đối chứng trên cả 3 vùng](zones_comparison.png)
*Hình 5: So sánh MAPE trên tập Test giữa các mô hình và đối chứng trên cả 3 vùng.*

Kết quả trên Bảng 6 khẳng định câu trả lời cho câu hỏi nghiên cứu thứ nhất: **`Ridge` đánh bại cả hai đối chứng `day_prior` và `week_prior` trên toàn bộ 3 khu vực**. Mức cải thiện rõ rệt nhất ở **Zone 2**, nơi `Ridge` giảm MAPE từ 5,378% (`day_prior`) và 4,809% (`week_prior`) xuống còn 4,012% (và 3,904% khi bỏ thời tiết). Ở chiều ngược lại, `SVR` và `Random Forest` suy giảm mạnh ở Zone 3 (MAPE lần lượt 16,090% và 8,511%) vì nhạy cảm với sự dịch chuyển mức tải mùa hè → mùa đông cuối năm (khi đỉnh nóng tháng 7 cao tới 47.598 còn cuối năm tải nền hạ thấp).

### 6.3. Diễn biến sai số theo từng bước dự báo ($h = 1 \dots 24$) trên Zone 1

Bảng 7 và Hình 6 minh họa sự thay đổi sai số theo độ xa bước dự báo trên tập Test Zone 1. Ở bước gần nhất ($h=1$), `Ridge` đạt **MAPE = 1,837%** (`MAE = 527,33`), giảm gần một nửa sai số so với `day_prior` (3,454%). Sai số tăng dần đến khoảng $h=12\text{–}18$ (3,55%–3,66%) do ảnh hưởng của thông tin phụ tải $T$ mờ dần và nhiều bước rơi vào khung cao điểm buổi tối, trước khi hồi nhẹ về 3,312% tại $h=24$ nhờ tính tuần hoàn 24 giờ.

**Bảng 7: Sai số MAPE (%) theo các bước dự báo tiêu biểu trên tập Test Zone 1**

| Mô hình | $h=1$ | $h=6$ | $h=12$ | $h=18$ | $h=24$ |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `ridge` | 1,837 | 3,123 | 3,552 | 3,657 | 3,312 |
| `ridge_no_weather` | 1,817 | 3,119 | 3,551 | 3,623 | 3,302 |
| `random_forest` | 2,701 | 3,600 | 4,032 | 3,737 | 3,161 |
| `svr` | 2,506 | 4,422 | 6,555 | 6,778 | 5,406 |
| `day_prior` | 3,454 | 3,453 | 3,463 | 3,469 | 3,469 |

![Diễn biến sai số MAPE theo 24 bước dự báo trên tập Test Zone 1](horizons.png)
*Hình 6: Diễn biến sai số MAPE theo 24 bước dự báo trên tập Test Zone 1.*

### 6.4. Thí nghiệm tác động của thời tiết (Weather Ablation) trên 3 vùng

Bảng 8 và Hình 7 đối chiếu trực tiếp `ridge` (có 5 biến thời tiết trễ 1h) và `ridge_no_weather` (chỉ dùng 15 đặc trưng `base`).

**Bảng 8: So sánh `ridge` (có thời tiết) và `ridge_no_weather` (bỏ thời tiết) trên tập Test 3 vùng**

| Vùng | Tập / Fold | MAPE có TT (%) | MAPE bỏ TT (%) | $\Delta$ MAPE (đ.%) | $\Delta$ MAE |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Zone 1 | Validation (TB 3 fold) | 3,541 | 3,536 | +0,005 | +1,94 |
| Zone 1 | Test ($N = 41.376$) | 3,273 | 3,261 | +0,012 | +6,01 |
| Zone 2 | Validation (TB 3 fold) | 5,506 | 5,537 | −0,030 | −5,25 |
| Zone 2 | Test ($N = 41.376$) | 4,012 | 3,904 | +0,108 | +24,89 |
| Zone 3 | Validation (TB 3 fold) | 5,519 | 5,491 | +0,029 | +3,00 |
| Zone 3 | Test ($N = 41.376$) | 5,416 | 5,407 | +0,009 | +0,93 |

![Ảnh hưởng của dữ liệu thời tiết trễ 1 giờ trên các vùng và các fold](weather.png)
*Hình 7: Ảnh hưởng của dữ liệu thời tiết trễ 1 giờ trên các vùng và các fold.*

Trả lời câu hỏi nghiên cứu thứ hai: **trong điều kiện chỉ dùng thời tiết quan sát trễ 1 giờ tại $T-1\text{h}$, biến thời tiết không làm giảm mà tăng nhẹ sai số trên tập Test ở cả 3 vùng** ($\Delta\text{MAPE}$ lần lượt +0,012, +0,108 và +0,009 điểm phần trăm; riêng Zone 2 trên các fold validation mùa nóng thời tiết giảm nhẹ −0,030 điểm %). Ba nguyên nhân kỹ thuật giải thích nhất quán hiện tượng này khớp với EDA ở Phần 3:

1. Thông tin thời tiết tại $T-1\text{h}$ là giá trị tĩnh duy nhất dùng chung cho cả 24 bước tương lai $T+1 \dots T+24$, không mang thông tin dự báo diễn biến thời tiết tại đúng giờ đích.
2. Quan hệ nhiệt độ – tải điện mang tính phi tuyến gắt theo ngưỡng 22°C, khiến biến nhiệt độ tuyến tính bậc 1 khó phát huy tác dụng trên `Ridge`.
3. Cảm biến `wind_speed` thay đổi bậc đo từ ~4,91 (mùa nóng/validation) xuống ~0,08 (cuối năm/test), đưa nhiễu dịch chuyển phân phối vào bộ trọng số.

### 6.5. Đánh giá giờ đỉnh 24h, giờ tăng tải mạnh $\ge Q_{95}$ và ca minh họa

Bảng 9 tổng hợp hành vi dự báo của `Ridge` so với đối chứng `day_prior` tại hai tình huống rủi ro nhất trên lưới điện: **giờ đỉnh cửa sổ 24 giờ** (1.724 cửa sổ) và **giờ tăng tải mạnh $\ge Q_{95}$** (Zone 1: 19 giờ/446 cặp; Zone 2: 72 giờ/1.700 cặp; Zone 3: 5 giờ/110 cặp). Hình 8 trực quan hóa kết quả so sánh này.

**Bảng 9: Đánh giá tại giờ đỉnh 24h và giờ tăng tải mạnh $\ge Q_{95}$ trên tập Test 3 vùng**

| Vùng & Tình huống | Mô hình | MAE | Sai lệch có dấu | Tỉ lệ thiếu (%) | Lệch giờ đỉnh (h) |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Zone 1 · Đỉnh 24h | `ridge` | **827,82** | +164,04 | 43,7 | **0,96** |
| Zone 1 · Đỉnh 24h | `day_prior` | 1.094,46 | −188,60 | 55,5 | 1,60 |
| Zone 1 · Tăng mạnh ($Q_{95}=8.772$) | `ridge` | **1.312,52** | +460,83 | 35,7 | – |
| Zone 1 · Tăng mạnh ($Q_{95}=8.772$) | `day_prior` | 1.784,92 | +123,19 | 53,8 | – |
| Zone 2 · Đỉnh 24h | `ridge` | **1.240,72** | −1.085,08 | 85,6 | **1,07** |
| Zone 2 · Đỉnh 24h | `day_prior` | 1.305,86 | −330,47 | 50,9 | 1,60 |
| Zone 2 · Tăng mạnh ($Q_{95}=5.008$) | `ridge` | **1.261,96** | −1.036,82 | 83,1 | – |
| Zone 2 · Tăng mạnh ($Q_{95}=5.008$) | `day_prior` | 1.508,46 | −169,12 | 48,0 | – |
| Zone 3 · Đỉnh 24h | `ridge` | 709,14 | −422,74 | 71,8 | **1,89** |
| Zone 3 · Đỉnh 24h | `day_prior` | **678,96** | −364,72 | 69,8 | 2,22 |
| Zone 3 · Tăng mạnh ($Q_{95}=6.279$) | `ridge` | **2.385,66** | −2.008,31 | 68,2 | – |
| Zone 3 · Tăng mạnh ($Q_{95}=6.279$) | `day_prior` | 2.648,66 | −2.006,50 | 65,5 | – |

![So sánh sai số giờ đỉnh 24h và giờ tăng tải mạnh >= Q95 trên 3 vùng](critical_hours.png)
*Hình 8: So sánh sai số giờ đỉnh 24h và giờ tăng tải mạnh $\ge Q_{95}$ trên 3 vùng.*

Trả lời câu hỏi nghiên cứu thứ ba: tại **Zone 1**, `Ridge` dự báo rất tốt cả đỉnh (827,82 MAE, lệch thời điểm đỉnh dưới 1 giờ) lẫn giờ tăng mạnh (1.312,52 MAE). Tuy nhiên ở **Zone 2 và Zone 3**, dù MAE và sai số thời điểm đỉnh vẫn tốt hơn `day_prior` (trừ Peak MAE Zone 3 chênh nhẹ 30 đơn vị), `Ridge` bộc lộ **xu hướng dự báo thiếu rõ rệt tại đỉnh** (Zone 2 thiếu trung bình −1.085,08 ở 85,6% cửa sổ; Zone 3 thiếu −422,74 ở 71,8% cửa sổ; và ở giờ tăng mạnh Zone 3 thiếu trung bình −2.008,31). Hai ca minh họa thực tế trên tập Test Zone 1 (Bảng 10) cho thấy cụ thể mức độ bám đỉnh ở bước xa $h=24$:

**Bảng 10: Hai ca minh họa cụ thể trên tập Test Zone 1 (bước xa $h = 24$)**

| Loại ca | Phát hành → Đích | Thực đo | `Ridge` | `day_prior` | Sai số Ridge | Ghi chú tình huống |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| Giờ đỉnh | `22/10 19:00` → `23/10 19:00` | 46.451,8 | 45.137,6 | 44.296,5 | −1.314,3 | Ridge sát đỉnh hơn `day_prior` (−2.155,3) |
| Tăng mạnh | `23/10 18:00` → `24/10 18:00` | 45.903,5 | 44.729,8 | 45.620,0 | −1.173,8 | Tải nhảy +11.740,6 chỉ trong 1 giờ |

### 6.6. Kiểm chứng tái lập, hiệu năng tính toán và Demo 24 giờ

Hệ thống trải qua kiểm định kỹ thuật toàn diện trước khi xuất kết quả cuối cùng:

- **Kiểm chứng nhân quả:** Thay đổi toàn bộ giá trị tương lai sau giờ phát hành mẫu `2017-11-24 07:00` cho kết quả dự báo của đủ 24/24 bước **bất biến tuyệt đối** (`future_mutation_invariant = True`).
- **Kiểm chứng nạp lại mô hình (`.joblib`):** Sai lệch lớn nhất khi dự báo lại từ tệp mô hình lưu đĩa so với lúc huấn luyện ở Zone 1 đều nhỏ hơn $10^{-10}$ (`Ridge`: $7{,}28 \times 10^{-12}$, `Random Forest`: $1{,}09 \times 10^{-11}$, `SVR`: $8{,}00 \times 10^{-11}$).
- **Hiệu năng tính toán (Zone 1):** Đọc và chia mẫu mất 0,07 s (284 MB RAM); toàn bộ quá trình tinh chỉnh, huấn luyện và suy luận mất 179,55 s (đỉnh RAM 481,88 MB); chấm điểm 2,92 s và kiểm chứng 2,57 s.
- **Demo dự báo 24 giờ:** Giao diện Streamlit (`app/tetouan_demo.py`) cho phép chọn khu vực (`zone1/2/3`), chọn ngày giờ phát hành trong tập kiểm thử và mô hình đã lưu để vẽ trực tiếp đường dự báo 24 giờ chồng lên thực đo và đối chứng ngày trước (Hình 9).

![Minh họa dự báo 24 giờ so với thực đo và đối chứng ngày trước trên tập Test Zone 1](demo.png)
*Hình 9: Minh họa dự báo 24 giờ so với thực đo và đối chứng ngày trước trên tập Test Zone 1.*

---

## 7. Kết luận, hạn chế và hướng phát triển

### 7.1. Kết luận chính

Đồ án đã hoàn thiện quy trình dự báo phụ tải điện đa bước 24 giờ cho thành phố Tetouan từ kiểm toán dữ liệu, khai phá EDA, chia tập chống rò rỉ đến huấn luyện và đánh giá đa chiều trên cả 3 khu vực:

1. **Mô hình học máy vượt đối chứng trên toàn bộ 3 vùng:** `Ridge` (với `StandardScaler` chỉ `fit` trong tập train và 24 bộ ước lượng trực tiếp) đạt `MAPE` tập Test là **3,273% (Zone 1)**, **4,012% (Zone 2)** và **5,416% (Zone 3)**, vượt trội rõ rệt so với `day_prior` (3,461%, 5,378%, 5,697%) và `week_prior` (3,851%, 4,809%, 9,997%), đồng thời nhanh và ổn định hơn hẳn `Random Forest` và `SVR`.
2. **Tác động thực tế của biến thời tiết trễ 1h:** Khi giữ nguyên dạng tuyến tính thô và không có dự báo thời tiết tương lai, việc đưa 5 biến thời tiết vào `Ridge` không giúp giảm sai số chung trên tập Test (tăng nhẹ +0,009 đến +0,108 điểm % MAPE). Kết quả này khớp hoàn toàn với phân tích EDA về ngưỡng phi tuyến nhiệt độ 22°C và nhiễu nhảy bậc của `wind_speed`.
3. **Năng lực bám đỉnh và giờ tăng mạnh:** Trên Zone 1, `Ridge` đạt `Peak MAE = 827,82` (giảm 24,4% so với `day_prior`) và lệch giờ đỉnh dưới 1 giờ; trên Zone 2 và Zone 3, mô hình vẫn giữ độ lệch thời điểm đỉnh tốt hơn đối chứng nhưng có thiên lệch dự báo thiếu biên độ đỉnh vào mùa cuối năm.

### 7.2. Hạn chế của nghiên cứu

- **Dữ liệu chỉ kéo dài 1 năm (2017):** Mỗi mùa, đợt nắng nóng và kỳ lễ Ramadan chỉ xuất hiện 1 lần, làm hạn chế khả năng học chu kỳ năm (`year_sin/cos`) và chưa kiểm chứng được tính lặp lại đa năm.
- **Thiếu siêu dữ liệu vật lý từ nguồn:** Bộ UCI không công bố đơn vị đo chính thức, múi giờ tuyệt đối và chưa làm rõ giá trị 10 phút là tức thời hay trung bình khoảng đo.
- **Chỉ sử dụng thời tiết quan sát trễ 1 giờ:** Do giả định không có dự báo thời tiết (NWP) cho $T+1 \dots T+24$, các biến khí tượng chưa phát huy hết vai trò ở các bước xa vào những ngày đổi thời tiết đột ngột.
- **Thiên lệch thiếu ở giờ đỉnh Zone 2 và Zone 3:** Tập Test rơi vào tháng 10–12 với mức tải nền thấp hơn mùa hè trong khi hàm mất mát L2 của `Ridge` kéo dự báo về mức trung bình, dẫn tới tỷ lệ dự báo thiếu đỉnh cao (71,8%–85,6%).

### 7.3. Hướng phát triển

1. **Tinh chỉnh bộ đặc trưng theo kết quả EDA:** Loại bỏ chính thức biến `wind_speed_lag1h` bị lỗi 2 bậc, bổ sung biến bản lề $\max(0, \text{temperature} - 22)$ để mô hình tuyến tính bắt được độ dốc điều hòa trên 22°C, và thêm cờ tách biệt `is_sunday`.
2. **Thử nghiệm mô hình kháng ngoại lai và kiểm thử nhiễu cảm biến:** Đưa vào `HuberRegressor` hoặc hồi quy phân vị (*Quantile Regression*) để giảm nhạy cảm trước các sự kiện nhảy tải như 20–21/04 và cải thiện độ phủ biên độ giờ đỉnh; đồng thời kiểm thử sức chịu đựng khi cảm biến bị nhiễu Gaussian, nhiễu xung hoặc đơ giá trị.
3. **Tích hợp dự báo thời tiết (NWP) và dữ liệu đa năm:** Kết hợp dữ liệu dự báo thời tiết theo giờ đích cho cửa sổ 24 giờ và mở rộng kiểm chứng sang các chuỗi đa năm hoặc bộ dữ liệu phụ tải đô thị Việt Nam khi được công bố mở.
