from __future__ import annotations
import argparse
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from .acquisition import CachedDownloader, sha256, write_json

URL = "https://archive.ics.uci.edu/static/public/849/power%2Bconsumption%2Bof%2Btetouan%2Bcity.zip"
DOI = "10.24432/C5B034"
LICENSE = "CC BY 4.0"
MEMBER = "Tetuan City power consumption.csv"
EXPECTED_ZIP_SHA256 = "3c4bf684161180937043a9fb65701a83d44b740b0d42f0492b6e7aec57ddbbfe"
TIME_FORMAT = "%m/%d/%Y %H:%M"
COLUMNS = {
    "Zone 1 Power Consumption": "zone1_load",
    "Zone 2  Power Consumption": "zone2_load",
    "Zone 3  Power Consumption": "zone3_load",
    "Temperature": "temperature",
    "Humidity": "humidity",
    "Wind Speed": "wind_speed",
    "general diffuse flows": "general_diffuse",
    "diffuse flows": "diffuse",
}
LOAD_COLUMNS = ["zone1_load", "zone2_load", "zone3_load"]
PLAUSIBLE_RANGES = {
    "zone1_load": (0, None), "zone2_load": (0, None), "zone3_load": (0, None),
    "temperature": (-10, 50), "humidity": (0, 100), "wind_speed": (0, 50),
    "general_diffuse": (0, 1500), "diffuse": (0, 1500),
}
FLATLINE_STEPS = 6  # 6 mốc 10 phút = 1 giờ đứng yên liên tục -> nghi cảm biến kẹt
VALUE_COLUMNS = list(COLUMNS.values())
WEATHER_COLUMNS = [c for c in VALUE_COLUMNS if c not in LOAD_COLUMNS]

# Sự kiện đã kiểm chứng trong DATA_AUDIT_TETOUAN.md mục 4.1. Khoảng [start, end): giữ giá trị, chỉ đánh dấu.
KNOWN_EVENTS = [{
    "event_id": "zone12_transfer_20170420",
    "start": "2017-04-20 12:10", "end": "2017-04-21 17:00",
    "zones": ["zone1_load", "zone2_load"],
    "reason": "Chuyển tải giữa Zone 1 và Zone 2: tỉ trọng Z1/(Z1+Z2) lệch khỏi dải P95 (0,041) của tháng 4",
}]


def read_raw_csv(payload: bytes) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        with archive.open(MEMBER) as stream:
            table = pd.read_csv(stream, encoding="utf-8-sig")
    missing = {"DateTime", *COLUMNS} - set(table.columns)
    if table.empty or missing:
        raise ValueError(f"CSV Tetouan sai cấu trúc hoặc rỗng; thiếu cột: {sorted(missing)}")
    table.insert(0, "source_line", np.arange(len(table)) + 2)
    return table


def _max_flat_run(values: pd.Series) -> int:
    groups = values.ne(values.shift()).cumsum()
    return int(values.groupby(groups).size().max())


def audit_table(raw: pd.DataFrame) -> dict:
    stamps = pd.to_datetime(raw["DateTime"], format=TIME_FORMAT, errors="coerce")
    valid = stamps.dropna()
    ordered = valid.sort_values()
    grid10 = pd.date_range(ordered.iloc[0], ordered.iloc[-1], freq="10min")
    hourly = pd.date_range(ordered.iloc[0].ceil("h"), ordered.iloc[-1].floor("h"), freq="h")
    present = pd.DatetimeIndex(valid)

    values = raw[list(COLUMNS)].rename(columns=COLUMNS).apply(pd.to_numeric, errors="coerce")
    stats = {}
    for col in values:
        series = values[col]
        low, high = PLAUSIBLE_RANGES[col]
        out_of_range = pd.Series(False, index=series.index)
        if low is not None:
            out_of_range |= series.lt(low)
        if high is not None:
            out_of_range |= series.gt(high)
        q1, q3 = series.quantile([0.25, 0.75])
        iqr = q3 - q1
        stats[col] = {
            "min": float(series.min()), "q1": float(q1), "median": float(series.median()),
            "q3": float(q3), "max": float(series.max()), "mean": float(series.mean()),
            "missing_or_non_numeric": int(series.isna().sum()),
            "non_finite": int(np.isinf(series).sum()),
            "negative": int(series.lt(0).sum()), "zero": int(series.eq(0).sum()),
            "outside_plausible_range": int(out_of_range.sum()),
            "plausible_range": [low, high],
            "iqr_outliers_3x": int((series.lt(q1 - 3 * iqr) | series.gt(q3 + 3 * iqr)).sum()),
            "longest_flat_run_10min": _max_flat_run(series),
            "flat_runs_at_least_1h": int(
                (series.groupby(series.ne(series.shift()).cumsum()).size() >= FLATLINE_STEPS).sum()),
        }

    # Bước nhảy lớn nhất giữa hai mốc 10 phút liên tiếp của từng vùng (gợi ý giờ tải tăng mạnh).
    by_time = values.set_index(stamps).sort_index()
    jumps = {}
    for col in LOAD_COLUMNS:
        diff = by_time[col].diff().abs().nlargest(5)
        jumps[col] = {str(k): round(float(v), 3) for k, v in diff.items()}

    return {
        "rows": int(len(raw)),
        "raw_columns": [c for c in raw.columns if c != "source_line"],
        "unparseable_timestamps": int(stamps.isna().sum()),
        "unique_timestamps": int(valid.nunique()),
        "duplicate_timestamps": int(valid.duplicated(keep=False).sum()),
        "is_sorted": bool(stamps.is_monotonic_increasing),
        "start": str(ordered.iloc[0]), "end": str(ordered.iloc[-1]),
        "days_covered": int(ordered.dt.normalize().nunique()),
        "interval_counts_minutes": {
            str(k.total_seconds() / 60): int(v)
            for k, v in ordered.diff().dropna().value_counts().items()},
        "expected_10min_slots": int(len(grid10)),
        "missing_10min_timestamps": int(len(grid10.difference(present))),
        "off_grid_rows": int((~present.isin(grid10)).sum()),
        "hourly_grid_size": int(len(hourly)),
        "missing_hourly_timestamps": int(len(hourly.difference(present))),
        "value_stats": stats,
        "largest_abs_10min_load_changes": jumps,
        "zone_correlation": {
            f"{a}~{b}": round(float(values[a].corr(values[b])), 4)
            for i, a in enumerate(LOAD_COLUMNS) for b in LOAD_COLUMNS[i + 1:]},
    }


def run_audit(root: Path) -> dict:
    root = Path(root)
    raw_dir = root / "data/tetouan/raw"
    payload = CachedDownloader().fetch(URL, raw_dir / "uci849.zip", read_raw_csv)
    zip_hash = sha256(payload)
    if zip_hash != EXPECTED_ZIP_SHA256:
        raise ValueError(f"SHA-256 của ZIP khác bản nhóm đã ghi: {zip_hash}")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        csv_bytes = archive.read(MEMBER)
    raw = read_raw_csv(payload)

    report = {
        "source_url": URL, "doi": DOI, "license": LICENSE, "csv_member": MEMBER,
        "archive_sha256": zip_hash, "csv_sha256": sha256(csv_bytes),
        "time_format": TIME_FORMAT,
        **audit_table(raw),
        "known": {
            "frequency": "10 phút (UCI: DateTime 'Each ten minutes')",
            "location": "3 lưới phân phối (Zone 1-3) của thành phố Tetouan, bắc Maroc",
            "uci_units_field": "UCI để trống cột Units cho cả 9 biến; UCI ghi không có giá trị thiếu",
            "citation": "Salam & El Hibaoui (2018), IRSEC; dataset donated 13/08/2023",
        },
        "open_assumptions": [
            "UCI không nêu đơn vị cho biến nào: giữ đơn vị nguồn cho cả tải và thời tiết.",
            "Nhiệt độ (3,2-40,0) và độ ẩm (11-95) có miền giá trị phù hợp °C và %, nhưng đây chỉ là suy luận.",
            "Múi giờ và DST chưa xác nhận: dùng đồng hồ gốc của tệp, không chuyển UTC.",
            "Chưa rõ giá trị 10 phút là tức thời hay trung bình khoảng đo.",
            "Thời điểm công bố số đo chưa tái dựng: giả định tải tại T có sẵn, thời tiết trễ 1 giờ.",
        ],
    }
    write_json(root / "reports/tetouan/audit.json", report)

    # Mẫu thật gửi nhóm (mốc ngày 2): 12:00 -> 13:00 ngày 01/03/2017, đúng ví dụ trong HOP_DONG_BAN_GIAO.
    sample_mask = raw["DateTime"].isin(["3/1/2017 12:00", "3/1/2017 12:10", "3/1/2017 13:00"])
    pd.concat([raw.head(7), raw.loc[sample_mask]]).to_csv(
        root / "data/tetouan/raw_sample.csv", index=False, encoding="utf-8")
    return report


def clean_observations(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Áp dụng quy tắc R1-R7. Trả về (bảng 10 phút, lý do từng ô bị bỏ, nhật ký đếm)."""
    log = {}
    stamps = pd.to_datetime(raw["DateTime"], format=TIME_FORMAT, errors="coerce")
    bad_time = stamps.isna()
    off_grid = stamps.notna() & stamps.ne(stamps.dt.floor("10min"))
    log["R1_unparseable_time_rows_dropped"] = int(bad_time.sum())
    log["R2_off_grid_rows_dropped"] = int(off_grid.sum())
    keep = ~(bad_time | off_grid)

    frame = raw.loc[keep, list(COLUMNS)].rename(columns=COLUMNS)
    frame.insert(0, "source_line", raw.loc[keep, "source_line"].astype("Int64"))
    frame.index = pd.DatetimeIndex(stamps[keep], name="observation_time")
    frame = frame.sort_index(kind="stable")

    numeric = frame[VALUE_COLUMNS].apply(pd.to_numeric, errors="coerce")
    issue = pd.DataFrame("", index=frame.index, columns=VALUE_COLUMNS)
    issue = issue.mask(numeric.isna(), "R4_empty_or_non_numeric")
    frame[VALUE_COLUMNS] = numeric

    duplicated = frame.index.duplicated(keep=False)
    conflicting = pd.Index([])
    if duplicated.any():
        spread = frame.loc[duplicated, VALUE_COLUMNS].groupby(level=0).nunique(dropna=False)
        conflicting = spread.index[spread.gt(1).any(axis=1)]
    first = ~frame.index.duplicated(keep="first")
    log["R3_duplicate_rows_removed"] = int((~first).sum())
    log["R3_conflicting_duplicate_timestamps"] = len(conflicting)
    frame, issue = frame.loc[first].copy(), issue.loc[first].copy()
    frame.loc[conflicting, VALUE_COLUMNS] = np.nan
    issue.loc[conflicting, VALUE_COLUMNS] = "R3_conflicting_duplicate"

    log["R4_empty_or_non_numeric_cells"] = int(issue.eq("R4_empty_or_non_numeric").sum().sum())
    implausible = {}
    for col in VALUE_COLUMNS:
        low, high = PLAUSIBLE_RANGES[col]
        series = frame[col]
        bad = pd.Series(np.isinf(series), index=series.index)
        if low is not None:
            bad |= series.lt(low) | (series.eq(low) & (col in LOAD_COLUMNS))
        if high is not None:
            bad |= series.gt(high)
        frame.loc[bad, col] = np.nan
        issue.loc[bad, col] = "R5_implausible_value"
        implausible[col] = int(bad.sum())
    log["R5_implausible_cells"] = implausible

    grid = pd.date_range(frame.index.min(), frame.index.max(), freq="10min", name="observation_time")
    log["R6_missing_slots_added_as_nan"] = int(len(grid.difference(frame.index)))
    frame, issue = frame.reindex(grid), issue.reindex(grid)
    issue = issue.fillna("R6_missing_slot")

    frame["event_id"] = ""
    for event in KNOWN_EVENTS:
        inside = (grid >= pd.Timestamp(event["start"])) & (grid < pd.Timestamp(event["end"]))
        frame.loc[inside, "event_id"] = event["event_id"]
    log["R7_event_flagged_rows"] = int(frame.event_id.ne("").sum())
    return frame, issue, log


def hourly_labels(obs: pd.DataFrame, issue: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bảng giờ cho D: giá trị đúng tại mốc HH:00 (không lấy trung bình giờ), không nội suy."""
    on_hour = obs.index[obs.index.minute == 0]
    table = obs.loc[on_hour, ["source_line", *LOAD_COLUMNS]].copy()
    table.index.name = "target_time"
    for zone in LOAD_COLUMNS:
        name = zone.removesuffix("_load")
        table[f"{name}_label_ok"] = table[zone].notna()
        table[f"{name}_event"] = False
        for event in KNOWN_EVENTS:
            if zone in event["zones"]:
                inside = (on_hour >= pd.Timestamp(event["start"])) & (on_hour < pd.Timestamp(event["end"]))
                table.loc[inside, f"{name}_event"] = True
    table["weather_ok"] = obs.loc[on_hour, WEATHER_COLUMNS].notna().all(axis=1)

    rows = []
    for zone in LOAD_COLUMNS:
        bad = table.index[~table[f"{zone.removesuffix('_load')}_label_ok"]]
        for stamp in bad:
            rows.append({"target_time": stamp, "zone": zone, "reason": issue.at[stamp, zone]})
    missing = pd.DataFrame(rows, columns=["target_time", "zone", "reason"])
    return table.reset_index(), missing


def trace_back(payload: bytes, obs: pd.DataFrame, when: str, column: str = "zone1_load") -> dict:
    """Tra một ô của bảng sạch về đúng dòng văn bản trong CSV gốc và so sánh giá trị."""
    stamp = pd.Timestamp(when)
    line = obs.at[stamp, "source_line"]
    if pd.isna(line):
        raise ValueError(f"{stamp} không có dòng gốc (mốc bị thiếu)")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        lines = archive.read(MEMBER).decode("utf-8-sig").splitlines()
    header = lines[0].split(",")
    raw_text = lines[int(line) - 1]
    raw_value = float(raw_text.split(",")[header.index(next(k for k, v in COLUMNS.items() if v == column))])
    clean_value = float(obs.at[stamp, column])
    return {
        "observation_time": str(stamp), "column": column, "source_line": int(line),
        "raw_csv_line": raw_text, "raw_value": raw_value, "clean_value": clean_value,
        "match": bool(np.isclose(raw_value, clean_value, rtol=0, atol=1e-9)),
    }


def run_clean(root: Path) -> dict:
    root = Path(root)
    payload = CachedDownloader().fetch(URL, root / "data/tetouan/raw/uci849.zip", read_raw_csv)
    if sha256(payload) != EXPECTED_ZIP_SHA256:
        raise ValueError("SHA-256 của ZIP khác bản nhóm đã ghi")
    obs, issue, log = clean_observations(read_raw_csv(payload))
    hours, missing = hourly_labels(obs, issue)

    data_dir, report_dir = root / "data/tetouan", root / "reports/tetouan"
    data_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    obs.to_parquet(data_dir / "observations.parquet")
    hours.to_csv(report_dir / "valid_hours.csv", index=False)
    missing.to_csv(report_dir / "missing_labels.csv", index=False)
    example = trace_back(payload, obs, "2017-03-01 13:00")
    summary = {
        "rules_applied": log, "known_events": KNOWN_EVENTS,
        "observations": {"rows": len(obs), "start": str(obs.index.min()), "end": str(obs.index.max()),
                         "columns": list(obs.columns)},
        "hourly_grid": {"hours": len(hours),
                        "label_ok": {z: int(hours[f"{z.removesuffix('_load')}_label_ok"].sum()) for z in LOAD_COLUMNS},
                        "event_hours": {z: int(hours[f"{z.removesuffix('_load')}_event"].sum()) for z in LOAD_COLUMNS},
                        "weather_ok": int(hours.weather_ok.sum())},
        "missing_labels": len(missing),
        "trace_example": example,
    }
    write_json(report_dir / "cleaning_log.json", summary)
    return summary


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")  # Windows mặc định cp1252 khi đầu ra bị chuyển hướng
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["audit", "clean", "all"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    if args.stage in ("audit", "all"):
        report = run_audit(args.root)
        print(f"Số dòng: {report['rows']:,} | {report['start']} -> {report['end']}")
        print(f"Thiếu mốc 10 phút: {report['missing_10min_timestamps']} | "
              f"trùng: {report['duplicate_timestamps']} | lưới giờ: {report['hourly_grid_size']}")
        print(f"SHA-256 ZIP: {report['archive_sha256']}")
        print("Đã ghi reports/tetouan/audit.json và data/tetouan/raw_sample.csv")
    if args.stage in ("clean", "all"):
        summary = run_clean(args.root)
        grid = summary["hourly_grid"]
        print(f"Bảng sạch: {summary['observations']['rows']:,} mốc 10 phút | lưới giờ: {grid['hours']}")
        print(f"Nhãn hợp lệ: {grid['label_ok']} | giờ có sự kiện: {grid['event_hours']}")
        print(f"Nhãn thiếu: {summary['missing_labels']} | tra ngược khớp: {summary['trace_example']['match']}")
        print("Đã ghi data/tetouan/observations.parquet, reports/tetouan/valid_hours.csv, "
              "missing_labels.csv, cleaning_log.json")


if __name__ == "__main__":
    main()
