# Kiểm toán dữ liệu Tetouan (UCI 849)

Dữ liệu và khai phá · **Ngày:** 25/11/2026
**Tái lập:** `python -m load_forecaster.tetouan_data audit` → [`audit.json`](audit.json)

Kết luận ngắn: tệp gốc **đầy đủ và sạch về mặt cấu trúc**: không thiếu, không trùng mốc, không có ô trống. Tuy vậy dữ liệu có **bốn hiện tượng bất thường về nội dung**  trước khi tạo đặc trưng và chấm điểm (mục 4). Chưa sửa giá trị nào.

## 1. Nguồn

| Mục | Giá trị |
|---|---|
| Bộ dữ liệu | Power Consumption of Tetouan City, UCI ID 849 |
| Tác giả | Salam & El Hibaoui (2018), IRSEC. Đưa lên UCI ngày 13/08/2023 |
| DOI · Giấy phép | [10.24432/C5B034](https://doi.org/10.24432/C5B034) · CC BY 4.0 |
| Tệp tải | [ZIP chính thức](https://archive.ics.uci.edu/static/public/849/power%2Bconsumption%2Bof%2Btetouan%2Bcity.zip) → lưu nguyên tại `data/tetouan/raw/uci849.zip` |
| SHA-256 ZIP | `3c4bf684161180937043a9fb65701a83d44b740b0d42f0492b6e7aec57ddbbfe` (khớp [NGUON_DU_LIEU.md](../../docs/NGUON_DU_LIEU.md)) |
| SHA-256 CSV | `ca8b2f30cf07dd872cb7f2aa45dac110ee38dbe5fc5910a6ff4bcc530dae3a40` |

Phạm vi: ba lưới phân phối (Zone 1–3) của thành phố Tetouan, bắc Maroc.

## 2. Cấu trúc

Tệp `Tetuan City power consumption.csv` có 9 cột, định dạng thời gian `tháng/ngày/năm giờ:phút`.

| Cột gốc | Tên chuẩn | Vai trò |
|---|---|---|
| `DateTime` | `observation_time` | Mốc đo |
| `Zone 1 Power Consumption` | `zone1_load` | Nhãn chính |
| `Zone 2  Power Consumption` | `zone2_load` | Nhãn mở rộng |
| `Zone 3  Power Consumption` | `zone3_load` | Nhãn mở rộng |
| `Temperature` | `temperature` | Thời tiết |
| `Humidity` | `humidity` | Thời tiết |
| `Wind Speed` | `wind_speed` | Thời tiết |
| `general diffuse flows` | `general_diffuse` | Thời tiết (bức xạ) |
| `diffuse flows` | `diffuse` | Thời tiết (bức xạ) |

⚠️ Tên cột Zone 2 và Zone 3 trong tệp gốc có **hai dấu cách** trước "Power". Đọc bằng tên gõ tay một dấu cách sẽ báo thiếu cột.

## 3. Kiểm tra thời gian và giá trị

| Kiểm tra | Kết quả |
|---|---|
| Số dòng dữ liệu | 52.416 (trang UCI ghi 52.417 vì tính cả dòng tiêu đề) |
| Khoảng thời gian | 01/01/2017 00:00 → **30/12/2017 23:50**: 364 ngày, **không có ngày 31/12** |
| Khoảng cách giữa hai mốc | 52.415/52.415 khoảng đều bằng 10 phút, dữ liệu đã sắp xếp |
| Mốc 10 phút thiếu · trùng · lệch lưới | 0 · 0 · 0 |
| Lưới giờ | 8.736 giờ, không thiếu giờ nào |
| Ô trống, ô không phải số, giá trị vô hạn | 0 ở cả 9 cột |
| Giá trị âm, bằng 0, ngoài miền vật lý | 0 ở cả 8 cột số |

| Cột | Min | Trung vị | Max | Trung bình |
|---|---:|---:|---:|---:|
| zone1_load | 13.895,7 | 32.265,9 | 52.204,4 | 32.345,0 |
| zone2_load | 8.560,1 | 20.823,2 | 37.408,9 | 21.042,5 |
| zone3_load | 5.935,2 | 16.415,1 | 47.598,3 | 17.835,4 |
| temperature | 3,25 | 18,78 | 40,01 | 18,81 |
| humidity | 11,34 | 69,86 | 94,80 | 68,26 |
| wind_speed | 0,050 | 0,086 | 6,483 | 1,959 |
| general_diffuse | 0,004 | 5,04 | 1.163 | 182,7 |
| diffuse | 0,011 | 4,46 | 936 | 75,0 |

Tương quan tải giữa các vùng: Z1–Z2 = 0,83 · Z1–Z3 = 0,75 · Z2–Z3 = 0,57.

## 4. Hiện tượng bất thường

**4.1 Chuyển tải giữa Zone 1 và Zone 2 ngày 20–21/04/2017 (quan trọng nhất).** Lúc 12:10 ngày 20/04, Zone 1 giảm từ 36.160 xuống 16.815, rồi từ 12:30 giữ quanh 26.700. Từ 12:50, Zone 2 tăng từ khoảng 21.500 lên khoảng 30.000 và giữ mức đó đến tối. So với cùng giờ thứ Năm tuần trước (13/04), lúc 13:00 Zone 1 thấp hơn khoảng 8.700 còn Zone 2 cao hơn khoảng 11.000, trong khi tổng hai vùng gần như không đổi (56.700 so với 54.400). Sáng 21/04 hai vùng lệch theo chiều ngược lại: Zone 1 khoảng 41.800, Zone 2 khoảng 16.800 lúc 12:00. Từ 17:00 ngày 21/04 tỉ trọng hai vùng trở lại bình thường (cùng giờ ngày 27/04 cũng bình thường). Giả thuyết: lưới điện được cấu hình lại, chuyển một phần phụ tải giữa hai lưới, chứ không phải nhu cầu thật thay đổi. Dòng CSV gốc: 15770–15788.
Đo bằng tỉ trọng Z1/(Z1+Z2) so với ngày thường của tháng 4, sự kiện kéo dài **[20/04 12:10, 21/04 17:00)**.
→ Khoảng này nằm hoàn toàn trong tập train của mọi lượt kiểm định và tập test, nên **D không cần chấm riêng**. *Cho B và C:* nhãn train và đặc trưng trễ 24h/168h trỏ vào khoảng này (tuần 21–28/04) sẽ sai lệch; B/C quyết định có xử lý hay không (chi tiết ở [QUY_TAC_LAM_SACH.md](QUY_TAC_LAM_SACH.md)).

**4.2 Đỉnh Zone 3 trong đợt nóng 23–27/07/2017.** Có 18 điểm vượt ngưỡng Q3 + 3×IQR (47.108), đều thuộc 5 ngày này. Giá trị cực đại 47.598,32636 xuất hiện đúng 2 lần (24/07 và 27/07). Nhiều khả năng đây là đỉnh tiêu thụ thật vào mùa nóng, **giữ nguyên, không coi là lỗi**. Việc giá trị max lặp lại y hệt có thể do thiết bị đo chạm ngưỡng; chưa kết luận.

**4.3 Tốc độ gió có hai chế độ.** Trung vị theo tháng khoảng 0,08 từ tháng 1 đến tháng 6 và tháng 11–12, nhưng khoảng 4,91 từ tháng 7 đến tháng 10 (hơn 90% số đo tháng 7–8 lớn hơn 1). Phân bố nhảy bậc như vậy giống thay đổi cảm biến hoặc đơn vị hơn là quy luật thời tiết.
→ *Đề xuất cho B:* xem xét kỹ trước khi dùng `wind_speed` làm đặc trưng, vì mô hình có thể học "mùa" qua cột này.

**4.4 Độ ẩm đứng yên.** Có 13 đoạn độ ẩm giữ nguyên từ 1 giờ trở lên (dài nhất 9 mốc = 1,5 giờ), đều ở mức 82–94%, 12/13 đoạn rơi vào ban đêm hoặc sáng sớm. Có thể do không khí gần bão hòa hoặc do độ phân giải của cảm biến. Mức ảnh hưởng nhỏ, chỉ ghi nhận.

*Không phải bất thường:* cột `diffuse` có 1.690 điểm vượt ngưỡng IQR vì ban đêm bức xạ gần 0, làm phân bố lệch mạnh.

## 5. Đã biết và giả định còn mở

**Đã biết:** tần suất 10 phút. Ba lưới phân phối của Tetouan. UCI ghi không có giá trị thiếu, và kiểm toán xác nhận điều này.

**Giả định còn mở**, nhóm giữ nguyên cách xử lý cho tới khi có bằng chứng:
1. **UCI để trống đơn vị cho cả 9 biến.** Giữ đơn vị nguồn và không quy đổi. Miền giá trị của nhiệt độ (3–40) và độ ẩm (11–95) phù hợp với °C và %, nhưng đó chỉ là suy luận.
2. Múi giờ và giờ mùa hè (DST) chưa xác nhận: dùng đồng hồ gốc của tệp, không chuyển sang UTC. *Bằng chứng gián tiếp (xem [EDA_TETOUAN.md](EDA_TETOUAN.md), mục Phát hiện bổ sung):* đồng hồ của tệp **nhất quán cả năm**. Tâm bức xạ trong ngày giữ quanh 13:00–13:20 suốt năm, không có bước nhảy 1 giờ; hình dạng tải trước và sau 26/03, 29/10 cũng không lệch 1 giờ. Vì vậy nhóm không cần xử lý DST trong tệp này.
3. Chưa rõ giá trị 10 phút là số đo tức thời hay trung bình của khoảng đo.
4. Thời điểm công bố số đo chưa được tái dựng: giả định tải tại giờ phát hành T đã có sẵn, thời tiết đến trễ 1 giờ (theo [kế hoạch nhóm](../../docs/KE_HOACH_NHOM_5_NGUOI.md)).

## 6. Hệ quả cho các thành viên khác

- **D:** giờ phát hành cuối cùng có đủ 24 giờ đích là **29/12/2017 23:00**. Lưới giờ có 8.736 giờ không thiếu, nên số cửa sổ dự kiến tính thẳng từ lưới này.
- **B:** dùng tên chuẩn ở mục 2. Lưu ý mục 4.1 và 4.3 khi chọn đặc trưng trễ và đặc trưng gió.
- **Nhiệm vụ 2 của A:** bảng sạch giữ nguyên giá trị gốc, đánh dấu (không xóa) các mốc trong mục 4.1, và không nội suy nhãn.
