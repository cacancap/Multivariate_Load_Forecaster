"""Bước 3 (Mở rộng v2): Bổ sung đặc trưng căn theo giờ đích T + h (tái sử dụng features.py v1).

Giữ nguyên toàn bộ logic ở `features.py` để bảo toàn đối chứng v1.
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
from tetouan_3zones.src.features import (
    FeatureConfig,
    build_calendar_features,
    build_origin_feature_bank,
)


@dataclass(frozen=True)
class FeatureConfigV2:
    """Cấu hình đặc trưng v2: ghép thêm phụ tải cùng giờ đích trong quá khứ."""

    base_cfg: FeatureConfig = FeatureConfig()
    include_target_aligned: bool = True
    target_aligned_lags: tuple[int, ...] = (24, 168)


def build_target_aligned_features(
    df_hourly: pd.DataFrame,
    target_zone: str,
    horizon: int,
    lags: tuple[int, ...] = (24, 168),
) -> pd.DataFrame:
    """Tạo phụ tải cùng giờ đích trong quá khứ: load(T + h - lag) tại origin T.

    Bắt buộc lag >= horizon để source_time = T + h - lag <= T (100% nhân quả).
    """
    assert target_zone in ZONE_COLS, f"target_zone không hợp lệ: {target_zone}"
    assert horizon >= 1, f"horizon phải >= 1, nhận được {horizon}"

    origins = df_hourly.index
    target_times = origins + pd.Timedelta(hours=horizon)
    series = df_hourly[target_zone]

    cols: dict[str, pd.Series] = {}
    for lag in lags:
        assert lag >= horizon, (
            f"Rò rỉ tương lai: lag={lag} < horizon={horizon} (T + h - lag > T)!"
        )
        source_times = target_times - pd.Timedelta(hours=lag)
        aligned = series.reindex(source_times)
        aligned.index = origins
        cols[f"target_load_lag{lag}h"] = aligned

    return pd.DataFrame(cols, index=origins)


def build_horizon_dataset_v2(
    df_hourly: pd.DataFrame,
    target_zone: str,
    horizon: int,
    cfg_v2: FeatureConfigV2 | None = None,
    origin_bank: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.Series]:
    """Tạo cặp (X, y) v2 cho 1 (target_zone, horizon), index theo origin_time T."""
    assert target_zone in ZONE_COLS, f"target_zone không hợp lệ: {target_zone}"
    assert horizon >= 1, f"horizon phải >= 1, nhận được {horizon}"

    cfg_v2 = cfg_v2 or FeatureConfigV2()
    base_cfg = cfg_v2.base_cfg
    if origin_bank is None:
        origin_bank = build_origin_feature_bank(df_hourly, target_zone, base_cfg)

    origins = df_hourly.index
    target_times = origins + pd.Timedelta(hours=horizon)

    parts: list[pd.DataFrame] = [origin_bank]
    if base_cfg.include_calendar:
        cal = build_calendar_features(target_times)
        cal.index = origins
        parts.append(cal)

    if cfg_v2.include_target_aligned:
        aligned = build_target_aligned_features(
            df_hourly, target_zone, horizon, lags=cfg_v2.target_aligned_lags
        )
        parts.append(aligned)

    X = pd.concat(parts, axis=1)

    if base_cfg.drop_features:
        cols_to_drop = [c for c in base_cfg.drop_features if c in X.columns]
        if cols_to_drop:
            X = X.drop(columns=cols_to_drop)

    y = df_hourly[target_zone].reindex(target_times)
    y.index = origins
    y.name = f"{target_zone}_h{horizon}"

    valid_mask = X.notna().all(axis=1) & y.notna()
    X_clean = X.loc[valid_mask].copy()
    y_clean = y.loc[valid_mask].copy()
    X_clean.index.name = "origin_time"
    y_clean.index.name = "origin_time"

    return X_clean, y_clean


def get_v2_feature_presets() -> dict[str, FeatureConfigV2]:
    """Ba cấu hình chuẩn cho ma trận khảo nghiệm Ablation v2."""
    return {
        "base_v2": FeatureConfigV2(
            base_cfg=FeatureConfig(include_weather=False),
            include_target_aligned=True,
            target_aligned_lags=(24, 168),
        ),
        "weather_full_v2": FeatureConfigV2(
            base_cfg=FeatureConfig(include_weather=True),
            include_target_aligned=True,
            target_aligned_lags=(24, 168),
        ),
        "weather_pruned_v2": FeatureConfigV2(
            base_cfg=FeatureConfig(
                include_weather=True,
                drop_features=(
                    "wind_speed_now",
                    "wind_speed_lag24h",
                    "diffuse_flows_now",
                    "diffuse_flows_lag24h",
                ),
            ),
            include_target_aligned=True,
            target_aligned_lags=(24, 168),
        ),
    }


if __name__ == "__main__":
    df_hourly = pd.read_parquet(Path("tetouan_3zones/outputs/hourly_clean.parquet"))
    presets = get_v2_feature_presets()

    for name, cfg_v2 in presets.items():
        X_h24, y_h24 = build_horizon_dataset_v2(
            df_hourly, "zone_1", horizon=24, cfg_v2=cfg_v2
        )
        print(f"[{name} | zone_1 | h=24] X={X_h24.shape}, y={y_h24.shape}")

    X_full, _ = build_horizon_dataset_v2(
        df_hourly, "zone_1", horizon=24, cfg_v2=presets["weather_full_v2"]
    )
    assert X_full.shape == (8543, 35), f"Kỳ vọng (8543, 35), nhận {X_full.shape}"

    t0 = pd.Timestamp("2017-06-15 12:00:00")
    df_perturbed = df_hourly.copy()
    df_perturbed.loc[df_perturbed.index > t0, :] = -99999.0
    X_pert, _ = build_horizon_dataset_v2(
        df_perturbed, "zone_1", horizon=24, cfg_v2=presets["weather_full_v2"]
    )
    assert np.allclose(X_full.loc[t0].to_numpy(), X_pert.loc[t0].to_numpy()), (
        "PHÁT HIỆN RÒ RỈ TƯƠNG LAI!"
    )
    print("Causality check: PASSED!")
