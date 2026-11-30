# Phiếu hỏi của A gửi B và D

**Từ:** A · **Nhánh:** `feat/memberA` · **Cách dùng:** B và D điền trực tiếp vào ô **Trả lời** (sửa file rồi commit, hoặc trả lời trong nhóm để A chép vào).

Mỗi câu đều có **phương án A đang dùng**. Phần của A đã hoàn thiện theo các phương án này. Nếu B hoặc D đồng ý thì không cần sửa gì; nếu chọn khác, A làm theo dòng **Nếu khác**.

---

## Phần D (chia tập, chấm điểm)

Tệp liên quan: `valid_hours.csv`, `missing_labels.csv`, `QUY_TAC_LAM_SACH.md`, `EDA_TETOUAN.md`.

### D1. Mốc cắt phần phát triển
- **Câu hỏi:** Giờ đầu tiên của tập test là giờ nào?
- **Hiện đang dùng:** 80% đầu lưới giờ, tức test bắt đầu từ `2017-10-19 04:00`.
- **Nếu khác:** chạy `python scripts/tetouan_eda.py --dev-end "<mốc của D>"` rồi cập nhật số liệu trong `EDA_TETOUAN.md` và `BAO_CAO_PHAN_A.md`.
- [ ] Đồng ý mốc hiện tại
- [ ] Dùng mốc khác: `____-__-__ __:00`

**D trả lời:**

### D2. Định nghĩa nhãn
- **Câu hỏi:** Nhãn của giờ đích là **giá trị đo tại đúng mốc HH:00**, không phải trung bình 6 mốc trong giờ, đúng không?
- **Hiện đang dùng:** giá trị tại mốc HH:00.
- **Nếu khác:** A thêm tùy chọn lấy trung bình giờ vào `hourly_labels()` và tạo lại `valid_hours.csv`.
- [ ] Đúng, lấy giá trị tại HH:00
- [ ] Lấy trung bình giờ

**D trả lời:**

### D3. Tra ngược một giờ đích (tiêu chí hoàn thành của A)
- **Câu hỏi:** D chọn một giờ đích bất kỳ, chạy `trace_back` theo mục 3 của `QUY_TAC_LAM_SACH.md`. Giá trị có khớp dòng CSV gốc không?
- **Nếu không khớp:** A tìm lỗi, sửa và chạy lại toàn bộ.

| Giờ đích | Vùng | `source_line` | Khớp? |
|---|---|---|---|
| | | | |

**D trả lời:**

### D4. Sự kiện chuyển tải Z1↔Z2
- **Câu hỏi:** Trong [20/04/2017 12:10, 21/04/2017 17:00), 28 giờ đích của Z1/Z2 bị ảnh hưởng. D có báo thêm sai số **khi bỏ** các cửa sổ chứa những giờ này không?
- **A đang dùng:** giữ nguyên giá trị, gắn `event_id`, đề xuất chấm bình thường và báo thêm một con số khi bỏ.
- **Nếu khác:** nếu D muốn loại hẳn, A đưa 28 giờ này vào `missing_labels.csv` với lý do `event`.
- [ ] Chấm bình thường và báo thêm số khi bỏ
- [ ] Chỉ chấm bình thường
- [ ] Loại hẳn khỏi phép chấm

**D trả lời:**

### D5. Ranh giới cuối dữ liệu (chỉ cần xác nhận đã đọc)
Dữ liệu không có ngày 31/12. Giờ phát hành cuối cùng có đủ 24 giờ đích là **29/12/2017 23:00**.
- [ ] Đã đọc

### D6. Giả thuyết từ EDA để D kiểm tra khi chấm (không bắt buộc)
Sai số theo giờ đích (dự kiến lớn nhất 18–21h); đối chứng "tuần trước" so với "ngày trước" vào Chủ nhật và thứ Hai; các giờ tăng tải mạnh; tháng Ramadan [27/05, 27/06).
- [ ] Sẽ kiểm tra
- [ ] Không kiểm tra

**D trả lời:**

---

## Phần B (đặc trưng)

Tệp liên quan: `data/tetouan/observations.parquet` (tạo bằng `python -m load_forecaster.tetouan_data all`), `TU_DIEN_COT.md`, `EDA_TETOUAN.md`.

### B1. Đọc bảng và tra một hàng (tiêu chí hoàn thành của A)
- **Câu hỏi:** B đọc được bảng không? Lệnh `obs.loc["2017-03-01 13:00", "zone1_load"]` có ra `34517.10638` không?
- **Nếu không:** A kiểm tra phiên bản pandas/pyarrow và cách tạo bảng.
- [ ] Đọc được, ra đúng giá trị
- [ ] Lỗi (ghi lỗi bên dưới)

**B trả lời:**

### B2. Cột `wind_speed`
- **Câu hỏi:** B có bỏ `wind_speed` khỏi danh sách thời tiết chính không? Cột này gần như chỉ nằm trên hai bậc hẹp (khoảng 0,08 và khoảng 4,9), nhiều khả năng do cảm biến (mục 4 của `TU_DIEN_COT.md`).
- **A đề xuất:** bỏ.
- **Nếu B vẫn dùng:** A ghi rõ hạn chế này trong mục A.4 của báo cáo.
- [ ] Bỏ
- [ ] Vẫn dùng

**B trả lời:**

### B3. Đặc trưng đề xuất từ EDA
- **Câu hỏi:** B dùng những đặc trưng nào dưới đây?
- **Nếu B không dùng:** A ghi lại để giải thích kết quả, không cần sửa gì.
- [ ] Mã hóa thứ trong tuần (thay cho cờ cuối tuần, vì chỉ Chủ nhật giảm rõ)
- [ ] `max(0, nhiệt độ − 22)` (tải theo nhiệt độ có ngưỡng khoảng 22°)
- [ ] Cờ `is_ramadan` cho [27/05, 27/06) (tải đêm tăng 27–55%)
- [ ] Tải trễ 168h

**B trả lời:**

### B4. Lưu ý kỹ thuật (chỉ cần xác nhận đã đọc)
1. Tra đặc trưng trễ theo **mốc thời gian** (`reindex(t - 24h)`), không dịch theo số hàng. Thời tiết trễ 1h do B tạo.
2. `general_diffuse` là **bức xạ tổng** (GHI); `diffuse` là bức xạ khuếch tán.
3. Sự kiện 20–21/04 làm lệch đặc trưng trễ 24h/168h của Z1/Z2 trong khoảng 21/04–28/04.
4. Đồng hồ của tệp nhất quán cả năm, **không cần xử lý DST**.
- [ ] Đã đọc

---

## Tin nhắn ngắn gửi nhóm

> A đã đẩy phần dữ liệu Tetouan lên nhánh `feat/memberA`. Nhờ D điền các câu D1–D6 và B điền các câu B1–B4 trong `reports/tetouan/TRAO_DOI_VOI_B_D.md`. Mỗi câu đã có phương án A đang dùng; nếu đồng ý thì chỉ cần đánh dấu. Hai câu bắt buộc: **D3** (tra ngược một giờ đích) và **B1** (đọc bảng, tra một hàng).

## Việc A làm sau khi có trả lời

| Câu | Nếu trả lời khác phương án của A | Thời gian |
|---|---|---|
| D1 | Chạy lại EDA với mốc mới, cập nhật số liệu trong 2 file báo cáo | 15–30 phút |
| D2 | Sửa `hourly_labels()`, tạo lại `valid_hours.csv`, chạy test | khoảng 30 phút |
| D3, B1 | Tìm và sửa lỗi nếu không khớp | tùy lỗi |
| D4 | Thêm 28 giờ vào `missing_labels.csv` | khoảng 15 phút |
| B2 | Thêm một câu vào mục A.4 Hạn chế | 5 phút |
