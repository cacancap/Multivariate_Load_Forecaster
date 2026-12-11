"""Ghép thử nguồn thời tiết TP.HCM 
Hai nguồn độc lập:
- H2: Meteostat trạm 48900 Tân Sơn Nhất, theo giờ, ghi theo UTC.
- H4: Open-Meteo Historical (ERA5) tại ô lưới gần Tân Sơn Nhất, yêu cầu trả theo giờ Việt Nam (UTC+7).
Ghép thử 1 tuần theo giờ, dò độ lệch múi giờ bằng nhiệt độ, đếm số giờ trùng cả năm.
Ghi kết quả: reports/vietnam/ghep_thu_hcm.json
"""
from __future__ import annotations
import argparse
import gzip
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from load_forecaster.acquisition import CachedDownloader, write_json

METEOSTAT_URL = "https://data.meteostat.net/hourly/{year}/48900.csv.gz"
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
# Tọa độ sân bay Tân Sơn Nhất (gần đúng).
LATITUDE, LONGITUDE = 10.8188, 106.6520
VIETNAM_UTC_OFFSET = 7


def check_meteostat(payload: bytes) -> None:
    head = gzip.decompress(payload)[:200].decode("utf-8")
    if not head.startswith("year,month,day,hour,temp"):
        raise ValueError("Tệp Meteostat sai cấu trúc")


def check_open_meteo(payload: bytes) -> None:
    body = json.loads(payload)
    if "hourly" not in body or "temperature_2m" not in body["hourly"]:
        raise ValueError(f"Phản hồi Open-Meteo không có dữ liệu theo giờ: {str(body)[:200]}")


def load_meteostat(payload: bytes) -> pd.DataFrame:
    frame = pd.read_csv(io.BytesIO(gzip.decompress(payload)))
    frame.index = pd.to_datetime(frame[["year", "month", "day", "hour"]])  # UTC
    return frame.sort_index()


def load_open_meteo(payload: bytes) -> tuple[pd.DataFrame, dict]:
    body = json.loads(payload)
    frame = pd.DataFrame(body["hourly"])
    frame.index = pd.to_datetime(frame.pop("time"))  # giờ địa phương theo tham số timezone
    meta = {k: body.get(k) for k in ("latitude", "longitude", "elevation", "timezone",
                                     "timezone_abbreviation", "utc_offset_seconds")}
    return frame.sort_index(), meta


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--year", type=int, default=2021)
    parser.add_argument("--week-start", default="2021-01-04")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    raw = Path(args.root) / "data/vietnam/raw"
    downloader = CachedDownloader(timeout=300)

    met_payload = downloader.fetch(METEOSTAT_URL.format(year=args.year),
                                   raw / f"meteostat_48900_{args.year}.csv.gz", check_meteostat)
    om_params = {"latitude": LATITUDE, "longitude": LONGITUDE,
                 "start_date": f"{args.year}-01-01", "end_date": f"{args.year}-12-31",
                 "hourly": "temperature_2m,relative_humidity_2m", "models": "era5",
                 "timezone": "Asia/Ho_Chi_Minh"}
    om_payload = downloader.fetch(OPEN_METEO_URL, raw / f"open_meteo_era5_hcm_{args.year}.json",
                                  check_open_meteo, params=om_params)

    station = load_meteostat(met_payload)
    era5, era5_meta = load_open_meteo(om_payload)

    week = pd.date_range(args.week_start, periods=7 * 24, freq="h")
    local = era5["temperature_2m"].reindex(week)
    offsets = {}
    for offset in range(0, 10):
        shifted = pd.Series(station["temp"].reindex(week - pd.Timedelta(hours=offset)).to_numpy(), index=week)
        both = local.notna() & shifted.notna()
        offsets[f"UTC+{offset}"] = {"overlap_hours": int(both.sum()),
                                    "corr": round(float(local[both].corr(shifted[both])), 3),
                                    "mae": round(float((local[both] - shifted[both]).abs().mean()), 2)}

    shift = pd.Timedelta(hours=VIETNAM_UTC_OFFSET)
    station_local = station["temp"].copy()
    station_local.index = station_local.index + shift
    year_hours = pd.date_range(f"{args.year}-01-01", f"{args.year}-12-31 23:00", freq="h")
    a = era5["temperature_2m"].reindex(year_hours)
    b = station_local.reindex(year_hours)
    both_year = a.notna() & b.notna()

    result = {
        "meteostat_48900": {"rows": len(station), "start_utc": str(station.index.min()),
                            "end_utc": str(station.index.max()),
                            "temp_missing": int(station["temp"].isna().sum()),
                            "rhum_missing": int(station["rhum"].isna().sum()) if "rhum" in station else None},
        "open_meteo_era5": {"rows": len(era5), "start_local": str(era5.index.min()),
                            "end_local": str(era5.index.max()),
                            "temp_missing": int(era5["temperature_2m"].isna().sum()), **era5_meta},
        "week_join": {"week_start_local": args.week_start, "expected_hours": len(week), "by_offset": offsets},
        "full_year_at_utc_plus_7": {"expected_hours": len(year_hours),
                                    "overlap_hours": int(both_year.sum()),
                                    "corr": round(float(a[both_year].corr(b[both_year])), 3),
                                    "mae": round(float((a[both_year] - b[both_year]).abs().mean()), 2),
                                    "mean_bias_era5_minus_station": round(float((a[both_year] - b[both_year]).mean()), 2)},
    }
    out = Path(args.root) / "reports/vietnam/ghep_thu_hcm.json"
    write_json(out, result)
    best = max(offsets, key=lambda k: offsets[k]["corr"])
    y = result["full_year_at_utc_plus_7"]
    print(f"Meteostat 48900: {len(station):,} giờ, thiếu nhiệt độ {result['meteostat_48900']['temp_missing']}")
    print(f"ERA5 (Open-Meteo): {len(era5):,} giờ, múi giờ {era5_meta['timezone']}")
    print(f"Tuần {args.week_start}: trùng {offsets['UTC+7']['overlap_hours']}/{len(week)} giờ ở UTC+7 "
          f"(r = {offsets['UTC+7']['corr']}); độ lệch khớp nhất: {best} (r = {offsets[best]['corr']})")
    print(f"Cả năm: trùng {y['overlap_hours']}/{y['expected_hours']} giờ, r = {y['corr']}, MAE = {y['mae']}°. Đã ghi {out}")


if __name__ == "__main__":
    main()
