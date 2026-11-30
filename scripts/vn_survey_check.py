""" tải và ghép thử nguồn dữ liệu Hà Nội.

Ghép thử 1 tuần theo giờ, dò độ lệch múi giờ bằng nhiệt độ ngoài trời và bức xạ.
Ghi kết quả: reports/vietnam/ghep_thu.json
"""
from __future__ import annotations

import argparse
import gzip
import io
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from load_forecaster.acquisition import CachedDownloader, sha256, write_json

HANOI_RES_URL = ("https://data.mendeley.com/public-files/datasets/s9wkdww94w/files/"
                 "2ce0ad19-8850-4f30-bc3a-150a0833c61b/file_downloaded")
HANOI_RES_SHA256 = "26b5cd1df28194d351e96941a844aa5a815d215741adef43c3143b79720484f0"  # do Mendeley công bố
METEOSTAT_URL = "https://data.meteostat.net/hourly/{year}/48820.csv.gz"
VIETNAM_UTC_OFFSET = 7


def check_zip(payload: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if not any(name.endswith("_LR.csv") for name in archive.namelist()):
            raise ValueError("ZIP HANOI-Res không có tệp căn hộ")


def check_meteostat(payload: bytes) -> None:
    head = gzip.decompress(payload)[:200].decode("utf-8")
    if not head.startswith("year,month,day,hour,temp"):
        raise ValueError("Tệp Meteostat sai cấu trúc")


def load_apartment(payload: bytes, apartment: str) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        member = next(n for n in archive.namelist() if n.endswith(f"/{apartment}.csv"))
        frame = pd.read_csv(io.BytesIO(archive.read(member)), sep=";")
    # Cột Year/Month/Day là "năm tham chiếu" 2021; thời điểm đo thật nằm ở Data_Acquisition_Time.
    frame.index = pd.to_datetime(frame["Data_Acquisition_Time"], format="%d.%m.%Y %H:%M")
    return frame.sort_index()


def load_meteostat(payloads: list[bytes]) -> pd.DataFrame:
    frame = pd.concat(pd.read_csv(io.BytesIO(gzip.decompress(p))) for p in payloads)
    frame.index = pd.to_datetime(frame[["year", "month", "day", "hour"]])  # UTC
    return frame.sort_index()


def solar_centroid_by_month(series: pd.Series) -> dict:
    minutes = series.index.hour * 60 + series.index.minute
    daily = (series * minutes).groupby(series.index.date).sum() / series.groupby(series.index.date).sum()
    daily.index = pd.to_datetime(daily.index)
    return {str(k.date()): round(v / 60, 2) for k, v in daily.resample("MS").median().items()}


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apartment", default="AP1_LR")
    parser.add_argument("--week-start", default="2021-01-04")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    raw = Path(args.root) / "data/vietnam/raw"
    downloader = CachedDownloader(timeout=300)

    res_payload = downloader.fetch(HANOI_RES_URL, raw / "hanoi_res.zip", check_zip)
    if sha256(res_payload) != HANOI_RES_SHA256:
        raise ValueError("SHA-256 của HANOI-Res khác giá trị Mendeley công bố")
    met_payloads = [downloader.fetch(METEOSTAT_URL.format(year=y), raw / f"meteostat_48820_{y}.csv.gz",
                                     check_meteostat) for y in (2020, 2021)]
    apartment = load_apartment(res_payload, args.apartment)
    station = load_meteostat(met_payloads)
    on_hour = apartment[apartment.index.minute == 0]

    week = pd.date_range(args.week_start, periods=7 * 24, freq="h")
    local = on_hour["T_Outdoor"].reindex(week)
    offsets = {}
    for offset in range(0, 10):
        shifted = pd.Series(station["temp"].reindex(week - pd.Timedelta(hours=offset)).to_numpy(), index=week)
        both = local.notna() & shifted.notna()
        offsets[f"UTC+{offset}"] = {"overlap_hours": int(both.sum()),
                                    "corr": round(float(local[both].corr(shifted[both])), 3),
                                    "mae": round(float((local[both] - shifted[both]).abs().mean()), 2)}
    shift = pd.Timedelta(hours=VIETNAM_UTC_OFFSET)
    matched = station["temp"].reindex(on_hour.index - shift).notna().to_numpy() & on_hour["T_Outdoor"].notna().to_numpy()

    result = {
        "hanoi_res": {"apartment": args.apartment, "rows": len(apartment),
                      "acquisition_start": str(apartment.index.min()), "acquisition_end": str(apartment.index.max()),
                      "columns": [c for c in apartment.columns],
                      "has_electricity_column": any(k in c.lower() for c in apartment.columns
                                                    for k in ("kwh", "power", "energy", "load", "consumption")),
                      "solar_centroid_local_hour_by_month": solar_centroid_by_month(apartment["GHI"])},
        "meteostat_48820": {"rows": len(station), "start_utc": str(station.index.min()),
                            "end_utc": str(station.index.max()), "temp_missing": int(station["temp"].isna().sum())},
        "week_join": {"week_start_local": args.week_start, "expected_hours": len(week), "by_offset": offsets},
        "full_period_overlap_hours_at_utc_plus_7": int(matched.sum()),
        "full_period_hours": len(on_hour),
    }
    out = Path(args.root) / "reports/vietnam/ghep_thu.json"
    write_json(out, result)
    best = max(offsets, key=lambda k: offsets[k]["corr"])
    print(f"HANOI-Res {args.apartment}: {len(apartment):,} mốc 15 phút, "
          f"{result['hanoi_res']['acquisition_start']} -> {result['hanoi_res']['acquisition_end']}, "
          f"có cột điện năng: {result['hanoi_res']['has_electricity_column']}")
    print(f"Tuần {args.week_start}: trùng {offsets['UTC+7']['overlap_hours']}/{len(week)} giờ ở UTC+7 "
          f"(r = {offsets['UTC+7']['corr']}); độ lệch khớp nhất: {best} (r = {offsets[best]['corr']})")
    print(f"Cả kỳ: trùng {result['full_period_overlap_hours_at_utc_plus_7']}/{len(on_hour)} giờ. Đã ghi {out}")


if __name__ == "__main__":
    main()
