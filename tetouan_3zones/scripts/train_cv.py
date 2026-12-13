"""Bước 4B: Huấn luyện và đánh giá 4-fold Expanding Window CV cho cả 3 Zones x 24 Horizons.

Chạy hoàn toàn trên tập Development (KHÔNG đụng vào Holdout Test 60 ngày cuối).
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "4")

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import ZONE_COLS
from tetouan_3zones.src.features import (
    FeatureConfig,
    build_horizon_dataset,
    build_origin_feature_bank,
)
from tetouan_3zones.src.models import (
    BASELINE_LAGS,
    MODEL_NAMES,
    build_model,
    compute_metrics,
    predict_seasonal_naive,
)
from tetouan_3zones.src.splits import (
    make_expanding_cv_splits,
    make_holdout_split,
    validate_splits,
)

HORIZONS = range(1, 25)


def run_cv_experiment() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Chạy Baseline và 3 mô hình ML trên cả 2 bộ đặc trưng (base vs base_weather)."""
    t_start = time.perf_counter()
    out_dir = ROOT_DIR / "tetouan_3zones" / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    df_hourly = pd.read_parquet(out_dir / "hourly_clean.parquet")
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(
        df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24
    )
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    rows: list[dict] = []

    # 1. Đánh giá 2 Baseline nhân quả trên đúng cùng tập gốc Validation của 4 folds
    print("Đang chấm Baseline (naive_24h, naive_168h)...")
    for zone in ZONE_COLS:
        for h in HORIZONS:
            target_times_all = df_hourly.index + pd.Timedelta(hours=h)
            y_all = df_hourly[zone].reindex(target_times_all)
            y_all.index = df_hourly.index

            for split in cv_splits:
                val_mask = (df_hourly.index >= split.val_start) & (
                    df_hourly.index <= split.val_end
                )
                val_origins = df_hourly.index[val_mask]
                y_val = y_all.loc[val_origins].to_numpy(dtype=float)

                for base_name, lag_hours in BASELINE_LAGS.items():
                    y_pred = predict_seasonal_naive(
                        df_hourly, val_origins, zone, h, lag_hours=lag_hours
                    )
                    metrics = compute_metrics(y_val, y_pred)
                    rows.append({
                        "feature_set": "baseline",
                        "model": base_name,
                        "fold": split.name,
                        "zone": zone,
                        "horizon": h,
                        "n_train": 0,
                        "n_val": len(val_origins),
                        **metrics,
                    })

    # 2. Huấn luyện & chấm điểm các mô hình ML trên 2 cấu hình đặc trưng
    feature_configs = {
        "base": FeatureConfig(include_weather=False),
        "base_weather": FeatureConfig(include_weather=True),
    }

    for feat_name, cfg in feature_configs.items():
        for zone in ZONE_COLS:
            t_zone = time.perf_counter()
            origin_bank = build_origin_feature_bank(df_hourly, zone, cfg)

            for h in HORIZONS:
                X, y = build_horizon_dataset(
                    df_hourly, zone, h, cfg=cfg, origin_bank=origin_bank
                )

                for split in cv_splits:
                    tr_mask = (X.index >= split.train_start) & (X.index <= split.train_end)
                    va_mask = (X.index >= split.val_start) & (X.index <= split.val_end)

                    X_train, y_train = X.loc[tr_mask], y.loc[tr_mask]
                    X_val, y_val = X.loc[va_mask], y.loc[va_mask]

                    for model_name in MODEL_NAMES:
                        estimator = build_model(model_name)
                        estimator.fit(X_train, y_train)
                        y_pred = estimator.predict(X_val)

                        metrics = compute_metrics(y_val.to_numpy(), y_pred)
                        rows.append({
                            "feature_set": feat_name,
                            "model": model_name,
                            "fold": split.name,
                            "zone": zone,
                            "horizon": h,
                            "n_train": len(X_train),
                            "n_val": len(X_val),
                            **metrics,
                        })

            print(
                f"  Xong [{feat_name} | {zone}] trong {time.perf_counter() - t_zone:.1f}s",
                flush=True,
            )

    detail_df = pd.DataFrame(rows)
    detail_df.to_csv(out_dir / "cv_detail.csv", index=False)

    summary_zone = (
        detail_df.groupby(["feature_set", "model", "zone"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
        .sort_values(["zone", "mape_percent"])
    )
    summary_zone.to_csv(out_dir / "cv_summary_by_zone.csv", index=False)

    summary_overall = (
        detail_df.groupby(["feature_set", "model"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
        .sort_values("mape_percent")
    )
    summary_overall.to_csv(out_dir / "cv_summary_overall.csv", index=False)

    print(f"\nHoàn tất toàn bộ CV trong {time.perf_counter() - t_start:.1f}s!")
    print("\n=== BẢNG XẾP HẠNG CV TRUNG BÌNH CẢ 3 ZONES (4 folds x 24 horizons) ===")
    print(summary_overall.to_string(index=False))
    print("\n=== BẢNG XẾP HẠNG CV THEO TỪNG ZONE ===")
    print(summary_zone.to_string(index=False))

    return detail_df, summary_overall


if __name__ == "__main__":
    run_cv_experiment()
