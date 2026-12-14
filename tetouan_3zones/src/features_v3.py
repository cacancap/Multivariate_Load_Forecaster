"""Bước 3 (Mở rộng v3): Đặc trưng chuyên biệt cho họ mô hình (linear vs tree) và cắt nhiễu mùa vụ.

Tái sử dụng `ZONE_COLS` (data.py), `FeatureConfig` / `build_origin_feature_bank` (features.py)
và `build_target_aligned_features` (features_v2.py) để không sao chép logic và bảo toàn v1/v2.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import ZONE_COLS
from tetouan_3zones.src.features import FeatureConfig, build_origin_feature_bank
from tetouan_3zones.src.features_v2 import build_target_aligned_features

DROP_SEASONAL_LEVEL_COLS: tuple[str, ...] = (
    "load_roll24_mean",
    "load_roll24_max",
    "load_roll24_min",
)
VALID_MODEL_FAMILIES: tuple[str, ...] = ("linear", "tree")


@dataclass(frozen=True)
class FeatureConfigV3:
    """Cấu hình v3: bật/tắt thời tiết tinh lọc + ngưỡng làm mát 22°C."""

    include_weather: bool = False
    cooling_threshold_c: float = 22.0
    target_aligned_lags: tuple[int, ...] = (24, 168)


def build_calendar_features_v3(target_times: pd.DatetimeIndex) -> pd.DataFrame:
    """Đặc trưng lịch tại giờ đích (T + h) và cờ Chủ nhật tại neo hôm qua (T + h - 24h)."""
    hour = target_times.hour.to_numpy(dtype=int)
    dow = target_times.dayofweek.to_numpy(dtype=float)
    anchor_dow = (target_times - pd.Timedelta(hours=24)).dayofweek.to_numpy(dtype=float)

    return pd.DataFrame(
        {
            "target_hour": hour,
            "target_dow_sin": np.sin(2.0 * np.pi * dow / 7.0),
            "target_dow_cos": np.cos(2.0 * np.pi * dow / 7.0),
            "target_is_sunday": (dow == 6).astype(float),
            "target_is_monday": (dow == 0).astype(float),
            "anchor_is_sunday": (anchor_dow == 6).astype(float),
        },
        index=target_times,
    )


def build_origin_feature_bank_v3(
    df_hourly: pd.DataFrame,
    target_zone: str,
    cfg_v3: FeatureConfigV3,
    model_family: str,
) -> pd.DataFrame:
    """Tính trước các đặc trưng tại origin T theo từng họ mô hình (`linear` hoặc `tree`)."""
    assert target_zone in ZONE_COLS, f"target_zone không hợp lệ: {target_zone}"
    assert model_family in VALID_MODEL_FAMILIES, (
        f"model_family phải thuộc {VALID_MODEL_FAMILIES}, nhận được {model_family}"
    )

    is_linear = model_family == "linear"
    base_cfg = FeatureConfig(
        include_calendar=False,
        include_target_lags=True,
        include_cross_zone=True,
        include_weather=cfg_v3.include_weather,
        load_lags=(0, 1, 2, 24, 48, 168),
        rolling_windows=(24,),
        diff_lags=() if is_linear else (1, 24),
        cross_zone_lags=(0, 24),
        weather_cols=("temp", "humidity", "gen_diffuse_flows"),
        weather_lags=(0, 24),
        weather_rolling_windows=(),
        weather_diff_lags=() if is_linear else (24,),
    )

    bank = build_origin_feature_bank(df_hourly, target_zone, base_cfg)
    cols_to_drop = [c for c in DROP_SEASONAL_LEVEL_COLS if c in bank.columns]
    if cols_to_drop:
        bank = bank.drop(columns=cols_to_drop)

    if cfg_v3.include_weather:
        if is_linear:
            bank["cooling_deg_now"] = np.maximum(
                0.0, df_hourly["temp"] - cfg_v3.cooling_threshold_c
            )
        else:
            bank["humidity_diff_24h"] = df_hourly["humidity"] - df_hourly["humidity"].shift(24)

    return bank


def build_horizon_dataset_v3(
    df_hourly: pd.DataFrame,
    target_zone: str,
    horizon: int,
    cfg_v3: FeatureConfigV3 | None = None,
    model_family: str = "tree",
    origin_bank: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.Series]:
    """Tạo cặp (X, y) v3 cho 1 (target_zone, horizon, model_family), index theo origin_time T."""
    assert target_zone in ZONE_COLS, f"target_zone không hợp lệ: {target_zone}"
    assert horizon >= 1, f"horizon phải >= 1, nhận được {horizon}"
    assert model_family in VALID_MODEL_FAMILIES, (
        f"model_family phải thuộc {VALID_MODEL_FAMILIES}, nhận được {model_family}"
    )

    cfg_v3 = cfg_v3 or FeatureConfigV3()
    if origin_bank is None:
        origin_bank = build_origin_feature_bank_v3(
            df_hourly, target_zone, cfg_v3, model_family=model_family
        )

    origins = df_hourly.index
    target_times = origins + pd.Timedelta(hours=horizon)

    cal = build_calendar_features_v3(target_times)
    cal.index = origins

    aligned = build_target_aligned_features(
        df_hourly, target_zone, horizon, lags=cfg_v3.target_aligned_lags
    )
    if model_family == "tree":
        aligned["target_load_lag24_minus_168"] = (
            aligned["target_load_lag24h"] - aligned["target_load_lag168h"]
        )

    X = pd.concat([origin_bank, cal, aligned], axis=1)

    y = df_hourly[target_zone].reindex(target_times)
    y.index = origins
    y.name = f"{target_zone}_h{horizon}"

    valid_mask = X.notna().all(axis=1) & y.notna()
    X_clean = X.loc[valid_mask].copy()
    y_clean = y.loc[valid_mask].copy()
    X_clean.index.name = "origin_time"
    y_clean.index.name = "origin_time"

    return X_clean, y_clean


def get_v3_feature_presets() -> dict[str, FeatureConfigV3]:
    """2 preset chuẩn cho Ablation v3 (base vs weather tinh lọc)."""
    return {
        "v3_base": FeatureConfigV3(include_weather=False),
        "v3_weather": FeatureConfigV3(include_weather=True),
    }


if __name__ == "__main__":
    df_hourly = pd.read_parquet(Path("tetouan_3zones/outputs/hourly_clean.parquet"))
    presets = get_v3_feature_presets()

    for preset_name, cfg_v3 in presets.items():
        for family in VALID_MODEL_FAMILIES:
            X_h24, y_h24 = build_horizon_dataset_v3(
                df_hourly, "zone_1", horizon=24, cfg_v3=cfg_v3, model_family=family
            )
            print(f"[{preset_name} | {family:6s} | h=24] X={X_h24.shape}, y={y_h24.shape}")

    t0 = pd.Timestamp("2017-06-15 12:00:00")
    df_perturbed = df_hourly.copy()
    df_perturbed.loc[df_perturbed.index > t0, :] = -99999.0

    for family in VALID_MODEL_FAMILIES:
        X_ref, _ = build_horizon_dataset_v3(
            df_hourly, "zone_1", horizon=24, cfg_v3=presets["v3_weather"], model_family=family
        )
        X_pert, _ = build_horizon_dataset_v3(
            df_perturbed, "zone_1", horizon=24, cfg_v3=presets["v3_weather"], model_family=family
        )
        assert np.allclose(X_ref.loc[t0].to_numpy(), X_pert.loc[t0].to_numpy()), (
            f"PHÁT HIỆN RÒ RỈ TƯƠNG LAI ở nhánh {family}!"
        )
    print("Causality check (linear & tree): PASSED!")
