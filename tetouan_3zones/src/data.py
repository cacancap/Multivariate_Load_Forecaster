"""Bước 2A: Đọc, kiểm toán lưới 10 phút và tổng hợp dữ liệu theo giờ (closed='right', label='right')."""

from __future__ import annotations

from pathlib import Path
import zipfile
import pandas as pd

RAW_ZIP_PATH = Path("data/tetouan/raw/uci849.zip")
RAW_CSV_NAME = "Tetuan City power consumption.csv"

# Chú ý bẫy 2 dấu cách ở tên cột gốc của Zone 2 và Zone 3
COLUMN_RENAME_MAP: dict[str, str] = {
    "Temperature": "temp",
    "Humidity": "humidity",
    "Wind Speed": "wind_speed",
    "general diffuse flows": "gen_diffuse_flows",
    "diffuse flows": "diffuse_flows",
    "Zone 1 Power Consumption": "zone_1",
    "Zone 2  Power Consumption": "zone_2",
    "Zone 3  Power Consumption": "zone_3",
}

WEATHER_COLS: list[str] = [
    "temp",
    "humidity",
    "wind_speed",
    "gen_diffuse_flows",
    "diffuse_flows",
]
ZONE_COLS: list[str] = ["zone_1", "zone_2", "zone_3"]


def load_raw_10min(zip_path: Path = RAW_ZIP_PATH) -> pd.DataFrame:
    """Đọc dữ liệu thô 10 phút từ file ZIP (read-only) và chuẩn hóa index thời gian."""
    # TODO:
    # 1. Mở `zip_path` bằng `zipfile.ZipFile`, đọc `RAW_CSV_NAME` bằng `pd.read_csv`.
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open("Tetuan City power consumption.csv") as f:
            df = pd.read_csv(f)
    # 2. Đổi tên các cột theo `COLUMN_RENAME_MAP` (kiểm tra không còn tên cột lạ).
    for column in df.columns:
        if (COLUMN_RENAME_MAP.__contains__(column)):
            df = df.rename(columns={column: COLUMN_RENAME_MAP[column]})
    # 3. Parse cột `DateTime` với `format="%m/%d/%Y %H:%M", errors="coerce"`,
    df["DateTime"] = pd.to_datetime(df["DateTime"], format="%m/%d/%Y %H:%M", errors="coerce")
    #    assert số lượng NaT == 0.
    print(f"Number of NaT: {df['DateTime'].isna().sum()}")
    # 4. Đặt `DateTime` làm DatetimeIndex, sort_index(), và trả về DataFrame.
    ts = df["DateTime"]
    print(f"Start timestampt: {ts.min()}, | End timestampt: {ts.max()}")
    print(f"Monotonic: {ts.is_monotonic_increasing}")
    dup_count = ts.duplicated().sum()
    print(f"Number of duplicated samples: {dup_count}")
    df = df.set_index("DateTime").sort_index()
    return df
    raise NotImplementedError


def audit_10min_grid(df: pd.DataFrame) -> dict:
    """Kiểm toán toàn vẹn trục thời gian 10 phút và giá trị số trước khi resample."""
    assert isinstance(df.index, pd.DatetimeIndex), "Index phải là DatetimeIndex!"
    assert df.index.is_monotonic_increasing, "Trục thời gian chưa tăng dần đơn điệu!"

    dup_count = int(df.index.duplicated().sum())
    assert dup_count == 0, f"Có {dup_count} timestamp bị trùng!"

    full_grid = pd.date_range(start=df.index.min(), end=df.index.max(), freq="10min")
    missing = int(len(full_grid.difference(df.index)))
    extra = int(len(df.index.difference(full_grid)))
    assert missing == 0, f"Thiếu {missing} mốc 10 phút!"
    assert extra == 0, f"Có {extra} mốc lệch lưới 10 phút!"

    cols = WEATHER_COLS + ZONE_COLS
    nan_count = int(df[cols].isna().sum().sum())
    non_positive = int((df[cols] <= 0).sum().sum())
    assert nan_count == 0, f"Có {nan_count} ô bị NaN!"
    assert non_positive == 0, f"Có {non_positive} ô <= 0!"

    return {
        "n_rows": int(len(df)),
        "start": str(df.index.min()),
        "end": str(df.index.max()),
        "duplicates": dup_count,
        "missing": missing,
        "extra": extra,
        "nan_count": nan_count,
        "non_positive": non_positive,
    }

def resample_to_hourly(df_10min: pd.DataFrame) -> pd.DataFrame:
    """Gom dữ liệu 10 phút sang 1 giờ bằng trung bình cộng, giữ độ tươi tại HH:00 (closed='right', label='right')."""
    cols = WEATHER_COLS + ZONE_COLS
    resampler = df_10min[cols].resample("1h", closed="right", label="right")

    df_hourly = resampler.mean()
    counts = resampler.count()

    full_mask = (counts == 6).all(axis=1)
    df_hourly = df_hourly.loc[full_mask].copy()

    assert len(df_hourly) == 8735, f"Kỳ vọng 8735 giờ, thực tế {len(df_hourly)}"
    assert df_hourly.index[0] == pd.Timestamp("2017-01-01 01:00:00")
    assert df_hourly.index[-1] == pd.Timestamp("2017-12-30 23:00:00")
    assert df_hourly.index.to_series().diff().dropna().eq(pd.Timedelta(hours=1)).all()
    assert df_hourly.isna().sum().sum() == 0

    return df_hourly

def prepare_hourly_data(
    zip_path: Path = RAW_ZIP_PATH,
    out_path: Path | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Chạy trọn quy trình: đọc thô -> kiểm toán 10 phút -> tổng hợp 1 giờ -> (tùy chọn) lưu parquet."""
    df_10min = load_raw_10min(zip_path)
    audit_report = audit_10min_grid(df_10min)
    df_hourly = resample_to_hourly(df_10min)

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        df_hourly.to_parquet(out_path)

    return df_hourly, audit_report

if __name__ == "__main__":
    df_hourly, report = prepare_hourly_data(
        out_path=Path("tetouan_3zones/outputs/hourly_clean.parquet")
    )
    print("Audit:", report)
    print("Hourly shape:", df_hourly.shape)
    print(df_hourly.head(3))
