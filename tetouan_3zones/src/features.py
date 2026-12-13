"""Bước 3: Tạo đặc trưng nhân quả (Causal Feature Engineering) cho bài toán Tetouan 3 Zones.

Thiết kế theo 4 nhóm đặc trưng cốt lõi:
- Nhóm 1 (Calendar): Đặc trưng lịch tại giờ đích (T + h) - biết trước 100%.
- Nhóm 2 (Target Load): Quá khứ phụ tải của chính Zone mục tiêu tại hoặc trước T.
- Nhóm 3 (Cross-Zone): Quá khứ phụ tải của 2 Zone còn lại tại hoặc trước T.
- Nhóm 4 (Weather): Thời tiết nhân quả tại hoặc trước T (tắt/bật để làm Ablation).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import pandas as pd

# Hỗ trợ chạy trực tiếp file hoặc import từ gốc dự án
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import WEATHER_COLS, ZONE_COLS


@dataclass(frozen=True)
class FeatureConfig:
    """Cấu hình tùy biến bật/tắt nhóm đặc trưng và các độ trễ (lags/rolling)."""

    # Bật/tắt từng nhóm đặc trưng
    include_calendar: bool = True
    include_target_lags: bool = True
    include_cross_zone: bool = True
    include_weather: bool = True

    # Tham số cho Nhóm 2 (Quá khứ Zone mục tiêu)
    load_lags: tuple[int, ...] = (0, 1, 2, 24, 48, 168)
    rolling_windows: tuple[int, ...] = (24,)
    diff_lags: tuple[int, ...] = (1, 24)

    # Tham số cho Nhóm 3 (Tương tác chéo 2 Zone còn lại)
    cross_zone_lags: tuple[int, ...] = (0, 24)

    # Tham số cho Nhóm 4 (Thời tiết nhân quả)
    weather_cols: tuple[str, ...] = tuple(WEATHER_COLS)
    weather_lags: tuple[int, ...] = (0, 24)
    weather_rolling_windows: tuple[int, ...] = (24,)
    weather_diff_lags: tuple[int, ...] = (24,)

    # Danh sách tên cột cụ thể muốn loại bỏ thêm (nếu cần tinh chỉnh nhanh)
    drop_features: tuple[str, ...] = ()


def _lag_col_name(prefix: str, lag: int) -> str:
    return f"{prefix}_now" if lag == 0 else f"{prefix}_lag{lag}h"


# ==============================================================================
# NHÓM 1: ĐẶC TRƯNG LỊCH TẠI GIỜ ĐÍCH (T + h)
# ==============================================================================
def build_calendar_features(target_times: pd.DatetimeIndex) -> pd.DataFrame:
    """Mã hóa chu kỳ giờ trong ngày (24h), thứ trong tuần (7 ngày) và cuối tuần tại T + h."""
    hour = target_times.hour.to_numpy(dtype=float)
    dow = target_times.dayofweek.to_numpy(dtype=float)

    return pd.DataFrame(
        {
            "target_hour_sin": np.sin(2.0 * np.pi * hour / 24.0),
            "target_hour_cos": np.cos(2.0 * np.pi * hour / 24.0),
            "target_dow_sin": np.sin(2.0 * np.pi * dow / 7.0),
            "target_dow_cos": np.cos(2.0 * np.pi * dow / 7.0),
            "target_is_weekend": (dow >= 5).astype(float),
        },
        index=target_times,
    )


# ==============================================================================
# NHÓM 2: QUÁ KHỨ PHỤ TẢI CỦA CHÍNH ZONE MỤC TIÊU (TẠI HOẶC TRƯỚC T)
# ==============================================================================
def build_target_load_features(
    df_hourly: pd.DataFrame,
    target_zone: str,
    cfg: FeatureConfig,
) -> pd.DataFrame:
    """Tạo các biến trễ (lags), thống kê trượt (rolling) và sai phân (diff) cho target_zone."""
    s = df_hourly[target_zone]
    cols: dict[str, pd.Series] = {}

    for lag in cfg.load_lags:
        cols[_lag_col_name("load", lag)] = s.shift(lag)

    for window in cfg.rolling_windows:
        roll = s.rolling(window=window, min_periods=window)
        cols[f"load_roll{window}_mean"] = roll.mean()
        cols[f"load_roll{window}_std"] = roll.std()
        cols[f"load_roll{window}_min"] = roll.min()
        cols[f"load_roll{window}_max"] = roll.max()

    for diff_lag in cfg.diff_lags:
        cols[f"load_diff_{diff_lag}h"] = s - s.shift(diff_lag)

    return pd.DataFrame(cols, index=df_hourly.index)


# ==============================================================================
# NHÓM 3: TƯƠNG TÁC CHÉO 2 ZONE CÒN LẠI (TẠI HOẶC TRƯỚC T)
# ==============================================================================
def build_cross_zone_features(
    df_hourly: pd.DataFrame,
    target_zone: str,
    cfg: FeatureConfig,
) -> pd.DataFrame:
    """Tạo biến trễ phụ tải từ 2 zone còn lại để mô hình nắm tương quan không gian."""
    cols: dict[str, pd.Series] = {}
    other_zones = [z for z in ZONE_COLS if z != target_zone]

    for zone in other_zones:
        s = df_hourly[zone]
        for lag in cfg.cross_zone_lags:
            cols[_lag_col_name(zone, lag)] = s.shift(lag)

    return pd.DataFrame(cols, index=df_hourly.index)


# ==============================================================================
# NHÓM 4: THỜI TIẾT NHÂN QUẢ (TẠI HOẶC TRƯỚC T)
# ==============================================================================
def build_weather_features(
    df_hourly: pd.DataFrame,
    cfg: FeatureConfig,
) -> pd.DataFrame:
    """Tạo đặc trưng thời tiết hiện tại/quá khứ tại T (không dùng thời tiết tương lai)."""
    cols: dict[str, pd.Series] = {}

    for col in cfg.weather_cols:
        s = df_hourly[col]
        for lag in cfg.weather_lags:
            cols[_lag_col_name(col, lag)] = s.shift(lag)

    if "temp" in cfg.weather_cols:
        temp_s = df_hourly["temp"]
        for window in cfg.weather_rolling_windows:
            cols[f"temp_roll{window}_mean"] = temp_s.rolling(
                window=window, min_periods=window
            ).mean()
        for diff_lag in cfg.weather_diff_lags:
            cols[f"temp_diff_{diff_lag}h"] = temp_s - temp_s.shift(diff_lag)

    return pd.DataFrame(cols, index=df_hourly.index)


# ==============================================================================
# GHÉP NỐI TỔNG THỂ THEO ORIGIN T VÀ HORIZON h
# ==============================================================================
def build_origin_feature_bank(
    df_hourly: pd.DataFrame,
    target_zone: str,
    cfg: FeatureConfig,
) -> pd.DataFrame:
    """Tính trước toàn bộ đặc trưng chỉ phụ thuộc vào mốc phát hành T (Nhóm 2, 3, 4)."""
    assert target_zone in ZONE_COLS, f"target_zone không hợp lệ: {target_zone}"
    parts: list[pd.DataFrame] = []

    if cfg.include_target_lags:
        parts.append(build_target_load_features(df_hourly, target_zone, cfg))
    if cfg.include_cross_zone:
        parts.append(build_cross_zone_features(df_hourly, target_zone, cfg))
    if cfg.include_weather:
        parts.append(build_weather_features(df_hourly, cfg))

    if not parts:
        return pd.DataFrame(index=df_hourly.index)
    return pd.concat(parts, axis=1)


def build_horizon_dataset(
    df_hourly: pd.DataFrame,
    target_zone: str,
    horizon: int,
    cfg: FeatureConfig | None = None,
    origin_bank: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.Series]:
    """Tạo cặp (X, y) sạch cho 1 (target_zone, horizon), index theo mốc phát hành origin_time.

    Truyền sẵn `origin_bank` giúp tăng tốc khi vòng lặp chạy qua 24 horizon liên tiếp.
    """
    assert target_zone in ZONE_COLS, f"target_zone không hợp lệ: {target_zone}"
    assert horizon >= 1, f"horizon phải >= 1, nhận được {horizon}"

    cfg = cfg or FeatureConfig()
    if origin_bank is None:
        origin_bank = build_origin_feature_bank(df_hourly, target_zone, cfg)

    origins = df_hourly.index
    target_times = origins + pd.Timedelta(hours=horizon)

    X = origin_bank.copy()
    if cfg.include_calendar:
        cal = build_calendar_features(target_times)
        cal.index = origins  # Căn lại theo origin_time T để ghép với đặc trưng tại T
        X = pd.concat([X, cal], axis=1)

    if cfg.drop_features:
        cols_to_drop = [c for c in cfg.drop_features if c in X.columns]
        if cols_to_drop:
            X = X.drop(columns=cols_to_drop)

    # Nhãn mục tiêu y(T + h), căn về index origin_time T
    y = df_hourly[target_zone].reindex(target_times)
    y.index = origins
    y.name = f"{target_zone}_h{horizon}"

    # Loại bỏ các dòng thiếu lịch sử khởi động (168h đầu) hoặc thiếu nhãn cuối chuỗi
    valid_mask = X.notna().all(axis=1) & y.notna()
    X_clean = X.loc[valid_mask].copy()
    y_clean = y.loc[valid_mask].copy()
    X_clean.index.name = "origin_time"
    y_clean.index.name = "origin_time"

    return X_clean, y_clean


if __name__ == "__main__":
    df_hourly = pd.read_parquet(Path("tetouan_3zones/outputs/hourly_clean.parquet"))

    cfg_base = FeatureConfig(include_weather=False)
    cfg_weather = FeatureConfig(include_weather=True)

    X_base, y_base = build_horizon_dataset(df_hourly, "zone_1", horizon=1, cfg=cfg_base)
    X_w, y_w = build_horizon_dataset(df_hourly, "zone_1", horizon=24, cfg=cfg_weather)

    print(f"[base | zone_1 | h=1 ] X={X_base.shape}, y={y_base.shape}")
    print(f"[base+weather | zone_1 | h=24] X={X_w.shape}, y={y_w.shape}")
    print("Danh sách cột (base+weather):", list(X_w.columns))

    # Kiểm tra chống rò rỉ tương lai (Causality Check):
    # Làm nhiễu toàn bộ dữ liệu SAU mốc t0 -> X tại t0 phải KHÔNG ĐỔI 100%.
    t0 = pd.Timestamp("2017-06-15 12:00:00")
    df_perturbed = df_hourly.copy()
    df_perturbed.loc[df_perturbed.index > t0, :] = -99999.0
    X_pert, _ = build_horizon_dataset(df_perturbed, "zone_1", horizon=24, cfg=cfg_weather)
    assert np.allclose(X_w.loc[t0].to_numpy(), X_pert.loc[t0].to_numpy()), (
        "PHÁT HIỆN RÒ RỈ TƯƠNG LAI!"
    )
    print("Causality check (chống rò rỉ tương lai): PASSED!")
