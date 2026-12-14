"""Bước 4 (Vòng 2 - Nâng cấp song song): Chạy CV với đặc trưng căn giờ đích & Residual Learning.

Bảo toàn toàn bộ mã nguồn và kết quả v1 (`outputs/cv_*.csv`) làm đối chứng khoa học.
Kết quả v2 và bảng/biểu đồ so sánh v1 -> v2 được xuất vào `outputs/cv_v2/` (hoặc `outputs/cv_v2_smoke/`).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "4")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import ZONE_COLS
from tetouan_3zones.src.features import build_origin_feature_bank
from tetouan_3zones.src.features_v2 import (
    build_horizon_dataset_v2,
    get_v2_feature_presets,
)
from tetouan_3zones.src.models import (
    BASELINE_LAGS,
    MODEL_NAMES,
    build_model_v2,
    compute_metrics,
    predict_seasonal_naive,
)
from tetouan_3zones.src.splits import (
    make_expanding_cv_splits,
    make_holdout_split,
    validate_splits,
)

SMOKE_HORIZONS: tuple[int, ...] = (1, 6, 12, 24)
FULL_HORIZONS: tuple[int, ...] = tuple(range(1, 25))

EXPERIMENT_MATRIX: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("raw", ("base_v2", "weather_full_v2")),
    ("residual", ("base_v2", "weather_full_v2", "weather_pruned_v2")),
)


def _evaluate_baselines(
    df_hourly: pd.DataFrame,
    cv_splits,
    horizons: tuple[int, ...],
) -> list[dict]:
    """Chấm 2 Baseline nhân quả trên đúng cùng tập gốc Validation của 4 folds."""
    rows: list[dict] = []
    for zone in ZONE_COLS:
        for h in horizons:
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
                        "target_mode": "baseline",
                        "feature_set": "baseline",
                        "model": base_name,
                        "fold": split.name,
                        "zone": zone,
                        "horizon": h,
                        "n_train": 0,
                        "n_val": len(val_origins),
                        **metrics,
                    })
    return rows


def _build_iteration_comparison(
    outputs_root: Path,
    v2_detail_df: pd.DataFrame,
    horizons: tuple[int, ...],
    is_smoke: bool,
) -> pd.DataFrame:
    """Ghép kết quả v1 và v2 (raw & residual) vào cùng bảng đối chứng với naive_24h."""
    if is_smoke:
        v1_detail = pd.read_csv(outputs_root / "cv_detail.csv")
        v1_detail = v1_detail[v1_detail["horizon"].isin(horizons)]
        v1_overall = (
            v1_detail.groupby(["feature_set", "model"], as_index=False)[
                ["mae", "rmse", "mape_percent"]
            ]
            .mean()
        )
    else:
        v1_overall = pd.read_csv(outputs_root / "cv_summary_overall.csv")

    v1_rows = v1_overall[v1_overall["feature_set"] != "baseline"].copy()
    v1_rows["stage"] = "v1_raw"
    v1_rows["target_mode"] = "raw"

    v2_overall = (
        v2_detail_df.groupby(["target_mode", "feature_set", "model"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
    )

    def _map_stage(mode: str) -> str:
        if mode == "baseline":
            return "baseline"
        if mode == "raw":
            return "v2_raw"
        return "v2_residual"

    v2_overall["stage"] = v2_overall["target_mode"].map(_map_stage)

    combined = pd.concat([v2_overall, v1_rows], ignore_index=True)
    naive24_mape = float(
        combined.loc[combined["model"] == "naive_24h", "mape_percent"].iloc[0]
    )
    combined["delta_vs_naive24_pp"] = combined["mape_percent"] - naive24_mape
    combined = combined[
        [
            "stage",
            "target_mode",
            "feature_set",
            "model",
            "mae",
            "rmse",
            "mape_percent",
            "delta_vs_naive24_pp",
        ]
    ].sort_values("mape_percent")
    return combined.reset_index(drop=True)


def _pick_best_entry(df_sub: pd.DataFrame) -> tuple[str, str, str]:
    """Trả về (target_mode, feature_set, model) có MAPE thấp nhất."""
    best = df_sub.sort_values("mape_percent").iloc[0]
    return str(best["target_mode"]), str(best["feature_set"]), str(best["model"])


def _plot_overall_comparison(
    outputs_root: Path,
    v2_detail_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
) -> None:
    """Biểu đồ 1: So sánh MAPE theo từng Zone và Overall giữa naive_24h, v1 best, v2 raw best, v2 residual best."""
    v1_detail = pd.read_csv(outputs_root / "cv_detail.csv")
    v1_detail = v1_detail[
        (v1_detail["horizon"].isin(horizons)) & (v1_detail["feature_set"] != "baseline")
    ]
    v1_overall = v1_detail.groupby(["feature_set", "model"], as_index=False)["mape_percent"].mean()
    v1_best_row = v1_overall.sort_values("mape_percent").iloc[0]
    v1_feat, v1_model = str(v1_best_row["feature_set"]), str(v1_best_row["model"])

    v2_overall = v2_detail_df.groupby(["target_mode", "feature_set", "model"], as_index=False)["mape_percent"].mean()
    _, v2_raw_feat, v2_raw_model = _pick_best_entry(v2_overall[v2_overall["target_mode"] == "raw"])
    _, v2_res_feat, v2_res_model = _pick_best_entry(v2_overall[v2_overall["target_mode"] == "residual"])

    candidates = [
        ("naive_24h", v2_detail_df[v2_detail_df["model"] == "naive_24h"], "#555555"),
        (f"v1 raw ({v1_model}/{v1_feat})", v1_detail[(v1_detail["feature_set"] == v1_feat) & (v1_detail["model"] == v1_model)], "#d62728"),
        (f"v2 raw ({v2_raw_model}/{v2_raw_feat})", v2_detail_df[(v2_detail_df["target_mode"] == "raw") & (v2_detail_df["feature_set"] == v2_raw_feat) & (v2_detail_df["model"] == v2_raw_model)], "#ff7f0e"),
        (f"v2 residual ({v2_res_model}/{v2_res_feat})", v2_detail_df[(v2_detail_df["target_mode"] == "residual") & (v2_detail_df["feature_set"] == v2_res_feat) & (v2_detail_df["model"] == v2_res_model)], "#2ca02c"),
    ]

    categories = [*ZONE_COLS, "Overall"]
    x = np.arange(len(categories))
    width = 0.2

    fig, ax = plt.subplots(figsize=(12.5, 5.5))
    for idx, (label, sub_df, color) in enumerate(candidates):
        vals = [
            float(sub_df[sub_df["zone"] == z]["mape_percent"].mean()) for z in ZONE_COLS
        ] + [float(sub_df["mape_percent"].mean())]
        offset = (idx - 1.5) * width
        bars = ax.bar(x + offset, vals, width, label=label, color=color, alpha=0.88)
        for bar in bars:
            h_val = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h_val + 0.15,
                f"{h_val:.2f}%",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=10, fontweight="bold")
    ax.set_ylabel("Mean CV MAPE (%)")
    ax.set_title("Iteration Progress (4-Fold CV): Baseline vs v1 Raw vs v2 Raw vs v2 Residual", fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=8.5)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_mape_by_horizon(
    outputs_root: Path,
    v2_detail_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
) -> None:
    """Biểu đồ 2: Đường cong MAPE theo horizon h=1..24 giữa các vòng cải tiến."""
    v1_detail = pd.read_csv(outputs_root / "cv_detail.csv")
    v1_detail = v1_detail[
        (v1_detail["horizon"].isin(horizons)) & (v1_detail["feature_set"] != "baseline")
    ]
    v1_overall = v1_detail.groupby(["feature_set", "model"], as_index=False)["mape_percent"].mean()
    v1_best_row = v1_overall.sort_values("mape_percent").iloc[0]
    v1_feat, v1_model = str(v1_best_row["feature_set"]), str(v1_best_row["model"])

    v2_overall = v2_detail_df.groupby(["target_mode", "feature_set", "model"], as_index=False)["mape_percent"].mean()
    _, v2_raw_feat, v2_raw_model = _pick_best_entry(v2_overall[v2_overall["target_mode"] == "raw"])
    _, v2_res_feat, v2_res_model = _pick_best_entry(v2_overall[v2_overall["target_mode"] == "residual"])

    curves = [
        ("naive_24h", v2_detail_df[v2_detail_df["model"] == "naive_24h"], "#555555", "--"),
        (f"v1 raw ({v1_model}/{v1_feat})", v1_detail[(v1_detail["feature_set"] == v1_feat) & (v1_detail["model"] == v1_model)], "#d62728", "-"),
        (f"v2 raw ({v2_raw_model}/{v2_raw_feat})", v2_detail_df[(v2_detail_df["target_mode"] == "raw") & (v2_detail_df["feature_set"] == v2_raw_feat) & (v2_detail_df["model"] == v2_raw_model)], "#ff7f0e", "-"),
        (f"v2 residual ({v2_res_model}/{v2_res_feat})", v2_detail_df[(v2_detail_df["target_mode"] == "residual") & (v2_detail_df["feature_set"] == v2_res_feat) & (v2_detail_df["model"] == v2_res_model)], "#2ca02c", "-"),
    ]

    fig, ax = plt.subplots(figsize=(11.5, 5.2))
    for label, sub_df, color, ls in curves:
        by_h = sub_df.groupby("horizon")["mape_percent"].mean().reindex(horizons)
        ax.plot(
            list(horizons),
            by_h.to_numpy(),
            marker="o",
            markersize=4,
            linewidth=2.0,
            linestyle=ls,
            color=color,
            label=label,
        )

    ax.set_xticks(list(horizons))
    ax.set_xlabel("Forecast Horizon h (hours ahead)")
    ax.set_ylabel("Mean CV MAPE (%) across 3 Zones")
    ax.set_title("CV MAPE by Horizon: Fixing the Mid-Day Blind Spot (h=6..18)", fontsize=12, fontweight="bold")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def run_cv_v2(is_smoke: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Chạy toàn bộ ma trận khảo nghiệm v2 và xuất bảng + biểu đồ đối chứng v1 -> v2."""
    t_start = time.perf_counter()
    horizons = SMOKE_HORIZONS if is_smoke else FULL_HORIZONS
    outputs_root = ROOT_DIR / "tetouan_3zones" / "outputs"
    out_dir = outputs_root / ("cv_v2_smoke" if is_smoke else "cv_v2")
    out_dir.mkdir(parents=True, exist_ok=True)

    df_hourly = pd.read_parquet(outputs_root / "hourly_clean.parquet")
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(
        df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24
    )
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    mode_label = "SMOKE (4 horizons)" if is_smoke else "FULL (24 horizons)"
    print(f"=== Chạy CV v2 [{mode_label}] | Xuất tại: {out_dir} ===", flush=True)

    rows = _evaluate_baselines(df_hourly, cv_splits, horizons)
    presets = get_v2_feature_presets()

    for target_mode, feat_names in EXPERIMENT_MATRIX:
        for feat_name in feat_names:
            cfg_v2 = presets[feat_name]
            for zone in ZONE_COLS:
                t_zone = time.perf_counter()
                origin_bank = build_origin_feature_bank(
                    df_hourly, zone, cfg_v2.base_cfg
                )

                for h in horizons:
                    X, y = build_horizon_dataset_v2(
                        df_hourly, zone, h, cfg_v2=cfg_v2, origin_bank=origin_bank
                    )

                    anchor_24 = df_hourly[zone].reindex(
                        X.index + pd.Timedelta(hours=h - 24)
                    )
                    anchor_24.index = X.index

                    for split in cv_splits:
                        tr_mask = (X.index >= split.train_start) & (
                            X.index <= split.train_end
                        )
                        va_mask = (X.index >= split.val_start) & (
                            X.index <= split.val_end
                        )

                        X_train, y_train = X.loc[tr_mask], y.loc[tr_mask]
                        X_val, y_val = X.loc[va_mask], y.loc[va_mask]

                        if target_mode == "residual":
                            anc_tr = anchor_24.loc[tr_mask]
                            anc_va = anchor_24.loc[va_mask]
                            assert not anc_tr.isna().any() and not anc_va.isna().any(), (
                                f"NaN ở anchor_24 ({feat_name} | {zone} | h={h} | {split.name})"
                            )
                            y_fit = y_train - anc_tr
                        else:
                            anc_va = None
                            y_fit = y_train

                        for model_name in MODEL_NAMES:
                            estimator = build_model_v2(model_name)
                            estimator.fit(X_train, y_fit)
                            raw_pred = estimator.predict(X_val)

                            if target_mode == "residual":
                                y_pred = anc_va.to_numpy(dtype=float) + raw_pred
                            else:
                                y_pred = raw_pred

                            metrics = compute_metrics(y_val.to_numpy(dtype=float), y_pred)
                            rows.append({
                                "target_mode": target_mode,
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
                    f"  Xong [{target_mode} | {feat_name} | {zone}] "
                    f"trong {time.perf_counter() - t_zone:.1f}s",
                    flush=True,
                )

    detail_df = pd.DataFrame(rows)
    detail_df.to_csv(out_dir / "cv_v2_detail.csv", index=False)

    summary_overall = (
        detail_df.groupby(["target_mode", "feature_set", "model"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
        .sort_values("mape_percent")
        .reset_index(drop=True)
    )
    summary_overall.to_csv(out_dir / "cv_v2_summary_overall.csv", index=False)

    summary_zone = (
        detail_df.groupby(
            ["target_mode", "feature_set", "model", "zone"], as_index=False
        )[["mae", "rmse", "mape_percent"]]
        .mean()
        .sort_values(["zone", "mape_percent"])
        .reset_index(drop=True)
    )
    summary_zone.to_csv(out_dir / "cv_v2_summary_by_zone.csv", index=False)

    by_horizon = (
        detail_df.groupby(
            ["target_mode", "feature_set", "model", "horizon"], as_index=False
        )[["mae", "rmse", "mape_percent"]]
        .mean()
        .sort_values(["horizon", "mape_percent"])
        .reset_index(drop=True)
    )
    by_horizon.to_csv(out_dir / "cv_v2_by_horizon.csv", index=False)

    comparison_df = _build_iteration_comparison(
        outputs_root, detail_df, horizons, is_smoke=is_smoke
    )
    comparison_df.to_csv(out_dir / "iteration_comparison.csv", index=False)

    _plot_overall_comparison(
        outputs_root,
        detail_df,
        horizons,
        out_dir / "v1_vs_v2_overall_comparison.png",
    )
    _plot_mape_by_horizon(
        outputs_root,
        detail_df,
        horizons,
        out_dir / "v1_vs_v2_mape_by_horizon.png",
    )

    print(f"\nHoàn tất CV v2 [{mode_label}] trong {time.perf_counter() - t_start:.1f}s!")
    print("\n=== BẢNG ĐỐI CHỨNG V1 -> V2 (TRUNG BÌNH 3 ZONES) ===")
    print(comparison_df.to_string(index=False))

    return detail_df, summary_overall, comparison_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy CV v2 (Tetouan 3 Zones)")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Chạy nhanh 4 horizons (1, 6, 12, 24) và xuất ra outputs/cv_v2_smoke/",
    )
    args = parser.parse_args()
    run_cv_v2(is_smoke=args.smoke)


if __name__ == "__main__":
    main()
