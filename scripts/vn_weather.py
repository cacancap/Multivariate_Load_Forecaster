"""Tải thời tiết ERA5 theo giờ (Open-Meteo) cho các điểm đại diện ba miền, rồi lấy trung bình có trọng số (dân số tỉnh).
Đầu ra: data/vietnam/weather/raw/<miền>_<điểm>.json, data/vietnam/weather/<miền>.csv, diem_dai_dien.csv (danh sách điểm và trọng số)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from load_forecaster.acquisition import CachedDownloader

URL = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES = {"temperature_2m": "temperature", "relative_humidity_2m": "humidity",
             "wind_speed_10m": "wind_speed", "shortwave_radiation": "general_diffuse",
             "diffuse_radiation": "diffuse"}
# Phạm vi ba miền (theo yêu cầu của nhóm):
#   Bắc  = từ Hà Tĩnh trở ra; Trung = Quảng Bình đến Khánh Hòa + 4 tỉnh Tây Nguyên (Kon Tum, Gia Lai, Đắk Lắk,
#   Đắk Nông); Nam = phần còn lại (Ninh Thuận, Bình Thuận, Lâm Đồng, Đông Nam Bộ, Đồng bằng sông Cửu Long).
# Mỗi tỉnh lấy một điểm là trung tâm tỉnh lỵ (tọa độ gần đúng). Trọng số = dân số tỉnh khoảng 2022, triệu người,
# làm tròn, NHẬP TAY từ trí nhớ, chưa đối chiếu bảng của Tổng cục Thống kê. Dân số chỉ là đại diện cho điện năng:
# tỉnh công nghiệp (Bắc Ninh, Bình Dương, Đồng Nai) tiêu thụ nhiều hơn tỷ lệ dân số.
# (khóa tệp, tỉnh, vĩ độ, kinh độ, trọng số)
POINTS = {
    "mien_bac": [
        ("ha_noi", "Hà Nội", 21.03, 105.85, 8.4), ("hai_phong", "Hải Phòng", 20.86, 106.68, 2.1),
        ("ha_long", "Quảng Ninh", 20.95, 107.08, 1.4), ("bac_ninh", "Bắc Ninh", 21.19, 106.07, 1.5),
        ("hai_duong", "Hải Dương", 20.94, 106.33, 2.0), ("hung_yen", "Hưng Yên", 20.65, 106.05, 1.3),
        ("thai_binh", "Thái Bình", 20.45, 106.34, 1.9), ("nam_dinh", "Nam Định", 20.42, 106.17, 1.9),
        ("thai_nguyen", "Thái Nguyên", 21.59, 105.85, 1.4), ("bac_giang", "Bắc Giang", 21.27, 106.19, 1.9),
        ("viet_tri", "Phú Thọ", 21.32, 105.40, 1.5), ("vinh_yen", "Vĩnh Phúc", 21.31, 105.60, 1.2),
        ("son_la", "Sơn La", 21.33, 103.91, 1.3), ("thanh_hoa", "Thanh Hóa", 19.81, 105.78, 3.7),
        ("vinh", "Nghệ An", 18.68, 105.68, 3.4), ("ha_tinh", "Hà Tĩnh", 18.34, 105.91, 1.3)],
    "mien_trung": [
        ("dong_hoi", "Quảng Bình", 17.47, 106.62, 0.9), ("dong_ha", "Quảng Trị", 16.82, 107.10, 0.6),
        ("hue", "Thừa Thiên Huế", 16.46, 107.59, 1.2), ("da_nang", "Đà Nẵng", 16.05, 108.20, 1.2),
        ("tam_ky", "Quảng Nam", 15.57, 108.47, 1.5), ("quang_ngai", "Quảng Ngãi", 15.12, 108.80, 1.3),
        ("quy_nhon", "Bình Định", 13.78, 109.22, 1.5), ("tuy_hoa", "Phú Yên", 13.09, 109.31, 0.9),
        ("nha_trang", "Khánh Hòa", 12.24, 109.20, 1.3), ("kon_tum", "Kon Tum", 14.35, 108.00, 0.6),
        ("pleiku", "Gia Lai", 13.98, 108.00, 1.6), ("buon_ma_thuot", "Đắk Lắk", 12.67, 108.04, 1.9),
        ("gia_nghia", "Đắk Nông", 12.00, 107.69, 0.7)],
    "mien_nam": [
        ("tp_hcm", "TP. Hồ Chí Minh", 10.82, 106.63, 9.3), ("thu_dau_mot", "Bình Dương", 10.99, 106.65, 2.7),
        ("bien_hoa", "Đồng Nai", 10.95, 106.82, 3.2), ("vung_tau", "Bà Rịa - Vũng Tàu", 10.35, 107.08, 1.2),
        ("tay_ninh", "Tây Ninh", 11.31, 106.10, 1.2), ("dong_xoai", "Bình Phước", 11.54, 106.90, 1.0),
        ("tan_an", "Long An", 10.53, 106.41, 1.7), ("my_tho", "Tiền Giang", 10.36, 106.36, 1.8),
        ("ben_tre", "Bến Tre", 10.24, 106.38, 1.3), ("vinh_long", "Vĩnh Long", 10.25, 105.97, 1.0),
        ("cao_lanh", "Đồng Tháp", 10.46, 105.63, 1.6), ("long_xuyen", "An Giang", 10.37, 105.43, 1.9),
        ("can_tho", "Cần Thơ", 10.04, 105.79, 1.2), ("rach_gia", "Kiên Giang", 10.01, 105.08, 1.7),
        ("soc_trang", "Sóc Trăng", 9.60, 105.97, 1.2), ("ca_mau", "Cà Mau", 9.18, 105.15, 1.2),
        ("da_lat", "Lâm Đồng", 11.94, 108.44, 1.3), ("phan_thiet", "Bình Thuận", 10.93, 108.10, 1.2),
        ("phan_rang", "Ninh Thuận", 11.57, 108.99, 0.6)],
}


def validate(payload: bytes) -> None:
    hourly = json.loads(payload).get("hourly") or {}
    missing = [name for name in VARIABLES if name not in hourly]
    if missing:
        raise ValueError(f"Phản hồi Open-Meteo thiếu biến: {missing}")


def read_point(payload: bytes) -> pd.DataFrame:
    frame = pd.DataFrame(json.loads(payload)["hourly"])
    frame.index = pd.to_datetime(frame.pop("time"))
    return frame.rename(columns=VARIABLES)[list(VARIABLES.values())].astype(float)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2022-01-01")
    parser.add_argument("--end", default="2026-01-01")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    out = Path(args.root) / "data/vietnam/weather"
    downloader = CachedDownloader(timeout=300)

    rows = []
    for region, points in POINTS.items():
        frames, weights = {}, {}
        for name, province, latitude, longitude, weight in points:
            path = out / "raw" / f"{region}_{name}_{args.start}_{args.end}.json"
            fresh = not path.exists()
            params = {"latitude": latitude, "longitude": longitude, "start_date": args.start,
                      "end_date": args.end, "hourly": ",".join(VARIABLES), "models": "era5",
                      "wind_speed_unit": "ms", "timezone": "Asia/Ho_Chi_Minh"}
            frames[name] = read_point(downloader.fetch(URL, path, validate, params=params))
            weights[name] = weight
            rows.append({"region": region, "province": province, "point": name, "latitude": latitude,
                         "longitude": longitude, "population_million_approx": weight})
            if fresh:
                time.sleep(5)
        stacked = pd.concat(frames, names=["point", "time"])
        # Trung bình có trọng số các điểm; thiếu ở điểm nào thì giờ đó để trống, không lấy trung bình lệch.
        wide = {column: stacked[column].unstack(level="point") for column in stacked.columns}
        weight = pd.Series(weights)
        mean = pd.DataFrame({column: (table * weight).sum(axis=1, min_count=1) / weight.sum()
                             for column, table in wide.items()})
        mean = mean.where(wide["temperature"].notna().all(axis=1))
        mean.index.name = "observation_time"
        mean.to_csv(out / f"{region}.csv", float_format="%.3f")
        spread = wide["temperature"]
        print(f"{region}: {len(points)} điểm, {len(mean):,} giờ, ô trống {int(mean.isna().sum().sum())}, "
              f"chênh nhiệt độ giữa các điểm trung bình {float((spread.max(axis=1) - spread.min(axis=1)).mean()):.1f}°C")
    pd.DataFrame(rows).to_csv(out / "diem_dai_dien.csv", index=False, encoding="utf-8-sig")

if __name__ == "__main__":
    main()
