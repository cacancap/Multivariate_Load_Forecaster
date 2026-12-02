# Khai phá dữ liệu Tetouan: quy luật phụ tải trên phần phát triển

**Dữ liệu và khai phá** để thực hiện phần B (chọn đặc trưng), D (thiết kế phép chấm), cả nhóm khi bảo vệ
**Tái lập:** `python scripts/tetouan_eda.py [--dev-end "<giờ test đầu tiên do D chốt>"]` → 4 hình `eda_*.png` và [eda_summary.json](eda_summary.json)

**Phạm vi:** chỉ phần phát triển, từ **01/01/2017 00:00 đến 19/10/2017 03:00** (6.988 giờ tròn, 80% đầu lưới giờ). Phần kiểm thử không được dùng cho các hình và quy luật (ngoại lệ duy nhất là kiểm toán đồng hồ ở mục 5). Mốc này khớp với ranh giới G2 trong [HOP_DONG_BAN_GIAO.md](../../docs/HOP_DONG_BAN_GIAO.md) (test bắt đầu `eval_start = 2017-10-19 04:00`).

> **Phân biệt hai mốc:** `19/10/2017 03:00` là **`target_time` cuối cùng** của phần phát triển (giờ đo cuối cùng mà EDA được nhìn). **`origin_time` cuối cùng** được dùng để sinh mẫu train là **`18/10/2017 03:00`** (= 19/10 03:00 − 24 giờ, ứng với `horizon = 24`). B/C/D dùng `train_end = 18/10 03:00` khi lọc mẫu theo `origin_time`.

Mọi số liệu đều lấy giá trị tại mốc HH:00 (giống nhãn), đơn vị tải là đơn vị nguồn.

## Tóm tắt cho B và D

| # | Phát hiện | Đề xuất cho B (đặc trưng) | Đề xuất cho D (chấm điểm) |
|---|---|---|---|
| 1 | Ba vùng cùng hình dạng ngày: đáy 6–7h, đỉnh 20h, dốc mạnh nhất 18h→20h | Giờ của giờ đích (sin/cos) là bắt buộc | Báo sai số theo giờ đích, chú ý 18–21h |
| 2 | Chỉ **Chủ nhật** giảm rõ (Z2 −9,7%); Thứ 7 gần như ngày thường; Zone 3 không có hiệu ứng cuối tuần | Mã hóa thứ trong tuần thay vì cờ "cuối tuần" | So đối chứng ngày trước với tuần trước vào CN và Thứ 2 |
| 3 | Tải theo nhiệt độ **có ngưỡng ~22°**: lúc 14:00 dốc gấp 5 (Z1) đến 25 lần (Z3) khi trên ngưỡng | Thử `max(0, nhiệt độ − 22)` cho Ridge | Thí nghiệm có/không thời tiết nên tách theo vùng |
| 4 | Dốc tối lặp lại hằng ngày nên đối chứng ngày trước bắt được; sai số lớn nhất của đối chứng là lúc chuyển từ CN sang Thứ 2 | Tải trễ 168h, thứ trong tuần | Báo riêng giờ tăng mạnh |
| 5 | **Ramadan + Eid (27/05–26/06)** làm tải lúc 0–3h tăng 27–55% | Có thể thử cờ `is_ramadan`. Cờ này luôn bằng 0 ở val/test nên chỉ giúp khử nhiễu tải đêm dị biệt trong train | Không cần: tháng Ramadan nằm hoàn toàn trong train (trước 27/07) |
| 6 | Đồng hồ của tệp nhất quán cả năm, không có bước nhảy DST | Không cần xử lý DST | n/a |

## 1. Hình 1: Đường tải điển hình theo giờ

![Hình 1](eda_1_daily_profile.png)

- **Nhận xét:** cả ba vùng có cùng hình dạng: thấp nhất lúc 6–7h, cao nhất lúc 20h. Tỉ lệ đỉnh/đáy là 1,93 (Z1), 1,92 (Z2) và 2,26 (Z3); Zone 3 "nhọn" nhất. Hai đường hình dạng của Zone 1 và 2 gần như trùng nhau, phù hợp với tương quan 0,83 trong kiểm toán.
- **Giả thuyết:** giờ của giờ đích là đặc trưng mạnh nhất. Sai số lớn nhất sẽ rơi vào các horizon có giờ đích 18–21h, nơi tải thay đổi nhanh nhất. *D kiểm tra bằng bảng sai số theo giờ đích.*

## 2. Hình 2: Ngày thường và cuối tuần

![Hình 2](eda_2_weekday_weekend.png)

- **Nhận xét:** so với trung bình cả kỳ, Chủ nhật thay đổi −4,8% (Z1), −9,7% (Z2), +0,7% (Z3). Thứ 7 chỉ +0,1% (Z1), −2,6% (Z2). Chênh lệch nằm ở buổi sáng – trưa; đỉnh tối gần như không đổi. Zone 3 không có hiệu ứng cuối tuần, có thể do khác loại phụ tải (khu dân cư hoặc du lịch so với khu làm việc).
- **Giả thuyết:** một cờ nhị phân "cuối tuần" (T7+CN) sẽ kém hơn mã hóa thứ trong tuần. Đối chứng tuần trước sẽ tốt hơn đối chứng ngày trước vào Chủ nhật và Thứ 2. *D kiểm tra bằng sai số của hai đối chứng tách theo thứ.*

## 3. Hình 3: Tải theo nhiệt độ ở cùng khung giờ

![Hình 3](eda_3_load_temperature.png)

Cố định giờ (04:00, 14:00, 20:00) để chu kỳ ngày không làm nhiễu quan hệ với nhiệt độ.

- **Nhận xét:** quan hệ **có ngưỡng**. Lúc 14:00, mỗi độ tăng thêm làm tải tăng:

  | Vùng | Dưới 22° | Từ 22° trở lên |
  |---|---:|---:|
  | Zone 1 | 94 | 470 |
  | Zone 2 | 75 | 590 |
  | Zone 3 | 47 | 1.171 |

  Mùa cũng gây nhiễu: Zone 3 tháng 7 trung bình 28.171 ở 27°, nhưng tháng 9 chỉ 14.910 dù vẫn 23°.
- **Giả thuyết:** Ridge dùng nhiệt độ thô không bắt được ngưỡng; thêm `max(0, nhiệt độ − 22)` sẽ giúp, còn Random Forest tự học được ngưỡng. Thời tiết có thể giúp Zone 3 nhiều nhất, nhưng đợt tăng tháng 7–8 của Zone 3 có thể do dân số mùa hè (Tetouan gần biển) chứ không chỉ do nhiệt. *B/D kiểm tra bằng thí nghiệm có/không thời tiết, tách theo vùng.*

## 4. Hình 4: Cửa sổ 24 giờ có tải tăng nhanh

![Hình 4](eda_4_ramp_window.png)

Chọn trong các cửa sổ phát hành lúc 12:00 của Zone 1, bỏ những cửa sổ chạm sự kiện chuyển tải 20–21/04: cửa sổ có bước tăng 1 giờ lớn nhất là **phát hành 12:00 Chủ nhật 26/03/2017**.

- **Nhận xét:** tải tăng **12.280 trong giờ 18:00→19:00**. Cùng giờ hôm trước cũng tăng 10.674, nên đối chứng ngày trước bắt được dốc tối. Đối chứng sai nhiều nhất lúc **08:00 sáng thứ Hai 27/03** (thấp hơn thực đo 6.177), vì nó lấy giá trị của sáng Chủ nhật.
- **Giả thuyết:** dốc tối là quy luật lặp lại, tương đối dễ dự báo. Sai số lớn đến từ chuyển ngày (Chủ nhật → Thứ 2), nên thứ trong tuần và tải trễ 168h giúp ở đây. *D chấm riêng giờ tăng mạnh theo ngưỡng P95 trên train.*

## 5. Phát hiện bổ sung

**Ramadan và Eid 2017.** Tỉ lệ tải đêm (1–3h) so với tải chiều (16–17h) của Zone 1 nhảy từ khoảng 0,77 lên 1,04 **đúng ngày 27/05**, rồi về lại khoảng 0,9 **từ ngày 27/06** (ngày 26/06, lễ Eid, vẫn cao). Trong khoảng [27/05, 27/06), tải lúc 0–3h cao hơn ngoài khoảng 27–55%, còn 8–12h thấp hơn 6–10%. Ranh giới được kiểm chứng bằng dữ liệu, khớp với lịch Ramadan 2017.

*Phạm vi ảnh hưởng:* toàn bộ khoảng này nằm **trong tập `train`** của cả 3 fold validation (từ 27/07) và tập test (từ 19/10), nên không ảnh hưởng trực tiếp đến phép chấm của D. Nếu B/C thử cờ `is_ramadan`, cần ghi rõ cờ này **luôn bằng 0 trên val/test**. Tác dụng duy nhất của cờ là giúp mô hình không học lệch theo tải đêm dị biệt trong train (*de-bias*), không phải để dự báo Ramadan.

**Đồng hồ của tệp nhất quán cả năm.** *Đây là kiểm tra thuộc kiểm toán dữ liệu, giống kiểm tra mốc thiếu, nên dùng toàn bộ tệp kể cả phần kiểm thử. Kiểm tra chỉ xét thời điểm, không rút ra mức tải hay quy luật nào để dùng cho mô hình.* Bức xạ bám theo giờ mặt trời, nên nếu đồng hồ có chuyển giờ mùa hè thì thời điểm "trưa mặt trời" sẽ nhảy 1 giờ. Tâm của đường bức xạ `general_diffuse` mỗi ngày giữ quanh 13:00–13:20 suốt năm, không có bước nhảy bền vững nào. Hình dạng tải ngày thường trong hai tuần trước và sau 26/03, 29/10 khớp nhau nhất ở độ lệch 0–10 phút, không phải 60 phút. Kết luận: không cần xử lý DST trong tệp này. Múi giờ tuyệt đối vẫn chưa xác nhận.

## 6. Hạn chế

- Dữ liệu chỉ có 1 năm, nên mỗi mùa và mỗi dịp lễ chỉ xuất hiện một lần. Các quy luật theo mùa chưa thể kiểm chứng lặp lại.
- Ngưỡng 22° được đọc từ hình rồi kiểm tra bằng độ dốc hai phía, chưa tối ưu hóa.
- Tương quan với nhiệt độ bị lẫn với mùa, nên không suy ra quan hệ nhân quả.
- Các số liệu phụ thuộc mốc cắt phần phát triển. Mốc hiện tại đã khớp G2 trong hợp đồng; nếu `splits.json` chính thức của D đổi `eval_start` của test, chạy lại `python scripts/tetouan_eda.py --dev-end "<eval_start mới>"`.
