"""Module xử lý & đo lường sự kiện Ramadan 2017 (Ramadan Intervention Ablation Study).

Nguyên tắc chuỗi thời gian: Mọi biến trễ (lags/rolling) bắt buộc tính trên lưới giờ
liên tục trước; sau đó mới lọc/gắn cờ trên các dòng mẫu Train (X_train, y_train).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import ZONE_COLS
from tetouan_3zones.src.features_v3 import FeatureConfigV3, build_horizon_dataset_v3

RAMADAN_START = pd.Timestamp("2017-05-27 00:00:00")
RAMADAN_END = pd.Timestamp("2017-06-26 23:00:00")

PRE_RAMADAN_START = pd.Timestamp("2017-04-27 00:00:00")
PRE_RAMADAN_END = pd.Timestamp("2017-05-26 23:00:00")

RAMADAN_BOUNDARY_RANGES: tuple[tuple[pd.Timestamp, pd.Timestamp], ...] = (
    (pd.Timestamp("2017-05-26 00:00:00"), pd.Timestamp("2017-05-28 23:00:00")),
    (pd.Timestamp("2017-06-25 00:00:00"), pd.Timestamp("2017-06-27 23:00:00")),
)

STRATEGIES: tuple[str, ...] = (
    "S0_keep_all",
    "S1_exclude_ramadan_train",
    "S2_exclude_boundaries_only",
    "S3_intervention_dummy",
)

_BINARY_FLAGS_RAMADAN = {
    "target_is_sunday",
    "target_is_monday",
    "anchor_is_sunday",
    "is_ramadan_target",
}


def _in_range(ts: pd.DatetimeIndex, start: pd.Timestamp, end: pd.Timestamp) -> np.ndarray:
    return np.asarray((ts >= start) & (ts <= end), dtype=bool)


def compute_ramadan_eda_profile(
    df_dev: pd.DataFrame,
    zones: list[str] | tuple[str, ...] = ZONE_COLS,
) -> pd.DataFrame:
    """So sánh hồ sơ phụ tải 24 giờ trong Ramadan so với 30 ngày liền trước trên Development."""
    assert df_dev.index.max() >= RAMADAN_END, "df_dev không bao phủ hết tháng Ramadan!"
    pre_df = df_dev.loc[PRE_RAMADAN_START:PRE_RAMADAN_END]
    ram_df = df_dev.loc[RAMADAN_START:RAMADAN_END]

    rows: list[dict] = []
    for zone in zones:
        abs_d24 = (df_dev[zone] - df_dev[zone].shift(24)).abs()
        pre_d24 = abs_d24.loc[PRE_RAMADAN_START:PRE_RAMADAN_END]
        ram_d24 = abs_d24.loc[RAMADAN_START:RAMADAN_END]

        for hour in range(24):
            p_vals = pre_df.loc[pre_df.index.hour == hour, zone]
            r_vals = ram_df.loc[ram_df.index.hour == hour, zone]
            pre_mean = float(p_vals.mean())
            ram_mean = float(r_vals.mean())
            diff_abs = ram_mean - pre_mean
            diff_pct = (diff_abs / pre_mean) * 100.0 if pre_mean != 0 else 0.0

            rows.append({
                "zone": str(zone),
                "hour": int(hour),
                "pre_mean": pre_mean,
                "ramadan_mean": ram_mean,
                "diff_abs": diff_abs,
                "diff_pct": diff_pct,
                "pre_abs_d24_mean": float(pre_d24.loc[pre_d24.index.hour == hour].mean()),
                "ramadan_abs_d24_mean": float(ram_d24.loc[ram_d24.index.hour == hour].mean()),
            })

    return pd.DataFrame(rows)


def ramadan_train_mask(
    origins: pd.DatetimeIndex,
    horizon: int,
    strategy: str,
) -> np.ndarray:
    """Trả về boolean mask CHỈ áp dụng cho tập Train (sau khi tính xong mọi lag liên tục)."""
    assert strategy in STRATEGIES, f"strategy không hợp lệ: {strategy}"
    if strategy in ("S0_keep_all", "S3_intervention_dummy"):
        return np.ones(len(origins), dtype=bool)

    target_times = origins + pd.Timedelta(hours=horizon)

    if strategy == "S1_exclude_ramadan_train":
        bad = _in_range(origins, RAMADAN_START, RAMADAN_END) | _in_range(
            target_times, RAMADAN_START, RAMADAN_END
        )
        return ~bad

    # S2_exclude_boundaries_only
    bad = np.zeros(len(origins), dtype=bool)
    for b_start, b_end in RAMADAN_BOUNDARY_RANGES:
        bad |= _in_range(origins, b_start, b_end) | _in_range(target_times, b_start, b_end)
    return ~bad


def add_ramadan_intervention_dummy(X: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Thêm biến giả `is_ramadan_target` = 1.0 nếu giờ đích (origin + h) thuộc Ramadan."""
    target_times = X.index + pd.Timedelta(hours=horizon)
    X_out = X.copy()
    X_out["is_ramadan_target"] = _in_range(
        target_times, RAMADAN_START, RAMADAN_END
    ).astype(float)
    return X_out


class _RidgeRamadanFeatureTransformer(BaseEstimator, TransformerMixin):
    """Tương tự Ridge v3 (OneHot giờ + tương tác CN/T2 + StandardScaler), giữ passthrough cờ nhị phân."""

    def __init__(self, feature_names: Sequence[str]):
        self.feature_names = list(feature_names)

    def fit(self, X, y=None):
        arr = np.asarray(X, dtype=float)
        name_to_idx = {name: i for i, name in enumerate(self.feature_names)}

        self.hour_idx_ = name_to_idx["target_hour"]
        self.sunday_idx_ = name_to_idx["target_is_sunday"]
        self.monday_idx_ = name_to_idx["target_is_monday"]
        self.binary_idxs_ = [
            i for i, name in enumerate(self.feature_names) if name in _BINARY_FLAGS_RAMADAN
        ]
        self.cont_idxs_ = [
            i
            for i, name in enumerate(self.feature_names)
            if name != "target_hour" and name not in _BINARY_FLAGS_RAMADAN
        ]

        self.encoder_ = OneHotEncoder(
            categories=[list(range(24))],
            drop="first",
            sparse_output=False,
            handle_unknown="ignore",
        )
        self.encoder_.fit(arr[:, [self.hour_idx_]])

        self.scaler_ = StandardScaler()
        self.scaler_.fit(arr[:, self.cont_idxs_])
        return self

    def transform(self, X):
        arr = np.asarray(X, dtype=float)
        cont_scaled = self.scaler_.transform(arr[:, self.cont_idxs_])
        bin_vals = arr[:, self.binary_idxs_]
        hour_ohe = self.encoder_.transform(arr[:, [self.hour_idx_]])

        sunday_inter = hour_ohe * arr[:, [self.sunday_idx_]]
        monday_inter = hour_ohe * arr[:, [self.monday_idx_]]
        return np.hstack([cont_scaled, bin_vals, hour_ohe, sunday_inter, monday_inter])


def build_ridge_ramadan_pipeline(
    feature_names: Sequence[str],
    alphas: tuple[float, ...] = (0.1, 1.0, 10.0, 50.0, 100.0),
) -> Pipeline:
    """Pipeline RidgeCV hỗ trợ passthrough `is_ramadan_target` khi chạy S3."""
    return Pipeline([
        ("prep", _RidgeRamadanFeatureTransformer(list(feature_names))),
        ("regressor", RidgeCV(alphas=alphas)),
    ])


if __name__ == "__main__":
    df_hourly = pd.read_parquet(Path("tetouan_3zones/outputs/hourly_clean.parquet"))
    eda = compute_ramadan_eda_profile(df_hourly.loc[: "2017-10-30 23:00"])
    night = eda[eda["hour"].isin([0, 1, 2, 3])].groupby("zone")["diff_pct"].mean()
    print("Tăng trưởng trung bình khung 0h-3h trong Ramadan (%):", night.round(2).to_dict())

    cfg = FeatureConfigV3(include_weather=False)
    X_lin, y_lin = build_horizon_dataset_v3(
        df_hourly, "zone_1", horizon=24, cfg_v3=cfg, model_family="linear"
    )
    assert not X_lin.isna().any().any() and not y_lin.isna().any()

    m_s0 = ramadan_train_mask(X_lin.index, horizon=24, strategy="S0_keep_all")
    m_s1 = ramadan_train_mask(X_lin.index, horizon=24, strategy="S1_exclude_ramadan_train")
    m_s2 = ramadan_train_mask(X_lin.index, horizon=24, strategy="S2_exclude_boundaries_only")
    assert m_s0.all()
    assert int((~m_s1).sum()) == 744 + 24, f"Kỳ vọng loại 768 giờ ở h=24, thực tế {(~m_s1).sum()}"
    assert 0 < int((~m_s2).sum()) < int((~m_s1).sum())

    # Kiểm tra các mẫu ngay trước 26/05 và ngay sau 27/06 giữ nguyên lag liên tục (0 NaN)
    pre_b = pd.Timestamp("2017-05-25 23:00:00")
    post_b = pd.Timestamp("2017-06-28 00:00:00")
    assert m_s1[X_lin.index.get_loc(pre_b)] and m_s1[X_lin.index.get_loc(post_b)]
    assert np.isclose(
        X_lin.loc[post_b, "load_lag24h"],
        df_hourly.loc[post_b - pd.Timedelta(hours=24), "zone_1"],
    )

    X_s3 = add_ramadan_intervention_dummy(X_lin, horizon=24)
    assert int(X_s3["is_ramadan_target"].sum()) == 744
    pipe = build_ridge_ramadan_pipeline(list(X_s3.columns))
    pipe.fit(X_s3.iloc[:4500], y_lin.iloc[:4500])
    print("ramadan.py unit checks: PASSED!")
