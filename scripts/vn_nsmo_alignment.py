"""Kiểm tra việc ghép phụ tải 30 phút với thời tiết theo giờ (Việt Nam).
-> Để đánh giá nội suy tuyến tính thời tiết (1h -> 30p) khi ghép với phụ tải
Đầu ra: reports/vietnam/nsmo/alignment_summary.json. 
"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import numpy as np
import pandas as pd
from load_forecaster.acquisition import write_json

ZONES = {"zone1_load": ("mien_bac", "mien_bac_mw"), "zone2_load": ("mien_trung", "mien_trung_mw"),
         "zone3_load": ("mien_nam", "mien_nam_mw")}
WEATHER = ["temperature", "humidity", "wind_speed", "general_diffuse", "diffuse"]


def is_flagged(flagged: pd.Series, index: pd.DatetimeIndex) -> np.ndarray:
    """Giờ gắn cờ (giờ không có trong bảng coi như gắn cờ, để loại)."""
    return flagged.reindex(index).fillna(True).to_numpy(dtype=bool)


def ape(prediction: pd.Series, actual: pd.Series) -> pd.Series:
    return ((prediction - actual).abs() / actual).dropna()


def summary(series: pd.Series, scale: float = 100.0) -> dict:
    return {"mean": round(float(series.mean() * scale), 3), "p95": round(float(series.quantile(0.95) * scale), 3),
            "p99": round(float(series.quantile(0.99) * scale), 3), "n": int(series.size)}


def load_alignment(raw: pd.DataFrame, flagged: pd.Series, dev_end: pd.Timestamp) -> dict:
    """A. Phụ tải: nội suy HH:30 từ hai điểm giờ, và 'tức thời' so với 'trung bình giờ'."""
    result = {}
    for zone, (_, column) in ZONES.items():
        half = raw[column].dropna()
        on_hour = half[half.index.minute == 0]
        actual = half[half.index.minute == 30]
        # Điểm HH:30 nội suy từ HH:00 và HH+1:00; chỉ tính khi cả hai giờ đều không gắn cờ và nằm trong phần phát triển.
        before = on_hour.reindex(actual.index - pd.Timedelta(minutes=30)).to_numpy()
        after = on_hour.reindex(actual.index + pd.Timedelta(minutes=30)).to_numpy()
        interpolated = pd.Series((before + after) / 2, index=actual.index)
        ok = (actual.index < dev_end) & ~is_flagged(flagged, actual.index.floor("h")) \
            & ~is_flagged(flagged, actual.index.ceil("h"))
        interp_ape = ape(interpolated[ok], actual[ok])
        by_hour = interp_ape.groupby(interp_ape.index.hour).mean() * 100
        by_year = interp_ape.groupby(interp_ape.index.year).mean() * 100
        signed = ((actual[ok] - interpolated[ok]) / actual[ok]).groupby(interp_ape.index.hour).mean() * 100
        # Trung bình giờ 'kết thúc tại HH:00' xấp xỉ bằng trung bình hai điểm 30 phút (HH-30, HH:00).
        previous = half.reindex(on_hour.index - pd.Timedelta(minutes=30)).to_numpy()
        hour_mean = pd.Series((previous + on_hour.to_numpy()) / 2, index=on_hour.index)
        good = (on_hour.index < dev_end) & ~is_flagged(flagged, on_hour.index)
        instant_vs_mean = ape(on_hour[good], hour_mean[good])
        # Đối chứng "cùng giờ hôm trước" tính bằng hai định nghĩa, cùng đo trên mốc HH:00 của chính định nghĩa đó.
        baseline = {}
        for label, series in (("instant", on_hour), ("hour_mean", hour_mean)):
            lag = series.shift(24, freq="h").reindex(series.index)
            keep = (series.index < dev_end) & ~is_flagged(flagged, series.index)
            baseline[label] = round(float(ape(lag[keep], series[keep]).mean() * 100), 3)
        result[zone] = {
            "interpolated_half_hour_ape_percent": summary(interp_ape),
            "mean_abs_error_mw": round(float((interpolated[ok] - actual[ok]).abs().mean()), 1),
            "interpolated_ape_by_year_percent": {str(k): round(float(v), 3) for k, v in by_year.items()},
            "interpolated_ape_by_hour_percent": {str(k): round(float(v), 3) for k, v in by_hour.items()},
            "interpolated_signed_error_by_hour_percent": {str(k): round(float(v), 3) for k, v in signed.items()},
            "instant_vs_hour_mean_ape_percent": summary(instant_vs_mean),
            "day_prior_mape_percent": baseline,
        }
    return result


def weather_interpolation(weather: dict[str, pd.DataFrame], dev_end: pd.Timestamp) -> dict:
    """B. Sai số khi nội suy tuyến tính chuỗi thời tiết theo giờ: bỏ một giờ, đoán lại từ giờ trước và giờ sau.
    Khoảng cách hai điểm kề là 2 giờ nên đây là cận trên: điểm HH:30 nằm giữa hai giờ cách 1 giờ,
    sai số nội suy với hàm trơn tỷ lệ bình phương độ dài đoạn, tức khoảng một phần tư."""
    result = {}
    for zone, frame in weather.items():
        frame = frame[frame.index < dev_end]
        result[zone] = {}
        for column in WEATHER:
            x = frame[column]
            guess = (x.shift(1) + x.shift(-1)) / 2
            error = (guess - x).dropna().abs()
            step = x.diff().abs().dropna()
            daytime = x.index.hour.isin(range(6, 19))
            entry = {"mean_abs_error": round(float(error.mean()), 3), "p95_abs_error": round(float(error.quantile(0.95)), 3),
                     "mean_abs_hourly_change": round(float(step.mean()), 3),
                     "error_over_hourly_change": round(float(error.mean() / step.mean()), 3)}
            if column in ("general_diffuse", "diffuse"):
                entry["mean_abs_error_daytime_6_18h"] = round(float(error[error.index.hour.isin(range(6, 19))].mean()), 2)
            result[zone][column] = entry
    return result


def demeaned_by(series: pd.Series, key) -> pd.Series:
    return series - series.groupby(key).transform("mean")


def correlation_by_offset(load: pd.DataFrame, weather: dict[str, pd.DataFrame], flagged: pd.Series,
                          dev_end: pd.Timestamp) -> dict:
    """C. Tương quan giữa phụ tải tại HH:00 và thời tiết ở HH:00 + k giờ (k < 0: thời tiết sớm hơn tải), đã loại
    chu kỳ ngày bằng cách trừ trung bình theo giờ của từng chuỗi."""
    result = {}
    keep = (load.index < dev_end) & ~is_flagged(flagged, load.index)
    for zone in ZONES:
        result[zone] = {}
        for column in ("temperature", "general_diffuse"):
            row = {}
            for k in (-6, -3, -2, -1, 0, 1, 2, 3):
                shifted = weather[zone][column].shift(-k, freq="h").reindex(load.index)
                frame = pd.DataFrame({"y": load[zone], "x": shifted})[keep].dropna()
                hour = frame.index.hour
                row[str(k)] = round(float(demeaned_by(frame["y"], hour).corr(demeaned_by(frame["x"], hour))), 3)
            result[zone][column] = row
    return result


def half_hour_weather_choice(raw: pd.DataFrame, weather: dict[str, pd.DataFrame], flagged: pd.Series,
                             dev_end: pd.Timestamp) -> dict:
    """Nếu làm bảng 30 phút: tải HH:30 tương quan với thời tiết ghép theo cách nào tốt hơn? (a) bậc thang: lấy giờ
    trước, (b) lấy giờ sau, (c) nội suy tuyến tính. Đã loại chu kỳ ngày theo từng điểm 30 phút trong ngày."""
    result = {}
    for zone, (_, column) in ZONES.items():
        half = raw[column].dropna()
        half = half[half.index.minute == 30]
        ok = (half.index < dev_end) & ~is_flagged(flagged, half.index.floor("h")) \
            & ~is_flagged(flagged, half.index.ceil("h"))
        half = half[ok]
        result[zone] = {}
        for name in ("temperature", "general_diffuse"):
            hourly = weather[zone][name]
            before = hourly.reindex(half.index.floor("h")).to_numpy()
            after = hourly.reindex(half.index.ceil("h")).to_numpy()
            options = {"previous_hour": before, "next_hour": after, "linear_interpolation": (before + after) / 2}
            row = {}
            for label, values in options.items():
                frame = pd.DataFrame({"y": half, "x": values}, index=half.index).dropna()
                slot = frame.index.hour * 2 + 1
                row[label] = round(float(demeaned_by(frame["y"], slot).corr(demeaned_by(frame["x"], slot))), 4)
            result[zone][name] = row
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    raw = pd.read_csv(ROOT / "data/vietnam/nsmo/phu_tai_30phut.csv", parse_dates=["thoi_gian"]).set_index("thoi_gian")
    tables = {zone: pd.read_parquet(ROOT / f"data/vietnam/{region}/observations.parquet")
              for zone, (region, _) in ZONES.items()}
    hourly = tables["zone1_load"]
    dev_end = hourly.index[len(hourly) * 4 // 5]  # cùng quy tắc 80/20 với phần chia tập của D
    flagged = hourly["event_id"].ne("")
    load = pd.DataFrame({zone: tables[zone][zone] for zone in ZONES})
    weather = {zone: tables[zone][WEATHER] for zone in ZONES}

    summary_json = {
        "development_end": str(dev_end),
        "load_half_hour": load_alignment(raw, flagged, dev_end),
        "weather_interpolation_leave_one_out": weather_interpolation(weather, dev_end),
        "load_weather_corr_by_offset_hours": correlation_by_offset(load, weather, flagged, dev_end),
        "half_hour_weather_matching": half_hour_weather_choice(raw, weather, flagged, dev_end),
    }
    write_json(ROOT / "reports/vietnam/nsmo/alignment_summary.json", summary_json)
    print("Đã ghi reports/vietnam/nsmo/alignment_summary.json")


if __name__ == "__main__":
    main()
