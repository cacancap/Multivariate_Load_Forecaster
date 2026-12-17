# Thiết kế 9 cấu hình đặc trưng đầu vào (3 mô hình × 3 chế độ)

Tài liệu này chốt bộ đặc trưng đầu vào và biến mục tiêu cho **9 cấu hình** tương ứng với 3 họ mô hình (**Ridge**, **Random Forest**, **SVR**) chạy trên 3 chế độ thực nghiệm để so sánh có kiểm soát:

- **CĐ1 (Baseline thô, không thời tiết):** Bộ đặc trưng gốc ở dạng thô (15 cột) với biến mục tiêu trực tiếp $y_{T+h}$, dùng làm mốc so sánh công bằng cho cả 3 mô hình.
- **CĐ2 (Cải tiến lịch & học phần dư, không thời tiết):** Loại bỏ các đặc trưng gây nhiễu hoặc nhạy cảm với dịch chuyển mức tải theo mùa (`year_sin/cos`, `load_mean24h`, `load_max24h`), thiết kế mã hóa lịch/giờ phù hợp với từng thuật toán và chuyển biến mục tiêu sang **học phần dư** $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$.
- **CĐ3 (CĐ2 + thời tiết):** Giữ nguyên toàn bộ cải tiến và biến mục tiêu phần dư ở CĐ2, bổ sung các biến thời tiết quan sát hợp lệ để đo lường giá trị thực chất của khí tượng.

**Quy tắc chung áp dụng cho cả 9 cấu hình:**
- Mọi biến đầu vào đều đảm bảo tính **nhân quả** ($\le T$ tại giờ phát hành $T$); các biến thời tiết lấy độ trễ 1 giờ ($T - 1\text{h}$).
- Huấn luyện theo chiến lược **dự báo trực tiếp 24 mô hình** ($h = 1 \dots 24$).
- Mọi bộ biến đổi/chuẩn hóa (`StandardScaler`, `OneHotEncoder`, `TransformedTargetRegressor`) chỉ được `fit` trên tập huấn luyện của từng fold và từng bước dự báo $h$.
- Từ CĐ2 trở đi:
  - **Chuyển biến mục tiêu sang phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$** (khi dự báo sẽ phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$) để triệt tiêu dịch chuyển mức tải nền từ mùa hè (train) sang mùa đông (test).
  - **Loại bỏ `load_mean24h` và `load_max24h`** vì hai biến này phản ánh mức tải tuyệt đối trong 24h gần nhất, dễ gây lệch phân phối mùa hè → mùa đông khi học phần dư (đặc biệt với mô hình cây quyết định).
  - **Loại bỏ `year_sin`, `year_cos`** (do dữ liệu chỉ phủ 1 năm 2017, dễ gây ngoại suy sai ở tập Test cuối năm) và ở CĐ3 **loại bỏ `wind_speed_lag1h`** (do cảm biến nhảy bậc bất thường từ $\sim 0{,}08$ lên $\sim 4{,}91$).

---

## Bảng tổng quan 9 cấu hình

| Mô hình | Chế độ | Biến mục tiêu | Số cột đầu vào | Số chiều sau mã hóa | Tiền xử lý |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Ridge** | CĐ1 | Trực tiếp $y_{T+h}$ | 15 | 15 | `StandardScaler` cho toàn bộ $\mathbf{X}$ |
| **Ridge** | CĐ2 | Phần dư $\Delta y_{T+h}$ | 10 | 78 | `OneHotEncoder(target_hour, drop='first')` + tương tác CN/T2 × giờ + `passthrough(cờ)` + `StandardScaler(liên tục)` |
| **Ridge** | CĐ3 | Phần dư $\Delta y_{T+h}$ | 15 | 83 | Giống CĐ2 + `StandardScaler` cho 5 biến thời tiết (gồm `cooling_deg`) |
| **Random Forest** | CĐ1 | Trực tiếp $y_{T+h}$ | 15 | 15 | Không chuẩn hóa (thang đo gốc) |
| **Random Forest** | CĐ2 | Phần dư $\Delta y_{T+h}$ | 12 | 12 | Không chuẩn hóa; `target_hour` số nguyên $0..23$, không tương tác |
| **Random Forest** | CĐ3 | Phần dư $\Delta y_{T+h}$ | 16 | 16 | Không chuẩn hóa; giống CĐ2 + 4 biến thời tiết thang đo gốc |
| **SVR (RBF)** | CĐ1 | Trực tiếp $y_{T+h}$ | 15 | 15 | `StandardScaler` cho toàn bộ $\mathbf{X}$ + `TransformedTargetRegressor(StandardScaler)` cho $y$ |
| **SVR (RBF)** | CĐ2 | Phần dư $\Delta y_{T+h}$ | 17 | 17 | `StandardScaler` cho toàn bộ $\mathbf{X}$ (Fourier giờ bậc 3 + độ dốc tải + cờ) + `TransformedTargetRegressor` cho $\Delta y$ |
| **SVR (RBF)** | CĐ3 | Phần dư $\Delta y_{T+h}$ | 21 | 21 | Giống CĐ2 + `StandardScaler` cho 4 biến thời tiết |

---

## 1. Ridge (Hồi quy tuyến tính phạt L2)

### 1.1. Ridge — CĐ1: Không thời tiết, dữ liệu thô (Baseline gốc)

- **Biến mục tiêu:** Dự báo trực tiếp $y_{T+h}$.
- **Tiền xử lý:** `StandardScaler` cho toàn bộ 15 cột đầu vào (chính là cấu hình `ridge_no_weather` gốc trong báo cáo).

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Tải quá khứ | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `load_mean24h`, `load_max24h`, `day_lag`, `week_lag` | 9 | `StandardScaler` |
| Giờ đích | `hour_sin`, `hour_cos` | 2 | `StandardScaler` |
| Thứ trong tuần | `weekday_sin`, `weekday_cos` | 2 | `StandardScaler` |
| Mùa trong năm | `year_sin`, `year_cos` | 2 | `StandardScaler` |

**Vì sao cấu hình như vậy:**
- Đây là điểm chuẩn tối giản (`ridge_no_weather` gốc) dùng đúng 15 đặc trưng cơ bản và biến mục tiêu trực tiếp giống hệt RF CĐ1 và SVR CĐ1 để so sánh công bằng trước khi đưa các cải tiến theo họ mô hình vào.
- Ridge áp dụng phạt L2 ($\alpha \|\mathbf{w}\|_2^2$) phụ thuộc trực tiếp vào độ lớn trọng số, nên bắt buộc phải chuẩn hóa $\mathbf{X}$ về trung bình 0, độ lệch chuẩn 1 để các biến tải (hàng chục nghìn) và các biến `sin/cos` (trong $[-1, 1]$) được điều chuẩn công bằng.

### 1.2. Ridge — CĐ2: Không thời tiết, cải tiến lịch, tương tác giờ & học phần dư

- **Biến mục tiêu:** Học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ (phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$).
- **Tiền xử lý:** `OneHotEncoder(target_hour, drop='first')` (tạo 23 cột) + tương tác `is_sunday × hour_k` và `is_monday × hour_k` ($k = 1 \dots 23$) + `passthrough` cho 2 cờ nhị phân + `StandardScaler` cho 7 biến tải liên tục. Tổng **10 cột đầu vào → 78 chiều**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Tải quá khứ | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `day_lag`, `week_lag` | 7 | `StandardScaler` |
| Giờ đích | `target_hour` ($0..23$) | 1 → 23 | `OneHotEncoder(drop='first')` |
| Cờ ngày | `is_sunday`, `is_monday` | 2 | `passthrough` ($0/1$) |
| Tương tác CN × giờ | `is_sunday × hour_k` ($k = 1 \dots 23$) | 23 | Tự sinh từ OneHot × cờ |
| Tương tác T2 × giờ | `is_monday × hour_k` ($k = 1 \dots 23$) | 23 | Tự sinh từ OneHot × cờ |

**Vì sao cấu hình như vậy:**
- **Học phần dư $\Delta y_{T+h}$ và bỏ `load_mean24h`, `load_max24h`:** Tập train nằm từ tháng 1–10 (bao gồm đỉnh nóng mùa hè), còn tập test nằm cuối năm (tháng 10–12, tải nền thấp hơn). Dự báo độ chênh so với cùng giờ hôm trước $\Delta y_{T+h}$ luôn dao động quanh 0 và ổn định qua các mùa; việc loại bỏ `load_mean24h`, `load_max24h` giúp giảm bớt đặc trưng mức tải tuyệt đối dễ gây lệch phân phối mùa hè → mùa đông khi học phần dư.
- **OneHot giờ (`drop='first'`) thay cho `hour_sin/cos`:** Ridge là mô hình tuyến tính, nếu chỉ dùng 1 cặp sin/cos bậc 1 sẽ bị ép theo hình sin đối xứng, khó khớp đồng thời đáy 6–7h và đỉnh nhọn 20h; OneHot 23 chiều giúp mô hình gán hệ số tự do cho từng giờ trong ngày.
- **Thêm `is_monday` bên cạnh `is_sunday`, bỏ `weekday_sin/cos` và `year_sin/cos`:** EDA chỉ ra Thứ 7 gần như giống ngày thường nên không cần `weekday_sin/cos`; ngược lại, sáng Thứ 2 là lúc `day_lag` lấy mức tải thấp của Chủ nhật (điển hình ca 27/03 trong EDA) nên cần `is_monday` để bù đúng độ lệch chuyển ngày, đồng thời bỏ `year_sin/cos` do dữ liệu chỉ dài 1 năm.
- **Tương tác `(is_sunday / is_monday) × hour_k`:** Nếu chỉ có cờ `is_sunday`/`is_monday`, Ridge chỉ dịch toàn bộ đường chênh lệch cả ngày lên hoặc xuống một hằng số; 46 cột tương tác cho phép học *độ điều chỉnh 24 giờ riêng* cho Chủ nhật và Thứ 2 (dùng `drop='first'` ở cả OneHot lẫn tương tác để tránh trùng lặp cộng tuyến tại $k=0$ với cờ chính).
- **Không đưa `load_diff_1h`, `load_diff_24h` vào Ridge:** Với mô hình tuyến tính, hai biến hiệu này là tổ hợp tuyến tính chính xác của các cột đã có (`load_now - load_lag1h`, `load_now - load_lag24h`), không bổ sung thông tin mới mà chỉ làm tăng đa cộng tuyến.

### 1.3. Ridge — CĐ3: CĐ2 + thời tiết

- **Biến mục tiêu:** Học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ (phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$).
- **Tiền xử lý:** Giống hệt Ridge CĐ2, bổ sung `StandardScaler` cho 5 biến thời tiết trễ 1 giờ. Tổng **15 cột đầu vào → 83 chiều**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Toàn bộ CĐ2 | (như bảng Ridge CĐ2) | 10 → 78 | (như Ridge CĐ2) |
| Thời tiết ($T-1\text{h}$) | `temperature_lag1h`, `humidity_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` | 4 | `StandardScaler` |
| Ngưỡng điều hòa | `cooling_deg` $= \max(0, \text{temperature\_lag1h} - 22)$ | 1 | `StandardScaler` |

**Vì sao cấu hình như vậy:**
- **Bổ sung `cooling_deg`:** EDA Phần 3 chứng minh quan hệ tải – nhiệt độ đổi dốc đột ngột tại ngưỡng $\sim 22^\circ\text{C}$ (độ dốc tăng gấp 5,0 lần ở Zone 1, 7,9 lần ở Zone 2 và 24,9 lần ở Zone 3). Vì Ridge chỉ học quan hệ tuyến tính bậc 1, biến bản lề $\max(0, T - 22)$ cung cấp đúng độ gãy khúc điều hòa mùa nóng cho mô hình tuyến tính.
- **Loại bỏ `wind_speed_lag1h`:** Kiểm toán EDA cho thấy cảm biến gió nhảy bậc nhân tạo 60 lần giữa tháng 7–10 (4,91) và các tháng còn lại (0,08), gây nhiễu phân phối giữa Validation và Test.

---

## 2. Random Forest (Rừng ngẫu nhiên)

### 2.1. Random Forest — CĐ1: Không thời tiết, dữ liệu thô (Baseline gốc)

- **Biến mục tiêu:** Dự báo trực tiếp $y_{T+h}$.
- **Tiền xử lý:** Không chuẩn hóa (dữ liệu ở thang đo gốc). Tổng **15 cột**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Tải quá khứ | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `load_mean24h`, `load_max24h`, `day_lag`, `week_lag` | 9 | Thang đo gốc |
| Giờ đích | `hour_sin`, `hour_cos` | 2 | Thang đo gốc |
| Thứ trong tuần | `weekday_sin`, `weekday_cos` | 2 | Thang đo gốc |
| Mùa trong năm | `year_sin`, `year_cos` | 2 | Thang đo gốc |

**Vì sao cấu hình như vậy:**
- Dùng đúng 15 cột đầu vào thô và biến mục tiêu trực tiếp như Ridge CĐ1 và SVR CĐ1 để đánh giá thuần túy sự khác biệt giữa mô hình cây và mô hình tuyến tính/kernel trên cùng tập thông tin ban đầu.
- Cây quyết định chia nhánh bằng ngưỡng trên từng biến đơn lẻ nên hoàn toàn bất biến với phép co giãn tuyến tính; không dùng `StandardScaler` giúp giữ nguyên ý nghĩa vật lý trực tiếp tại các nút chia.

### 2.2. Random Forest — CĐ2: Không thời tiết, lịch số nguyên, độ dốc tải & học phần dư

- **Biến mục tiêu:** Học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ (phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$).
- **Tiền xử lý:** Không chuẩn hóa (thang đo gốc). Tổng **12 cột**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Tải quá khứ | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `day_lag`, `week_lag` | 7 | Thang đo gốc |
| Độ dốc tải | `load_diff_1h` (`load_now − load_lag1h`), `load_diff_24h` (`load_now − load_lag24h`) | 2 | Thang đo gốc |
| Giờ đích | `target_hour` | 1 | Số nguyên $0..23$ |
| Cờ ngày | `is_sunday`, `is_monday` | 2 | $0/1$ |

**Vì sao cấu hình như vậy:**
- **Học phần dư $\Delta y_{T+h}$ và bỏ `load_mean24h`, `load_max24h`:** Random Forest không ngoại suy được ngoài khoảng giá trị nhãn $y$ đã gặp lúc huấn luyện; chuyển sang dự báo $\Delta y_{T+h}$ đưa mục tiêu về miền dao động quanh 0 ở cả mùa hè lẫn mùa đông, đồng thời loại bỏ `load_mean24h`, `load_max24h` giúp cây hạn chế tách nhánh dựa trên mức tải nền tuyệt đối của mùa hè.
- **Giữ `target_hour` dạng số nguyên $0..23$, không dùng OneHot:** Cây quyết định chia theo khoảng giá trị liên tiếp; chỉ một phép chia `target_hour >= 18` đã tách gọn toàn bộ khối giờ cao điểm tối. Nếu mã hóa OneHot thành 24 cột thưa, mỗi lần chia chỉ tách được đúng 1 giờ riêng lẻ, làm cây phân mảnh và dễ bị tham số `max_features=0.7` bỏ sót đúng cột giờ cần thiết.
- **Không thêm cột tương tác CN/T2 × giờ:** Bản chất cây quyết định là phân hoạch đệ quy theo nhiều tầng (tách `is_sunday`/`is_monday` rồi tách tiếp `target_hour`), nên cây tự học được tương tác mà không cần tạo biến tương tác thủ công.
- **Thêm `load_diff_1h` và `load_diff_24h`:** Do mỗi nút của RF chỉ chia vuông góc với 1 trục tọa độ, cây không tự tính được hiệu giữa `load_now` và `load_lag1h`/`load_lag24h`. Đưa sẵn hai biến độ dốc giúp cây bắt trực tiếp đà tăng tải tức thời và mức chênh lệch so với hôm qua tại $T$.

### 2.3. Random Forest — CĐ3: CĐ2 + thời tiết

- **Biến mục tiêu:** Học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ (phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$).
- **Tiền xử lý:** Không chuẩn hóa (thang đo gốc). Tổng **16 cột**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Toàn bộ CĐ2 | (như bảng RF CĐ2) | 12 | Thang đo gốc |
| Thời tiết ($T-1\text{h}$) | `temperature_lag1h`, `humidity_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` | 4 | Thang đo gốc |

**Vì sao cấu hình như vậy:**
- **Không cần `cooling_deg`:** Khác với Ridge tuyến tính, cây quyết định vốn hoạt động bằng cách tìm ngưỡng chia tối ưu trên từng biến; khi có `temperature_lag1h`, RF có thể tự đặt điểm cắt quanh $\sim 22^\circ\text{C}$ để tách chế độ điều hòa mà không cần biến bản lề.
- Tiếp tục loại bỏ `wind_speed_lag1h` để tránh cây phân tách nhầm theo hai bậc cảm biến giữa tập phát triển và tập kiểm thử.

---

## 3. SVR (Máy vector hỗ trợ — Kernel RBF)

### 3.1. SVR — CĐ1: Không thời tiết, dữ liệu thô (Baseline gốc)

- **Biến mục tiêu:** Dự báo trực tiếp $y_{T+h}$.
- **Tiền xử lý:** `StandardScaler` cho toàn bộ $\mathbf{X}$ và `TransformedTargetRegressor(StandardScaler)` cho biến mục tiêu $y$. Tổng **15 cột**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Tải quá khứ | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `load_mean24h`, `load_max24h`, `day_lag`, `week_lag` | 9 | `StandardScaler` |
| Giờ đích | `hour_sin`, `hour_cos` | 2 | `StandardScaler` |
| Thứ trong tuần | `weekday_sin`, `weekday_cos` | 2 | `StandardScaler` |
| Mùa trong năm | `year_sin`, `year_cos` | 2 | `StandardScaler` |

**Vì sao cấu hình như vậy:**
- Dùng đúng 15 cột thô chuẩn hóa và biến mục tiêu trực tiếp làm baseline chung cho SVR.
- Kernel RBF đo khoảng cách Euclid $\|\mathbf{x}_i - \mathbf{x}_j\|_2^2$, còn biên không nhạy $\epsilon$ (ví dụ $\epsilon = 0{,}1$) được tính trực tiếp trên thang đo của $y$. Vì tải điện dao động hàng chục nghìn đơn vị, bắt buộc phải chuẩn hóa **cả $\mathbf{X}$ lẫn $y$** chỉ trên tập huấn luyện thì siêu tham số $(C, \epsilon, \gamma)$ mới hoạt động hợp lý.

### 3.2. SVR — CĐ2: Không thời tiết, Fourier giờ bậc 3, độ dốc tải & học phần dư

- **Biến mục tiêu:** Học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ (phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$).
- **Tiền xử lý:** `StandardScaler` cho toàn bộ 17 cột $\mathbf{X}$ và `TransformedTargetRegressor(StandardScaler)` cho $\Delta y$. Tổng **17 cột**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Tải quá khứ | `load_now`, `load_lag1h`, `load_lag2h`, `load_lag24h`, `load_lag168h`, `day_lag`, `week_lag` | 7 | `StandardScaler` |
| Độ dốc tải | `load_diff_1h`, `load_diff_24h` | 2 | `StandardScaler` |
| Giờ đích (Fourier bậc 3) | `hour_sin`, `hour_cos`, `hour_sin2`, `hour_cos2`, `hour_sin3`, `hour_cos3` | 6 | `StandardScaler` |
| Cờ ngày | `is_sunday`, `is_monday` | 2 | `StandardScaler` |

**Vì sao cấu hình như vậy:**
- **Học phần dư $\Delta y_{T+h}$ và bỏ `load_mean24h`, `load_max24h`:** Kernel RBF suy giảm mạnh khi điểm kiểm thử rơi xa vùng tâm dữ liệu huấn luyện (khiến SVR dự báo trực tiếp bị sai lệch nặng cuối năm). Học phần dư $\Delta y_{T+h}$ kết hợp bỏ `load_mean24h`, `load_max24h` giữ cho không gian đặc trưng và mục tiêu tập trung ổn định quanh 0, giúp SVR không bị kéo tụt bởi dịch chuyển tải nền theo mùa.
- **Dùng Fourier bậc 3 cho giờ đích (khác với Ridge và RF):** Kernel RBF tính độ tương đồng theo khoảng cách Euclid giữa các điểm:
  - Nếu dùng `target_hour` số nguyên như RF, khoảng cách giữa $23\text{h}$ và $0\text{h}$ bị tính thành 23 đơn vị dù thực tế chỉ cách 1 giờ.
  - Nếu dùng OneHot 24 chiều như Ridge, mọi cặp giờ khác nhau đều có khoảng cách bằng $\sqrt{2}$, làm mất tính lân cận ("18h gần 19h hơn là 3h") và làm loãng trọng số khoảng cách của các biến tải.
  - Fourier bậc 3 vừa bảo toàn tính vòng tròn ($23\text{h}$ liền kề $0\text{h}$), vừa bổ sung hài bậc 2 và bậc 3 giúp bề mặt RBF dễ khớp đường cong phụ tải có hai cực trị không đối xứng (đáy 6–7h sáng và đỉnh 20h tối).
- **Thêm `load_diff_1h`, `load_diff_24h` và `is_sunday`, `is_monday`:** Khoảng cách Euclid trong RBF nhạy với sự thẳng hàng theo từng trục đặc trưng; đưa sẵn độ dốc tải và hai cờ chuyển ngày giúp các support vector nhóm đúng các giai đoạn tăng tải nhanh hoặc chuyển chế độ Chủ nhật ↔ Thứ 2.
- **Không cần cột tương tác thủ công:** Kernel RBF bản thân là ánh xạ phi tuyến vào không gian vô hạn chiều nên tự tạo thành phần tương tác giữa các biến đầu vào.

### 3.3. SVR — CĐ3: CĐ2 + thời tiết

- **Biến mục tiêu:** Học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ (phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$).
- **Tiền xử lý:** Giống SVR CĐ2, bổ sung `StandardScaler` cho 4 biến thời tiết trễ 1 giờ. Tổng **21 cột**.

| Nhóm | Tên đặc trưng | Số cột | Cách xử lý |
| :--- | :--- | :---: | :--- |
| Toàn bộ CĐ2 | (như bảng SVR CĐ2) | 17 | `StandardScaler` |
| Thời tiết ($T-1\text{h}$) | `temperature_lag1h`, `humidity_lag1h`, `general_diffuse_lag1h`, `diffuse_lag1h` | 4 | `StandardScaler` |

**Vì sao cấu hình như vậy:**
- **Không thêm `cooling_deg`:** Kernel RBF là bộ ước lượng phi tuyến toàn cục nên có thể tự học phản ứng phi tuyến theo nhiệt độ trên biến `temperature_lag1h` mà không cần thêm biến bản lề rời rạc.
- Tương tự Ridge CĐ3 và RF CĐ3, loại bỏ `wind_speed_lag1h` để tránh làm lệch khoảng cách Euclid giữa mùa nóng (gió bậc cao) và cuối năm (gió bậc thấp).

---

## 4. Chốt cấu hình mục tiêu và xử lý đặc trưng

1. **Biến mục tiêu đã chốt:**
   - **CĐ1 (cả 3 mô hình):** Dự báo trực tiếp mức tải $y_{T+h}$ (giữ nguyên mốc chuẩn thô).
   - **CĐ2 và CĐ3 (cả 3 mô hình):** Học phần dư $\Delta y_{T+h} = y_{T+h} - y_{T+h-24}$ và phục hồi $\hat{y}_{T+h} = y_{T+h-24} + \widehat{\Delta y}_{T+h}$.
2. **Loại bỏ `load_mean24h` và `load_max24h` ở CĐ2 và CĐ3:** Đã xóa khỏi toàn bộ CĐ2/CĐ3 của cả Ridge, Random Forest và SVR nhằm giảm thiểu đặc trưng mức tải tuyệt đối dễ lệch phân phối mùa hè → mùa đông khi học phần dư (giữ nguyên trong CĐ1 làm mốc chuẩn gốc).
3. **Trạng thái tài liệu:** Toàn bộ 9 cấu hình đã thống nhất xong, sẵn sàng cài đặt script và chạy thực nghiệm so sánh 3 chế độ.
