"""Lấy phụ tải theo miền từ biểu đồ công khai của NSMO (trang https://www.nsmo.vn/HeThongDien).
Biểu đồ nhận dữ liệu JSON từ GetChartPhuTaiVM?day=dd/mm/yyyy: 48 điểm/ngày (30 phút),
mốc 00:30 của ngày đó đến 00:00 ngày hôm sau; cột miền Bắc, Trung, Nam, hệ thống (MW).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
URL = "https://www.nsmo.vn/api/services/app/Pages/GetChartPhuTaiVM"
USER_AGENT = "student-research-load-forecasting"
COLUMNS = {"congSuatMB": "mien_bac_mw", "congSuatMT": "mien_trung_mw",
           "congSuatMN": "mien_nam_mw", "congSuatHT": "he_thong_mw"}
MAX_CONSECUTIVE_FAILURES = 5


def parse(payload: bytes) -> list[dict]:
    body = json.loads(payload.decode("utf-8-sig"))
    result = body.get("result") or {}
    if not result.get("status"):
        raise ValueError(f"NSMO trả trạng thái lỗi: {result.get('message')}")
    return (result.get("data") or {}).get("phuTais") or []


def download(day: pd.Timestamp) -> bytes:
    query = urllib.parse.urlencode({"day": day.strftime("%d/%m/%Y")})
    request = urllib.request.Request(f"{URL}?{query}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = response.read()
    parse(payload)  # chỉ cache phản hồi đọc được
    return payload


def collect(days: pd.DatetimeIndex, raw: Path, delay: float) -> list[str]:
    raw.mkdir(parents=True, exist_ok=True)
    failed, consecutive = [], 0
    for number, day in enumerate(days, 1):
        path = raw / f"{day:%Y-%m-%d}.json"
        if path.exists():
            continue
        try:
            path.write_bytes(download(day))
            consecutive = 0
        except urllib.error.HTTPError as error:
            if error.code in (401, 403, 429):
                raise SystemExit(f"Máy chủ từ chối (HTTP {error.code}) tại {day:%Y-%m-%d}. Dừng, không thử vượt.")
            failed.append(f"{day:%Y-%m-%d}: HTTP {error.code}")
            consecutive += 1
        except Exception as error:  # mạng chập chờn: bỏ qua ngày này, chạy lại sẽ thử tiếp
            failed.append(f"{day:%Y-%m-%d}: {error}")
            consecutive += 1
        if consecutive >= MAX_CONSECUTIVE_FAILURES:
            raise SystemExit(f"{consecutive} lỗi liên tiếp, dừng. Lỗi cuối: {failed[-1]}")
        if number % 50 == 0:
            print(f"  {number}/{len(days)} ngày", flush=True)
        time.sleep(delay)
    return failed


def build_table(days: pd.DatetimeIndex, raw: Path) -> tuple[pd.DataFrame, list[str]]:
    rows, empty_days = [], []
    for day in days:
        path = raw / f"{day:%Y-%m-%d}.json"
        points = parse(path.read_bytes()) if path.exists() else []
        if not points:
            empty_days.append(f"{day:%Y-%m-%d}")
        rows.extend(points)
    table = pd.DataFrame(rows).rename(columns={"thoiGian": "thoi_gian", **COLUMNS})
    table["thoi_gian"] = pd.to_datetime(table["thoi_gian"])
    return table.sort_values("thoi_gian")[["thoi_gian", *COLUMNS.values()]], empty_days


def summarize(table: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    expected = pd.date_range(start, end + pd.Timedelta(days=1), freq="30min")
    duplicated = int(table["thoi_gian"].duplicated().sum())
    series = table.drop_duplicates("thoi_gian").set_index("thoi_gian").reindex(expected)
    mb = series["mien_bac_mw"]
    gap = series["he_thong_mw"] - series[["mien_bac_mw", "mien_trung_mw", "mien_nam_mw"]].sum(axis=1, min_count=3)
    jumps = mb.pct_change(fill_method=None).abs()
    return {
        "expected_points": len(expected),
        "points_with_north_load": int(mb.notna().sum()),
        "missing_points": int(mb.isna().sum()),
        "duplicated_timestamps": duplicated,
        "north_zero_or_negative": int((mb <= 0).sum()),
        "north_min_mw": round(float(mb.min()), 1),
        "north_median_mw": round(float(mb.median()), 1),
        "north_max_mw": round(float(mb.max()), 1),
        "north_jumps_over_25_percent": int((jumps > 0.25).sum()),
        "system_minus_sum_of_regions_abs_max_mw": round(float(gap.abs().max()), 1),
    }


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2022-01-01")
    parser.add_argument("--end", default="2025-12-31")
    parser.add_argument("--delay", type=float, default=1.5, help="giây nghỉ giữa hai lần gọi (tối thiểu 1)")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)
    out = Path(args.root) / "data/vietnam/nsmo"
    # Thêm một ngày trước start để có mốc 00:00 của ngày đầu tiên.
    days = pd.date_range(start - pd.Timedelta(days=1), end, freq="D")

    print(f"{len(days)} ngày, nghỉ {max(args.delay, 1.0)} giây mỗi lần gọi", flush=True)
    failed = collect(days, out / "raw", max(args.delay, 1.0))
    table, empty_days = build_table(days, out / "raw")
    table = table[(table["thoi_gian"] >= start) & (table["thoi_gian"] <= end + pd.Timedelta(days=1))]
    table.to_csv(out / "phu_tai_30phut.csv", index=False)

    summary = {"source": "NSMO https://www.nsmo.vn/HeThongDien", "start": args.start, "end": args.end,
               "retrieved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "failed_requests": failed, "days_without_data": empty_days,
               **summarize(table, start, end)}
    (out / "tom_tat.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
