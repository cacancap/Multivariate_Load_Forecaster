# Phiếu hỏi của A gửi B và D

**Từ:** A · **Nhánh:** `EDA` · **Cách dùng:** B và D điền trực tiếp vào ô **Trả lời** (sửa file rồi commit, hoặc trả lời trong nhóm để A chép vào).

Mỗi câu đều có **phương án A đang dùng**. Phần của A đã hoàn thiện theo các phương án này. Nếu B hoặc D đồng ý thì không cần sửa gì; nếu chọn khác, A làm theo dòng **Nếu khác**.

> **Cập nhật theo hợp đồng bàn giao trên `main`** ([HOP_DONG_BAN_GIAO.md](../../docs/HOP_DONG_BAN_GIAO.md), mục 4): các câu **D1, D2, D4, D6, B2** đã được nhóm chốt và ghi kết quả bên dưới. B và D chỉ cần trả lời các câu còn mở (D3, D5, B1, B3, B4).

---

## Phần D (chia tập, chấm điểm)

Tệp liên quan: `valid_hours.csv`, `missing_labels.csv`, `QUY_TAC_LAM_SACH.md`, `EDA_TETOUAN.md`.

### D1. Mốc cắt phần phát triển
- **Câu hỏi:** Giờ đầu tiên của tập test là giờ nào?
- **Hiện đang dùng:** 80% đầu lưới giờ, tức test bắt đầu từ `2017-10-19 04:00`.
- **Nếu khác:** chạy `python scripts/tetouan_eda.py --dev-end "<mốc của D>"` rồi cập nhật số liệu trong `EDA_TETOUAN.md` và `BAO_CAO_PHAN_A.md`.
- [x] Đồng ý mốc hiện tại
- [ ] Dùng mốc khác: `____-__-__ __:00`

**Đã chốt (hợp đồng G2):** test bắt đầu `eval_start = 2017-10-19 04:00`. Cần phân biệt: `origin_time` cuối của train là `2017-10-18 03:00` (`train_end`), còn `target_time` cuối của phần phát triển là `2017-10-19 03:00`. EDA của A dùng đúng mốc này, không cần chạy lại.

### D2. Định nghĩa nhãn
- **Câu hỏi:** Nhãn của giờ đích là **giá trị đo tại đúng mốc HH:00**, không phải trung bình 6 mốc trong giờ, đúng không?
- **Hiện đang dùng:** giá trị tại mốc HH:00.
- **Nếu khác:** A thêm tùy chọn lấy trung bình giờ vào `hourly_labels()` và tạo lại `valid_hours.csv`.
- [x] Đúng, lấy giá trị tại HH:00
- [ ] Lấy trung bình giờ

**Đã chốt (hợp đồng, bảng G1):** D đối chiếu nhãn thực **tại đúng mốc `HH:00`**. Code chia tập của D trên `main` cũng chỉ dùng các mốc phút bằng 0. *Lưu ý cho B:* code chấm của D lấy `y_true` từ `samples_<zone>.parquet`, nên B phải lấy nhãn tại `HH:00`.

### D3. Tra ngược một giờ đích (tiêu chí hoàn thành của A)
- **Câu hỏi:** D chọn một giờ đích bất kỳ, chạy `trace_back` theo mục 3 của `QUY_TAC_LAM_SACH.md`. Giá trị có khớp dòng CSV gốc không?
- **Nếu không khớp:** A tìm lỗi, sửa và chạy lại toàn bộ.

| Giờ đích | Vùng | `source_line` | Khớp? |
|---|---|---|---|
| | | | |

**D trả lời:**

### D4. Sự kiện chuyển tải Z1↔Z2
- **Câu hỏi:** Trong [20/04/2017 12:10, 21/04/2017 17:00), 28 giờ đích của Z1/Z2 bị ảnh hưởng. D có báo thêm sai số **khi bỏ** các cửa sổ chứa những giờ này không?
- **A đang dùng:** giữ nguyên giá trị, gắn `event_id`, đề xuất chấm bình thường. *(Phương án "báo thêm một con số khi bỏ" không cần nữa, vì 28 giờ này không nằm trong tập chấm; xem kết luận bên dưới.)*
- **Nếu khác:** nếu D muốn loại hẳn, A đưa 28 giờ này vào `missing_labels.csv` với lý do `event`.
- [ ] Chấm bình thường và báo thêm số khi bỏ
- [x] Chỉ chấm bình thường
- [ ] Loại hẳn khỏi phép chấm

**Đã chốt (hợp đồng mục 4, điểm 1):** khoảng 20–21/04 nằm **hoàn toàn trong tập `train`** của cả 3 fold và tập test, nên không mẫu chấm nào chạm vào. **D không cần chấm lọc.** A giữ nguyên giá trị và cờ `event_id`. Lưu ý xử lý sự kiện được chuyển sang **B và C**, vì sự kiện ảnh hưởng nhãn train và đặc trưng trễ 24h/168h trong 21–28/04 (xem B4.3).

### D5. Ranh giới cuối dữ liệu (chỉ cần xác nhận đã đọc)
Dữ liệu không có ngày 31/12. Giờ phát hành cuối cùng có đủ 24 giờ đích là **29/12/2017 23:00**.
- [ ] Đã đọc

### D6. Giả thuyết từ EDA để D kiểm tra khi chấm (không bắt buộc)
Sai số theo giờ đích (dự kiến lớn nhất 18–21h); đối chứng "tuần trước" so với "ngày trước" vào Chủ nhật và thứ Hai; các giờ tăng tải mạnh.
- [ ] Sẽ kiểm tra
- [ ] Không kiểm tra

**Đã chốt (hợp đồng mục 4, điểm 2):** **bỏ yêu cầu D chấm riêng tháng Ramadan**, vì [27/05, 27/06) nằm hoàn toàn trong `train` (trước 27/07), không xuất hiện trong validation hay test. Các giả thuyết còn lại (theo giờ đích, theo thứ, giờ tăng mạnh) nằm trong phần chấm Giai đoạn 2 của D.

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
- **Hiện tại đề xuất:** bỏ.
- **Nếu B vẫn dùng:** A ghi rõ hạn chế này trong mục A.4 của báo cáo.
- [ ] Bỏ
- [ ] Vẫn dùng

**Đã chốt (hợp đồng mục 4, điểm 4):** A **giữ nguyên** cột `wind_speed` trong `observations.parquet`. Dùng hay loại cột này là **quyết định của B**, thể hiện trong `features.json`. Hạn chế của cột đã được ghi trong mục A.4 của báo cáo.

**B trả lời:**

### B3. Đặc trưng đề xuất từ EDA
- **Câu hỏi:** B dùng những đặc trưng nào dưới đây?
- **Nếu B không dùng:** A ghi lại để giải thích kết quả, không cần sửa gì.
- [ ] Mã hóa thứ trong tuần (thay cho cờ cuối tuần, vì chỉ Chủ nhật giảm rõ)
- [ ] `max(0, nhiệt độ − 22)` (tải theo nhiệt độ có ngưỡng khoảng 22°)
- [ ] Cờ `is_ramadan` cho [27/05, 27/06) (tải đêm tăng 27–55%). *Lưu ý:* cờ luôn bằng 0 trên val/test, chỉ có tác dụng khử nhiễu trong train
- [ ] Tải trễ 168h

**B trả lời:**

### B4. Lưu ý kỹ thuật (chỉ cần xác nhận đã đọc)
1. Tra đặc trưng trễ theo **mốc thời gian** (`reindex(t - 24h)`), không dịch theo số hàng. Thời tiết trễ 1h do B tạo.
2. `general_diffuse` là **bức xạ tổng** (GHI); `diffuse` là bức xạ khuếch tán.
3. Sự kiện 20–21/04 làm lệch nhãn train và đặc trưng trễ 24h/168h của Z1/Z2 trong khoảng 21/04–28/04. Toàn bộ nằm trong `train`, nên **B và C** quyết định có xử lý hay không. Không dùng `event_id`/`source_line` làm đặc trưng.
4. Đồng hồ của tệp nhất quán cả năm, **không cần xử lý DST**.
- [ ] Đã đọc

---

## Phần A cần chỉnh sửa gì sau khi có trả lời

| Câu | Nếu trả lời khác phương án của A | Thời gian |
|---|---|---|
| D1 | *(Đã chốt theo G2: không cần sửa; chỉ chạy lại nếu `splits.json` chính thức đổi mốc)* | 15–30 phút |
| D2 | Sửa `hourly_labels()`, tạo lại `valid_hours.csv`, chạy test | khoảng 30 phút |
| D3, B1 | Tìm và sửa lỗi nếu không khớp | tùy lỗi |
| D4 | *(Đã chốt: không cần sửa)* | n/a |
| B2 | Thêm một câu vào mục A.4 Hạn chế | 5 phút |
