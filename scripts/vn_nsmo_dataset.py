"""Làm sạch phụ tải NSMO và ghép thời tiết thành ba bảng cùng định dạng observations.parquet (G1).
"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from load_forecaster.acquisition import write_json

LOADS = {"mien_bac_mw": "zone1_load", "mien_trung_mw": "zone2_load", "mien_nam_mw": "zone3_load"}
WEATHER = ["temperature", "humidity", "wind_speed", "general_diffuse", "diffuse"]
REGIONS = ["mien_bac", "mien_trung", "mien_nam"]

# (mã, từ, đến) – đầu đóng, cuối mở. Lịch nghỉ lễ theo lịch nghỉ của cán bộ, công chức (kể cả ngày nghỉ bù và
# cuối tuần liền kề). 2022–2023 đã đối chiếu thông báo của Bộ LĐTB&XH và công văn 8056/VPCP-KGVX; 2024–2025 chưa.
EVENTS = [
    # 2022
    ("holiday_newyear", "2022-01-01", "2022-01-04"),
    ("tet_2022", "2022-01-31", "2022-02-07"),
    ("holiday_hung_kings", "2022-04-10", "2022-04-12"),
    ("holiday_30_4", "2022-04-30", "2022-05-04"),
    ("holiday_2_9", "2022-09-01", "2022-09-05"),
    # 2023
    ("holiday_newyear", "2023-01-01", "2023-01-03"),
    ("tet_2023", "2023-01-20", "2023-01-27"),
    ("holiday_hung_kings", "2023-04-29", "2023-04-30"),
    ("holiday_30_4", "2023-04-30", "2023-05-04"),
    ("holiday_2_9", "2023-09-01", "2023-09-05"),
    # 2024–2025
    ("holiday_newyear", "2024-01-01", "2024-01-02"),
    ("tet_2024", "2024-02-08", "2024-02-15"),
    ("holiday_hung_kings", "2024-04-18", "2024-04-19"),
    ("holiday_30_4", "2024-04-27", "2024-05-02"),
    ("holiday_2_9", "2024-08-31", "2024-09-04"),
    ("holiday_newyear", "2025-01-01", "2025-01-02"),
    ("tet_2025", "2025-01-25", "2025-02-03"),
    ("holiday_hung_kings", "2025-04-07", "2025-04-08"),
    ("holiday_30_4", "2025-04-30", "2025-05-05"),
    ("holiday_2_9", "2025-08-30", "2025-09-03"),
    ("storm_yagi", "2024-09-07", "2024-09-09"),
    # Cắt điện luân phiên do thiếu điện ở miền Bắc (báo chí: từ giữa/cuối 05/2023, EVN nói từ 23/06 cơ bản đủ điện).
    # Khoảng gắn cờ lấy theo dữ liệu: 3 tuần 05/06–25/06/2023 miền Bắc chỉ 15.400–16.000 MW dù nhiệt độ ~30°C,
    # thấp hơn rõ so với tuần liền trước (17.000–17.500 MW) và liền sau. Cờ dùng chung cho cả ba bảng.
    ("suspect_load_shedding_north", "2023-06-05", "2023-06-26"),
    # Bất thường nhìn thấy trong dữ liệu, chưa rõ nguyên nhân.
    ("suspect_north_dip", "2025-07-11 03:00", "2025-07-11 04:00"),
    ("low_north_load_unexplained", "2025-07-22", "2025-07-23"),
    ("suspect_total_mismatch", "2025-08-04", "2025-08-05"),
    ("suspect_central_near_zero", "2025-08-10 08:00", "2025-08-10 15:00"),
]


def event_column(index: pd.DatetimeIndex) -> pd.Series:
    labels = pd.Series("", index=index, dtype=object)
    for name, start, end in EVENTS:
        mask = (index >= pd.Timestamp(start)) & (index < pd.Timestamp(end))
        labels[mask] = np.where(labels[mask] == "", name, labels[mask] + ";" + name)
    return labels


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    base = ROOT / "data/vietnam"
    raw = pd.read_csv(base / "nsmo/phu_tai_30phut.csv", parse_dates=["thoi_gian"]).set_index("thoi_gian")
    grid = pd.date_range("2022-01-01 00:00", "2025-12-31 23:00", freq="h", name="observation_time")

    loads = raw.reindex(grid)[list(LOADS)].rename(columns=LOADS).astype(float)
    missing_before = loads.isna().sum()
    invalid = loads <= 0
    loads = loads.mask(invalid)
    events = event_column(grid)

    # File riêng chỉ có miền Bắc (30 phút, như nguồn).
    raw[["mien_bac_mw"]].to_csv(base / "nsmo/phu_tai_mien_bac.csv")

    log = {"source": "NSMO https://www.nsmo.vn/HeThongDien; thời tiết ERA5 qua Open-Meteo",
           "grid": [str(grid[0]), str(grid[-1]), len(grid)],
           "load_missing_in_source": {k: int(v) for k, v in missing_before.items()},
           "load_non_positive_set_empty": {k: [str(t) for t in grid[invalid[k]]] for k in invalid},
           "flagged_hours": {name: int(events.str.contains(name).sum()) for name, _, _ in EVENTS},
           "tables": {}}

    for region in REGIONS:
        weather = pd.read_csv(base / f"weather/{region}.csv", parse_dates=["observation_time"],
                              index_col="observation_time")
        table = loads.join(weather.reindex(grid)[WEATHER])
        table["event_id"] = events
        table.index.name = "observation_time"
        out = base / region / "observations.parquet"
        out.parent.mkdir(parents=True, exist_ok=True)
        table.to_parquet(out)
        log["tables"][region] = {"rows": len(table), "empty_cells": int(table[list(LOADS.values()) + WEATHER].isna().sum().sum())}
        print(f"{region}: {len(table):,} dòng, ô trống {log['tables'][region]['empty_cells']} -> {out}")

    report = ROOT / "reports/vietnam/nsmo"
    report.mkdir(parents=True, exist_ok=True)
    write_json(report / "cleaning_log.json", log)


if __name__ == "__main__":
    main()
