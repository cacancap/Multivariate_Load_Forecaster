# BÁO CÁO ĐỒ ÁN MÔN HỌC IT3190
## DỰ BÁO PHỤ TẢI ĐIỆN ĐA BƯỚC 24 GIỜ KẾT HỢP THỜI TIẾT TẠI THÀNH PHỐ TETOUAN (ZONE 1, ZONE 2, ZONE 3)

*Kiểm toán dữ liệu, chia tập chuỗi thời gian có embargo, khai phá EDA, thiết kế 9 cấu hình đặc trưng chuyên biệt theo họ mô hình và học phần dư*

---

**ĐẠI HỌC BÁCH KHOA HÀ NỘI**  
**TRƯỜNG CÔNG NGHỆ THÔNG TIN VÀ TRUYỀN THÔNG**  
*Môn học: Nhập môn Học máy và Khai phá dữ liệu (IT3190)*

**Giảng viên hướng dẫn:** Cô Nguyễn Thị Kim Anh

**Nhóm thực hiện:** Nhóm 3 (5 thành viên, Vai trò A – E)

| Vai trò | Họ và tên | MSSV | Nhiệm vụ | Độ hoàn thành |
| :---: | :--- | :---: | :--- | :---: |
| **A** | Vũ Đình Đồng | `202400036` | Tải dữ liệu thô, phân tích EDA | 100% |
| **B** | Nguyễn Minh Dũng | `202416170` | Thiết kế đặc trưng đầu vào cho mô hình | 100% |
| **C** | Phạm Trung Chính | `202416142` | Huấn luyện mô hình | 100% |
| **D** | Nguyễn Xuân Sơn | `202416345` | Chia tập huấn luyện, đánh giá kết quả và đề xuất cải tiến | 100% |
| **E** | Nguyễn Trần Minh Hiển | `202416198` | Tích hợp, demo giao diện | 100% |

*Hà Nội, tháng 12 năm 2026*

---

## Tóm tắt điều hành (Executive Summary)

Đồ án xây dựng hệ thống dự báo phụ tải điện đa bước cho **24 giờ tiếp theo** tại thành phố Tetouan (Maroc) trên cả 3 khu vực phân phối (**Zone 1, Zone 2, Zone 3**) với quy trình kiểm soát rò rỉ dữ liệu nghiêm ngặt từ kiểm toán dữ liệu thô, chia tập theo trục thời gian có **embargo ≥ 24 giờ**, khai phá EDA trên phần phát triển đến thiết kế thực nghiệm đối chứng **9 cấu hình (3 mô hình × 3 chế độ)**.

Từ bộ dữ liệu *Power Consumption of Tetouan City* (UCI ID 849, **52.416** bản ghi 10 phút từ `01/01/2017` đến `30/12/2017`, trích xuất **8.736** mốc giờ tròn `HH:00`), phân tích EDA trên 80% tập phát triển chỉ ra các quy luật cốt lõi: chu kỳ ngày rõ nét (đáy 6–7h, đỉnh 20h), hiệu ứng Chủ nhật tách biệt với Thứ 7, ngưỡng đổi dốc nhiệt độ quanh $\sim 22^\circ\text{C}$, tháng Ramadan và lỗi nhảy 2 bậc của cảm biến tốc độ gió (`wind_speed`). Dựa trên đó, hệ thống triển khai tiến trình 3 chế độ cho cả **Ridge**, **Random Forest** và **SVR (RBF)**: **CĐ1** (15 đặc trưng thô, dự báo trực tiếp), **CĐ2** (cải tiến lịch riêng từng mô hình, loại bỏ `year_sin/cos`, `load_mean24h`, `load_max24h` và chuyển sang **học phần dư** $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$) và **CĐ3** (CĐ2 + thời tiết quan sát trễ 1 giờ, bỏ `wind_speed_lag1h`, bổ sung `cooling_deg` cho Ridge).

Trên tập kiểm thử độc lập (**41.376** cặp giờ chung mỗi vùng, **1.724** cửa sổ đủ 24 giờ, độ phủ **98,63%**; với `Random Forest` được huấn luyện lại ở mức **`n_estimators = 200`** sau khi chốt cấu trúc trên CV để so sánh công bằng và `SVR` được mở rộng lưới tìm kiếm về $C < 1{,}0$, $\epsilon > 0{,}1$), việc chuyển từ **CĐ1 → CĐ2** mang lại bước nhảy vọt cho cả 3 họ mô hình: tại **Zone 1**, `SVR` giảm MAPE từ **5,337% → 2,536%**, `Ridge` giảm **3,386% → 2,597%** và `Random Forest` giảm **3,477% → 2,775%** (đều vượt xa đối chứng `day_prior` **3,461%** và `week_prior` **3,851%**); tại **Zone 2**, `SVR` giảm **6,363% → 3,180%**, `Ridge` giảm **3,819% → 3,232%**, `Random Forest` giảm **3,821% → 3,423%** (so với `day_prior` **5,378%**); tại **Zone 3**, `SVR` giảm mạnh từ **12,571% → 5,456%**, `Ridge` đạt **5,408%–5,417%** (so với `day_prior` **5,697%**). Ở phép kiểm định **Stress-test 3 kiểu biến động mạnh**, các mô hình CĐ2/CĐ3 cắt giảm tới **50%–65%** sai số so với đối chứng ngây thơ khi phụ tải đổi chế độ hoặc tăng sốc $\ge Q_{95}$.

---

## Mục lục

1. [Bài toán và mục tiêu](#1-bài-toán-và-mục-tiêu)
2. [Dữ liệu, kiểm toán và chia tập chuỗi thời gian](#2-dữ-liệu-kiểm-toán-và-chia-tập-chuỗi-thời-gian)
3. [Khai phá dữ liệu (EDA trên 80% tập phát triển)](#3-khai-phá-dữ-liệu-eda-trên-80-tập-phát-triển)
4. [Thiết kế đặc trưng và mô hình hóa (9 cấu hình = 3 mô hình × 3 chế độ)](#4-thiết-kế-đặc-trưng-và-mô-hình-hóa-9-cấu-hình--3-mô-hình--3-chế-độ)
5. [Tinh chỉnh siêu tham số và lựa chọn trên tập Validation](#5-tinh-chỉnh-siêu-tham-số-và-lựa-chọn-trên-tập-validation)
6. [Đánh giá trên tập Test độc lập và phân tích sâu](#6-đánh-giá-trên-tập-test-độc-lập-và-phân-tích-sâu)
7. [Kết luận, hạn chế và hướng phát triển](#7-kết-luận-hạn-chế-và-hướng-phát-triển)
8. [Tài liệu tham khảo](#tài-liệu-tham-khảo)

---

## 1. Bài toán và mục tiêu

### 1.1. Bối cảnh và mục tiêu vận hành

Trong vận hành hệ thống điện đô thị, nhu cầu tiêu thụ điện biến thiên liên tục theo giờ trong ngày, ngày trong tuần và điều kiện khí tượng. Dự báo chính xác phụ tải cho cửa sổ 24 giờ tiếp theo phục vụ trực tiếp ba mục tiêu:

- **Lập kế hoạch huy động nguồn và dự phòng quay:** Giảm rủi ro thiếu công suất cục bộ vào giờ cao điểm buổi tối và hạn chế lãng phí nguồn phát vào giờ thấp điểm rạng sáng.
- **Cảnh báo sớm giờ đỉnh và giờ tăng tải mạnh (ramp hours):** Giúp điều độ viên chủ động ứng phó ở các khung giờ chuyển chế độ (ví dụ Chủ nhật sang Thứ 2) hoặc tăng tải đột biến trong 1 giờ.
- **Kiểm chứng định lượng tác động của thiết kế đặc trưng, học phần dư và thời tiết:** Tách bạch đóng góp của từng lớp cải tiến qua 3 chế độ có kiểm soát (**CĐ1 → CĐ2 → CĐ3**) trên cùng tập đánh giá.

### 1.2. Phát biểu bài toán và ràng buộc nhân quả

Tại mỗi mốc giờ tròn phát hành (*origin time*) $T$, hệ thống cần dự báo đồng thời **24 giá trị phụ tải** tại các giờ đích (*target time*) $T + h$ với bước dự báo (*horizon*) $h \in \{1, 2, \dots, 24\}$:

$$\hat{y}_{T+1}, \; \hat{y}_{T+2}, \; \dots, \; \hat{y}_{T+24}$$

trong đó nhãn chuẩn $y_{T+h}$ là giá trị đo được tại đúng mốc giờ tròn `HH:00` (không lấy trung bình cả giờ nhằm **giữ nguyên biên độ đỉnh thực tế**, tránh hiệu ứng làm mượt làm suy giảm nhân tạo công suất cực đại giờ cao điểm). Để bám sát điều kiện vận hành thực tế và ngăn chặn hoàn toàn rò rỉ dữ liệu tương lai (*data leakage*), hệ thống áp đặt 3 ràng buộc nhân quả:

1. Tại thời điểm phát hành $T$, số đo phụ tải quá khứ và hiện tại $y_t$ đã sẵn có với mọi $t \le T$.
2. Số đo thời tiết quan sát đến **chậm 1 giờ**, tức tại giờ phát hành $T$ chỉ được truy xuất dữ liệu thời tiết tại các mốc $t \le T - 1\text{ giờ}$.
3. Không sử dụng dự báo thời tiết tương lai và **tuyệt đối không nội suy** nhãn $y_{T+h}$ bị thiếu.

### 1.3. Ba câu hỏi nghiên cứu trọng tâm

1. Việc chuyển từ dữ liệu thô dự báo trực tiếp (**CĐ1**) sang thiết kế đặc trưng riêng theo họ mô hình kết hợp học phần dư (**CĐ2**) có giúp cả `Ridge`, `Random Forest` và `SVR` vượt qua hai đối chứng ngây thơ (`day_prior`, `week_prior`) trên cả 3 khu vực hay không?
2. Việc bổ sung biến thời tiết quan sát trễ 1 giờ (sau khi đã loại biến nhiễu `wind_speed_lag1h` ở **CĐ3**) giúp cải thiện hay làm tăng sai số ở điều kiện bình thường và điều kiện biến động mạnh?
3. Khi phụ tải biến động đột ngột (chênh lệch ngày lớn, cả 2 đối chứng cùng sai $>8\%$, tăng tải sốc $\ge Q_{95}$), mô hình học máy vượt trội hơn giải pháp "không dùng mô hình" (copy hôm trước) ở mức nào?

---

## 2. Dữ liệu, kiểm toán và chia tập chuỗi thời gian

### 2.1. Nguồn dữ liệu và khảo sát nguồn Việt Nam

Nghiên cứu sử dụng bộ dữ liệu **Power Consumption of Tetouan City** từ kho UCI (ID 849, Salam & El Hibaoui, 2018, giấy phép CC BY 4.0; SHA-256 tệp nguồn: `3c4bf684161180937043a9fb65701a83d44b740b0d42f0492b6e7aec57ddbbfe`).

- **Phạm vi:** Thành phố Tetouan (Maroc), 3 lưới phân phối điện (`Zone 1`, `Zone 2`, `Zone 3`).
- **Thời gian & tần suất:** Từ `01/01/2017 00:00` đến `30/12/2017 23:50` với chu kỳ 10 phút (**52.416 dòng**), trích xuất đúng **8.736 mốc giờ tròn** `HH:00`.
- **Lý do chọn Tetouan sau khảo sát nguồn Việt Nam:** Nhóm đã khảo sát dữ liệu công khai tại Hà Nội và TP.HCM; dữ liệu thời tiết theo giờ (Meteostat, ERA5 qua Open-Meteo) sẵn có và khớp 168/168 giờ thử nghiệm, nhưng hiện chưa có chuỗi phụ tải điện theo giờ cấp thành phố nào tại Việt Nam được công bố mở kèm tệp tải xuống hợp lệ (NSMO chỉ có dashboard theo ngày, HANOI-Res không có cột điện năng). Do đó, Tetouan đảm bảo tính minh bạch và tái lập hoàn toàn.

### 2.2. Kiểm toán chất lượng và quy tắc làm sạch R1–R7

**Bảng 1: Quy tắc làm sạch và số lần áp dụng trên dữ liệu thật (nhật ký: `cleaning_log.json`)**

| Mã | Tình huống | Cách xử lý | Số lần |
| :---: | :--- | :--- | ---: |
| R1 | Thời gian không đọc được | Bỏ dòng | 0 |
| R2 | Mốc lệch lưới 10 phút (ví dụ 00:05) | Bỏ dòng | 0 |
| R3 | Mốc trùng, **giá trị giống hệt** | Giữ một bản | 0 |
| R3 | Mốc trùng, **giá trị khác nhau** | Giữ mốc, đặt mọi giá trị = NaN (không biết bản nào đúng) | 0 |
| R4 | Ô trống, không phải số | NaN | 0 |
| R5 | Vô hạn; tải $\le 0$; nhiệt độ ngoài $[-10, 50]$; độ ẩm ngoài $[0, 100]$; gió ngoài $[0, 50]$; bức xạ ngoài $[0, 1500]$ | NaN | 0 |
| R6 | Mốc 10 phút bị thiếu | Thêm mốc với giá trị NaN, `source_line` = `<NA>` | 0 |
| R7 | Sự kiện đã kiểm chứng | **Giữ giá trị**, ghi `event_id` | 173 mốc |

**Bảng 2: Thống kê mô tả các biến trong bộ dữ liệu Tetouan ($N = 52.416$ mốc 10 phút)**

| Cột chuẩn | Nhóm | Min | Q1 | Trung vị | Q3 | Max | Đơn vị & ghi chú (Salam & El Hibaoui, 2018) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| `zone1_load` | Tải (chính) | 13.895,7 | 26.310,7 | 32.265,9 | 37.309,0 | 52.204,4 | **kW** *(trạm phân phối Quads)* |
| `zone2_load` | Tải vùng 2 | 8.560,1 | 16.980,8 | 20.823,2 | 24.713,7 | 37.408,9 | **kW** *(trạm phân phối Smir)* |
| `zone3_load` | Tải vùng 3 | 5.935,2 | 13.129,3 | 16.415,1 | 21.624,1 | 47.598,3 | **kW** *(trạm phân phối Boussafou)* |
| `temperature` | Thời tiết | 3,25 | 14,41 | 18,78 | 22,89 | 40,01 | **°C** |
| `humidity` | Thời tiết | 11,34 | 58,31 | 69,86 | 81,40 | 94,80 | **%** |
| `wind_speed` | Thời tiết | 0,050 | 0,078 | 0,086 | 4,915 | 6,483 | **km/h** *(bất thường 2 bậc cảm biến)* |
| `general_diffuse` | Bức xạ | 0,004 | 0,062 | 5,036 | 319,6 | 1.163,0 | **W/m²** *(bức xạ khuếch tán tổng / GHI)* |
| `diffuse` | Bức xạ | 0,011 | 0,122 | 4,456 | 101,0 | 936,0 | **W/m²** *(bức xạ khuếch tán / DHI)* |

*Ghi chú đơn vị gốc:* Theo công bố SCADA gốc của Salam & El Hibaoui (2018, *IRSEC*; UCI ID 849), phụ tải điện 3 trạm phân phối được đo bằng **kW**, nhiệt độ bằng **°C**, độ ẩm bằng **%** và tốc độ gió bằng **km/h**. Theo đó, toàn bộ các chỉ số sai số tuyệt đối (MAE, RMSE, Sai lệch có dấu) ở Mục 6 đều có đơn vị là **kW**.

- **Kiểm chứng đồng hồ nhất quán:** Tâm đường bức xạ `general_diffuse` giữ ổn định quanh 13:00–13:20 cả 12 tháng, đường tải quanh các ngày chuyển giờ DST khớp tại độ lệch 0–10 phút → không cần chỉnh DST.
- **Bộ quy tắc R1–R7:** Toàn bộ `R1–R6` (lỗi timestamp, lệch lưới 10 phút, trùng giờ xung đột, giá trị rỗng, ngoài miền vật lý, thiếu mốc) đều bằng **0** trên dữ liệu thật (và đã qua unit test với dữ liệu giả cài lỗi). Riêng `R7` gắn cờ **173 mốc** sự kiện chuyển tải `zone12_transfer_20170420` (`20/04 12:10 → 21/04 17:00`); hệ thống **giữ nguyên các mốc này trong tập huấn luyện** (không xóa bỏ và không nội suy) để không làm mất các sự kiện vận hành thực tế.

### 2.3. Cách chia tập Train / Validation / Test và lý do thiết kế

#### Vì sao không chia ngẫu nhiên mà phải chia theo thời gian?
Chuỗi phụ tải điện có độ tự tương quan cực cao giữa các giờ kề nhau. Nếu chia ngẫu nhiên 80/20, mô hình có thể thấy mẫu lúc `14:00` trong tập train rồi quay lại đoán giờ `13:00` cùng ngày trong tập test, gây rò rỉ tương lai và làm đẹp giả tạo sai số. Do đó toàn bộ hệ thống giữ nguyên **trục thời gian một chiều từ quá khứ đến tương lai**.

#### Vì sao chia Validation thành 3 fold mở rộng (Expanding Window) kèm Embargo ≥ 24 giờ?
Nếu chỉ cắt một đoạn Validation duy nhất ở cuối phần phát triển, việc chọn siêu tham số dễ bị thiên lệch theo thời tiết hoặc sự kiện đặc thù của riêng tháng đó. Trên lưới **8.736 giờ tròn**, hệ thống chia tập 2 tầng:

1. **Tầng 1 (80% Phát triển / 20% Kiểm thử độc lập):** 6.988 giờ đầu (`01/01 00:00 → 19/10 03:00`) dành cho EDA, thiết kế đặc trưng và tinh chỉnh siêu tham số; 1.748 giờ cuối (`19/10 04:00 → 30/12 23:00`, $\approx 73$ ngày) khóa kín làm tập Test chỉ chấm một lần.
2. **Tầng 2 (3 fold Validation mở rộng × 28 ngày):** Trong phần phát triển, dùng `TimeSeriesSplit` trượt tiến với 3 cửa sổ Validation dài đúng **28 ngày (672 giờ)** liên tiếp (27/07 → 19/10) và tập Train mở rộng dần từ đầu năm, giúp kiểm định độ bền vững của siêu tham số qua nhiều giai đoạn.
3. **Khoảng đệm Embargo ≥ 24 giờ:** Do mỗi giờ phát hành `train_end` mang theo nhãn xa nhất tại $\text{train\_end} + 24\text{h}$ ($h=24$), hệ thống bắt buộc $\text{train\_end} + 24\text{h} < \text{eval\_start}$ để không một giờ đích nào trong tập huấn luyện chồng lấn sang tập đánh giá.

**Bảng 3: Ranh giới thời gian chính xác của 3 fold Validation và tập Test (Tetouan 2017)**

| Khối | Tập Train (`origin_time`) | Số giờ Train | Số giờ phát hành hiệu dụng* | Tập Đánh giá (`eval_start` → `eval_end`) | Số giờ Eval |
| :--- | :--- | ---: | ---: | :--- | ---: |
| Fold 1 (Val) | `01/01 00:00` → `26/07 03:00` | 4.948 | 4.780 | `27/07 04:00` → `24/08 03:00` | 672 (28 ngày) |
| Fold 2 (Val) | `01/01 00:00` → `23/08 03:00` | 5.620 | 5.452 | `24/08 04:00` → `21/09 03:00` | 672 (28 ngày) |
| Fold 3 (Val) | `01/01 00:00` → `20/09 03:00` | 6.292 | 6.124 | `21/09 04:00` → `19/10 03:00` | 672 (28 ngày) |
| **Test (Độc lập)** | `01/01 00:00` → `18/10 03:00` | **6.964** | **6.796** | `19/10 04:00` → `30/12 23:00` | **1.748** (≈ 73 ngày) |

*\*Số giờ phát hành hiệu dụng là số mẫu hợp lệ sau khi trừ đúng **168 giờ warm-up** đầu năm cần thiết để tính `load_lag168h` và `week_lag`.*

---

## 3. Khai phá dữ liệu (EDA trên 80% tập phát triển)

> [!NOTE]
> Toàn bộ 4 phân tích trực quan và kiểm toán biến dưới đây chỉ sử dụng **80% tập phát triển** (`01/01/2017 00:00` → `19/10/2017 03:00`, gồm 6.988 giờ tròn), hoàn toàn không nhìn vào tập Test cuối năm.

### 3.1. Bốn phát hiện quy luật từ trực quan hóa

![Đường phụ tải trung bình theo giờ trong ngày của 3 vùng (phần phát triển)](eda/eda_hourly_zones.png)
*Hình 1: Đường phụ tải trung bình theo giờ trong ngày của 3 vùng.*

1. **Nhịp điệu 24 giờ và độ dốc buổi tối:** Cả 3 vùng có đáy vào **6–7h sáng**, tăng dốc mạnh nhất ở **18h→20h** và đạt đỉnh lúc **20h tối** (tỉ lệ đỉnh/đáy: Zone 1 = 1,93; Zone 2 = 1,92; Zone 3 = 2,26). Vì đường cong 24h có hình dạng phi tuyến rõ rệt nhưng mỗi thuật toán lại xử lý trục giờ khác nhau, quan sát này dẫn trực tiếp đến quyết định tách cách mã hóa `target_hour` ở Mục 4: `Ridge` tuyến tính dùng `OneHot` 23 chiều để học hệ số riêng cho từng khung giờ; `Random Forest` dùng số nguyên $0..23$ để tách khối giờ cao điểm chỉ bằng một phép chia ngưỡng; còn `SVR` dùng cặp Fourier bậc 1 (`hour_sin`, `hour_cos`) để bảo toàn tính lân cận vòng tròn 23h ↔ 0h.

![So sánh đường tải theo thứ trong tuần trên phần phát triển](eda/eda_weekday_weekend.png)
*Hình 2: So sánh phụ tải ngày thường và cuối tuần.*

2. **Chủ nhật giảm mạnh ở Zone 1/2, Thứ 7 gần giống ngày thường:** So với trung bình kỳ, **Chủ nhật** giảm **−4,8%** (Zone 1) và **−9,7%** (Zone 2), trong khi **Thứ 7** gần như tương đương ngày thường (Zone 1: +0,1%, Zone 2: −2,6%); riêng **Zone 3** không có hiệu ứng giảm tải cuối tuần (Chủ nhật **+0,7%**, Thứ 7 **+1,7%**). Do đó, gộp Thứ 7 + Chủ nhật vào `is_weekend` sẽ làm méo Thứ 7; thay vào đó cần tách cờ `is_sunday` và thêm `is_monday` để xử lý ngày chuyển tiếp sau Chủ nhật.

![Quan hệ giữa phụ tải và nhiệt độ khi cố định khung giờ](eda/eda_temp_load.png)
*Hình 3: Quan hệ phi tuyến phụ tải – nhiệt độ tại khung giờ 04:00, 14:00, 20:00.*

3. **Ngưỡng gãy khúc nhiệt độ quanh 22°C:** Tại 14:00, tốc độ tăng tải theo mỗi °C tăng vọt khi vượt **22°C**: Zone 1 tăng từ $94 \to 470\text{ kW/}^\circ\text{C}$ (gấp 5,0 lần), Zone 2 từ $75 \to 590\text{ kW/}^\circ\text{C}$ (gấp 7,9 lần), Zone 3 từ $47 \to 1.171\text{ kW/}^\circ\text{C}$ (gấp 24,9 lần). Mô hình tuyến tính như `Ridge` khó học được độ gãy này nếu thiếu biến bản lề `cooling_deg` $= \max(0, T - 22)$.

![Cửa sổ 24 giờ có bước tăng tải 1 giờ lớn nhất trên Zone 1](eda/eda_ramp_window.png)
*Hình 4: Cửa sổ tăng tải mạnh nhất Zone 1 (phát hành 12:00 Chủ nhật 26/03/2017).*

4. **Bước nhảy chế độ Chủ nhật → Thứ 2 & hiện tượng Ramadan:** Tại cửa sổ 26/03 12:00, phụ tải tăng +12.280 trong khung 18h→19h, nhưng `day_prior` sai nặng nhất vào **08:00 sáng Thứ 2 (27/03)** vì bê mức tải thấp sáng Chủ nhật áp sang Thứ 2 (lệch 6.177). Ngoài ra, trong tháng Ramadan (27/05–26/06), phụ tải 0–3h sáng tăng 27–55% và nằm trọn trong tập phát triển: nhóm quyết định **không gắn cờ `is_ramadan`** (vì sự kiện chỉ xuất hiện một lần trong tập train nên cờ đó không thể tổng quát hóa sang cuối năm), đồng thời **giữ nguyên toàn bộ dữ liệu gốc khi huấn luyện** (không xóa hay lọc bỏ) để bảo toàn sự kiện thực tế, trong khi khung học phần dư $\Delta y_{T+h}$ tự hấp thụ phần lớn độ dịch chuyển nền kéo dài nhiều ngày liên tiếp.

### 3.2. Phát hiện dấu hiệu bất thường cảm biến và đề xuất loại bỏ thuộc tính rủi ro

Ba đề xuất dưới đây rút ra từ số đo của 80% tập phát triển. Riêng Hình 4b dùng thêm *lịch* (ngày, tháng) của giai đoạn kiểm thử, không đọc số đo nào của giai đoạn đó.

#### (a) Đề xuất không dùng `wind_speed`

**Dấu hiệu 1 — giá trị chỉ dồn ở hai mức.** Trong 41.928 mốc 10 phút của tập phát triển, có 24.165 mốc dưới 0,5 và 17.681 mốc trên 4; chỉ **82 mốc (0,2%)** nằm giữa hai mức này (Hình 4a).

![Tốc độ gió theo thời gian và phân bố giá trị, tập phát triển](eda/eda_wind.png)
*Hình 4a: Tốc độ gió theo thời gian (trái) và phân bố giá trị (phải), tập phát triển.*

**Dấu hiệu 2 — chuyển mức đột ngột và lặp lại.** Hai mức cùng xuất hiện trong mọi tháng (Bảng E1), với 76 lần đổi mức. Có 28 lần giá trị nhảy hơn 4 đơn vị chỉ trong 10 phút, trong đó 25 lần nhiệt độ đổi dưới $0{,}5^\circ\text{C}$ và độ ẩm đổi dưới 3 điểm.

**Bảng E1: Tỉ lệ mốc 10 phút có `wind_speed` ở mức cao ($>4$) theo tháng (%)**

| T1 | T2 | T3 | T4 | T5 | T6 | T7 | T8 | T9 | T10\* |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 12,8 | 21,0 | 19,1 | 2,9 | 45,6 | 30,8 | 94,1 | 92,2 | 57,4 | 42,9 |

*\* Tháng 10 chỉ tính đến 19/10 03:00.*

**Dấu hiệu 3 — liên hệ với tải biến mất khi so trong cùng tháng.**

**Bảng E2: Tương quan Pearson giữa thời tiết và phụ tải giờ tròn (tập phát triển), Zone 1 / Zone 2 / Zone 3**

| Cách tính | `wind_speed` | `temperature` |
| :--- | :---: | :---: |
| Trên giá trị gốc | 0,15 / 0,25 / 0,27 | 0,42 / 0,52 / 0,44 |
| Trừ trung bình theo giờ | 0,32 / 0,40 / 0,38 | 0,50 / 0,57 / 0,51 |
| Trừ trung bình theo tháng và giờ | −0,03 / −0,06 / 0,03 | 0,02 / 0,07 / 0,14 |

Hai dòng đầu cho thấy gió có vẻ liên hệ với tải, nhưng khi so trong cùng tháng và cùng giờ thì $|r| \le 0{,}06$. Vậy liên hệ ban đầu chủ yếu do mức cao tập trung vào tháng nóng, cũng là tháng tải cao (Bảng E1). Nhiệt độ cũng giảm mạnh ở dòng cuối nhưng được giữ lại, vì có quan hệ dạng ngưỡng với tải (Hình 3) mà hệ số Pearson không đo hết, và số đo biến thiên liên tục, hợp lý.

**Đề xuất:** không đưa `wind_speed_lag1h` vào CĐ3. Ba dấu hiệu trên đủ để *nghi ngờ* lỗi cảm biến hoặc lỗi ghi số liệu, nhưng chưa khẳng định được vì không có nhật ký thiết bị.

#### (b) Đề xuất bỏ `year_sin`, `year_cos` (từ CĐ2)

![Vị trí trong năm mã hóa bằng (year_cos, year_sin): phần phát triển và phần kiểm thử](eda/eda_year_coverage.png)
*Hình 4b: Vị trí trong năm mã hóa bằng `(year_cos, year_sin)`: phần phát triển và phần kiểm thử.*

Phần phát triển phủ ngày thứ 1–292 của năm, phần kiểm thử là ngày thứ 292–364. Toàn bộ giờ kiểm thử có `year_sin` $<0$ và `year_cos` $>0$, trong khi chỉ 5,9% giờ phát triển (đầu và giữa tháng 10) nằm trong góc này. Xét riêng từng biến thì giá trị vẫn nằm trong miền đã thấy, nhưng **cặp giá trị** của tháng 11–12 chưa từng xuất hiện. Cuối tháng 12 lại nằm sát đầu tháng 1 trên vòng tròn, nên mô hình có thể mượn hành vi của một giai đoạn khác. Một năm dữ liệu cũng không đủ để học chu kỳ năm. Đây là *rủi ro ngoại suy*; EDA chưa đo mức sai số do riêng hai biến này gây ra.

#### (c) Đề xuất bỏ `load_mean24h`, `load_max24h` (từ CĐ2)

**Bảng E3: Bằng chứng về `load_mean24h` và `load_max24h` (tập phát triển)**

| Chỉ số | Zone 1 | Zone 2 | Zone 3 |
| :--- | :---: | :---: | :---: |
| `load_mean24h`: tháng 7–9 so với tháng 1–4 | +13,3% | +24,0% | +28,7% |
| `load_max24h`: tháng 7–9 so với tháng 1–4 | +10,0% | +20,7% | +26,8% |
| `load_now` (được giữ lại): cùng phép so | +13,4% | +24,0% | +28,4% |
| $r$(`load_mean24h`, `load_max24h`) | 0,898 | 0,954 | 0,993 |
| $|r|$ riêng phần lớn nhất với $\Delta y$: `load_mean24h` | 0,08 | 0,05 | 0,03 |
| $|r|$ riêng phần lớn nhất với $\Delta y$: `load_max24h` | 0,07 | 0,05 | 0,03 |

*\* $r$ riêng phần: tương quan giữa biến đang xét và $\Delta y_{T+h}$ sau khi đã trừ phần giải thích được (hồi quy tuyến tính) bởi 7 biến tải được giữ lại; lấy giá trị lớn nhất trong $h \in \{1, 6, 12, 24\}$.*

Mức tải nền đổi mạnh theo mùa, nhưng `load_now` và các biến trễ cũng đổi tương tự, nên riêng điều này chưa đủ để bỏ hai biến. Tương quan cao giữa hai biến chỉ cho phép bỏ *một* trong hai. Lý do chính là khi đã có 7 biến tải, mỗi biến này giải thích thêm không quá khoảng 0,7% phương sai còn lại của $\Delta y$ ($|r| \le 0{,}08$). Phép đo này chỉ xét quan hệ tuyến tính, nên quyết định cuối cùng dựa trên thực nghiệm ablation trên 3 fold Validation ở Mục 5.

---

## 4. Thiết kế đặc trưng và mô hình hóa (9 cấu hình = 3 mô hình × 3 chế độ)

### 4.1. Vì sao huấn luyện 24 mô hình trực tiếp ($h = 1 \dots 24$) thay vì 1 mô hình duy nhất?

Thay vì gộp cả 24 bước vào một mô hình chung có thêm cột `horizon` hoặc dùng dự báo đệ quy (*recursive*, lấy kết quả $h=1$ làm đầu vào đoán $h=2$), hệ thống áp dụng **chiến lược dự báo trực tiếp 24 mô hình độc lập** cho từng thuật toán:

1. **Không tích lũy sai số đệ quy:** Mỗi bước $h$ đều dự báo thẳng từ các quan sát thực tế tại $T$ trở về trước, tránh hiệu ứng khuếch đại sai số qua từng bước trung gian.
2. **Tối ưu cấu trúc trọng số theo độ xa $h$:** Ở $h=1$, trọng số dồn mạnh vào `load_now` và `load_diff_1h` để bắt quán tính ngắn hạn; ngược lại ở $h=24$, trọng số chuyển sang `day_lag` và `week_lag` vì lúc này `load_now` chính là tải cùng giờ hôm trước. Một mô hình đơn lẻ dùng chung bộ hệ số cho mọi $h$ không thể linh hoạt điều chỉnh cơ chế chuyển trọng số này.

### 4.2. Vì sao chuyển sang học phần dư (Residual Learning) ở CĐ2 và CĐ3?

Bộ dữ liệu Tetouan chỉ kéo dài 1 năm: 80% dữ liệu huấn luyện (tháng 1–10) chứa đỉnh nóng mùa hè với mức tải cao, trong khi 20% dữ liệu kiểm thử (tháng 10–12) rơi vào mùa đông với mức tải nền thấp hơn. Nếu dự báo trực tiếp mức tải tuyệt đối $y_{T+h}$ (dao động 5.900–52.200):
- `Random Forest` không thể ngoại suy ngoài miền giá trị đã thấy;
- `SVR (RBF)` bị suy giảm nghiêm trọng khi điểm test lệch xa tâm huấn luyện;
- `Ridge` bị thiên lệch kéo về mức tải nền trung bình của giai đoạn huấn luyện (mùa hè) khi dịch chuyển sang mùa khác.

Khi chuyển sang **học phần dư so với cùng giờ hôm trước**:

$$\Delta y_{T+h} = y_{T+h} - y_{T+h-24} \quad \Longrightarrow \quad \hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$$

biến mục tiêu $\Delta y_{T+h}$ luôn xoay quanh 0 và ổn định qua các mùa, triệt tiêu dịch chuyển phân phối tải nền theo mùa đồng thời giữ nguyên 100% tính nhân quả ($y_{T+h-24}$ luôn đã biết tại $T$ với mọi $h \in 1..24$).

> [!NOTE]
> **Vì sao CĐ2 vẫn giữ 7 biến mức tải tuyệt đối (`load_now`, `load_lag*`, `day_lag`, `week_lag`) khi đã chuyển sang học phần dư?**
> Biên độ của phần dư $\Delta y_{T+h}$ tỉ lệ thuận với quy mô tải nền hiện hành (cùng một mức biến thiên tương đối nhưng trị tuyệt đối lớn hơn hẳn vào ngày tải cao so với ngày tải thấp). Đồng thời, việc giữ cả `day_lag` ($y_{T+h-24}$) và `week_lag` ($y_{T+h-168}$) cho phép mô hình so sánh trực tiếp chênh lệch giữa tuần trước và hôm qua (`week_lag − day_lag` — đặc biệt hữu ích tại các pha chuyển chế độ Chủ nhật ↔ Thứ 2). Hệ thống chỉ loại bỏ `load_mean24h` và `load_max24h` do dư thừa và đa cộng tuyến mạnh ($r \approx 0{,}90\text{–}0{,}99$, kiểm chứng qua ablation CV ở Mục 5).

### 4.3. Tổng quan 9 cấu hình và bảng đầu vào chuyên biệt cho từng mô hình

Để tách bạch đóng góp của thiết kế đặc trưng và thời tiết khỏi thuật toán, hệ thống triển khai **3 chế độ thực nghiệm** đồng bộ trên cả 3 họ mô hình:

- **CĐ1 (Baseline thô, không thời tiết):** Dùng chung đúng 15 cột đầu vào nguyên bản và dự báo trực tiếp mức tải $y_{T+h}$ cho cả Ridge, Random Forest và SVR để làm mốc so sánh công bằng ban đầu.
- **Điểm khác nhau chung ở CĐ2 so với CĐ1 (Cải tiến lịch & học phần dư, không thời tiết):**
  1. Chuyển biến mục tiêu từ mức tuyệt đối $y_{T+h}$ sang **học phần dư** $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$.
  2. Loại bỏ các biến gây nhiễu hoặc nhạy cảm dịch chuyển mùa gồm `year_sin/cos`, `weekday_sin/cos`, `load_mean24h`, `load_max24h`.
  3. Thay bằng các cờ ngày chọn lọc theo EDA (`is_sunday`, `is_monday`) và thiết kế **cách mã hóa giờ + đặc trưng dẫn xuất phù hợp riêng cho từng họ mô hình**.
- **Điểm khác nhau chung ở CĐ3 so với CĐ2 (Bổ sung thời tiết nhân quả):** Giữ nguyên toàn bộ thiết kế lịch, tải và mục tiêu phần dư của CĐ2, chỉ bổ sung nhóm **4 biến thời tiết quan sát trễ 1 giờ ($T-1\text{h}$)** gồm `temperature_lag1h`, `humidity_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` (đã loại bỏ `wind_speed_lag1h` bị lỗi cảm biến 2 bậc; riêng Ridge bổ sung thêm `cooling_deg`) nhằm đo lường thuần túy tác động của yếu tố khí tượng.

**Bảng 3: Tổng quan 9 cấu hình thực nghiệm (3 mô hình × 3 chế độ)**

| Mô hình | Chế độ | Biến mục tiêu | Số cột đầu vào | Số chiều sau mã hóa | Tiền xử lý |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Ridge** | CĐ1 (`ridge_cd1`) | Trực tiếp $y_{T+h}$ | 15 | 15 | `StandardScaler` toàn bộ $\mathbf{X}$ |
| **Ridge** | CĐ2 (`ridge_cd2`) | Phần dư $\Delta y_{T+h}$ | 10 | 78 | `OneHot(target_hour, drop='first')` + tương tác CN/T2 × giờ + `passthrough(cờ)` + `StandardScaler(liên tục)` |
| **Ridge** | CĐ3 (`ridge_cd3`) | Phần dư $\Delta y_{T+h}$ | 15 | 83 | Giống CĐ2 + `StandardScaler` cho 5 biến thời tiết (gồm `cooling_deg`) |
| **Random Forest** | CĐ1 (`rf_cd1`) | Trực tiếp $y_{T+h}$ | 15 | 15 | Không chuẩn hóa (thang đo gốc) |
| **Random Forest** | CĐ2 (`rf_cd2`) | Phần dư $\Delta y_{T+h}$ | 12 | 12 | Không chuẩn hóa; `target_hour` số nguyên $0..23$, không tương tác |
| **Random Forest** | CĐ3 (`rf_cd3`) | Phần dư $\Delta y_{T+h}$ | 16 | 16 | Giống CĐ2 + 4 biến thời tiết thang đo gốc |
| **SVR (RBF)** | CĐ1 (`svr_cd1`) | Trực tiếp $y_{T+h}$ | 15 | 15 | `StandardScaler(X)` + `TransformedTargetRegressor(StandardScaler)` cho $y$ |
| **SVR (RBF)** | CĐ2 (`svr_cd2`) | Phần dư $\Delta y_{T+h}$ | 13 | 13 | `StandardScaler(X)` (Fourier bậc 1 + độ dốc tải + cờ) + `TransformedTargetRegressor` cho $\Delta y$ |
| **SVR (RBF)** | CĐ3 (`svr_cd3`) | Phần dư $\Delta y_{T+h}$ | 17 | 17 | Giống CĐ2 + `StandardScaler` cho 4 biến thời tiết |

> [!IMPORTANT]
> **Xác nhận phạm vi fit không rò rỉ của bộ chuẩn hóa (`StandardScaler`):** Mọi bộ biến đổi tỷ lệ và mã hóa trong hệ thống — bao gồm `StandardScaler` trên đầu vào $\mathbf{X}$ của Ridge/SVR, `TransformedTargetRegressor(..., transformer=StandardScaler())` trên biến mục tiêu $y$ / $\Delta y$ của SVR, cũng như `OneHotEncoder` và `StandardScaler` bên trong `RidgeInteractionPreprocessor` — đều được đóng gói hoàn toàn trong `sklearn.pipeline.Pipeline` và chỉ gọi `.fit(...)` trên **tập Train của từng fold và từng bước dự báo $h$** (tuyệt đối không fit trên Validation, Test hay toàn bộ tập phát triển).

**Quy ước mốc thời gian của các biến đặc trưng:**
- **Nhóm biến tính theo mốc phát hành $T$:** `load_now` ($y_T$), `load_lag1h` ($y_{T-1}$), `load_lag2h` ($y_{T-2}$), `load_lag24h` ($y_{T-24}$), `load_lag168h` ($y_{T-168}$), `load_mean24h` (trung bình 24h kết thúc tại $T$), `load_max24h` (cực đại 24h kết thúc tại $T$), `load_diff_1h` ($y_T - y_{T-1}$), `load_diff_24h` ($y_T - y_{T-24}$), cùng các biến thời tiết quan sát trễ tại $T-1\text{h}$.
- **Nhóm biến tính theo giờ đích $T+h$:** `day_lag` ($y_{T+h-24}$), `week_lag` ($y_{T+h-168}$), `target_hour` (giờ trong ngày của $T+h$, $0..23$), `hour_sin/cos` (mã hóa Fourier bậc 1 theo giờ của $T+h$), `is_sunday` (cờ Chủ nhật tại $T+h$), `is_monday` (cờ Thứ 2 tại $T+h$).

#### Bảng 4a: Thiết kế đầu vào riêng cho Ridge (CĐ1 → CĐ2 → CĐ3)

| Chế độ | Nhóm đặc trưng | Tên đặc trưng | Số cột → chiều | Cách xử lý |
| :--- | :--- | :--- | :---: | :--- |
| **CĐ1** | Tải & Lịch thô | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `load_mean24h`, `load_max24h`, `day_lag`, `week_lag`, `hour_sin/cos`, `weekday_sin/cos`, `year_sin/cos` | 15 → 15 | `StandardScaler` toàn bộ $\mathbf{X}$ |
| **CĐ2** | Tải quá khứ (7) | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `day_lag`, `week_lag` | 7 → 7 | `StandardScaler` |
| **CĐ2** | Giờ đích & Cờ | `target_hour` ($0..23$), `is_sunday`, `is_monday` | 3 → 25 | `OneHot(drop='first')` (23) + `passthrough` (2) |
| **CĐ2** | Tương tác × giờ | `is_sunday × hour_k`, `is_monday × hour_k` ($k=1..23$) | — → 46 | Tự sinh từ OneHot × cờ ($0/1$) |
| **CĐ3** | Thời tiết ($T-1\text{h}$) | `temperature_lag1h`, `cooling_deg` ($\max(0, T-22)$), `humidity_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` | +5 → 83 | `StandardScaler` |

**Lý do thiết kế riêng cho Ridge (ngoài thay đổi chung của 3 chế độ):**
- **`OneHot(target_hour, drop='first')` + 46 cột tương tác CN/T2 × giờ:** Ridge là mô hình tuyến tính nên nếu chỉ dùng cờ `is_sunday`/`is_monday` thì chỉ dịch được đường dự báo cả ngày lên/xuống một hằng số; bộ OneHot và tương tác cho phép Ridge học *hình dạng đường cong 24 giờ riêng* cho Chủ nhật và Thứ 2 (dùng `drop='first'` để tránh đa cộng tuyến tại $k=0$).
- **Không thêm `load_diff_1h`, `load_diff_24h`:** Hai biến hiệu này là tổ hợp tuyến tính chính xác của `load_now`, `load_lag1h` và `load_lag24h` đã có sẵn, không bổ sung thông tin mới cho hồi quy tuyến tính mà chỉ tăng đa cộng tuyến.
- **Bổ sung `cooling_deg = max(0, temperature_lag1h − 22)` ở CĐ3:** Ridge tuyến tính bậc 1 không tự học được ngưỡng gãy khúc điều hòa $22^\circ\text{C}$ đã phát hiện trong EDA, nên cần biến bản lề này.

#### Bảng 4b: Thiết kế đầu vào riêng cho Random Forest (CĐ1 → CĐ2 → CĐ3)

| Chế độ | Nhóm đặc trưng | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :--- | :---: | :--- |
| **CĐ1** | Tải & Lịch thô | Giống hệt 15 cột Ridge CĐ1 | 15 | Thang đo gốc |
| **CĐ2** | Tải quá khứ (7) | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `day_lag`, `week_lag` | 7 | Thang đo gốc |
| **CĐ2** | Độ dốc tải (2) | `load_diff_1h` (`load_now − load_lag1h`), `load_diff_24h` (`load_now − load_lag24h`) | 2 | Thang đo gốc |
| **CĐ2** | Giờ & Cờ ngày (3) | `target_hour` ($0..23$), `is_sunday`, `is_monday` | 3 | Số nguyên $0..23$ + cờ $0/1$ |
| **CĐ3** | Thời tiết ($T-1\text{h}$) | `temperature_lag1h`, `humidity_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` | +4 → 16 | Thang đo gốc |

**Lý do thiết kế riêng cho Random Forest (ngoài thay đổi chung của 3 chế độ):**
- **Giữ `target_hour` dạng số nguyên $0..23$ (không OneHot):** Cây quyết định chia theo khoảng giá trị liên tiếp nên chỉ 1 phép chia (ví dụ `target_hour >= 18`) đã tách gọn khối giờ cao điểm tối; nếu dùng OneHot 24 cột thưa sẽ làm cây phân mảnh và dễ bị `max_features=0.7` bỏ sót cột giờ cần dùng.
- **Thêm `load_diff_1h`, `load_diff_24h`:** Cây chia vuông góc từng trục tọa độ nên không tự tính được hiệu giữa hai biến tải; cấp sẵn hai biến độ dốc giúp cây bắt trực tiếp đà tăng tải tức thời và chênh lệch so với hôm qua.
- **Không thêm cột tương tác thủ công hay `cooling_deg`, giữ thang đo gốc:** Cây tự học tương tác bằng cách chia đa tầng (`is_sunday`/`is_monday` rồi đến `target_hour`), tự đặt điểm cắt quanh $22^\circ\text{C}$ trên `temperature_lag1h`, và bất biến với phép co giãn tuyến tính nên không cần `StandardScaler`.

#### Bảng 4c: Thiết kế đầu vào riêng cho SVR – Kernel RBF (CĐ1 → CĐ2 → CĐ3)

| Chế độ | Nhóm đặc trưng | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :--- | :---: | :--- |
| **CĐ1** | Tải & Lịch thô | Giống hệt 15 cột Ridge CĐ1 | 15 | `StandardScaler(X)` + `StandardScaler(y)` |
| **CĐ2** | Tải & Độ dốc (9) | 7 biến tải quá khứ + `load_diff_1h`, `load_diff_24h` | 9 | `StandardScaler(X)` |
| **CĐ2** | Giờ Fourier bậc 1 (2) | `hour_sin`, `hour_cos` | 2 | `StandardScaler(X)` |
| **CĐ2** | Cờ ngày (2) | `is_sunday`, `is_monday` | 2 | `StandardScaler(X)` |
| **CĐ3** | Thời tiết ($T-1\text{h}$) | `temperature_lag1h`, `humidity_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` | +4 → 17 | `StandardScaler(X)` |

**Lý do thiết kế riêng cho SVR (ngoài thay đổi chung của 3 chế độ):**
- **Dùng Fourier bậc 1 cho giờ đích (2 cột):** Kernel RBF tính độ tương đồng bằng khoảng cách Euclid — nếu dùng `target_hour` số nguyên thì 23h bị tính cách 0h tới 23 đơn vị, còn nếu dùng OneHot 24 chiều thì mọi giờ cách đều $\sqrt{2}$ (mất tính lân cận và làm loãng trọng số biến tải). Cặp Fourier bậc 1 (`hour_sin`, `hour_cos`) đã đủ bảo toàn tính vòng tròn 23h ↔ 0h trên đường tròn đơn vị, trong khi kernel RBF tự ánh xạ phi tuyến lên không gian vô hạn chiều để khớp các đỉnh không đối xứng trong ngày mà không cần thêm bậc 2, bậc 3 (tránh làm nặng trọng số khoảng cách Euclid cho biến giờ).
- **Thêm `load_diff_1h`, `load_diff_24h`:** Đưa sẵn trục độ dốc giúp các support vector nhóm trực diện hơn các pha tăng/giảm tải nhanh trong không gian đặc trưng.
- **Chuẩn hóa kép $\mathbf{X}$ và mục tiêu, bỏ tương tác thủ công & `cooling_deg`:** Vì khoảng cách Euclid phụ thuộc thang đo $\mathbf{X}$ còn biên $\epsilon$ tính trực tiếp trên biến mục tiêu, bắt buộc phải chuẩn hóa cả hai qua `TransformedTargetRegressor`; ngược lại, kernel RBF tự ánh xạ phi tuyến nên không cần biến tương tác hay bản lề `cooling_deg`.

---

## 5. Tinh chỉnh siêu tham số và lựa chọn trên tập Validation

Trên 3 fold Validation của phần phát triển (`seed = 42`), hệ thống quét lưới siêu tham số tại các bước đại diện $h \in \{1, 6, 12, 24\}$ và chọn cấu hình tốt nhất theo quy tắc ưu tiên mô hình nhanh hơn nếu chênh lệch CV MAPE nhỏ hơn $0{,}1$ điểm %:
- **Ridge:** $\alpha \in \{0{,}1;\; 1{,}0;\; 10{,}0;\; 100{,}0\}$.
- **Random Forest:** `n_estimators=24`, `max_depth` $\in \{8, 14\}$, `min_samples_leaf` $\in \{2, 6\}$, `max_features=0.7`, `max_samples=0.8`.
- **SVR (RBF):** Lưới mở rộng gồm **14 tổ hợp**: lưới $4 \times 3$ với $C \in \{0{,}1;\; 0{,}3;\; 1{,}0;\; 3{,}0\}$, $\epsilon \in \{0{,}05;\; 0{,}1;\; 0{,}2\}$, $\gamma = \text{scale}$, cùng 2 bộ đối chứng biên chặt $(3{,}0;\; 0{,}05;\; 0{,}03)$ và $(5{,}0;\; 0{,}08;\; 0{,}05)$.

**Lý do chọn không gian tìm kiếm và quy tắc lựa chọn:**
- **Quét trên $h \in \{1, 6, 12, 24\}$ và quy tắc chênh $< 0{,}1$ đ.%:** Chọn 4 mốc đại diện đủ 4 tầm dự báo (cận 1h, 6h, 12h và trọn chu kỳ 24h) giúp giảm 6 lần thời gian tìm kiếm; đồng thời ưu tiên mô hình nhanh hơn khi chênh $< 0{,}1$ đ.% để tránh đánh đổi chi phí tính toán gấp hàng chục lần chỉ cho mức cải thiện không đáng kể trên CV.
- **Ridge ($\alpha \in \{0{,}1;\; 1{,}0;\; 10{,}0;\; 100{,}0\}$):** Quét theo thang logarit (bội số 10) từ phạt L2 nhẹ đến mạnh, đủ kiểm soát đa cộng tuyến giữa các biến tải trễ và nhóm biến mã hóa giờ/tương tác.
- **Random Forest (`n_estimators=24` khi CV, nâng lên `n_estimators=200` khi đánh giá Test):** Cân bằng giữa chống overfitting (cây nông, lá lớn) và khả năng bắt phi tuyến (cây sâu, lá nhỏ); `max_features=0.7` và `max_samples=0.8` tạo đa dạng giữa các cây. Mức `n_estimators=24` là sự đánh đổi tốc độ hợp lý trong pha quét lưới CV (~12–17s/vùng cho 9 cấu hình × 3 vùng × 24 bước × 3 fold); sau khi chốt `max_depth` và `min_samples_leaf` tối ưu trên Validation, lần huấn luyện lại duy nhất trên toàn bộ tập phát triển để đánh giá Test ở Mục 6 sử dụng **`n_estimators=200`** nhằm giảm phương sai rừng cây và so sánh công bằng với `Ridge` và `SVR`.
- **SVR RBF (lưới mở rộng 14 tổ hợp, loại bỏ hiện tượng chạm biên):** Với lưới nhỏ ban đầu chỉ có `(1,0; 0,1; scale)` ở biên dưới $C$, cả 3 vùng ở CĐ2/CĐ3 đều rơi đúng vào biên đó ngay trong pha Validation. Do đó, hoàn toàn ở pha Validation và **trước khi mở khóa tập Test**, nhóm quyết định mở rộng lưới về phía điều chuẩn mạnh hơn ($C \in \{0{,}1;\; 0{,}3;\; 1{,}0;\; 3{,}0\}$) và ống dung sai rộng hơn ($\epsilon \in \{0{,}05;\; 0{,}1;\; 0{,}2\}$), giữ cố định $\gamma=\text{scale}$. Kết quả quét lưới (`svr_grid_search.csv`) trên $h \in \{1, 6, 12, 24\}$ cho thấy đường cong CV MAPE theo $C$ tạo **dạng chữ U rõ nét** với đáy nằm trong khoảng $C \in [0{,}1;\; 1{,}0]$ (ví dụ Zone 2 CĐ2/CĐ3 chạm đáy tại $C=0{,}3\text{–}1{,}0$; Zone 3 CĐ2 chạm đáy tại $C=0{,}3$), trong khi biến thiên theo $\epsilon$ rất phẳng (chênh $< 0{,}02$ đ.%). Dưới quy tắc ưu tiên mô hình nhanh hơn khi chênh $< 0{,}1$ đ.%, hệ thống chọn $C=0{,}1$ hoặc $0{,}3$ cùng $\epsilon=0{,}2$ (giảm số support vector, rút ngắn gần một nửa thời gian khớp so với $C=3{,}0,\; \epsilon=0{,}05$ và đạt CV MAPE ổn định trong vùng đáy chữ U trên Validation).

**Bảng 5: Siêu tham số tối ưu, CV MAPE trung bình (3 fold × 24 bước) và thời gian CV của 9 cấu hình**

| Vùng | Cấu hình | Tham số tối ưu trên Validation | CV MAPE (%) | Thời gian CV (s) |
| :--- | :--- | :--- | ---: | ---: |
| **Zone 1** | `ridge_cd1` | $\alpha = 1{,}0$ | 3,553 | 0,44 |
| **Zone 1** | `ridge_cd2` | $\alpha = 10{,}0$ | 2,927 | 1,15 |
| **Zone 1** | `ridge_cd3` | $\alpha = 1{,}0$ | **2,907** | 1,23 |
| **Zone 1** | `rf_cd1` | `depth=8, min_leaf=6` | 3,511 | 13,75 |
| **Zone 1** | `rf_cd2` | `depth=8, min_leaf=2` | 3,095 | 12,72 |
| **Zone 1** | `rf_cd3` | `depth=8, min_leaf=6` | 3,070 | 17,01 |
| **Zone 1** | `svr_cd1` | $C=3{,}0,\; \epsilon=0{,}05,\; \gamma=0{,}03$ | 3,730 | 146,56 |
| **Zone 1** | `svr_cd2` | $C=0{,}1,\; \epsilon=0{,}2,\; \gamma=\text{scale}$ | 2,974 | 89,02 |
| **Zone 1** | `svr_cd3` | $C=0{,}1,\; \epsilon=0{,}2,\; \gamma=\text{scale}$ | 3,012 | 89,03 |
| **Zone 2** | `ridge_cd1` | $\alpha = 1{,}0$ | 5,647 | 0,39 |
| **Zone 2** | `ridge_cd2` | $\alpha = 10{,}0$ | 3,943 | 1,11 |
| **Zone 2** | `ridge_cd3` | $\alpha = 0{,}1$ | 3,981 | 1,18 |
| **Zone 2** | `rf_cd1` | `depth=14, min_leaf=6` | 5,680 | 16,10 |
| **Zone 2** | `rf_cd2` | `depth=8, min_leaf=6` | 4,178 | 12,60 |
| **Zone 2** | `rf_cd3` | `depth=8, min_leaf=2` | 4,229 | 17,26 |
| **Zone 2** | `svr_cd1` | $C=3{,}0,\; \epsilon=0{,}05,\; \gamma=0{,}03$ | 4,863 | 151,26 |
| **Zone 2** | `svr_cd2` | $C=0{,}3,\; \epsilon=0{,}2,\; \gamma=\text{scale}$ | **3,941** | 84,24 |
| **Zone 2** | `svr_cd3` | $C=0{,}1,\; \epsilon=0{,}2,\; \gamma=\text{scale}$ | 4,018 | 85,51 |
| **Zone 3** | `ridge_cd1` | $\alpha = 1{,}0$ | 5,489 | 0,40 |
| **Zone 3** | `ridge_cd2` | $\alpha = 10{,}0$ | 4,718 | 1,12 |
| **Zone 3** | `ridge_cd3` | $\alpha = 1{,}0$ | 4,930 | 1,18 |
| **Zone 3** | `rf_cd1` | `depth=8, min_leaf=6` | 6,083 | 13,34 |
| **Zone 3** | `rf_cd2` | `depth=8, min_leaf=6` | 4,744 | 12,65 |
| **Zone 3** | `rf_cd3` | `depth=8, min_leaf=6` | 4,723 | 17,17 |
| **Zone 3** | `svr_cd1` | $C=3{,}0,\; \epsilon=0{,}05,\; \gamma=0{,}03$ | 12,878 | 95,15 |
| **Zone 3** | `svr_cd2` | $C=0{,}1,\; \epsilon=0{,}2,\; \gamma=\text{scale}$ | **4,655** | 73,72 |
| **Zone 3** | `svr_cd3` | $C=0{,}3,\; \epsilon=0{,}2,\; \gamma=\text{scale}$ | 4,692 | 73,10 |

> [!NOTE]
> **Bối cảnh phần cứng và môi trường đo thời gian chạy:** Các phép đo thời gian thực thi CV và Test trong báo cáo được ghi nhận trên cấu hình:
> - **CPU:** Intel Core i7-10750H @ 2.60 GHz (6 nhân vật lý / 12 luồng logic), hệ điều hành Windows 11.
> - **Phần mềm:** Python 3.13.2, `scikit-learn 1.9.0`, `numpy 2.4.4`, `pandas 3.0.2`.
> - **Cấu hình song song hóa:** 3 khu vực chạy đồng thời qua `ProcessPoolExecutor(max_workers=3)` (riêng lượt chạy bổ sung `--svr-only` dùng `max_workers=6` cho 9 cặp vùng–cấu hình SVR); trong mỗi tiến trình, BLAS/OpenMP được giới hạn 1 luồng (`threadpool_limits(limits=1)`) để tránh tranh chấp luồng cho `Ridge`/`SVR`, còn `RandomForestRegressor` chạy với `n_jobs=2` (`RF_THREADS_WORKER = 2`).

Trên cả 3 vùng, bộ cải tiến CĐ2 giúp giảm CV MAPE rất sâu so với CĐ1 (Zone 1 từ `3,51%–3,73%` xuống `2,93%–3,10%`; Zone 2 từ `4,86%–5,68%` xuống `3,94%–4,18%`; Zone 3 từ `5,49%–12,88%` xuống `4,65%–4,74%`).

### 5.1. Kiểm chứng Ablation trên Validation: Tách bạch Học phần dư vs Thiết kế đặc trưng & loại bỏ `load_mean24h/max24h`

Vì bước chuyển **CĐ1 → CĐ2** thay đổi đồng thời cả biến mục tiêu (trực tiếp → phần dư) lẫn tập đặc trưng riêng cho từng họ mô hình, nhóm thực hiện thêm thực nghiệm đối chứng trung gian (**CĐ1 + chỉ thêm Residual**, giữ nguyên 15 cột đầu vào gốc của CĐ1) trên chính 3 fold Validation nhằm tách bạch đóng góp thực sự của từng thành phần.

**Bảng 5b: Ablation tách bạch đóng góp trên 3 fold Validation — CV MAPE (%)**

| Vùng | Họ mô hình | CĐ1 gốc | CĐ1 + chỉ Residual | CĐ2 đầy đủ | $\Delta$ do Residual (đ.%) | $\Delta$ do Đặc trưng riêng (đ.%) | Tổng $\Delta$ (đ.%) | Tỉ trọng Residual / Đặc trưng |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | :---: |
| **Zone 1** | `Ridge` | 3,553 | 3,555 | **2,927** | +0,002 | **−0,628** | −0,627 | −0,3% / **100,3%** |
| **Zone 1** | `Random Forest` | 3,511 | 3,254 | **3,095** | **−0,256** | −0,160 | −0,416 | **61,6%** / 38,4% |
| **Zone 2** | `Ridge` | 5,647 | 5,644 | **3,943** | −0,002 | **−1,701** | −1,703 | 0,1% / **99,9%** |
| **Zone 2** | `Random Forest` | 5,680 | 4,647 | **4,178** | **−1,033** | −0,469 | −1,502 | **68,8%** / 31,2% |
| **Zone 3** | `Ridge` | 5,489 | 5,418 | **4,718** | −0,072 | **−0,699** | −0,771 | 9,3% / **90,7%** |
| **Zone 3** | `Random Forest` | 6,083 | 5,602 | **4,744** | **−0,481** | **−0,858** | −1,339 | 36,0% / **64,0%** |

Bảng 5b cho thấy hai cơ chế cải thiện hoàn toàn khác biệt giữa hai họ mô hình:
- **Với `Ridge`:** Trong CĐ1 gốc đã có sẵn biến `day_lag`, nên một mô hình tuyến tính vốn đã có thể gán trọng số gần 1 cho `day_lag` và chỉ đổi biến mục tiêu sang phần dư gần như không đổi sai số (`−0,002` đến `−0,072` đ.%). Do đó, **90,7%–100% mức cải thiện của `Ridge` đến từ thiết kế đặc trưng riêng** (`OneHot(target_hour)` + 46 tương tác CN/T2 × giờ + loại bỏ `year_sin/cos`, `load_mean24h/max24h`).
- **Với `Random Forest`:** Cây quyết định chia vuông góc từng trục nên không tự học được phép cộng đồng nhất $\hat{y} = y_{T+h-24} + \widehat{\Delta y}$; vì vậy **chỉ riêng học phần dư đã cắt giảm ngay 61,6% tổng sai số ở Zone 1 (`−0,256` đ.%), 68,8% ở Zone 2 (`−1,033` đ.%) và 36,0% ở Zone 3 (`−0,481` đ.%)**. Phần còn lại (**31,2%–64,0%**) đến từ thiết kế đặc trưng riêng (`load_diff_1h/24h`, `target_hour`, `is_sunday/is_monday`, loại biến trôi phân phối).

*(Ghi chú phạm vi thực nghiệm Bảng 5b: Thực nghiệm đối chứng trung gian `CĐ1 + chỉ Residual` không chạy bổ sung cho `SVR` do chi phí quét lưới CV của kernel RBF rất lớn [~74–151s/vùng cho mỗi lượt 3 fold × 24 bước]. Tuy vậy, về mặt cơ chế, bước nhảy mạnh nhất của `SVR` từ CĐ1 → CĐ2 [ví dụ Zone 3 giảm từ 12,878% xuống 4,655% CV MAPE] phản ánh đồng thời hai tác động: (i) học phần dư giúp chuẩn hóa phân phối mục tiêu về quanh 0 thay vì ngoại suy biên độ tuyệt đối ngoài dải, và (ii) loại bỏ đặc trưng trôi phân phối cùng với điều chuẩn mạnh hơn [$C = 0{,}1\text{–}0{,}3$, $\epsilon = 0{,}2$] giúp giảm nhiễu trong không gian khoảng cách RBF.)*

Ngoài ra, phép kiểm chứng ablation loại bỏ `load_mean24h` và `load_max24h` trên 3 fold Validation tại CĐ2 cũng xác nhận CV MAPE giảm đồng loạt trên cả 3 vùng: `ridge_cd2` giảm `2,929% → 2,927%` (Zone 1), `3,966% → 3,943%` (Zone 2), `4,790% → 4,718%` (Zone 3); đặc biệt `rf_cd2` giảm rõ rệt `3,174% → 3,095%` (`−0,079` đ.% Zone 1), `4,351% → 4,178%` (`−0,173` đ.% Zone 2) và `5,615% → 4,744%` (**`−0,871` đ.% Zone 3**).

### 5.2. Chốt lựa chọn mô hình trên Validation trước khi mở tập Test

Áp dụng đúng quy tắc ưu tiên mô hình nhanh hơn khi chênh lệch CV MAPE nhỏ hơn $0{,}1$ điểm % trên Bảng 5 (trước khi mở khóa tập Test):
- **Zone 1:** `ridge_cd3` (2,907%, 1,23s) chỉ thấp hơn `ridge_cd2` (2,927%, 1,15s) `0,020` đ.% (`< 0,1` đ.%), còn `svr_cd2` (2,974%, 89,02s) có CV MAPE cao hơn và chậm gấp **77 lần** → chốt **`ridge_cd2`**.
- **Zone 2:** `svr_cd2` (3,941%, 84,24s) chỉ thấp hơn `ridge_cd2` (3,943%, 1,11s) đúng `0,002` đ.% (`< 0,1` đ.%) nhưng chậm gấp **76 lần** → chốt **`ridge_cd2`**.
- **Zone 3:** `svr_cd2` (4,655%, 73,72s) chỉ thấp hơn `ridge_cd2` (4,718%, 1,12s) `0,063` đ.% (`< 0,1` đ.%) nhưng chậm gấp **66 lần** → chốt **`ridge_cd2`**.

Như vậy, trên cả 3 khu vực, quyết định lựa chọn trên Validation trước khi mở tập Test vẫn thống nhất chọn **`ridge_cd2`**. Đối chiếu sang kết quả tập Test ở Mục 6.1 cho thấy sự đánh đổi tốc độ – độ chính xác rất rõ nét giữa cả 3 họ mô hình: trên pha refit toàn bộ tập phát triển và suy luận tập Test (`selection_9modes.json`), `ridge_cd2` chỉ mất ~`0,43–0,45s`/vùng (`0,44s` Zone 1; `0,43s` Zone 2; `0,45s` Zone 3), nhanh hơn khoảng **90 lần** so với `rf_cd2` bản 200 cây (~`39,64–40,88s`/vùng) và khoảng **100–120 lần** so với `svr_cd2` (~`44,15–51,90s`/vùng). Về độ chính xác, `svr_cd2` đạt MAPE nhỉnh nhất tại Zone 1 (`2,536%` vs `2,597%`) và Zone 2 (`3,180%` vs `3,232%`), `ridge_cd2` đạt **MAE thấp nhất tại Zone 3 (`649,68` vs `654,83` kW)** và **RMSE thấp nhất tại Zone 1 (`1.031,26` vs `1.044,09` kW)**, trong khi `rf_cd2` dù đã nâng lên 200 cây (~`40s`/vùng) vẫn kém chính xác hơn cả hai mô hình còn lại trên cả 3 vùng.

---

## 6. Đánh giá trên tập Test độc lập và phân tích sâu

Sau khi khóa toàn bộ siêu tham số trên Validation, mỗi cấu hình được huấn luyện lại một lần duy nhất trên toàn bộ tập phát triển (`01/01 00:00 → 18/10 03:00`, bảo toàn embargo $\ge 24\text{h}$) và chấm điểm một lần duy nhất trên tập Test (`19/10 04:00 → 30/12 23:00`). Riêng đối với `Random Forest`, để tránh phương sai lớn của 24 cây và so sánh công bằng với `Ridge` và `SVR`, lần huấn luyện cuối cùng trên tập phát triển nâng số cây từ `n_estimators=24` (khi quét CV) lên **`n_estimators=200`** (thời gian refit và suy luận Test ~`40s`/vùng ở CĐ2, tương đương nhóm `SVR`, giữ nguyên `max_depth`, `min_samples_leaf`, `max_features=0.7`, `max_samples=0.8` đã chốt trên Validation). Cả 3 khu vực đạt đúng **41.376 cặp giờ chung** (**1.724 cửa sổ** đủ 24 giờ, **coverage = 98,63%**).

### Định nghĩa các độ đo đánh giá

Với $N$ cặp dự báo – thực đo $(\hat{y}_i, y_i)$ trên các cửa sổ đủ 24 giờ và $W$ cửa sổ phát hành $w \in \{1,\dots,W\}$:

$$\text{MAE} = \frac{1}{N}\sum_{i=1}^{N} |\hat{y}_i - y_i|, \qquad \text{RMSE} = \sqrt{\frac{1}{N}\sum_{i=1}^{N} (\hat{y}_i - y_i)^2}, \qquad \text{MAPE} = \frac{100\%}{N}\sum_{i=1}^{N}\left|\frac{\hat{y}_i - y_i}{y_i}\right| \; (y_i \neq 0)$$

- **Sai lệch có dấu (*Mean Signed Error*):** $\frac{1}{N}\sum_{i=1}^{N} (\hat{y}_i - y_i)$ — giá trị **dương (+)** biểu thị mô hình dự báo **thừa** so với thực tế, giá trị **âm (−)** biểu thị dự báo **thiếu**.
- **Tỉ lệ thiếu (*Under-prediction Rate*):** $\frac{100\%}{N}\sum_{i=1}^{N} \mathbb{I}(\hat{y}_i < y_i)$ — phần trăm số giờ mà giá trị dự báo thấp hơn tải thực đo.
- **Peak MAE và Peak Timing Error:** Với mỗi cửa sổ 24 giờ thứ $w$, gọi $h^*_w = \arg\max_{h \in 1..24} y_{w,h}$ là giờ đỉnh thực đo và $\hat{h}^*_w = \arg\max_{h \in 1..24} \hat{y}_{w,h}$ là giờ đỉnh dự báo:

$$\text{Peak MAE} = \frac{1}{W}\sum_{w=1}^{W} |\hat{y}_{w,h^*_w} - y_{w,h^*_w}|, \qquad \text{Peak Timing Error} = \frac{1}{W}\sum_{w=1}^{W} |\hat{h}^*_w - h^*_w|$$

### 6.1. Kết quả tổng thể 9 cấu hình trên tập Test (Zone 1, Zone 2, Zone 3)

**Bảng 6: So sánh hiệu năng tổng thể trên tập Test ($N = 41.376$, Coverage = 98,63%)**

| Vùng | Cấu hình / Đối chứng | MAE (kW) | RMSE (kW) | MAPE (%) | Sai lệch có dấu (kW) | Tỉ lệ thiếu (%) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| **Zone 1** | `ridge_cd1` | 948,56 | 1.232,30 | 3,386 | +616,19 | 22,8 |
| **Zone 1** | `ridge_cd2` | 741,59 | **1.031,26** | 2,597 | +356,38 | 31,3 |
| **Zone 1** | `ridge_cd3` | 764,54 | 1.056,48 | 2,659 | +384,67 | 30,8 |
| **Zone 1** | `rf_cd1` | 981,93 | 1.311,45 | 3,477 | +613,27 | 27,5 |
| **Zone 1** | `rf_cd2` | 793,76 | 1.136,49 | 2,775 | +294,33 | 38,6 |
| **Zone 1** | `rf_cd3` | 789,70 | 1.126,19 | 2,767 | +286,96 | 38,6 |
| **Zone 1** | `svr_cd1` | 1.530,04 | 1.953,82 | 5,337 | +1.326,35 | 16,4 |
| **Zone 1** | **`svr_cd2`** | **726,12** | 1.044,09 | **2,536** | +257,30 | 38,2 |
| **Zone 1** | `svr_cd3` | 745,71 | 1.063,25 | 2,608 | +266,02 | 38,0 |
| **Zone 1** | `day_prior` *(đối chứng)* | 1.000,02 | 1.482,68 | 3,461 | +69,92 | 45,5 |
| **Zone 1** | `week_prior` *(đối chứng)* | 1.114,41 | 1.556,00 | 3,851 | +454,13 | 40,1 |
| **Zone 2** | `ridge_cd1` | 864,48 | 1.179,51 | 3,819 | −318,45 | 61,9 |
| **Zone 2** | `ridge_cd2` | 730,56 | 1.025,49 | 3,232 | −159,42 | 58,5 |
| **Zone 2** | `ridge_cd3` | 813,92 | 1.102,01 | 3,521 | −399,19 | 68,1 |
| **Zone 2** | `rf_cd1` | 885,55 | 1.240,46 | 3,821 | −308,34 | 61,2 |
| **Zone 2** | `rf_cd2` | 767,73 | 1.101,29 | 3,423 | −88,70 | 55,7 |
| **Zone 2** | `rf_cd3` | 786,45 | 1.117,92 | 3,487 | −163,12 | 58,5 |
| **Zone 2** | `svr_cd1` | 1.516,25 | 1.899,73 | 6,363 | −1.323,24 | 84,8 |
| **Zone 2** | **`svr_cd2`** | **715,26** | **1.021,08** | **3,180** | −119,18 | 57,2 |
| **Zone 2** | `svr_cd3` | 791,98 | 1.096,64 | 3,499 | −271,50 | 63,8 |
| **Zone 2** | `day_prior` *(đối chứng)* | 1.182,04 | 1.773,20 | 5,378 | −35,86 | 50,2 |
| **Zone 2** | `week_prior` *(đối chứng)* | 1.096,44 | 1.568,36 | 4,809 | −280,03 | 55,1 |
| **Zone 3** | `ridge_cd1` | 652,86 | **1.128,68** | **5,408** | −78,47 | 57,0 |
| **Zone 3** | **`ridge_cd2`** | **649,68** | 1.139,63 | 5,417 | +75,77 | 46,2 |
| **Zone 3** | `ridge_cd3` | 656,77 | 1.138,17 | 5,470 | +61,09 | 47,5 |
| **Zone 3** | `rf_cd1` | 909,45 | 1.353,77 | 8,374 | +393,05 | 31,7 |
| **Zone 3** | `rf_cd2` | 689,78 | 1.167,44 | 5,827 | +140,13 | 40,7 |
| **Zone 3** | `rf_cd3` | 681,90 | 1.170,36 | 5,746 | +133,32 | 41,5 |
| **Zone 3** | `svr_cd1` | 1.410,01 | 1.742,22 | 12,571 | +1.046,98 | 16,1 |
| **Zone 3** | `svr_cd2` | 654,83 | 1.174,20 | 5,456 | +52,67 | 47,2 |
| **Zone 3** | `svr_cd3` | 660,07 | 1.160,97 | 5,522 | +85,72 | 44,4 |
| **Zone 3** | `day_prior` *(đối chứng)* | 683,46 | 1.229,27 | 5,697 | +33,66 | 50,3 |
| **Zone 3** | `week_prior` *(đối chứng)* | 1.200,25 | 1.972,81 | 9,997 | +210,08 | 41,5 |

**Nhận xét và lý giải cơ chế từ CĐ1 → CĐ2:**
- **Bước nhảy tổng thể & lý do `SVR` hưởng lợi mạnh nhất:** Ở CĐ1 (thô), `rf_cd1` (3,477% Z1, 8,374% Z3) và đặc biệt `svr_cd1` (5,337% Z1, 6,363% Z2, 12,571% Z3) đều thua đối chứng `day_prior`. Khi chuyển sang CĐ2 (đồng thời mở rộng lưới tìm kiếm SVR về $C < 1{,}0$, $\epsilon > 0{,}1$), cả 3 họ mô hình đều cắt giảm sai số sâu và vượt `day_prior` ở Zone 1 và Zone 2 (Zone 1: SVR **2,536%**, Ridge 2,597%, RF 2,775% vs `day_prior` 3,461%; Zone 2: SVR **3,180%**, Ridge 3,232%, RF 3,423% vs `day_prior` 5,378%); tại Zone 3, SVR giảm tới **7,12 điểm %** xuống **5,456%** (vượt `day_prior` **5,697%** cả về MAPE lẫn MAE), RF giảm **2,55 điểm %** xuống **5,827%**, còn `ridge_cd2` đạt **MAE thấp nhất 649,68 kW**. Việc tháo bỏ giới hạn biên `C=1,0` giúp SVR phát huy trọn vẹn năng lực tổng quát hóa trong khung phần dư: thay vì bị overfit vào nhiễu ở $C=1{,}0$, điều chuẩn $C=0{,}1\text{–}0{,}3$ và biên $\epsilon=0{,}2$ giúp `svr_cd2` vươn lên đứng đầu về MAPE và MAE trên cả Zone 1 và Zone 2. Trong khi đó, nâng `Random Forest` lên `200` cây ở lần huấn luyện cuối giúp giảm `0,025–0,111` đ.% so với bản 24 cây nhưng vẫn xếp sau `Ridge` và `SVR` ở CĐ2 trên cả 3 vùng.

**Phân tích các bất thường tại Zone 3:**
- *Vì sao MAPE Zone 3 (~5,4%) gấp đôi Zone 1 (~2,6%) dù MAE thấp hơn (649,68 vs 741,59)?* Nguyên nhân đến từ hai yếu tố: (i) mẫu số tải nền $y_i$ của Zone 3 nhỏ hơn nhiều so với Zone 1 (ở Bảng 2, giá trị nhỏ nhất của Zone 3 là 5.935,2 so với 13.895,7 của Zone 1; trung vị 16.415,1 so với 32.265,9), nên cùng một sai số tuyệt đối $\sim 650$ đơn vị sẽ tạo sai số phần trăm lớn gấp đôi; và (ii) các mô hình đều tối ưu hàm mất mát theo thang kW tuyệt đối ($L_2$/MSE ở `Ridge`/`Random Forest` và $\epsilon$-insensitive dạng $L_1$ ở `SVR`) chứ không tối ưu trực tiếp MAPE.
- *Vì sao `ridge_cd1` (5,408%) có MAPE ngang/nhỉnh nhẹ `ridge_cd2` (5,417%) ở Zone 3?* Kết quả này khớp trực tiếp với phát hiện EDA ở Mục 3.1: khác với Zone 1 (−4,8%) và Zone 2 (−9,7%), **Zone 3 không có hiệu ứng giảm tải Chủ nhật (+0,7%)**, nên 46 cột tương tác Chủ nhật/Thứ 2 × giờ của `ridge_cd2` không phát huy lợi thế định hình lại đường cong cuối tuần như ở hai vùng đầu. Dù vậy, `ridge_cd2` vẫn đạt **MAE thấp nhất ở Zone 3 (649,68 vs 652,86)** và giữ tỉ lệ thiếu cân bằng hơn nhiều so với `ridge_cd1` (46,2% vs 57,0%).

**Lưu ý về ý nghĩa thống kê đối với các chênh lệch sát nút:** Tại các cặp so sánh có khoảng cách MAPE trên tập Test chỉ khoảng `0,01–0,06` điểm % — như Zone 1 (`svr_cd2` 2,536% vs `ridge_cd2` 2,597%), Zone 2 (`svr_cd2` 3,180% vs `ridge_cd2` 3,232%) hay Zone 3 (`ridge_cd1` 5,408% vs `ridge_cd2` 5,417%) — các cửa sổ trượt 24 giờ có sự chồng lấp và tự tương quan theo thời gian nên chưa đủ cơ sở để khẳng định sự vượt trội có ý nghĩa thống kê nếu chưa thực hiện kiểm định Diebold–Mariano (với ước lượng phương sai HAC/Newey–West) hoặc block bootstrap theo ngày. Do đó, nhóm diễn giải các chênh lệch `0,01–0,06` đ.% này ở mức **tương đương thực nghiệm** và ưu tiên lựa chọn `ridge_cd2` dựa trên lợi thế vượt trội rõ rệt về tốc độ huấn luyện (~100 lần nhanh hơn `svr_cd2`) và tính ổn định vận hành.

### 6.2. Diễn biến sai số theo bước dự báo ($h = 1 \dots 24$) trên Zone 1

**Bảng 7: MAPE (%) theo các bước dự báo tiêu biểu trên tập Test Zone 1**

| Cấu hình / Đối chứng | $h=1$ | $h=6$ | $h=12$ | $h=18$ | $h=24$ |
| :--- | ---: | ---: | ---: | ---: | ---: |
| `ridge_cd1` | 1,742 | 3,217 | 3,731 | 3,783 | 3,362 |
| **`ridge_cd2`** | **1,632** | **2,474** | 2,636 | 2,831 | 2,844 |
| `ridge_cd3` | 1,636 | 2,546 | 2,624 | 2,961 | 2,958 |
| `rf_cd1` | 2,580 | 3,194 | 3,655 | 3,769 | 3,125 |
| `rf_cd2` | 1,770 | 2,775 | 2,990 | 2,919 | 2,754 |
| `rf_cd3` | 1,779 | 2,751 | 2,959 | 2,925 | 2,759 |
| `svr_cd1` | 1,979 | 4,688 | 6,023 | 6,833 | 5,698 |
| **`svr_cd2`** | 1,754 | 2,534 | **2,586** | **2,656** | **2,694** |
| `svr_cd3` | 1,804 | 2,684 | 2,654 | 2,703 | 2,706 |
| `day_prior` *(đối chứng)* | 3,454 | 3,453 | 3,463 | 3,469 | 3,469 |
| `week_prior` *(đối chứng)* | 3,859 | 3,851 | 3,848 | 3,852 | 3,847 |

Ở CĐ1, `ridge_cd1` chỉ vượt `day_prior` ở tầm ngắn ($h=1\text{–}6$) rồi tụt lại ở $h=12\text{–}18$ (`3,731%–3,783%` vs `3,463%–3,469%`); sang CĐ2, cả `ridge_cd2`, `svr_cd2` và `rf_cd2` đều thắng `day_prior` trên trọn 24 bước (`ridge_cd2` dẫn đầu ở tầm gần $h=1\text{–}6$ với **1,632%–2,474%**, còn `svr_cd2` vượt lên dẫn đầu ở tầm xa $h=12\text{–}24$ với **2,586%–2,694%**). Đáng chú ý, đường cong sai số của nhiều cấu hình không tăng đơn điệu mà tạo đỉnh quanh $h=12\text{–}18$ rồi giảm nhẹ ở $h=24$ (ví dụ `ridge_cd1` từ `3,783%` xuống `3,362%`, `rf_cd2` từ `2,990%` xuống `2,754%`). Hiện tượng này bắt nguồn từ cấu trúc hai nguồn tín hiệu của phụ tải: ở $h$ nhỏ, mô hình bám sát quán tính tức thời từ `load_now`; ở $h=12\text{–}18$, giờ đích lệch pha mạnh nhất so với thời điểm phát hành $T$ nên mất quán tính ngắn hạn; còn tại $h=24$, giờ đích quay lại trùng pha chu kỳ ngày với $T$ (`load_now` lúc này chính là tải cùng giờ hôm trước). Việc sai số nhanh chóng bão hòa sau $h=12$ thay vì phân kỳ tăng dần cũng phù hợp với đặc tính không truyền ngược sai số của chiến lược huấn luyện trực tiếp 24 mô hình độc lập.

### 6.3. Thí nghiệm tác động thời tiết (CĐ3 vs CĐ2)

**Bảng 8: Chênh lệch hiệu năng khi thêm thời tiết $T-1\text{h}$ (CĐ3 trừ CĐ2) trên tập Test**

| Vùng | Họ mô hình | CĐ2 MAPE (%) | CĐ3 MAPE (%) | $\Delta$ MAPE (đ.%) | CĐ2 MAE → CĐ3 MAE (kW) | $\Delta$ MAE (kW) |
| :--- | :--- | ---: | ---: | ---: | :---: | ---: |
| **Zone 1** | `ridge` | 2,597 | 2,659 | +0,062 | 741,59 → 764,54 | +22,95 |
| **Zone 1** | `random_forest` | 2,775 | 2,767 | **−0,008** | 793,76 → 789,70 | **−4,06** |
| **Zone 1** | `svr` | 2,536 | 2,608 | +0,072 | 726,12 → 745,71 | +19,59 |
| **Zone 2** | `ridge` | 3,232 | 3,521 | +0,289 | 730,56 → 813,92 | +83,36 |
| **Zone 2** | `random_forest` | 3,423 | 3,487 | +0,064 | 767,73 → 786,45 | +18,72 |
| **Zone 2** | `svr` | 3,180 | 3,499 | +0,319 | 715,26 → 791,98 | +76,72 |
| **Zone 3** | `ridge` | 5,417 | 5,470 | +0,053 | 649,68 → 656,77 | +7,09 |
| **Zone 3** | `random_forest` | 5,827 | **5,746** | **−0,081** | 689,78 → 681,90 | **−7,88** |
| **Zone 3** | `svr` | 5,456 | 5,522 | +0,065 | 654,83 → 660,07 | +5,24 |

**Giải thích khoa học:** Trên bình quân toàn tập Test, bổ sung thời tiết quan sát tại $T-1\text{h}$ vào mô hình phần dư làm tăng nhẹ MAPE từ $+0{,}053$ đến $+0{,}319$ điểm % ở `Ridge` và `SVR` (cùng `RF` Zone 2), trong khi `rf_cd3` giảm nhẹ ở Zone 1 (**−0,008** đ.%) và Zone 3 (**−0,081** đ.%). Lý do là **chênh lệch tải giữa hai ngày liên tiếp $\Delta y_{T+h}$ phụ thuộc vào sự thay đổi thời tiết tại đúng $T+h$ so với $T+h-24$**, trong khi hệ thống tuân thủ nghiêm ngặt không rò rỉ tương lai nên chỉ có 1 mốc thời tiết tĩnh tại $T-1\text{h}$. Hơn nữa, trong khung học phần dư, các biến `temperature_lag1h` và bản lề `cooling_deg` tại $T-1\text{h}$ mới chỉ phản ánh mức nhiệt tuyệt đối tại một thời điểm duy nhất $T-1\text{h}$, chưa biểu diễn trực tiếp biến hiệu thời tiết giữa 2 ngày ($\Delta\text{Temp} = \text{Temp}_{T-1} - \text{Temp}_{T-25}$) hay nhiệt độ dự báo tại đúng $T+h$. Đáng chú ý là sự tương phản theo bản chất thuật toán: `SVR` chịu phạt lớn nhất ở Zone 2 (`+0,319` đ.%, còn Zone 1/3 chỉ `+0,065–+0,072` đ.% sau khi điều chỉnh $C=0{,}1\text{–}0{,}3$) vì 4 chiều thời tiết tĩnh làm loãng khoảng cách Euclid trong kernel RBF, còn `Random Forest` gần như miễn nhiễm (`−0,081` đến `+0,064` đ.%) do cây quyết định chủ động bỏ qua các nhánh chia kém hữu ích. Tuy nhiên, ở các ngày có cú nhảy tải lớn giữa 2 ngày liên tiếp (Mục 6.4 dưới đây), biến thời tiết trong `ridge_cd3` lại phát huy tác dụng giảm sai số rõ rệt.

### 6.4. Giờ đỉnh, giờ tăng tải mạnh và Stress-test 3 kiểu biến động mạnh

Khi hai ngày liên tiếp bình thường và giống hệt nhau, cách "không dùng mô hình" (`day_prior` – copy hôm trước) ăn may vì bản thân ngày hôm sau không đổi. Nhưng đúng những lúc hệ thống điện cần dự báo nhất — khi phụ tải đổi chế độ đột ngột (Chủ nhật → Thứ 2), tăng sốc nhiều nghìn đơn vị trong 1 giờ, hoặc cả hai mốc đối chứng lịch sử đều sụp đổ — cách copy hôm trước bị hụt rất nặng.

**Bảng 9: Đánh giá giờ đỉnh 24h và giờ tăng tải mạnh $\ge Q_{95}$ trên tập Test 3 vùng**

*(Ghi chú: Ngưỡng tăng tải mạnh dương $Q_{95}$ dùng cho Bảng 9 và Stress-test Kiểu 3a, cũng như ngưỡng biến động 1 giờ $Q_{90}(|\Delta y_{1\text{h}}|)$ dùng cho Kiểu 3b, đều được tính **duy nhất trên tập Train** `01/01 00:00 → 18/10 03:00` với kiểm định `target_time < eval_start`, hoàn toàn không sử dụng dữ liệu Test.)*

| Vùng | Cấu hình / Đối chứng | Đỉnh 24h MAE (kW) | Đỉnh: Tỉ lệ thiếu (%) | Đỉnh: Lệch giờ (h) | Tăng mạnh Q95 MAE (kW) |
| :--- | :--- | ---: | :---: | :---: | ---: |
| **Zone 1** | `ridge_cd1` | 837,99 | 33,2 | **1,03** | 1.331,43 |
| **Zone 1** | **`ridge_cd2`** | **741,48** | 64,6 | 1,42 | **985,83** |
| **Zone 1** | `svr_cd2` | 783,71 | 63,5 | 1,23 | 1.033,67 |
| **Zone 1** | `rf_cd2` | 847,17 | 62,8 | 1,25 | 1.124,41 |
| **Zone 1** | `day_prior` *(đối chứng)* | 1.094,46 | 55,5 | 1,60 | 1.784,92 |
| **Zone 2** | `ridge_cd2` | 1.108,29 | 82,5 | 1,42 | 1.144,16 |
| **Zone 2** | `rf_cd2` | 1.013,64 | 69,5 | 1,41 | 1.069,08 |
| **Zone 2** | **`svr_cd2`** | **952,66** | **68,4** | **1,12** | **999,33** |
| **Zone 2** | `day_prior` *(đối chứng)* | 1.305,86 | 50,9 | 1,60 | 1.508,46 |
| **Zone 3** | **`ridge_cd2`** | **663,20** | **58,7** | **1,89** | **2.387,30** |
| **Zone 3** | `svr_cd3` | 668,41 | 63,7 | 1,94 | 2.488,36 |
| **Zone 3** | `day_prior` *(đối chứng)* | 678,96 | 69,8 | 2,22 | 2.648,66 |

**Diễn giải nghịch lý dự báo đỉnh (What – Why – So what):** Dù `ridge_cd2` và `svr_cd2` cắt giảm mạnh sai số giờ đỉnh và giờ tăng tải mạnh $\ge Q_{95}$ so với `day_prior` (ví dụ tại Zone 1 giảm Peak MAE từ `1.094,46` xuống `741,48` và Ramp Q95 MAE từ `1.784,92` xuống `985,83`), tỉ lệ dự báo thiếu tại giờ đỉnh lại rất cao ở cả Zone 1 (`62,8%–64,6%` dù tổng thể chỉ thiếu `31,3%–38,6%`) và Zone 2 (`68,4%–82,5%`). Nguyên nhân khác nhau theo cơ chế hàm mất mát của từng họ mô hình: ở **`ridge_cd2`** (và **`rf_cd2`**), hàm mất mát bình phương ($L_2$/MSE) kéo dự báo về kỳ vọng có điều kiện và **làm phẳng các điểm cực trị đỉnh**; trong khi đó, **`svr_cd2`** tối ưu hàm mất mát $\epsilon$-insensitive tuyến tính (dạng $L_1$), nên hiện tượng hụt đỉnh bắt nguồn từ **tính đối xứng của hàm mất mát** kết hợp với **điều chuẩn mạnh ($C = 0{,}1\text{–}0{,}3$)** và **ống dung sai rộng ($\epsilon = 0{,}2$)** làm phẳng các cực trị hiếm. Đây là cơ sở trực tiếp để đề xuất thử nghiệm hàm mất mát bất đối xứng hoặc Quantile Regression ở Mục 7.3.

Để chứng minh khách quan trên toàn tập Test (không chọn lọc ca đẹp), Bảng 10 trình bày phép **Stress-test 3 kiểu chênh lệch mạnh**:
1. **Chênh lệch cao giữa 2 ngày liên tiếp:** Các giờ đích có $|y - y_{\text{day\_prior}}| / y > 8\%$.
2. **Chênh lệch kép (Double Baseline Fail):** Các giờ đích mà **cả** `day_prior` **lẫn** `week_prior` **đều** sai lệch $> 8\%$.
3. **Biến động 1 giờ mạnh:** Gồm giờ tăng sốc dương $\Delta y_{1\text{h}} \ge Q_{95}$ (ngưỡng phân vị 95% các bước tăng dương chỉ tính trên tập Train) và Top 10% biến động 1 giờ lớn nhất ($|\Delta y_{1\text{h}}| \ge Q_{90}(|\Delta y_{1\text{h}}|)$ cũng chỉ tính trên tập Train).

**Bảng 10: Kết quả Stress-test 3 kiểu biến động mạnh trên tập Test — MAPE (%)**

| Vùng | Cấu hình / Đối chứng | Kiểu 1: Chênh ngày $>8\%$ | Kiểu 2: Chênh lệch kép (cả 2 baseline $>8\%$) | Kiểu 3a: Tăng sốc $\ge Q_{95}$ | Kiểu 3b: Top 10% biến động 1h |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Zone 1** | *Quy mô mẫu* | *201 giờ (4.782 cặp)* | *50 giờ (1.200 cặp)* | *19 giờ (446 cặp)* | *85 giờ (2.007 cặp)* |
| **Zone 1** | `ridge_cd1` | 7,214 | 10,340 | 3,261 | 2,620 |
| **Zone 1** | `ridge_cd2` | 4,891 | 8,231 | **2,366** | **2,097** |
| **Zone 1** | **`ridge_cd3`** | **4,663** | **7,956** | 2,413 | 2,302 |
| **Zone 1** | `rf_cd2` / `rf_cd3` | 5,455 / 5,412 | 8,275 / 8,140 | 2,713 / 2,775 | 2,270 / 2,295 |
| **Zone 1** | `svr_cd2` / `svr_cd3` | 5,365 / 5,528 | 8,274 / 8,362 | 2,496 / 2,580 | **2,085** / 2,152 |
| **Zone 1** | `day_prior` *(đối chứng)* | **12,303** | **13,945** | **4,347** | **3,215** |
| **Zone 1** | `week_prior` *(đối chứng)* | 5,691 | 11,914 | 5,165 | 3,226 |
| **Zone 2** | *Quy mô mẫu* | *363 giờ (8.663 cặp)* | *107 giờ (2.552 cặp)* | *72 giờ (1.700 cặp)* | *252 giờ (6.014 cặp)* |
| **Zone 2** | `ridge_cd1` | 7,339 | 9,697 | 3,350 | 3,460 |
| **Zone 2** | `ridge_cd2` | 5,877 | 9,590 | 3,506 | 3,433 |
| **Zone 2** | **`ridge_cd3`** | **5,571** | **8,874** | 4,659 | 3,799 |
| **Zone 2** | `rf_cd2` / `rf_cd3` | 6,776 / 6,834 | 9,773 / 9,703 | 3,319 / 3,515 | 3,331 / 3,340 |
| **Zone 2** | `svr_cd2` / `svr_cd3` | 5,971 / 6,726 | 9,216 / 9,185 | **3,101** / 3,366 | **3,098** / 3,292 |
| **Zone 2** | `day_prior` *(đối chứng)* | **15,801** | **15,883** | **4,773** | **4,120** |
| **Zone 2** | `week_prior` *(đối chứng)* | 6,528 | 14,027 | 4,101 | 4,273 |
| **Zone 3** | *Quy mô mẫu* | *347 giờ (8.211 cặp)* | *203 giờ (4.869 cặp)* | *5 giờ (110 cặp)* | *66 giờ (1.556 cặp)* |
| **Zone 3** | `ridge_cd1` | **14,224** | **16,597** | 10,096 | 5,773 |
| **Zone 3** | `ridge_cd2` / `ridge_cd3` | 14,791 / 14,502 | 16,958 / 16,681 | 10,108 / **10,075** | **5,750** / 5,782 |
| **Zone 3** | `rf_cd2` / `rf_cd3` | 15,657 / 15,772 | 17,598 / 17,709 | 10,363 / 10,463 | 5,860 / 5,910 |
| **Zone 3** | `svr_cd2` / `svr_cd3` | 15,989 / 15,581 | 18,101 / 17,846 | 10,749 / 10,480 | 5,851 / 5,903 |
| **Zone 3** | `day_prior` *(đối chứng)* | **17,253** | **19,119** | **11,199** | **6,077** |
| **Zone 3** | `week_prior` *(đối chứng)* | 15,617 | 23,625 | 9,512 | 9,462 |

**Phát hiện quan trọng từ Stress-test:**
- **Chiến thắng tuyệt đối trước đối chứng ngây thơ khi biến động mạnh:** Ở Zone 1 kiểu 1, `day_prior` sai tới **12,303%** nhưng `ridge_cd3` chỉ còn **4,663%** (giảm **62%** sai số). Ở Zone 2 kiểu 1, `day_prior` sai **15,801%** trong khi `ridge_cd3` chỉ **5,571%** (giảm gần **3 lần**). Ở ca **chênh lệch kép** (Kiểu 2 — cả hôm trước lẫn tuần trước đều lệch $>8\%$), `ridge_cd3` ở cả Zone 1 (**7,956%** vs 13,945%/11,914%) lẫn Zone 2 (**8,874%** vs 15,883%/14,027%) vẫn giữ vững độ ổn định vượt trội.
- **Vai trò thật của thời tiết khi đổi chế độ:** Dù `ridge_cd3` nhỉnh hơn `ridge_cd2` một chút trên trung bình toàn tập Test, **trong cả Kiểu 1 lẫn Kiểu 2 trên toàn bộ 3 vùng, `ridge_cd3` đều vượt `ridge_cd2`** (Zone 1: `4,663%` vs `4,891%` và `7,956%` vs `8,231%`; Zone 2: `5,571%` vs `5,877%` và `8,874%` vs `9,590%`; Zone 3: `14,502%` vs `14,791%` và `16,681%` vs `16,958%`). Điều này chứng minh thời tiết quan sát tại $T-1\text{h}$ có giá trị thực tế rõ rệt ở những ngày phụ tải chuyển chế độ đột ngột.
- **Lưu ý cỡ mẫu nhỏ tại Zone 3 Kiểu 3a ($n=5$ giờ đích):** Ở lát cắt tăng sốc $\ge Q_{95}$ của Zone 3 chỉ xuất hiện đúng **5 giờ đích độc lập** (110 cặp dự báo–thực đo), nơi `week_prior` tình cờ đạt `9,512%` nhỉnh hơn các mô hình (`~10,08%–10,11%`). Cỡ mẫu quá nhỏ khiến phương sai thống kê cao và không đại diện cho xu hướng chung (ngay tại Kiểu 3b với 66 giờ đích, các mô hình vẫn vượt `week_prior` tới hơn 3,5 điểm %: `5,750%` vs `9,462%`).

### 6.5. Kiểm chứng nhân quả và giao diện Demo 24 giờ

![Minh họa dự báo 24 giờ so với thực đo và đối chứng ngày trước trên tập Test Zone 1](demo.png)
*Hình 5: Minh họa giao diện Demo dự báo 24 giờ (Streamlit `app/tetouan_demo.py`).*

Hệ thống đã qua kiểm định bất biến tương lai (`future_mutation_invariant = True` trên đủ 24/24 bước khi thay đổi toàn bộ dữ liệu sau giờ phát hành) và kiểm chứng sai số nạp lại mô hình `.joblib` nhỏ hơn $10^{-10}$; đồng thời toàn bộ bộ chuẩn hóa `StandardScaler` trong `sklearn.pipeline.Pipeline` và các ngưỡng sự kiện ($Q_{95}, Q_{90}$) đều chỉ fit/tính trên tập Train của từng fold. Giao diện trực quan hóa 24 giờ trên Streamlit (`app/tetouan_demo.py`) đã tích hợp đầy đủ **9 cấu hình (3 mô hình × 3 chế độ)**: cho phép chọn 1 cấu hình chính (mặc định `ridge_cd2`), vẽ chồng thêm tùy ý các cấu hình còn lại để so sánh trực tiếp CĐ1/CĐ2/CĐ3 cùng `day_prior`, `week_prior`, đồng thời trình bày kết quả tổng thể, ablation Validation, đồ thị horizon 1..24 và bảng Stress-test 3 kiểu trên từng khu vực.

---

## 7. Kết luận, hạn chế và hướng phát triển

### 7.1. Kết luận chính

1. **Thiết kế đặc trưng chuyên biệt theo họ mô hình kết hợp học phần dư ($\Delta y = y_{T+h} - y_{T+h-24}$) tạo bước nhảy chất lượng quyết định:** Từ **CĐ1 → CĐ2**, mọi họ mô hình đều giảm sai số mạnh và đánh bại các đối chứng ngây thơ (`day_prior`, `week_prior`): tại Zone 1, `svr_cd2` đạt **2,536%** và `ridge_cd2` đạt **2,597%** (giảm 0,86–0,93 đ.% so với `day_prior`); tại Zone 2, `svr_cd2` đạt **3,180%** và `ridge_cd2` đạt **3,232%** (giảm ~2,2 đ.% so với `day_prior`); tại Zone 3, `svr_cd2` giảm từ 12,571% xuống **5,456%** (vượt `day_prior` 5,697%), còn `ridge_cd2` đạt MAE thấp nhất (**649,68 kW**).
2. **Làm rõ bản chất tác động của thời tiết trễ 1h (CĐ2 vs CĐ3):** Khi không dùng dự báo thời tiết tương lai, biến thời tiết tại $T-1\text{h}$ không làm giảm sai số trung bình toàn mùa ở `Ridge` và `SVR` (tăng nhẹ $+0{,}053\text{--}+0{,}319$ đ.%, trong khi `rf_cd3` giảm nhẹ `−0,008` đ.% ở Zone 1 và `−0,081` đ.% ở Zone 3), **nhưng lại giúp `Ridge` dự báo chính xác hơn hẳn vào các ngày biến động mạnh giữa hai ngày liên tiếp trên cả 3 vùng**.
3. **Khẳng định giá trị vận hành thực tiễn qua Stress-test:** Đúng ở những kịch bản đối chứng copy hôm trước sụp đổ (sai số 12,3%–19,1%), các mô hình CĐ2/CĐ3 giảm tới 50%–65% sai số, đặc biệt tại Zone 1 giờ tăng sốc $\ge Q_{95}$ (`ridge_cd2` chỉ **2,366%** so với `day_prior` **4,347%**).

### 7.2. Hạn chế

- **Dữ liệu chỉ kéo dài 1 năm (2017):** Mỗi mùa chỉ xuất hiện 1 lần, không thể học chu kỳ năm an toàn và buộc phải loại bỏ `year_sin/cos` cũng như các biến mức tải nền `load_mean24h/max24h` ở chế độ phần dư.
- **Thiếu dự báo thời tiết tương lai (NWP):** Chỉ dùng thời tiết tại $T-1\text{h}$ cho cả 24 bước khiến biến khí tượng mất tín hiệu biến thiên ở các bước xa $h=12..24$.
- **Zone 2 còn thiên lệch thiếu nhẹ ở đỉnh:** Dù đã cải thiện rất mạnh so với CĐ1, tỉ lệ dự báo thiếu tại đỉnh 24h ở Zone 2 vẫn còn 68,4%–82,5%.

### 7.3. Hướng phát triển

1. **Bổ sung biến hiệu thời tiết và dự báo thời tiết theo giờ đích (NWP) trên dữ liệu đa năm:** Tạo biến hiệu thời tiết nhân quả $\Delta\text{Temp} = \text{Temp}_{T-1} - \text{Temp}_{T-25}$ để đo trực tiếp mức thay đổi thời tiết giữa hai ngày, đồng thời tích hợp nhiệt độ/bức xạ dự báo tại đúng $T+h$ (cùng hiệu so với $T+h-24$) để biến khí tượng phát huy tối đa sức mạnh trong khung học phần dư.
2. **Thử nghiệm Gradient Boosting và hàm mất mát bất đối xứng:** Bên cạnh `Random Forest` đã được mở rộng lên `200` cây ở bản đánh giá Test để giảm phương sai, hướng tiếp theo là thử nghiệm Gradient Boosting (`LightGBM`/`HistGradientBoosting`) và Quantile Regression hoặc hàm mất mát bất đối xứng nhằm giảm thiên lệch thiếu tại giờ đỉnh ở Zone 2, đồng thời mở rộng kiểm chứng sang dữ liệu phụ tải đô thị Việt Nam khi được công bố mở.
3. **Triển khai suy luận trực tuyến thời gian thực:** Kết nối giao diện Demo với API dữ liệu khí tượng NWP và luồng đo SCADA/lưới phân phối theo giờ để phát hành dự báo trực tiếp cho 24 giờ tới thay vì chạy trên kho lưu trữ tĩnh của tập Test.

---

## Tài liệu tham khảo

1. **[1]** Salam, A., & El Hibaoui, A. (2018). *Power Consumption of Tetouan City* [Dataset]. UCI Machine Learning Repository (ID 849). DOI: `10.24432/C5B034`, Giấy phép: CC BY 4.0. URL: https://archive.ics.uci.edu/dataset/849/power+consumption+of+tetouan+city
2. **[2]** Salam, A., & El Hibaoui, A. (2018). *Comparison of Machine Learning Algorithms for the Power Consumption Prediction: Case Study of Tetouan City*. In *2018 6th International Renewable and Sustainable Energy Conference (IRSEC)*, IEEE, pp. 1–5. DOI: `10.1109/IRSEC.2018.8703007`.
3. **[3]** Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, É. (2011). *Scikit-learn: Machine Learning in Python*. *Journal of Machine Learning Research*, 12, 2825–2830.
4. **[4]** Công ty Vận hành Hệ thống điện và Thị trường điện Quốc gia (NSMO/A0). *Bản tin vận hành hệ thống điện quốc gia*. URL: https://www.nsmo.vn/HeThongDien (khảo sát nguồn phụ tải Việt Nam).
5. **[5]** Zippenfenig, P. (2023). *Open-Meteo Historical Weather API (ERA5 Reanalysis)*. Giấy phép: CC BY 4.0. URL: https://open-meteo.com/en/docs/historical-weather-api (khảo sát nguồn thời tiết theo giờ cho Hà Nội và TP.HCM).
6. **[6]** Meteostat. *Open Weather & Climate Data*. URL: https://meteostat.net/ (khảo sát nguồn dữ liệu khí tượng theo giờ).
