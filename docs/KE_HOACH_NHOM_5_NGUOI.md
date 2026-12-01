# Phiếu phân công nhóm IT3190 · Dự báo phụ tải 24 giờ tại Tetouan

**Dùng trên nhánh làm việc chung (`main`, PR qua `planning`).** Kế hoạch chia công việc thành **2 giai đoạn**:
- **Giai đoạn 1 (Tuần 1–2):** Nối thông luồng chính **Zone 1** theo đúng **6 tệp hợp đồng cốt lõi** trong [HOP_DONG_BAN_GIAO.md](HOP_DONG_BAN_GIAO.md) (mỗi tệp đúng **1 chủ sở hữu**) để 5 người code song song ngay bằng bộ mẫu `data/tetouan_mock/`.
- **Giai đoạn 2 (Tuần 2–3):** Mở rộng đa vùng (**Zone 2–3**), chẩn đoán giờ đỉnh/tăng mạnh, bổ sung chỉ số đuôi (`WAPE`, `P95 AE`, `MBE`, `Skill Score`), **kiểm tra sức chống nhiễu** (`HuberRegressor`, nhiễu cảm biến, ngoại lai tập train), giải thích đặc trưng (`feature_importance`), ca minh họa (`case_studies`) và đóng gói báo cáo + slide bảo vệ.

Ngày bắt đầu ______ · Hạn nộp ______ · A ______ · B ______ · C ______ · D ______ · E ______

> **Trạng thái hiện tại:** Thành viên **A** đã có bản hoàn thiện sơ bộ trên nhánh `origin/EDA` (`observations.parquet`, kiểm toán, 4 hình EDA, khảo sát nguồn Việt Nam). Trước khi merge nhánh A vào `main`, A chỉ cần điều chỉnh 4 điểm nhỏ nêu tại mục 4 của [HOP_DONG_BAN_GIAO.md](HOP_DONG_BAN_GIAO.md).

---

## 1. Cả nhóm đang giải quyết bài toán gì?

Lúc **12:00 hôm nay**, dự báo phụ tải tại **13:00, 14:00, …, 12:00 ngày mai** (24 số cho 24 giờ tiếp theo). Dữ liệu Tetouan gốc ghi mỗi 10 phút; nhãn chấm là số đo tại đúng giờ tròn `HH:00` theo đơn vị gốc. Giả định tải tại `T` đã có, thời tiết quan sát trễ 1 giờ (`T - 1h`).

**Zone 1** là thực nghiệm chính. Sau khi luồng Zone 1 thông suốt và qua kiểm tra hợp đồng, nhóm mở rộng sang **Zone 2 và Zone 3** trên cùng quy tắc chia thời gian.

---

## 2. Bản đồ I/O cốt lõi & Làm việc song song ngay từ ngày 1

Để không ai phải chờ người đứng trước mới viết được code, nhóm dùng bộ mẫu nhẹ **`data/tetouan_mock/`** (7 tệp, chuẩn 100% schema Giai đoạn 1). Khi dữ liệu thật trong `data/tetouan/` sẵn sàng, mọi người chỉ đổi `--data-dir` sang `data/tetouan` mà không cần sửa cấu trúc bảng.

| Vai trò | Tệp sở hữu (đầu ra Giai đoạn 1) | Đầu vào mock để code ngay | Lệnh tự kiểm tra hợp đồng trước khi PR |
|---|---|---|---|
| **A · Dữ liệu** | `observations.parquet` | CSV/ZIP UCI thật (hoặc mock) | `python scripts/check_contracts.py --role A --data-dir data/tetouan_mock` |
| **B · Tạo mẫu** | `samples_<zone>.parquet`, `features.json`, `build_features()` | `data/tetouan_mock/observations.parquet` | `python scripts/check_contracts.py --role B --data-dir data/tetouan_mock --zone zone1` |
| **C · Huấn luyện** | `predictions.parquet`, `models/<zone>/`, `predict_saved()` | `data/tetouan_mock/samples_zone1.parquet`, `features.json`, `splits.json` | `python scripts/check_contracts.py --role C --run-dir data/tetouan_mock` |
| **D · Đánh giá** | `splits.json`, `scores.csv` | `data/tetouan_mock/observations.parquet`, `samples_zone1.parquet`, `predictions.parquet` | `python scripts/check_contracts.py --role D --data-dir data/tetouan_mock --run-dir data/tetouan_mock` |
| **E · Tích hợp** | `forecast.csv`, demo 24h, báo cáo & gói nộp | `data/tetouan_mock/observations.parquet`, `scores.csv`, `forecast.csv` | `python scripts/check_contracts.py --role E --run-dir data/tetouan_mock` |

---

## 3. Phân công chi tiết từng thành viên (Giai đoạn 1 & Giai đoạn 2)

### A · Dữ liệu, Kiểm toán & Khai phá
- **Giai đoạn 1 (cần chốt để merge `origin/EDA` vào `main`):**
  1. Tải [bộ UCI Tetouan](https://doi.org/10.24432/C5B034), giữ tệp gốc và SHA-256. Tạo `data/tetouan/observations.parquet` chuẩn hợp đồng G1 (`zone1_load..zone3_load`, 5 cột thời tiết, `source_line`, `event_id`).
  2. Trên **phần phát triển do D xác định** (`splits.json`, không chạm test), vẽ các hình EDA cơ sở (đường tải ngày 3 vùng, ngày thường vs cuối tuần, tải theo nhiệt độ, 1 cửa sổ tăng nhanh) kèm nhận xét & giả thuyết gửi B/D.
  3. Cập nhật 4 điểm đã rà trên `origin/EDA`: làm rõ mốc `origin_time` cuối train (`18/10 03:00`) vs `target_time` cuối phát triển (`19/10 03:00`), chuyển lưu ý sự kiện 20–21/04 và Ramadan về đúng phạm vi tập `train` của B/C.
- **Giai đoạn 2:** Hoàn thiện bảng khảo sát nguồn dữ liệu điện & thời tiết Việt Nam (Hà Nội, TP.HCM), đối chiếu số giờ trùng nếu ghép được tệp và ghi rõ phần thiếu.

### B · Tạo mẫu & Đặc trưng nhân quả
- **Giai đoạn 1:**
  1. Đọc `observations.parquet` của A, xuất `data/tetouan/samples_zone1.parquet` và `features.json` (`base` và `weather`), kèm hàm dùng chung `build_features(obs, origins, zone)`.
  2. Kiểm tra nghiêm tính nhân quả: thay đổi số liệu tải/thời tiết **sau** `origin_time` không làm thay đổi đầu vào tại `origin_time`. B **không** đưa `source_line`, `event_id` vào danh sách đặc trưng số.
- **Giai đoạn 2:**
  1. Xuất thêm `samples_zone2.parquet`, `samples_zone3.parquet`.
  2. Thử nghiệm các giả thuyết từ EDA của A (như loại bỏ `wind_speed`, thêm `max(0, nhiệt độ - 22)`, xử lý ảnh hưởng sự kiện 20–21/04 và tháng Ramadan trong tập `train` — lưu ý cờ `is_ramadan` luôn bằng `0` trên val/test nên chỉ có tác dụng khử nhiễu lúc train).
  3. Đọc `scores.csv` của D để giải thích việc thêm thời tiết giúp hay làm tăng sai số ở từng vùng.

### C · Xây dựng mô hình & Dự báo
- **Giai đoạn 1:**
  1. Đọc `samples_zone1.parquet`, `features.json` (từ B) và `splits.json` (từ D).
  2. Huấn luyện trực tiếp 24 mô hình cho 24 bước (`Ridge`, `Random Forest`, `SVR`, và biến thể `Ridge` bỏ thời tiết); fit mọi bước chuẩn hóa chỉ trên tập `train` từng lượt.
  3. Xuất `predictions.parquet`, `models/zone1/<model>-h<h>.joblib` và hàm `predict_saved(model_dir, features_df, zone, model)` cho D và E.
- **Giai đoạn 2:**
  1. Mở rộng huấn luyện cho Zone 2 và Zone 3 trên cùng `splits.json`.
  2. Bổ sung mô hình đối chứng hàm mất mát bền ngoại lai (**`HuberRegressor`**) để đối chiếu độ kháng nhiễu với `Ridge` (L2), đặc biệt trước các điểm nhảy tải trong tập train (như sự kiện 20–21/04).
  3. Xuất bảng độ quan trọng đặc trưng (`feature_importance`) ở `h=1` vs `h=24` để B và E giải thích cơ chế mô hình.

### D · Chia tập, Đối chứng & Đánh giá đa chiều
- **Giai đoạn 1:**
  1. Chốt trước `data/tetouan/splits.json` (80% phát triển / 20% kiểm thử, 3 fold mở rộng × 28 ngày, chừa embargo ≥ 24 giờ). Giao cho A (khóa EDA) và C (huấn luyện).
  2. Đọc `predictions.parquet` (từ C) và `day_lag`, `week_lag`, `y_true` (từ B), viết hai đối chứng `day_prior` và `week_prior`, chấm công bằng trên **cùng tập cặp giờ chung** và xuất `scores.csv` (`MAE`, `RMSE`, `MAPE`, `coverage` tổng hợp và theo từng horizon `1..24`).
- **Giai đoạn 2:**
  1. Bổ sung chỉ số đuôi & độ lệch vào bảng chấm mở rộng: `WAPE`, `P95 AE`, `MBE` (sai lệch có dấu), `Skill Score` so với `day_prior` (để so sánh công bằng 3 vùng) và độ lệch chuẩn qua 3 fold.
  2. Chấm giờ quan trọng: **đỉnh cửa sổ 24h** (độ lớn & độ lệch giờ) và **giờ tăng tải mạnh** (ngưỡng P95 mức tăng dương theo giờ trên `train`).
  3. Thực hiện **kiểm tra sức chống nhiễu** (nhiễu Gaussian/xung/đơ cảm biến khi suy luận bằng `build_features()` của B + nhiễm ngoại lai tập train) và phân tích lỗi theo giờ + chọn **2 ca minh họa** (1 tốt nhất, 1 sai nặng nhất) giao E.

### E · Tích hợp, Demo, Báo cáo & Trưởng nhóm
- **Giai đoạn 1:**
  1. Vận hành `python scripts/check_contracts.py --role all ...` trước mỗi lần ghép nhánh vào `main`.
  2. Dựng luồng demo gọi trực tiếp `build_features()` của B và `predict_saved()` của C để xuất `forecast.csv` (24 bước cho 1 giờ phát hành mẫu) và vẽ biểu đồ 24 giờ kèm đường thực đo từ `observations.parquet` của A; đối chiếu khớp số liệu với `scores.csv` của D.
- **Giai đoạn 2:**
  1. Hoàn thiện giao diện demo đa vùng, bổ sung biểu đồ giải thích mô hình, chống nhiễu và 2 ca minh họa từ C/D.
  2. Điều phối biên tập báo cáo PDF 7 chương, chuẩn bị slide & kịch bản bảo vệ 15 phút (5 người), `readme.txt` và gói ZIP nộp bài.

---

## 4. Lịch ba tuần & Quy tắc chống chờ nhau

| Khi nào | Mục tiêu cả nhóm cần đạt | Cách tránh chờ nhau |
|---|---|---|
| **Tuần 1** | Khóa hợp đồng G1–G6; merge phần A (`origin/EDA`) sau khi chỉnh 4 điểm; nối thông luồng **Zone 1** đầu-cuối trên `data/tetouan_mock/` rồi chuyển sang `data/tetouan/`. | B, C, D, E lấy tệp từ `data/tetouan_mock/` code độc lập ngay từ ngày 1, tự chạy `check_contracts.py --role <X>` trước khi PR. |
| **Tuần 2** | Hoàn tất chạy Zone 1 thật; chốt lựa chọn mô hình trên validation; triển khai song song các hạng mục Giai đoạn 2 (Zone 2–3, `Huber`, giờ quan trọng, chống nhiễu, khảo sát VN). | Chạy đánh giá Giai đoạn 2 tách thành bảng mở rộng riêng, không phá vỡ cấu trúc 6 tệp cốt lõi đang chạy ổn. |
| **Tuần 3** | Chốt kiểm thử cuối, đối chiếu số trên demo với `scores.csv`, ghép báo cáo 7 chương, tập duyệt bảo vệ 15 phút và đóng gói ZIP. | Mỗi số liệu đưa lên slide/PDF phải truy ngược được về tệp CSV/JSON kết quả đã kiểm tra hợp đồng. |
