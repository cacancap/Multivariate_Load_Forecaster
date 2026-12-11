# Lấy dữ liệu về máy

## 0. Chuẩn bị (làm một lần)

Cần Python 3.12 trở lên (`scipy` trong `requirements.txt` không cài được trên 3.11).

```powershell
git fetch origin
git switch EDA          # khi PR của A đã merge thì dùng main
git pull
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
$env:PYTHONIOENCODING = "utf-8"    # để in được tiếng Việt
```

## 1. Tetouan (thực nghiệm chính)

```powershell
python -m load_forecaster.tetouan_data all
python scripts/check_contracts.py --role A --data-dir data/tetouan
```

Đúng khi thấy `Role A PASS: observations.parquet (52416 dòng, 10 cột)`. Mất khoảng một phút. Ý nghĩa từng cột: [tetouan/TU_DIEN_COT.md](tetouan/TU_DIEN_COT.md).

## 2. Ba miền Việt Nam (phần mở rộng, cân nhắc đưa vào thực nghiệm)

Chạy **đúng thứ tự**:

```powershell
python scripts/vn_nsmo_crawl.py --start 2022-01-01 --end 2025-12-31    # phụ tải NSMO, khoảng một giờ
python scripts/vn_weather.py                                           # thời tiết ERA5 2022–2025, vài phút
python scripts/vn_nsmo_dataset.py                                      # làm sạch và ghép
```

Kiểm tra:

```powershell
python scripts/check_contracts.py --role A --data-dir data/vietnam/mien_bac
python scripts/check_contracts.py --role A --data-dir data/vietnam/mien_trung
python scripts/check_contracts.py --role A --data-dir data/vietnam/mien_nam
```

Đúng khi cả ba đều `PASS` với `35064 dòng, 9 cột`.

Bốn năm 01/01/2022 – 31/12/2025. Kết quả: `data/vietnam/<miền>/observations.parquet`. Trong đó `zone1_load`, `zone2_load`, `zone3_load` là miền **Bắc, Trung, Nam**; thời tiết là của miền ghi ở tên thư mục. Chi tiết: [vietnam/nsmo/EDA_NSMO.md](vietnam/nsmo/EDA_NSMO.md).

### Nếu bị lỗi

- Crawl bị ngắt hoặc vài ngày lỗi mạng: chạy lại đúng lệnh đó, ngày đã tải được bỏ qua. Xem `failed_requests` trong `data/vietnam/nsmo/tom_tat.json`, phải rỗng trước khi sang bước tiếp theo.
- Máy chủ từ chối (401, 403, 429): script tự dừng. **Không tìm cách vượt**; xin bản dữ liệu từ A.
- Số liệu nguồn có thể được cập nhật về sau, nên kết quả có thể lệch nhẹ so với của A. Khi so sánh mô hình, cả nhóm nên dùng cùng một bản (xin A gửi file).

## 3. Lưu ý

- **Không commit hay chia sẻ ra ngoài** bất kỳ file nào trong `data/`. Dữ liệu NSMO có bản quyền và chưa có điều khoản cho dùng lại, mà kho GitHub này công khai.
- Chỉ chạy `vn_nsmo_crawl.py` khi thật sự cần, và không giảm thời gian nghỉ giữa các lần gọi.
- Sau khi chạy, nếu `git status` báo thay đổi trong `reports/` thì đừng commit các thay đổi đó.
