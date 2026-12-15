# BÁO CÁO ĐỒ ÁN MÔN HỌC IT3190
## DỰ BÁO PHỤ TẢI ĐIỆN ĐA BƯỚC 24 GIỜ KẾT HỢP THỜI TIẾT TẠI THÀNH PHỐ TETOUAN (ZONE 1, ZONE 2, ZONE 3)

*Kiểm toán dữ liệu 10 phút sang lưới giờ chuẩn `mean` (`closed='right', label='right'`), chia tập chuỗi thời gian có `embargo = 25h`, phân tích EDA & kiểm toán đặc trưng, thiết kế đặc trưng chuyên biệt theo họ mô hình, can thiệp biên Ramadan và tối ưu hóa hàm mất mát lai `Hybrid-Loss (L2 + L1)`*

---

**ĐẠI HỌC BÁCH KHOA HÀ NỘI**  
**TRƯỜNG CÔNG NGHỆ THÔNG TIN VÀ TRUYỀN THÔNG**  
*Môn học: Nhập môn Học máy và Khai phá dữ liệu (IT3190)*

**Giảng viên hướng dẫn:** Cô Nguyễn Thị Kim Anh

**Nhóm thực hiện:** Nhóm 3

*Hà Nội, tháng 12 năm 2026*

---

## Tóm tắt điều hành (Executive Summary)

Đồ án xây dựng một hệ thống dự báo phụ tải điện đa bước hoàn chỉnh cho **24 giờ tiếp theo** ($h = 1 \dots 24$) tại thành phố Tetouan (Maroc) đồng thời trên cả **3 khu vực phân phối (`zone_1`, `zone_2`, `zone_3`)**, tuân thủ tuyệt đối các ràng buộc nhân quả thực tế và quy trình đánh giá chống rò rỉ dữ liệu 2 pha: **tất cả khai phá, kiểm toán đặc trưng, nghiên cứu ablation và khóa chọn mô hình đều chỉ thực hiện trên 4-fold Expanding Window CV** (`Development`), sau đó mới **mở khóa đánh giá trên Holdout Test 60 ngày cuối**.

Xuất phát từ tệp SCADA 10 phút gốc của UCI ID 849 (**52.416** dòng, `01/01/2017 00:00` → `30/12/2017 23:50`), hệ thống chuẩn hóa sang **8.735 giờ liên tục** (`2017-01-01 01:00` → `2017-12-30 23:00`) bằng phép gom trung bình cộng `closed='right', label='right'` (chỉ giữ khung giờ đủ 6 mẫu), khắc phục lỗi khoảng trắng kép ở tên cột gốc và triển khai chia tập `4-fold Expanding Window CV × 30 ngày` + `Holdout Test 60 ngày` (`1.440` origins × `24h` = `34.560` cặp/zone) với khoảng đệm **`embargo = 25h`** $\ge 24\text{h}$.

Hành trình cải tiến khoa học qua **5 vòng thực nghiệm định lượng liên tiếp** cho thấy bước tiến rõ rệt và nhất quán từ CV đến Holdout:

1. **Vòng `v1` (Đặc trưng tại gốc $T$, dự báo mức tải trực tiếp $y_{T+h}$):** Mô hình tốt nhất (`base / random_forest`) chỉ đạt **`8.449%`** MAPE trên 4-fold CV (`Ridge` đạt `9.233%`), thua xa đối chứng ngây thơ `naive_24h` (**`4.763%`**).
2. **Kiểm toán Đặc trưng (`Feature Audit`) & Vòng `v2` (Target-aligned lags + Residual $\Delta y_{24\text{h}}$):** Kiểm toán phát hiện 2 nguyên nhân chí mạng của `v1`: (i) điểm mù giữa ngày $h=6..18$ khiến `|Spearman|` của `load_now` sụp từ `0.934` xuống `0.169–0.215`, và (ii) dịch chuyển mức tải mùa hè (`fold_1` Zone 3 có `17.61%` nhãn nằm ngoài miền Train). Bổ sung neo mục tiêu `target_load_lag24h/168h` kết hợp học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ kéo OOR% xuống `0.00%–0.42%` và đưa `v2_residual / base_v2 / ridge` xuống **`4.445%`** CV MAPE (lần đầu thắng `naive_24h`).
3. **Vòng `v3` (Chuyên biệt hóa theo họ mô hình + loại biến trượt + `XGBoost`):** Phân nhánh đặc trưng riêng cho Linear (`OneHot(target_hour)` + `cooling_deg_now`) và Tree (`target_hour` nguyên + `humidity_diff_24h` + `target_load_lag24_minus_168`), đồng thời loại bỏ cụm `load_roll24_mean/max/min` và `wind_speed`, giúp toàn bộ **8/8** cấu hình vượt `naive_24h`: `xgboost (v3_weather)` đạt **`3.997%`**, `ridge (v3_base)` đạt **`4.007%`** (RMSE thấp nhất `1,313.69 kW`) và **`ensemble_50_50`** giảm tiếp còn **`3.824%`** CV MAPE.
4. **Nghiên cứu Ablation 1 — Can thiệp biên Ramadan `S2`:** Đêm Ramadan 2017 (`27/05–26/06`) khiến tải `0h–3h` vọt `+39.95%` đến `+45.33%`. Chiến lược **`S2_exclude_boundaries_only`** (chỉ loại 6 ngày biên chuyển pha khỏi tập Train sau khi tính lag liên tục, cắt `3.2%` dòng Train) giúp `ensemble_50_50` hạ từ `3.824%` → **`3.661%`** trên CV (`-0.163 pp`) và hạ Holdout từ **`3.597%`** (`S0-L2`) → **`3.502%`** (`S2-L2`).
5. **Nghiên cứu Ablation 2 — Kiểm định Laplace MLE & `Hybrid-Loss (L2 + L1)`:** Phần dư $\Delta y_{24\text{h}}$ mang độ nhọn vượt chuẩn cao (*excess kurtosis* `4.19–5.87`) và khớp phân phối **Laplace** vượt trội Gaussian ($\Delta\text{AIC} = +1,887.7$ đến $+2,060.3$). Thay vì ép tất cả về L1, phương án **lai `Ridge L2` + `Tree L1 (MAE)`** dung hòa được độ nhạy vùng đỉnh/ngày thường của L1 và độ bền chống cú sốc chuyển pha của L2, đưa **`ens_hybrid_ridge_hgb_l1`** lên **#1 CV (`3.5999%` MAPE, `1,276.44 kW` RMSE)** để khóa làm mô hình chính.

Trên **Holdout Test độc lập 60 ngày cuối** (`103.680` cặp dự báo–thực đo trên 3 Zones), **Mốc 3 (`S2-Hybrid-L1`)** đạt **`3.487%`** MAPE (`648.66 kW` MAE, `1,005.64 kW` RMSE, Peak MAE `689.13 kW`) với mô hình khóa từ CV (`ens_hybrid_ridge_hgb_l1`) — giảm **`-1.095 pp`** so với `naive_24h` (`4.582%`, Peak MAE `950.25 kW`), đồng thời hai biến thể đối chứng hậu kiểm cùng nhánh đều đạt kết quả còn tốt hơn nhờ hiệu ứng mùa đông của `XGBoost L1`: **`ens_hybrid_3way`** đạt **`3.448%`** (`MAE 638.54 kW`, **`RMSE 999.21 kW`**, Peak MAE `676.95 kW`) và **`ens_hybrid_ridge_xgb_l1`** đạt **`3.443%`** (`-1.140 pp`). Toàn bộ nhánh suy luận vượt qua kiểm định nhân quả **`24/24 PASSED`** và tái nạp **`144` tệp `.joblib`** với sai số tối đa **`3.64e-12`**.

---

## Mục lục

- [1. Bài toán, Mục tiêu & Ràng buộc nhân quả](#1-bài-toán-mục-tiêu--ràng-buộc-nhân-quả)
- [2. Dữ liệu, Kiểm toán `R1–R7` & Chia tập Chuỗi thời gian](#2-dữ-liệu-kiểm-toán-r1r7--chia-tập-chuỗi-thời-gian)
- [3. Khai phá Dữ liệu (EDA) & Kiểm toán Đặc trưng (Development Set Only)](#3-khai-phá-dữ-liệu-eda--kiểm-toán-đặc-trưng-development-set-only)
- [4. Tiến hóa Thiết kế Đặc trưng & Mô hình hóa (`v1 → v2 → v3`)](#4-tiến-hóa-thiết-kế-đặc-trưng--mô-hình-hóa-v1--v2--v3)
- [5. Hai Nghiên cứu Ablation Chuyên sâu trên 4-fold CV (Holdout khóa kín)](#5-hai-nghiên-cứu-ablation-chuyên-sâu-trên-4-fold-cv-holdout-khóa-kín)
- [6. Đánh giá Độc lập trên Holdout Test 60 Ngày & Phân tích Sâu](#6-đánh-giá-độc-lập-trên-holdout-test-60-ngày--phân-tích-sâu)
- [7. Kết luận, Hạn chế & Hướng phát triển](#7-kết-luận-hạn-chế--hướng-phát-triển)
- [Tài liệu tham khảo](#tài-liệu-tham-khảo)

---

## 1. Bài toán, Mục tiêu & Ràng buộc nhân quả

### 1.1. Bối cảnh vận hành

Trong vận hành lưới điện phân phối đô thị, phụ tải biến thiên liên tục theo nhịp sinh hoạt giờ trong ngày, ngày trong tuần, thời tiết và các sự kiện lịch – văn hóa đặc thù. Dự báo chính xác cho cửa sổ **24 giờ tới** tại từng khu vực (`Zone 1`, `Zone 2`, `Zone 3`) phục vụ trực tiếp ba bài toán điều độ:

- **Lập lịch huy động nguồn và dự phòng quay:** Hạn chế thiếu hụt công suất cục bộ vào giờ cao điểm buổi tối và giảm lãng phí phát điện vào vùng đáy rạng sáng.
- **Cảnh báo sớm giờ đỉnh (Peak) và giờ tăng tải đột ngột (Ramp):** Hỗ trợ điều độ viên chuẩn bị phương án ứng phó khi hệ thống chuyển chế độ (ví dụ Chủ nhật sang Thứ 2 hoặc thay đổi thời tiết đột ngột).
- **Kiểm soát chặt chẽ độ tin cậy nhân quả:** Đảm bảo mô hình hoàn toàn khả thi khi triển khai trực tuyến, không dựa vào thông tin tương lai.

### 1.2. Phát biểu bài toán và 3 ràng buộc nhân quả

Tại mỗi mốc giờ tròn phát hành (*origin time*) $T$, hệ thống dự báo đồng thời **24 giá trị phụ tải** cho từng khu vực tại các giờ đích (*target time*) $T + h$ với bước dự báo (*horizon*) $h \in \{1, 2, \dots, 24\}$:

$$\hat{y}_{T+1}, \; \hat{y}_{T+2}, \; \dots, \; \hat{y}_{T+24}$$

Toàn bộ đặc trưng đầu vào và phép chuẩn hóa tuân thủ nghiêm ngặt 3 ràng buộc nhân quả:

1. **Ràng buộc phụ tải:** Tại thời điểm phát hành $T$, chỉ được phép sử dụng các giá trị phụ tải tại $t \le T$ (bao gồm $y_T$, $y_{T-1}$, $y_{T+h-24}$, $y_{T+h-168}$ vì với $h \le 24$ ta luôn có $T+h-24 \le T$).
2. **Ràng buộc thời tiết trễ quan sát:** Toàn bộ biến khí tượng (`temp`, `humidity`, `wind_speed`, `gen_diffuse_flows`, `diffuse_flows`) đều áp dụng độ trễ quan sát $\le T$ (trong chuỗi đặc trưng giữ trễ an toàn từ $T-1\text{h}$ hoặc $T$), **tuyệt đối không sử dụng dự báo thời tiết tương lai (NWP)** tại $T+h$.
3. **Không nội suy nhãn và không rò rỉ thống kê:** Không nội suy nhân tạo nhãn thiếu, mọi scaler (`StandardScaler`), mã hóa (`OneHotEncoder`) và ngưỡng phân vị (`Q95`, `Q90`) chỉ được tính/fit trên tập Train của từng fold.

### 1.3. Quy ước tổng hợp dữ liệu giờ chuẩn `mean` (`closed='right', label='right'`)

Từ chuỗi gốc tần suất 10 phút (`52.416` mẫu), hệ thống gom về lưới 1 giờ bằng phép lấy trung bình cộng:

$$\text{df\_hourly} = \text{df\_10min.resample}(\text{"1h"}, \, \text{closed="right"}, \, \text{label="right"}).\text{mean}()$$

và lọc chỉ giữ các khung giờ có đủ trọn vẹn `6/6` mẫu 10 phút. Kết quả thu được chính xác **8.735 giờ liên tục** từ `2017-01-01 01:00:00` đến `2017-12-30 23:00:00` (`diff == 1h` 100%, 0 `NaN`). Cách gắn nhãn này định nghĩa giá trị tại `14:00` là trung bình của 6 mốc `13:10, 13:20, 13:30, 13:40, 13:50, 14:00` — hoàn toàn thuộc quá khứ và thời điểm `14:00`, bảo toàn độ tươi dữ liệu tại `HH:00` mà không nhìn trộm bất kỳ mẫu `14:10..14:50` nào của tương lai.

> [!NOTE]
> **Đối chiếu phương pháp luận: Tổng hợp `mean` 6 mẫu (`closed='right', label='right'`) vs Lấy mẫu tức thời `HH:00`**
>
> Trong quá trình khảo nghiệm tiền đề của nhóm, tồn tại hai quy ước rời rạc hóa chuỗi 10 phút về lưới 1 giờ: (1) lấy điểm tức thời tại đúng `HH:00` (cho `8.736` giờ), và (2) lấy trung bình cộng `mean` 6 mẫu kết thúc tại `HH:00` (`closed='right', label='right'`, cho `8.735` giờ). Mỗi lựa chọn mang đặc tính vật lý riêng:
> - **Lấy điểm tức thời `HH:00`:** Bảo toàn biên độ đỉnh tức thời (*instantaneous peak*) tại một khoảnh khắc 10 phút, nhưng nhạy với nhiễu đo đơn điểm hoặc dao động ngẫu nhiên trong một chu kỳ 10 phút.
> - **Tổng hợp `mean` 6 mẫu (`closed='right', label='right'`):** Triệt tiêu nhiễu ngẫu nhiên ở thang 10 phút, phản ánh đúng **điện năng tiêu thụ trung bình trong suốt giờ** (phù hợp bài toán lập lịch nguồn và thị trường điện theo giờ), đồng thời vẫn bảo toàn tính nhân quả nghiêm ngặt tại mốc `HH:00`. Do hiệu ứng làm mượt nhẹ 6 mẫu, biên độ cực đại giờ cao điểm và giờ đỉnh trung bình có thể dịch nhẹ so với điểm tức thời (`21h` thay vì `20h`).
>
> Để đảm bảo tính nhất quán tuyệt đối trong so sánh khoa học, **toàn bộ báo cáo này thống nhất sử dụng luồng `mean` (`8.735` giờ) làm chuẩn duy nhất** và **không trộn lẫn bất kỳ con số Validation/Test nào từ luồng tức thời `HH:00`**.

### 1.4. Bốn câu hỏi nghiên cứu trọng tâm

1. Vì sao các mô hình chuẩn (`Ridge`, `Random Forest`, `HistGBM`) học trực tiếp trên đặc trưng tại gốc $T$ (**`v1`**) lại thua thảm `naive_24h`, và việc kết hợp **target-aligned lags + học phần dư $\Delta y_{24\text{h}}$ (`v2`)** cùng **thiết kế đặc trưng theo họ mô hình + `XGBoost` (`v3`)** khắc phục điều đó như thế nào?
2. Đối với hiện tượng dịch chuyển nhịp sinh học tháng **Ramadan 2017**, nên giữ nguyên dữ liệu (`S0`), loại cả tháng (`S1`), gắn biến giả (`S3`), hay chỉ **cách ly 6 ngày biên chuyển pha (`S2`)** trên tập Train?
3. Phân phối sai số/phần dư $\Delta y_{24\text{h}}$ tuân theo chuẩn Gaussian hay **Laplace** (đuôi nhọn)? Khi kết hợp tuyến tính `Ridge (L2)` với cây tăng cường `HistGBM / XGBoost (L1/MAE)` tạo thành **`Hybrid-Loss`**, hiệu ứng cộng hưởng giữa độ nhạy trung bình/đỉnh (L1) và độ bền chống sốc chuyển pha (L2) thể hiện ra sao?
4. Trên **Holdout Test 60 ngày cuối hoàn toàn độc lập**, chuỗi nâng cấp qua 3 mốc lớn **`S0-L2 → S2-L2 → S2-Hybrid-L1`** cải thiện bao nhiêu ở tổng thể, từng Zone, đỉnh 24h và Stress-test 5 kịch bản so với `naive_24h`?

---

## 2. Dữ liệu, Kiểm toán `R1–R7` & Chia tập Chuỗi thời gian

### 2.1. Nguồn dữ liệu và khảo sát nguồn Việt Nam

Nghiên cứu sử dụng bộ dữ liệu **Power Consumption of Tetouan City** từ kho UCI Machine Learning Repository (ID 849; Salam & El Hibaoui, 2018; giấy phép CC BY 4.0; SHA-256 tệp nguồn: `3c4bf684161180937043a9fb65701a83d44b740b0d42f0492b6e7aec57ddbbfe`).

- **Phạm vi:** 3 lưới phân phối của thành phố Tetouan (Maroc) gồm `Zone 1` (trạm Quads), `Zone 2` (trạm Smir) và `Zone 3` (trạm Boussafou), đo bằng **kW**.
- **Chuỗi gốc:** `52.416` bản ghi 10 phút từ `2017-01-01 00:00` đến `2017-12-30 23:50`.
- **Khảo sát nguồn dữ liệu Việt Nam:** Nhóm đã kiểm tra khả năng khai thác dữ liệu tại Hà Nội và TP.HCM; dữ liệu khí tượng theo giờ (Open-Meteo ERA5, Meteostat) sẵn có và khớp `168/168` giờ thử nghiệm, tuy nhiên chưa có chuỗi phụ tải điện theo giờ cấp thành phố nào tại Việt Nam được công bố mở kèm tệp tải xuống hợp lệ (NSMO chỉ cung cấp dashboard tổng hợp ngày, HANOI-Res không có cột điện năng). Do đó Tetouan là lựa chọn chuẩn mực để bảo đảm minh bạch và tái lập hoàn toàn.

### 2.2. Kiểm toán chất lượng `R1–R7` và sửa lỗi định dạng nguồn

Khi xây dựng bộ nạp `tetouan_3zones/src/data.py`, quá trình kiểm tra schema CSV gốc phát hiện một bẫy định dạng thực tế: cột tiêu thụ của Zone 2 và Zone 3 trong file UCI chứa **2 dấu cách liên tiếp** (`Zone 2  Power Consumption` và `Zone 3  Power Consumption`), dễ gây lỗi `KeyError` nếu chuẩn hóa tên cột thiếu cẩn trọng. Bộ nạp ánh xạ chuẩn hóa 8 cột về `temp`, `humidity`, `wind_speed`, `gen_diffuse_flows`, `diffuse_flows`, `zone_1`, `zone_2`, `zone_3`, sau đó chạy bộ kiểm toán `R1–R7`:

| Mã | Tình huống kiểm toán | Cách xử lý | Số lần trên dữ liệu thật |
| :---: | :--- | :--- | ---: |
| **R1** | Thời gian không đọc được (`NaT`) | Bỏ dòng | **0** |
| **R2** | Mốc lệch lưới 10 phút (vd `00:05`) | Bỏ dòng | **0** |
| **R3** | Mốc trùng timestamp (giống hoặc xung đột) | Giữ 1 bản / đặt NaN nếu xung đột | **0** |
| **R4** | Ô trống, không phải số | Đặt NaN | **0** |
| **R5** | Vô hạn hoặc $\le 0$ / ngoài miền vật lý | Đặt NaN | **0** |
| **R6** | Mốc 10 phút bị thiếu trên lưới liên tục | Chèn mốc NaN | **0** |
| **R7** | Sự kiện vận hành đã kiểm chứng | **Giữ nguyên giá trị**, gắn cờ nhật ký | **173 mốc** |

- **Kiểm chứng đồng hồ & DST:** Đỉnh đường bức xạ `gen_diffuse_flows` ổn định quanh `13:00–13:20` suốt 12 tháng; đường tải quanh các ngày chuyển giờ DST khớp tại độ lệch `0–10` phút nên không chỉnh dịch đồng hồ.
- **Sự kiện `R7` (`zone12_transfer_20170420`):** Gắn cờ `173` mốc 10 phút (`20/04 12:10 → 21/04 17:00`) phản ánh đợt chuyển tải thực tế giữa Zone 1 và Zone 2; toàn bộ được giữ nguyên nhằm không che giấu cú sốc vận hành thật.

**Bảng 1: Thống kê mô tả lưới giờ chuẩn `mean` (`8.735` giờ từ `2017-01-01 01:00` đến `2017-12-30 23:00`, nguồn: `outputs/eda_dev/eda_dev_metrics.json`)**

| Biến chuẩn | Nhóm (Đơn vị) | Min | Q25 | Trung vị | Q75 | Max | Mean | Std |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `zone_1` | Phụ tải Zone 1 (kW) | 14,129.6 | 26,343.6 | 32,297.6 | 37,313.1 | 51,648.2 | 32,345.2 | 7,070.8 |
| `zone_2` | Phụ tải Zone 2 (kW) | 8,688.4 | 16,981.2 | 20,804.1 | 24,689.9 | 36,059.6 | 21,042.2 | 5,166.8 |
| `zone_3` | Phụ tải Zone 3 (kW) | 6,132.1 | 13,165.7 | 16,413.5 | 21,691.2 | 47,086.2 | 17,835.7 | 6,592.0 |
| `temp` | Nhiệt độ (°C) | 3.64 | 14.41 | 18.79 | 22.87 | 39.77 | 18.81 | 5.81 |
| `humidity` | Độ ẩm (%) | 12.34 | 58.34 | 69.93 | 81.33 | 94.75 | 68.26 | 15.47 |
| `wind_speed` | Tốc độ gió (km/h)* | 0.055 | 0.078 | 0.086 | 4.915 | 5.982 | 1.960 | 2.341 |
| `gen_diffuse_flows` | Bức xạ GHI (W/m²) | 0.019 | 0.064 | 9.685 | 325.73 | 946.17 | 182.72 | 260.79 |
| `diffuse_flows` | Bức xạ DHI (W/m²) | 0.038 | 0.125 | 8.456 | 105.53 | 869.67 | 75.04 | 119.68 |

*\*`wind_speed` mang dị thường 2 bậc nhảy vọt giữa `< 0.5` và `> 4.0`, được phân tích chi tiết ở Mục 3.1.*

### 2.3. Chia tập Chuỗi thời gian chống rò rỉ (Expanding Window CV + Holdout Test)

Vì chuỗi phụ tải có tự tương quan rất cao (ACF `1h` từ `0.918` đến `0.950`), việc chia ngẫu nhiên sẽ gây rò rỉ tương lai trực tiếp. Hệ thống áp dụng kiến trúc chia tập một chiều tại `tetouan_3zones/src/splits.py` với ràng buộc cứng **`gap = 25h`** (vì mỗi origin `train_end` kéo theo nhãn xa nhất ở `train_end + 24h`, nên khoảng cách tối thiểu $25\text{h}$ giữa `train_end` và `val_start` bảo đảm tập Train và tập Eval không giao nhau trên bất kỳ giờ đích nào):

**Bảng 2: Ranh giới chính xác của 4 fold Expanding Window CV và Holdout Test 60 ngày (`validate_splits: PASSED`)**

| Khối | `train_start` → `train_end` | Số giờ Train (`origin`) | Gap | `val_start` → `val_end` | Số giờ Eval (`origin`) | Số cặp (`3 Zones × 24h`) |
| :--- | :--- | ---: | :---: | :--- | ---: | ---: |
| `fold_1` | `2017-01-01 01:00` → `2017-06-30 23:00` | 4,343h | 25h | `2017-07-02 00:00` → `2017-07-31 23:00` | 720h (30 ngày) | 51,840 |
| `fold_2` | `2017-01-01 01:00` → `2017-07-30 23:00` | 5,063h | 25h | `2017-08-01 00:00` → `2017-08-30 23:00` | 720h (30 ngày) | 51,840 |
| `fold_3` | `2017-01-01 01:00` → `2017-08-29 23:00` | 5,783h | 25h | `2017-08-31 00:00` → `2017-09-29 23:00` | 720h (30 ngày) | 51,840 |
| `fold_4` | `2017-01-01 01:00` → `2017-09-28 23:00` | 6,503h | 25h | `2017-09-30 00:00` → `2017-10-29 23:00` | 720h (30 ngày) | 51,840 |
| **Tổng CV** | *4 folds × 30 ngày (Tháng 7 – 10)* | *4,343h → 6,503h* | **25h** | `2017-07-02` → `2017-10-29` | **2,880h** | **207,360** |
| **Holdout Test** | `2017-01-01 01:00` → `2017-10-29 23:00` | **7,247h** | **25h** | `2017-10-31 00:00` → `2017-12-29 23:00` | **1,440h (60 ngày)** | **103,680** |

*Lưu ý warm-up:* Do các đặc trưng trễ tuần (`168h`) và sai phân dài nhất yêu cầu tối đa `168–192h` đầu năm để khởi tạo đầy đủ, số giờ huấn luyện hiệu dụng ở cuối Holdout với `v3` là `7,079` giờ (`S0`) và `6,910` giờ sau khi loại 6 ngày biên Ramadan (`S2`). Biên tối đa của tập Development phục vụ EDA & Feature Audit bị chặn cứng trước `holdout_split.val_start` (`2017-01-01 01:00` → `2017-10-30 23:00`, tổng cộng **`7,271` giờ**).

---

## 3. Khai phá Dữ liệu (EDA) & Kiểm toán Đặc trưng (Development Set Only)

> [!IMPORTANT]
> Toàn bộ 4 biểu đồ EDA, bảng kiểm toán `Feature Audit` và phân tích Ramadan dưới đây **chỉ sử dụng tập Development** (`<= 2017-10-30 23:00`, `7,271` giờ). Tuyệt đối không truy cập bất kỳ giá trị nào của 60 ngày Holdout Test.

### 3.1. Bốn quy luật EDA nền tảng (`outputs/eda_dev/`)

![Đường phụ tải điển hình 24h theo 3 Zone trên tập Development](outputs/eda_dev/01_eda_hourly_zones.png)
*Hình 1: Đường phụ tải trung bình 24h kèm dải IQR (Q25–Q75) của 3 Zone trên tập Development chuẩn `mean`.*

1. **Chu kỳ ngày rõ nét và độ dốc buổi tối:** Trên lưới chuẩn `mean`, cả 3 khu vực đạt đáy vào rạng sáng (`zone_1` tại **06h**: `23,524.4 kW`; `zone_2` tại **06h**: `14,406.0 kW`; `zone_3` tại **07h**: `12,504.2 kW`), tăng vọt từ 18h→20h và đạt đỉnh tại **21h** (`zone_1`: `44,849.9 kW`, `zone_2`: `27,330.2 kW`, `zone_3`: `27,786.4 kW`). Tỉ lệ đỉnh/đáy lần lượt đạt **`1.91x`**, **`1.90x`** và **`2.22x`**. Độ phi tuyến cao giữa các giờ đòi hỏi các họ mô hình phải mã hóa `target_hour` phù hợp (`OneHot` cho `Ridge`, số nguyên $0..23$ cho cây quyết định).

![So sánh ngày thường, Thứ 7 và Chủ nhật trên 3 Zone](outputs/eda_dev/02_eda_weekday_weekend.png)
*Hình 2: Đường tải ngày thường (T2–T6) vs Thứ 7 vs Chủ nhật trên 3 Zone.*

2. **Chủ nhật tách biệt hoàn toàn với Thứ 7 — hành vi Zone 3 khác biệt:** So với trung bình toàn tập Development, phụ tải **Chủ nhật** giảm rõ rệt ở `zone_1` (**`-4.82%`**, hay `-5.75%` so với ngày thường T2–T6) và `zone_2` (**`-9.68%`**, hay `-11.83%` so với ngày thường), trong khi **Thứ 7** gần như bám sát ngày thường (`zone_1`: `-0.03%`, `zone_2`: `-2.36%`). Riêng **`zone_3`** không hề giảm tải cuối tuần (Thứ 7 `+1.21%`, Chủ nhật `+0.47%` so với TB kỳ). Điều này khẳng định việc gộp chung Thứ 7 và Chủ nhật thành một cờ `is_weekend` sẽ làm nhiễu Thứ 7; cần tách riêng `target_is_sunday` và `target_is_monday` (ngày bật lại chế độ làm việc) cũng như `anchor_is_sunday` (để nhận diện mốc hôm qua là Chủ nhật).

![Quan hệ phi tuyến giữa Nhiệt độ và Phụ tải Zone 1 tại 04h, 14h, 20h](outputs/eda_dev/03_eda_temp_load.png)
*Hình 3: Quan hệ phụ tải – nhiệt độ của Zone 1 tại 04:00, 14:00, 20:00 và điểm gãy khúc 22°C tại 14:00.*

3. **Ngưỡng gãy khúc nhiệt độ tại 22°C:** Khi cố định khung giờ để tách riêng ảnh hưởng của nhiệt độ khỏi chu kỳ ngày, tương quan Pearson của `zone_1` với `temp` đạt `r = 0.738` lúc `04:00`, `r = 0.561` lúc `14:00` và `r = 0.313` lúc `20:00`. Đáng chú ý nhất tại `14:00`, độ dốc tăng tải theo nhiệt độ gãy khúc mạnh khi vượt ngưỡng **22°C**:
   - `zone_1`: từ **`+77.9 kW/°C`** (`< 22°C`) vọt lên **`+505.7 kW/°C`** (`≥ 22°C`, gấp **`6.49` lần**).
   - `zone_2`: từ **`+206.6 kW/°C`** lên **`+612.9 kW/°C`** (gấp **`2.97` lần**).
   - `zone_3`: từ **`-105.3 kW/°C`** đảo chiều dựng đứng lên **`+1,240.6 kW/°C`** khi vượt `22°C`.
   Do mô hình tuyến tính không tự biểu diễn được hàm gãy khúc này, biến bản lề **`cooling_deg_now = max(0, temp - 22)`** đóng vai trò thiết yếu cho nhánh `Ridge`.

![Cửa sổ 24h có bước tăng tải 1h lớn nhất trên Zone 1](outputs/eda_dev/04_eda_ramp_window.png)
*Hình 4: Cửa sổ 24h quanh bước tăng 1h lớn nhất Zone 1 (`2017-05-07 20:00`) và cú chuyển pha Chủ nhật → Thứ 2 sáng `2017-05-08 09:00`.*

4. **Cú sốc ramp 1h & sự sụp đổ của `naive_24h` vào sáng Thứ 2:** Trên tập Development, bước tăng tải 1 giờ lớn nhất của `zone_1` xảy ra lúc **`2017-05-07 20:00` (Chủ nhật)** với **`+10,164.5 kW`** trong một giờ. Tuy nhiên trong cửa sổ 24h quanh biến cố này (`07/05 10:00 → 08/05 09:00`), mô hình copy hôm trước `naive_24h` lại sai nặng nhất vào **`2017-05-08 09:00` (sáng Thứ 2)** với mức lệch **`5,590.0 kW`** (`29,536.5 kW` thực đo vs `23,946.5 kW` của sáng Chủ nhật). Đây là động lực trực tiếp dẫn đến việc bổ sung `anchor_is_sunday` và `target_is_monday` trong bản thiết kế nâng cao.

**Phát hiện bất thường cảm biến `wind_speed` và đề xuất loại `load_roll24_mean/max`:**
- **Bất thường `wind_speed`:** Trong `7,271` giờ tập Development, **`55.76%`** số giờ có `wind_speed < 0.5` và **`43.43%`** nằm ở mức `> 4.0`, chỉ có **`0.81%`** rơi vào khoảng chuyển tiếp `[0.5, 4.0]`. Trung vị tháng 1–6 chỉ là `0.082` nhưng vọt lên `4.911` ở tháng 7–10 (tháng 7 có tới `93.95%` giờ ở mức `> 4.0`). Khi kiểm tra tương quan với phụ tải: giá trị thô cho `r = 0.143 / 0.249 / 0.229`, nhưng sau khi khử trung bình theo từng `(tháng, giờ)` thì tương quan sụp về **`-0.047 / -0.055 / +0.016`** (trái với `temp` vẫn giữ tương quan dương `0.154` ở `zone_3`). Do đó, `wind_speed` nhiều khả năng phản ánh lỗi nhảy 2 bậc cảm biến/ghi dữ liệu đồng pha mùa hè chứ không phải quan hệ nhân quả, cần cân nhắc loại bỏ khỏi bộ thời tiết rút gọn.
- **Bằng chứng về `load_roll24_mean` và `load_roll24_max`:** Trung bình trượt 24h mang mức tải nền dịch chuyển mạnh giữa tháng 7–9 và tháng 1–4 (`+13.30%` ở Z1, `+23.93%` ở Z2, `+28.73%` ở Z3), đồng thời `r(load_roll24_mean, load_roll24_max)` cao ngất (`0.911`, `0.955`, `0.994`). Trong bài toán học phần dư, giữ các biến mức nền dư thừa dễ khiến cây quyết định chia nhánh theo mức nền mùa hè và mất tổng quát hóa sang mùa thu–đông.

---

### 3.2. Kiểm toán Đặc trưng Định lượng (`Feature Audit`, nguồn: `outputs/feature_audit/`)

Sau thất bại ban đầu ở vòng `v1` (`MAPE = 8.449%` vs `naive_24h = 4.763%`), hệ thống thực hiện kiểm toán định lượng 33 đặc trưng tại gốc $T$ trên tập Development (`outputs/feature_audit/audit_summary.md`), giải mã 4 gốc rễ:

| Hạng mục kiểm toán | Phát hiện định lượng chính | Ý nghĩa thiết kế mô hình |
| :--- | :--- | :--- |
| **1. Điểm mù giữa ngày ($h=6..18$)** | Tương quan `|Spearman|` của `load_now` với $y_{T+h}$ đạt `0.934` ở $h=1$ và `0.955` ở $h=24$, nhưng rơi tự do xuống **`0.177` ($h=6$), `0.215` ($h=12$), `0.169` ($h=18$)**. Trong khi đó, ứng viên neo mục tiêu **`target_load_lag24h`** giữ ổn định **`0.954–0.955`** trên cả 24 bước! | Nếu thiếu neo `target_load_lag24h = y(T+h-24)` và `target_load_lag168h`, mọi mô hình chỉ nhìn $y_T$ đều bị "mù" ở các bước trung gian. |
| **2. Dịch chuyển mùa (OOR%)** | Ở `fold_1` (train tháng 1–6, val tháng 7), tỉ lệ nhãn $y_{T+h}$ vượt ra ngoài biên Train (**OOR%**) là **`2.39%`** (Z1), **`12.33%`** (Z2) và **`17.61%`** (Z3). Khi chuyển sang phần dư $\Delta y_{24\text{h}}$, OOR% giảm gần như bằng 0: **`0.00%`** (Z1), **`1.11%`** (Z2), **`0.42%`** (Z3) — TB 4 fold chỉ `0.00% / 0.28% / 0.10%`. | Cây quyết định (`RF`, `HistGBM`, `XGBoost`) không thể ngoại suy vượt biên Train khi dự báo `raw y`; học phần dư **bắt buộc** để triệt tiêu dịch chuyển mùa. |
| **3. Đa cộng tuyến (`VIF = ∞`)** | Tồn tại 8 tổ hợp tuyến tính chính xác (`R² = 1.0`, `VIF = ∞`) do giữ đồng thời `load_now`, `lag1h`, `lag24h`, `diff_1h`, `diff_24h`, `temp_now`, `temp_lag24h`, `temp_diff_24h`; cộng thêm 26 cặp có `|r| >= 0.85` (`zone_3_now` vs `zone_3_lag24h` = `0.9884`). | Cần điều chuẩn L2 (`RidgeCV`) hoặc tinh gọn/phân nhánh đặc trưng để tránh phân tán tầm quan trọng trên cây. |
| **4. Đuôi nhọn phần dư $\Delta y_{24\text{h}}$** | Phân phối phần dư $\Delta y_{24\text{h}}$ có tâm quanh 0 nhưng độ nhọn vượt chuẩn (*excess kurtosis*) rất cao: **`4.67`** (Z1), **`4.13`** (Z2) và **`5.80`** (Z3) với tỷ lệ ngoại lai IQR `8.4%–12.3%`. | Gợi ý mạnh rằng phần dư mang hình thái **Laplace** (đuôi dày) chứ không phải Gaussian → mở đường cho Ablation hàm mất mát L1/Huber ở Chương 5. |

````carousel
![So sánh phân phối mục tiêu Raw y vs Residual dy](outputs/feature_audit/01_target_raw_vs_residual_dist.png)
<!-- slide -->
![So sánh tỉ lệ OOR% giữa Raw y và Residual dy qua 4 fold](outputs/feature_audit/02_fold_shift_oor_comparison.png)
<!-- slide -->
![Bản đồ nhiệt độ liên quan đặc trưng theo horizon h=1..24](outputs/feature_audit/03_relevance_heatmap_horizons.png)
<!-- slide -->
![Ma trận tương quan đa cộng tuyến giữa các đặc trưng](outputs/feature_audit/04_feature_collinearity_heatmap.png)
<!-- slide -->
![Tự tương quan ACF đến độ trễ 168h trên 3 Zone](outputs/feature_audit/05_zone_acf_168h.png)
````
*Hình 5 (Carousel 5 ảnh): Trực quan hóa kết quả Feature Audit — (1) Phân phối đuôi nhọn của $\Delta y_{24\text{h}}$, (2) Khử dịch chuyển OOR% từ `17.61% → 0.42%`, (3) Heatmap `|Spearman|` vạch trần điểm mù $h=6..18$, (4) Đa cộng tuyến `VIF = ∞`, và (5) ACF cực đại tại trễ `24h`, `48h`, `168h`.*

---

### 3.3. Phân tích chuyên sâu sự kiện Ramadan 2017 (`outputs/ramadan_ablation/`)

Năm 2017, tháng lễ Ramadan diễn ra từ **`27/05/2017` đến `26/06/2017`** (nằm trọn trong tập Train của cả 4 fold CV và Holdout). So sánh với 30 ngày liền trước (`27/04–26/05/2017`) trong `ramadan_eda_profile.csv` cho thấy sự đảo lộn nhịp sinh hoạt ban đêm (*Suhoor*) vô cùng đặc trưng:

![Hồ sơ phụ tải 24h trước và trong tháng Ramadan 2017 trên 3 Zone](outputs/ramadan_ablation/01_ramadan_hourly_profile_3zones.png)
*Hình 6: Hồ sơ phụ tải 24h trước Ramadan vs trong Ramadan 2017 trên 3 Zone (`outputs/ramadan_ablation/01_ramadan_hourly_profile_3zones.png`).*

**Bảng 3: Biến động phụ tải khung giờ đêm `0h–3h` trong Ramadan 2017 (`outputs/ramadan_ablation/ramadan_eda_profile.csv`)**

| Khu vực | TB `0h–3h` Trước Ramadan (kW) | TB `0h–3h` Trong Ramadan (kW) | Mức tăng `0h–3h` | Đỉnh tăng 1 giờ cụ thể | TB `|Δ24h|` Trước vs Trong Ramadan (kW) |
| :--- | ---: | ---: | ---: | :--- | ---: |
| `zone_1` | 28,057.9 | 39,847.5 | **`+43.27%`** | `03:00`: **`+57.97%`** (`+14,412 kW`) | `585.8` → **`965.3`** |
| `zone_2` | 17,099.3 | 23,694.6 | **`+39.95%`** | `03:00`: **`+54.34%`** (`+8,133 kW`) | `483.3` → **`907.4`** |
| `zone_3` | 17,132.5 | 24,661.1 | **`+45.33%`** | `03:00`: **`+58.01%`** (`+8,793 kW`) | `396.8` → **`496.6`** |

Trong ban ngày (`08:00–13:00`), phụ tải lại giảm nhẹ `−5.7%` đến `−15.8%` trước khi tăng sớm vào buổi chiều tối (`18:00–19:00`). Đặc biệt quan sát trị tuyệt đối phần dư 24 giờ `|Δ24h|`: dù mức tải nền ban đêm vọt lên hơn `+40%`, nhưng khi bước vào **giữa tháng Ramadan**, ngày hôm nay khớp với ngày hôm qua đều là Ramadan nên `|Δ24h|` vẫn hữu hạn; trái lại, toàn bộ cú sốc khổng lồ tập trung tại **vùng biên vào Ramadan (`27/05`) và thoát Ramadan (`26/06`)** — đây là manh mối dẫn tới thực nghiệm can thiệp biên ở Chương 5.

---

## 4. Tiến hóa Thiết kế Đặc trưng & Mô hình hóa (`v1 → v2 → v3`)

### 4.1. Kiến trúc 24 mô hình trực tiếp và cơ chế học phần dư

Với mỗi thuật toán và từng khu vực, hệ thống huấn luyện **24 mô hình độc lập** (mỗi bước $h \in \{1..24\}$ một bộ trọng số riêng), giúp:
1. **Không tích lũy sai số đệ quy (*error accumulation*):** Bước $h=24$ dự báo trực tiếp từ các quan sát thực tại $\le T$ thay vì lặp qua 23 dự báo trung gian.
2. **Chuyển dịch trọng số linh hoạt theo $h$:** Ở $h=1$, `load_now` và `load_diff_1h` chi phối mạnh quán tính ngắn hạn; nhưng đến $h=24$, `load_now` trùng với `y(T+h-24)` (tức biến neo ngày hôm qua), trọng số lúc này dịch sang quán tính 24h và xu hướng tuần.

Ở chế độ **học phần dư (`Residual Learning`)**, thay vì dự báo trực tiếp $y_{T+h}$, mô hình học độ sai lệch so với tải cùng giờ hôm trước:

$$\Delta y_{T+h} = y_{T+h} - y_{T+h-24}, \qquad \hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$$

### 4.2. Hành trình tiến hóa đặc trưng `v1 → v2 → v3`

- **Phiên bản `v1` (`src/features.py`):** Chỉ gồm 33 đặc trưng tính tại gốc $T$ (`load_now`, các trễ từ $T$, rolling 24h, biến lịch đích `sin/cos` và thời tiết trễ) dự báo trực tiếp $y_{T+h}$. Vì thiếu `target_load_lag24h/168h` và không dùng residual, toàn bộ `v1` sụp đổ ở $h=6..18$ (**`8.449%–9.233%`**, thua sâu `naive_24h = 4.763%`).
- **Phiên bản `v2` (`src/features_v2.py`):** Bổ sung đúng 2 biến neo mục tiêu **`target_load_lag24h = y(T+h-24)`** và **`target_load_lag168h = y(T+h-168)`** (đều $\le T$ nhân quả) kết hợp mục tiêu **Residual $\Delta y_{24\text{h}}$**. Ngay lập tức `v2_residual / base_v2 / ridge` nhảy vọt xuống **`4.445%`** (`-4.788 pp` so với `v1 ridge`, vượt `naive_24h` `-0.317 pp`), nhưng các mô hình cây (`RF`, `HistGBM`) vẫn vướng `5.235%–5.415%` do còn giữ các biến trượt nền mùa (`load_roll24_mean/max/min`) và dùng chung một bảng đặc trưng với `Ridge`.
- **Phiên bản `v3` (`src/features_v3.py`, `src/models.py`):**
  1. **Loại bỏ đồng thời:** cụm trượt mức nền `load_roll24_mean/max/min`, các biến dư thừa gây đa cộng tuyến trực tiếp và nhiễu `wind_speed` ở nhánh base.
  2. **Tách nhánh đầu vào chuyên biệt theo họ mô hình:**
     - **Nhánh `Linear` (`RidgeCV`):** Biến đổi nội bộ trong pipeline `_RidgeV3FeatureTransformer` gồm `OneHotEncoder(target_hour)` (23 chiều, học hệ số riêng từng khung giờ thay vì cặp `sin/cos` đơn tần), bổ sung `target_is_sunday`, `target_is_monday`, `anchor_is_sunday` và **`cooling_deg_now = max(0, temp - 22)`** khi bật thời tiết.
     - **Nhánh `Tree` (`Random Forest`, `HistGBM`, `XGBoost`):** Giữ `target_hour` dạng số nguyên $0..23$ (chia khối cao điểm chỉ bằng 1 nhát cắt), bổ sung `humidity_diff_24h` và **`target_load_lag24_minus_168`** (chênh lệch tuần tại đúng giờ đích $T+h$).
  3. **Bổ sung `XGBoost` (`xgboost==3.4.1`):** Kết hợp tăng cường độ dốc có điều chuẩn L2/L1 (`max_depth=5`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`).

**Bảng 4: Tổng hợp tiến hóa hiệu năng qua 3 vòng trên 4-fold CV (`207.360` cặp dự báo–thực đo, nguồn: `cv_summary_overall.csv`, `cv_v2/iteration_comparison.csv`, `cv_v3/cv_v3_summary_overall.csv`)**

| Vòng | Target Mode | Feature Set | Model | MAE (kW) | RMSE (kW) | MAPE (%) | Chênh vs `naive_24h` |
| :---: | :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| `v1` | `raw` | `base` | `ridge` | 2,261.58 | 2,784.57 | 9.233% | +4.470 pp |
| `v1` | `raw` | `base` | `random_forest` | 2,112.69 | 2,675.73 | 8.449% | +3.686 pp |
| *Đối chứng* | *Baseline* | *Baseline* | **`naive_24h`** | **1,148.13** | **1,651.64** | **4.763%** | **0.000 pp** |
| `v2` | `residual` | `base_v2` | `random_forest` | 1,358.24 | 1,796.84 | 5.415% | +0.652 pp |
| `v2` | `residual` | `weather_pruned_v2` | `hist_gbm` | 1,284.01 | 1,688.22 | 5.235% | +0.472 pp |
| `v2` | `residual` | `base_v2` | `ridge` | 1,103.02 | 1,443.56 | 4.445% | -0.317 pp |
| `v3` | `residual` | `v3_base` | `hist_gbm` | 1,006.71 | 1,412.53 | 4.144% | -0.618 pp |
| `v3` | `residual` | `v3_base` | `random_forest` | 992.16 | 1,392.23 | 4.095% | -0.667 pp |
| `v3` | `residual` | `v3_weather` | `ridge` | 983.81 | 1,322.10 | 4.014% | -0.749 pp |
| `v3` | `residual` | `v3_base` | `ridge` | 981.83 | **1,313.69** | 4.007% | -0.756 pp |
| `v3` | `residual` | `v3_weather` | **`xgboost`** | **972.29** | 1,382.25 | **3.997%** | **-0.766 pp** |
| `v3` | `residual` | `ridge_base + xgb_weather` | **`ensemble_50_50`** | **934.98** | 1,365.68* | **3.824%** | **-0.938 pp** |

*\*Lưu ý kỹ thuật nhỏ: ở `cv_summary_overall` (`v1/v2/v3`), RMSE tổng hợp được tính bằng trung bình RMSE theo nhóm `(zone, fold)` rồi lấy trung bình (`ridge_v3_base = 1,313.69`); còn ở các script bước sau (`ramadan_ablation`, `loss_ablation`), RMSE tổng hợp là pooled RMSE trên toàn bộ `207.360` cặp (`ridge_v3_base = 1,395.10`, `ensemble_50_50 = 1,365.68`). Luôn so sánh đúng cùng cách tính trong từng bảng.*

````carousel
![So sánh tổng thể v1 vs v2 trên 4-fold CV](outputs/cv_v2/v1_vs_v2_overall_comparison.png)
<!-- slide -->
![MAPE theo bước dự báo h=1..24 giữa v1 và v2](outputs/cv_v2/v1_vs_v2_mape_by_horizon.png)
<!-- slide -->
![Tiến hóa v1, v2 và v3 theo từng Zone](outputs/cv_v3/v1_v2_v3_by_zone.png)
<!-- slide -->
![Hồi phục sai số theo từng Fold và Horizon ở v3](outputs/cv_v3/v3_fold_recovery_and_horizon.png)
````
*Hình 7 (Carousel 4 ảnh): Cú nhảy `v1 → v2 → v3` trên 4-fold CV — vá hoàn toàn điểm mù $h=6..18$ ở `v2`, giúp cả cây và tuyến tính đồng loạt vượt `naive_24h` ở `v3`.*

Điểm đặc biệt ở `v3` là sự **bù trừ bổ sung giữa hai họ mô hình theo khu vực** (`cv_v3_summary_by_zone.csv`):
- Trên `zone_1` và `zone_2` (tải đô thị – dân dụng lớn, có hiệu ứng Chủ nhật rõ rệt), **`xgboost`** dẫn đầu với `3.240%–3.285%` (Z1) và `4.269%–4.293%` (Z2).
- Ngược lại trên **`zone_3`** (biến thiên mùa/nhiệt mạnh hơn, không giảm Chủ nhật), **`ridge_v3_base`** lại đạt **`4.096%`** (so với `xgboost` `4.413%` và `naive_24h` `4.293%`).
Chính sự bổ sung chéo này giải thích vì sao **`ensemble_50_50 = 0.5 · ridge_v3_base + 0.5 · xgboost_v3_weather`** đạt `3.824%`, đánh bại cả hai mô hình thành phần tới `0.17–0.18 pp`!

---

## 5. Hai Nghiên cứu Ablation Chuyên sâu trên 4-fold CV (Holdout khóa kín)

### 5.1. Nghiên cứu Ablation 1: Can thiệp sự kiện Ramadan (`S0` vs `S1` vs `S2` vs `S3`)

Để xử lý cú sốc Ramadan (Mục 3.3) mà không gây rò rỉ dữ liệu, mọi đặc trưng trễ `v3` đều được tính trước trên lưới giờ liên tục; sau đó mặt nạ can thiệp chỉ áp dụng thuần túy lên `(X_train, y_train)`. Bốn chiến lược được kiểm chứng trên 4-fold CV (`outputs/ramadan_ablation/ramadan_cv_ablation_overall.csv`):
- **`S0_keep_all`:** Giữ nguyên toàn bộ tập Train (`avg_train_rows = 5,255`).
- **`S1_exclude_ramadan_train`:** Loại toàn bộ tháng Ramadan khỏi tập Train (`4,498.5` dòng).
- **`S2_exclude_boundaries_only`:** Chỉ loại các điểm gốc có `origin` hoặc `target` rơi vào vùng **6 ngày biên chuyển pha** (`26–28/05` lúc vào và `25–27/06` lúc thoát Ramadan), giữ nguyên phần lõi tháng Ramadan (`5,086` dòng, chỉ cắt **`3.2%`** Train).
- **`S3_intervention_dummy`:** Giữ nguyên dữ liệu + thêm 3 biến giả `is_ramadan`, `is_ramadan_entry_boundary`, `is_ramadan_exit_boundary`.

**Bảng 5: Kết quả đối chứng 4 chiến lược Ramadan trên 4-fold CV (`207.360` cặp, nguồn: `outputs/ramadan_ablation/ramadan_cv_ablation_overall.csv`, `ramadan_ablation_summary.md`)**

| Mô hình | Chiến lược | Avg Train Rows | MAE (kW) | RMSE (kW) | MAPE (%) | $\Delta$ vs `S0` (Overall) | MAPE đêm `0h–3h` | $\Delta$ vs `S0` (`0h–3h`) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ensemble_50_50`** | **`S2_exclude_boundaries_only`** | 5,086 | **885.96** | **1,298.62** | **3.6610%** | **`-0.1632 pp`** | **2.9921%** | **`-0.1348 pp`** |
| `ensemble_50_50` | `S1_exclude_ramadan_train` | 4,499 | 932.79 | 1,340.88 | 3.8121% | -0.0121 pp | 3.1801% | +0.0532 pp |
| `ensemble_50_50` | `S0_keep_all` | 5,255 | 934.98 | 1,365.68 | 3.8242% | +0.0000 pp | 3.1269% | +0.0000 pp |
| `ensemble_50_50` | `S3_intervention_dummy` | 5,255 | 965.42 | 1,397.53 | 3.9241% | +0.0999 pp | 3.2137% | +0.0868 pp |
| `ridge_v3_base` | **`S2_exclude_boundaries_only`** | 5,086 | **910.01** | **1,304.48** | **3.7484%** | **`-0.2582 pp`** | **3.0971%** | **`-0.3136 pp`** |
| `ridge_v3_base` | `S0_keep_all` | 5,255 | 981.83 | 1,395.10 | 4.0066% | +0.0000 pp | 3.4108% | +0.0000 pp |
| `ridge_v3_base` | `S1_exclude_ramadan_train` | 4,499 | 1,038.04 | 1,448.45 | 4.1774% | +0.1708 pp | 3.7952% | +0.3845 pp |
| `xgboost_v3_weather` | **`S2_exclude_boundaries_only`** | 5,086 | **933.16** | **1,383.30** | **3.8789%** | **`-0.1180 pp`** | 3.1777% | -0.0104 pp |
| `xgboost_v3_weather` | `S1_exclude_ramadan_train` | 4,499 | 943.92 | 1,392.92 | 3.9205% | -0.0764 pp | **3.1357%** | -0.0524 pp |
| `xgboost_v3_weather` | `S0_keep_all` | 5,255 | 972.29 | 1,449.57 | 3.9969% | +0.0000 pp | 3.1881% | +0.0000 pp |
| *Đối chứng* | `naive_24h` | 0 | 1,148.13 | 1,721.64 | 4.7626% | — | 3.1589% | — |

![So sánh chiến lược can thiệp Ramadan trên 4-fold CV](outputs/ramadan_ablation/02_ramadan_ablation_cv_comparison.png)
*Hình 8: Kết quả Ablation `S0..S3` — `S2_exclude_boundaries_only` thắng tuyệt đối trên toàn bộ 3 mô hình và 3 Zones.*

**Giải mã cơ chế tại sao `S2` thắng cả `S1` lẫn `S3`:**
- **Loại trọn cả tháng (`S1`) làm hại nặng `Ridge` (`+0.1708 pp`):** Tháng Ramadan (cuối tháng 5 – cuối tháng 6) trùng đúng giai đoạn chuyển mùa xuân–hè. Xóa trọn 30 ngày khiến `Ridge` mất mẫu nhiệt độ chuyển tiếp để ước lượng `load_diff` mùa hè. Thực nghiệm kiểm chứng `Raw vs Residual` trên 4 horizons `(1, 6, 12, 24)` cho thấy với **`Residual`**, giữa phần thân Ramadan tải ổn định ở nền mới nên `S1` gần như không mang lợi ích gì (`3.3596% → 3.3515%`, chỉ `-0.008 pp`) so với `Raw` (`xgboost` giảm mạnh `-0.290 pp`).
- **Biến giả (`S3`) gây hỏng (`+0.0999 pp`):** Các giờ hậu kiểm CV/Holdout đều không phải Ramadan (cờ luôn `= 0`), nhưng đưa biến giả vào Train lại hút mất một phần trọng số khỏi đặc trưng lịch/trễ và tạo phương sai dư.
- **Chỉ cắt biên (`S2`) giải quyết đúng nút thắt:** Ở 6 ngày biên vào/ra Ramadan, $\Delta y_{24\text{h}}$ bùng phát đột biến dương/âm hàng chục nghìn kW trong vài giờ, làm méo hệ số hồi quy L2 của `Ridge` (`3.748%` vs `4.007%`, `-0.258 pp`; riêng khung `0h–3h` giảm `-0.314 pp`). Chỉ cắt `3.2%` dữ liệu biên giữ nguyên hoàn toàn chuỗi chuyển mùa cho `Ridge` lẫn `XGBoost`!

---

### 5.2. Nghiên cứu Ablation 2: Kiểm định Laplace MLE, Hàm mất mát & `Hybrid-Loss`

Từ phát hiện độ nhọn cao ở Chương 3.2, phần này kiểm chứng giả thuyết phân phối trên `7,247` mẫu phần dư $\Delta y_{24\text{h}}$ của tập Development (bằng Maximum Likelihood Estimation — AIC và kiểm định Kolmogorov–Smirnov):

**Bảng 6: Kiểm định độ khớp phân phối Laplace vs Gaussian trên phần dư $\Delta y_{24\text{h}}$ (Development set, `n = 7,247`/Zone, `outputs/loss_ablation_cv_hybrid/laplace_vs_gaussian_fit.csv`)**

| Khu vực | Kurtosis vượt chuẩn | Skew | Gaussian AIC | Laplace AIC | **$\Delta\text{AIC}$ (Gauss − Lap)** | Gaussian KS | Laplace KS | Kết luận (AIC & KS) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `zone_1` | **4.717** | +0.051 | 130,858.9 | 128,798.7 | **`+2,060.3`** | 0.1150 | **0.0432** | **Laplace** |
| `zone_2` | **4.189** | +0.363 | 129,994.8 | 128,107.1 | **`+1,887.7`** | 0.1271 | **0.0548** | **Laplace** |
| `zone_3` | **5.868** | -0.410 | 120,412.5 | 118,501.8 | **`+1,910.7`** | 0.0967 | **0.0206** | **Laplace** |

Phân phối **Laplace** thắng tuyệt đối ở cả 3 khu vực với $\Delta\text{AIC}$ gần `+1,900` đến `+2,060` (vượt xa ngưỡng xác thực thống kê `> 10`), còn thống kê KS giảm **2.3 đến 4.7 lần**. Theo lý thuyết Maximum Likelihood Estimation, cực đại hóa hàm hợp lý Laplace tương đương với tối thiểu hóa **hàm mất mát `L1 (MAE)`** thay vì `L2 (MSE)`.

Thử nghiệm **14 cấu hình** trên 4-fold CV (đều áp dụng Ramadan `S2`) so sánh đơn mô hình (`L2`, `L1/MAE`, `Huber`) và 3 biến thể **`Hybrid-Loss (L2 Ridge + L1 Tree)`**:

**Bảng 7: Đối chứng Hàm mất mát & Hybrid-Loss trên 4-fold CV (`S2`, `207.360` cặp, nguồn: `outputs/loss_ablation_cv_hybrid/loss_ablation_overall.csv`, `loss_ablation_peak_and_stress.csv`)**

| Model ID | Họ & Loss | MAE (kW) | RMSE (kW) | MAPE (%) | Peak MAE | Peak Timing | Normal MAPE | Type 1 (`>8%`) | Type 2 (Double) | Type 3a (`≥Q95`) |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ens_hybrid_ridge_hgb_l1`** | **Hybrid 50/50 (Ridge L2 + HGB L1)** | 871.13 | **1,276.44** | **3.5999%** | 1,007.32 | 0.76h | 2.742% | **7.926%** | **11.151%** | 3.597% |
| `ens_hybrid_3way` | Hybrid 3-way (Ridge+HGB L1+XGB L1) | **870.79** | 1,287.76 | 3.6054% | **989.02** | **0.74h** | **2.682%** | 8.235% | 11.518% | **3.525%** |
| `ens_hybrid_ridge_xgb_l1` | Hybrid 50/50 (Ridge L2 + XGB L1) | 873.40 | 1,285.18 | 3.6095% | 997.85 | **0.74h** | 2.707% | 8.133% | 11.316% | 3.572% |
| `ens_l2` | Ensemble 50/50 (L2 + L2) | 885.96 | 1,298.62 | 3.6610% | 1,016.80 | 0.77h | 2.807% | 7.981% | 11.217% | 3.630% |
| `hgb_l1_mae` | HistGBM (L1 / MAE) | 900.03 | 1,333.22 | 3.7430% | 1,005.54 | 0.78h | 2.787% | 8.546% | 12.015% | 3.535% |
| `linear_l2_ridge` | RidgeCV (L2) | 910.01 | 1,304.48 | 3.7484% | 1,070.51 | 0.82h | 2.997% | **7.585%** | **10.538%** | 3.850% |
| `xgb_l1_mae` | XGBoost (L1 / MAE) | 904.71 | 1,354.89 | 3.7623% | **986.61** | 0.80h | 2.709% | 8.987% | 12.364% | **3.500%** |
| `xgb_huber` | XGBoost (Pseudo-Huber*) | 921.98 | 1,371.18 | 3.8285% | 1,016.81 | 0.77h | 2.867% | 8.680% | 12.143% | 3.576% |
| `xgb_l2_mse` | XGBoost (L2 / MSE) | 933.16 | 1,383.30 | 3.8789% | 1,026.96 | 0.81h | 2.927% | 8.684% | 12.156% | 3.611% |
| `hgb_l2_mse` | HistGBM (L2 / MSE) | 962.73 | 1,416.34 | 4.0080% | 1,076.43 | 0.83h | 3.138% | 8.467% | 11.921% | 3.772% |
| `linear_huber` | HuberRegressor ($\alpha=10$) | 1,107.81 | 1,665.37 | 4.5889% | 1,109.83 | 1.06h | 2.614% | 13.361% | 14.459% | 4.187% |
| `naive_24h` | Baseline | 1,148.13 | 1,721.64 | 4.7626% | 1,148.00 | 1.09h | 2.712% | 13.812% | 14.742% | 4.330% |

*\*Lưu ý cài đặt: `XGBRegressor(objective="reg:pseudohubererror")` mặc định dùng `huber_slope=1.0`, sẽ bị sụp dự báo về 0 khi phần dư cỡ `1,000–2,000 kW`; hệ thống đã đặt `huber_slope = std(y_train)` tính thuần trên tập Train từng fold để bảo toàn thang đo không rò rỉ.*

````carousel
![Kiểm định phân phối Laplace vs Gaussian trên phần dư 24h](outputs/loss_ablation_cv_hybrid/01_residual_laplace_vs_gaussian_fit.png)
<!-- slide -->
![So sánh L2 vs L1 vs Huber trên từng nhánh mô hình](outputs/loss_ablation_cv_hybrid/02_loss_ablation_l2_vs_l1_vs_huber.png)
<!-- slide -->
![Hiệu quả cộng hưởng của 3 biến thể Hybrid-Loss Ensemble trên CV](outputs/loss_ablation_cv_hybrid/03_hybrid_loss_ensemble_cv.png)
````
*Hình 9 (Carousel 3 ảnh): (1) Đồ thị kiểm chứng khớp phân phối Laplace vs Gaussian ($\Delta\text{AIC} \approx +2,000$), (2) Cây `L1` thắng đậm cây `L2`, nhưng `Linear Huber` gãy ở cú sốc, (3) Cả 3 biến thể Hybrid-Loss đều đánh bại `ens_l2`.*

**Ba phát hiện học thuật then chốt và quyết định khóa chọn mô hình trước Holdout:**
1. **Chuyển từ L2 sang L1 (MAE) cải thiện vượt bậc các mô hình cây:** `hgb_l1_mae` giảm mạnh từ `4.008% → 3.743%` (`-0.265 pp`, RMSE `-83.1 kW`); `xgb_l1_mae` giảm từ `3.879% → 3.762%` (`-0.117 pp`, RMSE `-28.4 kW`) và đạt Peak MAE đơn mô hình tốt nhất (`986.61 kW`). Do `L1` không phạt bình phương các ngày nhiễu dị biệt, mô hình cây bám sát phần lớn ngày thường (`Normal = 2.709%–2.787%`) và các cú ramp thông thường tốt hơn hẳn `L2`.
2. **Sự đánh đổi `L1 vs L2` và lý do `HuberRegressor` thất bại:** Trên nhánh tuyến tính, `HuberRegressor` (`alpha = 10.0`) bị quá điều chuẩn nặng vì hàm mất mát dữ liệu Huber tăng tuyến tính theo chuẩn hóa $\sigma$ (nhỏ hơn nhiều bậc so với tổn thất bình phương của Ridge), khiến trọng số co về 0 (`4.589%`, sụp ở Type 1 `13.361%`). Trong khi đó, `linear_l2_ridge` lại là cấu hình mạnh nhất toàn bảng ở các kịch bản sốc chuyển pha (`Type 1 = 7.585%`, `Type 2 = 10.538%`) nhờ giữ độ nhạy cao với các tín hiệu biến động lớn.
3. **Cộng hưởng `Hybrid-Loss (L2 Ridge + L1 Tree)` & Khóa mô hình chính (`model_selection_locked.json`):** Kết hợp `Ridge L2` với `Tree L1` lấy đúng sở trường của hai thế giới: tất cả 3 biến thể Hybrid-Loss đều hạ sâu dưới `3.61%` và đánh bại `ens_l2` (`3.6610%`). Theo đúng quy tắc khóa chọn đã định nghĩa trước trên CV (*MAPE thấp nhất; trong ngưỡng `0.05 pp` ưu tiên RMSE thấp hơn*), **`ens_hybrid_ridge_hgb_l1`** (`3.5999%` MAPE, RMSE thấp nhất **`1,276.44 kW`**, đánh bại `ens_l2` trên cả 3 Zones, Peak MAE và toàn bộ 5 kịch bản Stress-test) **được khóa làm mô hình chính trước khi mở Holdout Test**. Hai biến thể `ens_hybrid_3way` (`0.50*ridge + 0.25*hgb_l1 + 0.25*xgb_l1`) và `ens_hybrid_ridge_xgb_l1` được giữ làm cấu hình đối chứng.

---

## 6. Đánh giá Độc lập trên Holdout Test 60 Ngày & Phân tích Sâu

Sau khi toàn bộ thiết kế đặc trưng (`v3`), chiến lược Ramadan (`S2`), hàm mất mát (`Hybrid-L1`) và lựa chọn mô hình chính (`ens_hybrid_ridge_hgb_l1`) được khóa cứng trên 4-fold CV, hệ thống tiến hành đánh giá 1 lần trên **60 ngày Holdout Test độc lập** (`2017-10-31 00:00 → 2017-12-29 23:00`, `1,440` cửa sổ 24h × 3 Zones = `103,680` cặp dự báo–thực đo).

### 6.1. Bảng tiến hóa 3 Mốc lớn trên Holdout Test (`S0-L2 → S2-L2 → S2-Hybrid-L1`)

**Bảng 8: Đối chiếu xuyên suốt 3 Mốc lịch sử trên Holdout Test 60 ngày cuối (`outputs/holdout_v3_ramadan_s2_hybrid_l1/holdout_3milestones_comparison.csv`)**

| Mốc thực nghiệm | Model ID | MAE (kW) | RMSE (kW) | MAPE (%) | $\Delta$ vs `naive_24h` | Z1 / Z2 / Z3 (%) | Peak MAE | Timing Err | Normal | Type 1 | Type 2 | Type 3a | Type 3b |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Baseline** | `naive_24h` | 900.50 | 1,466.12 | **4.582%** | 0.000 pp | 3.26 / 4.98 / 5.51 | 950.25 | 1.60h | 2.447% | 15.279% | 17.327% | 4.176% | 3.748% |
| **Mốc 1 (`S0-L2`)** | `ensemble_50_50` *(Ridge+XGB L2)* | 679.71 | 1,033.14 | **3.597%** | -0.985 pp | 2.46 / 3.16 / 5.17 | 715.84 | 1.17h | 2.610% | 8.280% | 11.752% | 2.972% | 2.872% |
| **Mốc 2 (`S2-L2`)** | `ensemble_50_50` *(+Ramadan S2)* | 654.74 | 1,008.77 | **3.502%** | -1.080 pp | 2.25 / 3.10 / 5.16 | 702.37 | 1.14h | 2.528% | **8.129%** | **11.640%** | 2.941% | 2.833% |
| **Mốc 3 (Khóa CV)** | **`ens_hybrid_ridge_hgb_l1`** | 648.66 | 1,005.64 | **3.487%** | **-1.095 pp** | 2.25 / 3.02 / 5.19 | 689.13 | 1.16h | 2.481% | 8.289% | 12.002% | 2.920% | 2.819% |
| *Mốc 3 (Hậu kiểm)* | `ens_hybrid_3way` *(50/25/25)* | **638.54** | **999.21** | 3.448% | -1.135 pp | **2.18 / 2.98** / 5.18 | **676.95** | **1.11h** | **2.403%** | 8.455% | 12.276% | **2.867%** | **2.773%** |
| *Mốc 3 (Hậu kiểm)* | `ens_hybrid_ridge_xgb_l1` | 643.53 | 1,002.67 | **3.443%** | **-1.140 pp** | 2.26 / 3.00 / **5.07** | 683.28 | 1.15h | 2.418% | 8.318% | 11.947% | 2.880% | 2.774% |

Nhìn qua 3 mốc lịch sử, từng bước cải tiến được khóa chặt từ CV đều chứng minh giá trị bền vững trên tương lai độc lập:
- **Mốc 1 → Mốc 2 (Can thiệp biên Ramadan `S2`):** Hạ thêm **`-0.095 pp`** MAPE (`3.597% → 3.502%`), giảm `-24.96 kW` MAE và `-24.38 kW` RMSE; trong đó thành phần `ridge_v3_base` đơn lẻ hưởng lợi rõ nhất từ `3.946% → 3.723%` (`-0.222 pp`).
- **Mốc 2 → Mốc 3 (Hybrid-Loss `L2 + L1`):** Mô hình được khóa trước từ CV **`ens_hybrid_ridge_hgb_l1`** tiếp tục giảm thêm ở hầu hết chỉ số cốt lõi: MAPE xuống **`3.487%`** (`-1.095 pp` so với `naive_24h`), MAE giảm xuống `648.66 kW`, Peak MAE tụt tiếp từ `702.37 → 689.13 kW`, và đặc biệt **lần đầu vượt qua `naive_24h` sát ngưỡng ngày thường** (`Normal = 2.481%` vs `2.447%`).
- **Đối chứng hậu kiểm (tính trung thực khoa học):** Do tuân thủ quy tắc không chọn lại mô hình theo Test, `ens_hybrid_ridge_hgb_l1` (`3.487%`) là con số báo cáo chính thức. Tuy nhiên quan sát hậu kiểm cho thấy hai biến thể có mặt **`xgb_l1_v3_weather`** tiến vượt bậc lên **`3.443%`** (`ens_hybrid_ridge_xgb_l1`) và **`3.448%`** (`ens_hybrid_3way`, đạt kỷ lục **RMSE < 1,000 kW** = `999.21 kW`, Peak MAE `676.95 kW`, Normal `2.403%` < `naive_24h`).

---

### 6.2. Phân tích theo Zone, Horizon $h=1..24$ & Vai trò thời tiết mùa đông

**Bảng 9: Chi tiết kết quả Mốc 3 (`S2-Hybrid-L1`) trên Holdout Test theo tổng thể và từng khu vực (`outputs/holdout_v3_ramadan_s2_hybrid_l1/holdout_overall_metrics.csv`, `holdout_by_zone_metrics.csv`)**

| Model ID | Overall MAE / RMSE / MAPE | `zone_1` MAPE / MAE | `zone_2` MAPE / MAE | `zone_3` MAPE / MAE | Mean Bias (kW) | Under-pred (%) |
| :--- | :---: | :---: | :---: | :---: | ---: | ---: |
| **`ens_hybrid_ridge_hgb_l1`** *(Khóa CV)* | 648.66 / 1,005.64 / **3.487%** | 2.252% / 637.91 | 3.024% / 681.02 | 5.186% / 627.04 | +42.36 | 48.1% |
| `ens_hybrid_3way` *(Hậu kiểm)* | **638.54** / **999.21** / 3.448% | **2.180%** / **617.59** | **2.981%** / **671.57** | 5.181% / 626.47 | **+15.07** | **49.6%** |
| `ens_hybrid_ridge_xgb_l1` *(Hậu kiểm)* | 643.53 / 1,002.67 / **3.443%** | 2.256% / 637.29 | 3.002% / 679.68 | **5.070%** / **613.63** | +27.96 | 48.6% |
| `xgb_l1_v3_weather` | 651.58 / 1,020.98 / 3.537% | 2.180% / 618.82 | 3.051% / 686.63 | 5.380% / 649.29 | -39.52 | 53.2% |
| `hgb_l1_v3_base` | 682.19 / 1,045.61 / 3.721% | 2.289% / 653.08 | 3.165% / 705.98 | 5.708% / 687.53 | -10.72 | 52.0% |
| `ridge_v3_base` | 707.39 / 1,060.36 / 3.723% | 2.637% / 744.93 | 3.264% / 740.58 | 5.269% / 636.67 | +95.44 | 45.2% |
| `naive_24h` | 900.50 / 1,466.12 / 4.582% | 3.259% / 933.20 | 4.978% / 1,103.86 | 5.510% / 664.44 | +12.16 | 48.9% |
| `naive_168h` | 1,040.90 / 1,612.56 / 5.985% | 3.085% / 875.57 | 4.352% / 979.83 | 10.519% / 1,267.30 | +61.22 | 48.1% |

![So sánh Holdout MAPE tổng thể và theo từng Zone ở Mốc 3](outputs/holdout_v3_ramadan_s2_hybrid_l1/01_holdout_overall_by_zone.png)
*Hình 10: Holdout MAPE tổng thể và phân tách theo 3 Zone — `zone_1` và `zone_2` đạt hiệu suất xuất sắc (`2.18%–3.02%`), riêng `zone_3` có mẫu số nhỏ vào mùa đông.*

![Đường cong Holdout MAPE theo horizon h=1..24 trên 3 Zone](outputs/holdout_v3_ramadan_s2_hybrid_l1/02_holdout_mape_by_horizon.png)
*Hình 11: Đường cong Holdout MAPE theo bước dự báo $h=1..24$ trên 3 Zone (Mốc 3).*

**Hai phân tích cơ chế nổi bật:**
1. **Nghịch lý `Zone 3` (MAE nhỏ nhất nhưng MAPE cao nhất):** Trên Holdout Test, `zone_3` có MAE tuyệt đối **thấp nhất trong 3 vùng** (`613.63–627.04 kW`), nhưng MAPE lại ở mức `5.070%–5.186%` do mức phụ tải nền mùa đông tháng 11–12 của Zone 3 tụt xuống rất thấp (`~12,000–13,500 kW`, bằng 1/3 đỉnh hè), làm thu hẹp mẫu số tỉ lệ phần trăm. Trong khi đó ở `zone_1` và `zone_2`, các mô hình Hybrid cắt giảm hơn `1.0–2.0 pp` MAPE so với `naive_24h` (`2.18%–2.25%` vs `3.26%`; `2.98%–3.02%` vs `4.98%`).
2. **Vì sao `XGBoost L1` + thời tiết trỗi dậy trên Holdout mùa đông so với CV?** Ở 4-fold CV (tháng 7–10), `hgb_l1_v3_base` (`3.743%`) nhỉnh hơn nhẹ `xgb_l1_v3_weather` (`3.762%`); nhưng trên Holdout tháng 11–12, `xgb_l1_v3_weather` (`3.537%`) vượt `hgb_l1_v3_base` (`3.721%`) tới **`0.184 pp`** (đặc biệt trên `zone_3`: `5.380%` vs `5.708%`). Nguyên nhân nằm ở cấu trúc thời tiết mùa đông (nhiệt độ thấp hơn ngưỡng $22^\circ\text{C}$, độ ẩm thay đổi mạnh theo `humidity_diff_24h`) kết hợp sự tương thích cao giữa hệ số điều chuẩn cây của `XGBoost` với `v3_weather`.
3. **Động lực theo Horizon $h=1..24$:** Trên cả 3 vùng, sai số ở $h=1..4$ thấp đột biến nhờ quán tính `load_now` và `load_diff_1h`, tăng dần đến vùng bình nguyên ở $h=10..20$ rồi giữ ổn định quanh ngưỡng trung bình mà không sụp đổ như `v1` nhờ sự có mặt của `target_load_lag24h` và `target_load_lag168h`.

---

### 6.3. Peak Error 24h & Stress-test 3 kịch bản trên Holdout Test

Hệ thống đánh giá chất lượng vận hành thực tiễn qua **Peak Error theo cửa sổ 24h** (`1,440` cửa sổ/zone) và **Stress-test 5 lát cắt biến động**, với toàn bộ ngưỡng phân vị ramp (`Q95` tăng dương và `Q90` tuyệt đối) chỉ tính trên tập Train (`<= 2017-10-29 23:00`):
- `zone_1`: `Q95_pos_ramp = 4,844.27 kW`, `Q90_abs_ramp = 4,795.77 kW`
- `zone_2`: `Q95_pos_ramp = 3,057.72 kW`, `Q90_abs_ramp = 2,912.68 kW`
- `zone_3`: `Q95_pos_ramp = 3,590.99 kW`, `Q90_abs_ramp = 3,326.06 kW`

**Bảng 10: Kết quả Peak Error 24h & Stress-test 5 kịch bản trên Holdout Test Mốc 3 (`outputs/holdout_v3_ramadan_s2_hybrid_l1/holdout_peak_metrics.csv`, `holdout_stress_test.csv`, `holdout_summary.md`)**

| Model ID | Peak MAE | $\Delta$ Peak vs `naive_24h` | Peak MAPE | Peak Bias | Timing Err | Normal | Type 1 (`>8%`) | Type 2 (Double `>8%`) | Type 3a (`≥Q95`) | Type 3b (`≥Q90`) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`ens_hybrid_ridge_hgb_l1`** *(Khóa CV)* | 689.13 | -261.12 | 2.478% | -232.96 | 1.16h | 2.481% | 8.289% | 12.002% | 2.920% | 2.819% |
| `ens_hybrid_3way` *(Hậu kiểm)* | **676.95** | **-273.30** | **2.444%** | -228.31 | 1.11h | **2.403%** | 8.455% | 12.276% | **2.867%** | **2.773%** |
| `ens_hybrid_ridge_xgb_l1` *(Hậu kiểm)* | 683.28 | -266.96 | **2.444%** | -237.44 | 1.15h | 2.418% | 8.318% | 11.947% | 2.880% | 2.774% |
| `xgb_l1_v3_weather` | 686.16 | -264.09 | 2.501% | -219.01 | **1.09h** | 2.427% | 8.916% | 12.881% | 2.897% | 2.823% |
| `hgb_l1_v3_base` | 728.80 | -221.45 | 2.685% | **-210.05** | 1.18h | 2.667% | 8.851% | 12.980% | 3.054% | 3.007% |
| `ridge_v3_base` | 752.57 | -197.68 | 2.664% | -255.87 | 1.35h | 2.801% | **8.045%** | **11.233%** | 3.168% | 3.033% |
| `naive_24h` | 950.25 | 0.00 | 3.241% | -216.08 | 1.60h | 2.447% | 15.279% | 17.327% | 4.176% | 3.748% |
| `naive_168h` | 1,113.17 | +162.92 | 4.392% | -66.21 | 1.13h | 5.398% | 9.156% | 16.541% | 4.836% | 4.658% |

![Peak Error 24h và Thiên lệch trung bình trên Holdout Mốc 3](outputs/holdout_v3_ramadan_s2_hybrid_l1/03_holdout_peak_and_bias.png)
*Hình 12: Peak MAE, sai lệch thời điểm đỉnh (Timing Error) và sai lệch có dấu (Bias) trên Holdout Mốc 3.*

![Stress-test 3 kịch bản biến động mạnh trên Holdout Mốc 3](outputs/holdout_v3_ramadan_s2_hybrid_l1/04_holdout_stress_test_3types.png)
*Hình 13: Stress-test 5 kịch bản — mô hình Hybrid-Loss giảm tới ~45%–48% sai số so với `naive_24h` khi biến động mạnh.*

**Diễn giải bản chất vận hành:**
- **Cắt giảm mạnh Peak Error & Timing Error:** So với `naive_24h` (`950.25 kW`, lệch giờ đỉnh `1.60h`), các mô hình Hybrid giảm Peak MAE tới **`261–273 kW`** (còn `676.95–689.13 kW`) và kéo sai số thời điểm đỉnh xuống **`1.11–1.16h`** (`-0.44` đến `-0.49` giờ). Riêng ở `zone_1`, Peak MAPE chỉ còn **`1.55%–1.57%`** (so với `2.60%` của `naive_24h`), độ lệch giờ đỉnh chỉ **`0.54–0.57` giờ**.
- **Tại sao mô hình vẫn mang thiên lệch thiếu ở đỉnh (`Peak Bias ≈ -228` đến `-233 kW`)?** Phần lớn nguyên nhân nằm ở `zone_2` (Under-pred tại đỉnh `70.1%–72.1%`), nơi đỉnh buổi tối tháng 11–12 tăng tốc gắt trong thời gian ngắn khi không có biến dự báo nhiệt độ/bức xạ tương lai tại giờ đỉnh $T+h$.
- **Xác nhận đúng giả thuyết đánh đổi `L1 vs L2` từ CV ra Holdout:** Nhờ thành phần `ridge_v3_base` (L2 đạt `Type 1 = 8.045%`, `Type 2 = 11.233%`), các biến thể Hybrid-Loss giữ vững bản lĩnh trong các ngày chuyển chế độ (cắt giảm gần một nửa sai số so với `naive_24h` `15.279% / 17.327%`), đồng thời kết hợp phần cây `L1` để kéo `Normal` và `Ramp (Type 3a/3b)` xuống sâu (`2.40%–2.48%` và `2.77%–2.92%`, giảm ~30% sai số ramp so với `naive_24h` `4.176%`).

---

### 6.4. Kiểm chứng nhân quả `24/24 PASSED` & Tái lập triển khai `.joblib`

Trước khi kết thúc Bước 5C, hệ thống chạy tự động hai kiểm định kỹ thuật bắt buộc trên bộ mô hình Holdout cuối cùng (`outputs/holdout_v3_ramadan_s2_hybrid_l1/saved_models/`):
1. **Kiểm định bất biến tương lai (*Causality Future Mutation Check*):** Gây nhiễu ngẫu nhiên toàn bộ dữ liệu sau giờ phát hành $T$ trên đủ 24 bước dự báo $h=1..24$ cho cả 3 họ mô hình (`ridge`, `hist_gbm_l1`, `xgboost_l1`). Kết quả: **`24/24 PASSED`** (sai lệch đặc trưng bằng `0.0`), khẳng định tuyệt đối không có rò rỉ dữ liệu tương lai.
2. **Đóng gói và kiểm chứng tái nạp mô hình:** Lưu trọn bộ **`144` mô hình** (`24 horizons × 3 Zones × 2 thành phần` của mô hình khóa CV `ens_hybrid_ridge_hgb_l1`: 72 tệp `ridge_v3_base` + 72 tệp `hgb_l1_v3_base`) dưới định dạng `.joblib` kèm đối chiếu dự báo nạp lại trên tập Test: sai số tuyệt đối lớn nhất **`max_abs_diff = 3.64e-12 < 1e-10`**, bảo đảm sẵn sàng 100% cho suy luận thực tế và giao diện Demo (dự kiến ở bước tích hợp tiếp theo).

---

## 7. Kết luận, Hạn chế & Hướng phát triển

### 7.1. Bốn đóng góp cốt lõi của đồ án

1. **Chứng minh vai trò quyết định của `Feature Audit`, Target-aligned lags và Học phần dư (`v1 → v2 → v3`):** Trả lời trọn vẹn Câu hỏi 1 — không phải cứ tăng độ phức tạp thuật toán là giảm được sai số; việc vá điểm mù $h=6..18$ bằng `target_load_lag24h/168h`, chuyển mục tiêu sang $\Delta y_{24\text{h}}$ (triệt tiêu OOR% từ `17.61% → 0.42%`) và phân nhánh đặc trưng theo họ mô hình đã kéo 4-fold CV MAPE từ **`8.449%` (`v1`)** xuống **`3.824%` (`v3 ensemble`)**.
2. **Giải pháp can thiệp biên Ramadan tối giản (`S2_exclude_boundaries_only`):** Trả lời Câu hỏi 2 — chứng minh bằng kiểm định `Raw vs Residual` rằng học phần dư đã tự hấp thụ phần lõi Ramadan; chỉ cần loại đúng 6 ngày biên chuyển pha khỏi tập Train (`3.2%` số dòng) là đủ giúp giảm sai số nhất quán trên cả CV (`3.824% → 3.661%`) lẫn Holdout (`3.597% → 3.502%`).
3. **Chứng minh thực nghiệm phân phối Laplace & đề xuất `Hybrid-Loss (L2 + L1)`:** Trả lời Câu hỏi 3 — kiểm định MLE xác nhận phần dư $\Delta y_{24\text{h}}$ tuân theo phân phối Laplace ($\Delta\text{AIC} \approx +2,000$), lý giải vì sao cây `L1` thắng đậm cây `L2` ở ngày thường/giờ đỉnh trong khi `Ridge L2` thống trị ngày chuyển pha (`Type 1/2`). Phép ghép `Hybrid-Loss` cộng hưởng trọn vẹn hai ưu điểm và thắng toàn diện trên cả CV (`3.5999%`) lẫn Holdout (`3.487%` khóa CV; `3.443%–3.448%` đối chứng hậu kiểm).
4. **Quy trình chống rò rỉ 2 pha mẫu mực & sẵn sàng triển khai:** Toàn bộ ngưỡng đánh giá, nghiên cứu ablation và khóa lựa chọn đều hoàn tất trước khi mở Holdout 60 ngày cuối; pass `24/24` kiểm định nhân quả và tái nạp `144` `.joblib` ở sai số `3.64e-12`.

### 7.2. Hạn chế hiện tại

- **Chiều dài chuỗi chỉ có 1 năm (`2017`):** Mỗi mùa và sự kiện Ramadan chỉ xuất hiện duy nhất một lần, khiến mô hình không thể học chu kỳ năm và buộc phải loại bỏ biến mùa dài hạn.
- **Thiếu dự báo thời tiết tương lai (NWP) tại giờ đích $T+h$:** Do ràng buộc nhân quả chỉ dùng khí tượng quan sát trễ, ở các bước xa $h=12..24$ hoặc chiều tối nhiệt độ thay đổi nhanh (như `zone_2` vào mùa đông), mô hình còn thiên lệch thiếu nhẹ tại đỉnh 24h (`Peak Bias ≈ -233 kW`).
- **Tỉ lệ phần trăm trên `Zone 3` mùa đông nhạy với mẫu số nhỏ:** Mức tải nền `zone_3` giảm sâu về ~12 MW cuối năm khiến cùng một sai số tuyệt đối (~620 kW, nhỏ nhất 3 vùng) biểu hiện thành MAPE `~5.1%–5.2%`.

### 7.3. Hướng phát triển tiếp theo

1. **Bổ sung biến hiệu thời tiết và tích hợp dự báo NWP tại $T+h$:** Khi có API dự báo thời tiết theo giờ (Open-Meteo/ECMWF), tính $\widehat{\text{Temp}}_{T+h} - \text{Temp}_{T+h-24}$ để kích hoạt trực tiếp phản ứng nhiệt độ phi tuyến của từng khu vực vào giờ cao điểm.
2. **Trọng số Ensemble thích nghi theo mùa / nhánh 3 thành phần (`Ridge + HistGBM L1 + XGBoost L1`):** Khai thác sự trỗi dậy của `xgb_l1_v3_weather` trong mùa lạnh (`3.443%–3.448%`) thông qua cơ chế trộn 3 thành phần hoặc điều chỉnh trọng số động trên cửa sổ trượt gần nhất (*rolling recent CV*).
3. **Mở rộng Quantile Regression & Tích hợp giao diện Demo Streamlit:** Huấn luyện thêm bộ dự báo dải phân vị $(Q_{10}, Q_{50}, Q_{90})$ phục vụ lập dự phòng quay theo rủi ro, đồng thời kết nối bộ `144` `.joblib` đã kiểm định vào ứng dụng trực quan hóa 24 giờ trên Streamlit.

---

## Tài liệu tham khảo

1. **[1]** Salam, A., & El Hibaoui, A. (2018). *Power Consumption of Tetouan City* [Dataset]. UCI Machine Learning Repository (ID 849). DOI: `10.24432/C5B034`, Giấy phép: CC BY 4.0. URL: https://archive.ics.uci.edu/dataset/849/power+consumption+of+tetouan+city
2. **[2]** Salam, A., & El Hibaoui, A. (2018). *Comparison of Machine Learning Algorithms for the Power Consumption Prediction: Case Study of Tetouan City*. In *2018 6th International Renewable and Sustainable Energy Conference (IRSEC)*, IEEE, pp. 1–5. DOI: `10.1109/IRSEC.2018.8703007`.
3. **[3]** Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., & Duchesnay, É. (2011). *Scikit-learn: Machine Learning in Python*. *Journal of Machine Learning Research*, 12, 2825–2830.
4. **[4]** Chen, T., & Guestrin, C. (2016). *XGBoost: A Scalable Tree Boosting System*. In *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, pp. 785–794.
5. **[5]** Công ty Vận hành Hệ thống điện và Thị trường điện Quốc gia (NSMO/A0). *Bản tin vận hành hệ thống điện quốc gia*. URL: https://www.nsmo.vn/HeThongDien (khảo sát nguồn phụ tải Việt Nam).
6. **[6]** Zippenfenig, P. (2023). *Open-Meteo Historical Weather API (ERA5 Reanalysis)*. Giấy phép: CC BY 4.0. URL: https://open-meteo.com/en/docs/historical-weather-api (khảo sát nguồn thời tiết theo giờ).
7. **[7]** Meteostat. *Open Weather & Climate Data*. URL: https://meteostat.net/ (khảo sát nguồn dữ liệu khí tượng theo giờ).
