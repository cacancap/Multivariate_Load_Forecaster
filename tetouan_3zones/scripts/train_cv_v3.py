"""Bước 4 (Vòng 3 - Chuyên biệt hóa & XGBoost): Chạy Residual Learning với đặc trưng v3.

Bảo toàn 100% mã nguồn và kết quả v1 (`outputs/cv_*.csv`) và v2 (`outputs/cv_v2/*`).
Xuất toàn bộ kết quả v3 và bảng/biểu đồ đối chứng 3 vòng (v1 -> v2 -> v3) vào `outputs/cv_v3/`.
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
from tetouan_3zones.src.features_v3 import (
    build_horizon_dataset_v3,
    build_origin_feature_bank_v3,
    get_v3_feature_presets,
)
from tetouan_3zones.src.models import (
    BASELINE_LAGS,
    MODEL_NAMES_V3,
    build_model_v3,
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
TREE_MODELS = {"random_forest", "hist_gbm", "xgboost"}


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


def _build_3round_comparison(
    outputs_root: Path,
    v3_detail_df: pd.DataFrame,
    horizons: tuple[int, ...],
) -> pd.DataFrame:
    """Tổng hợp bảng tiến trình Baseline -> v1 -> v2 -> v3 trên đúng cùng tập horizons."""
    v1_detail = pd.read_csv(outputs_root / "cv_detail.csv")
    v1_detail = v1_detail[
        (v1_detail["horizon"].isin(horizons)) & (v1_detail["feature_set"] != "baseline")
    ]
    v1_agg = (
        v1_detail.groupby(["feature_set", "model"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
    )
    v1_agg["stage"] = "v1_raw"
    v1_agg["target_mode"] = "raw"

    v2_detail = pd.read_csv(outputs_root / "cv_v2" / "cv_v2_detail.csv")
    v2_detail = v2_detail[
        (v2_detail["horizon"].isin(horizons)) & (v2_detail["target_mode"] != "baseline")
    ]
    v2_agg = (
        v2_detail.groupby(["target_mode", "feature_set", "model"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
    )
    v2_agg["stage"] = v2_agg["target_mode"].map(
        lambda m: "v2_raw" if m == "raw" else "v2_residual"
    )

    v3_agg = (
        v3_detail_df.groupby(["target_mode", "feature_set", "model"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
    )
    v3_agg["stage"] = v3_agg["target_mode"].map(
        lambda m: "baseline" if m == "baseline" else "v3_residual"
    )

    combined = pd.concat([v3_agg, v2_agg, v1_agg], ignore_index=True)
    naive24_mape = float(
        combined.loc[combined["model"] == "naive_24h", "mape_percent"].iloc[0]
    )
    combined["delta_vs_naive24_pp"] = combined["mape_percent"] - naive24_mape
    cols = [
        "stage",
        "target_mode",
        "feature_set",
        "model",
        "mae",
        "rmse",
        "mape_percent",
        "delta_vs_naive24_pp",
    ]
    return combined[cols].sort_values("mape_percent").reset_index(drop=True)


def _best_subset(df_detail: pd.DataFrame) -> tuple[str, str, str, pd.DataFrame]:
    """Tìm (target_mode, feature_set, model) có MAPE trung bình thấp nhất trong tập con."""
    agg = (
        df_detail.groupby(["target_mode", "feature_set", "model"], as_index=False)[
            "mape_percent"
        ]
        .mean()
        .sort_values("mape_percent")
    )
    row = agg.iloc[0]
    tm, fs, md = str(row["target_mode"]), str(row["feature_set"]), str(row["model"])
    mask = (
        (df_detail["target_mode"] == tm)
        & (df_detail["feature_set"] == fs)
        & (df_detail["model"] == md)
    )
    return tm, fs, md, df_detail.loc[mask]


def _plot_3round_by_zone(
    outputs_root: Path,
    v3_detail_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
) -> None:
    """Biểu đồ 1: So sánh theo từng Zone & Overall (naive_24h, v1 best, v2 best, Ridge v3, Tree v3)."""
    v1_detail = pd.read_csv(outputs_root / "cv_detail.csv")
    v1_detail = v1_detail[
        (v1_detail["horizon"].isin(horizons)) & (v1_detail["feature_set"] != "baseline")
    ].copy()
    v1_detail["target_mode"] = "raw"

    v2_detail = pd.read_csv(outputs_root / "cv_v2" / "cv_v2_detail.csv")
    v2_detail = v2_detail[
        (v2_detail["horizon"].isin(horizons)) & (v2_detail["target_mode"] != "baseline")
    ]

    _, v1_fs, v1_md, v1_sub = _best_subset(v1_detail)
    v2_tm, v2_fs, v2_md, v2_sub = _best_subset(v2_detail)
    _, r3_fs, r3_md, r3_sub = _best_subset(
        v3_detail_df[
            (v3_detail_df["target_mode"] == "residual") & (v3_detail_df["model"] == "ridge")
        ]
    )
    _, t3_fs, t3_md, t3_sub = _best_subset(
        v3_detail_df[
            (v3_detail_df["target_mode"] == "residual")
            & (v3_detail_df["model"].isin(TREE_MODELS))
        ]
    )

    series_list = [
        ("naive_24h", v3_detail_df[v3_detail_df["model"] == "naive_24h"], "#555555"),
        (f"v1 best ({v1_md}/{v1_fs})", v1_sub, "#d62728"),
        (f"v2 best ({v2_tm}/{v2_md}/{v2_fs})", v2_sub, "#ff7f0e"),
        (f"v3 Ridge ({r3_fs})", r3_sub, "#1f77b4"),
        (f"v3 best Tree ({t3_md}/{t3_fs})", t3_sub, "#2ca02c"),
    ]

    categories = [*ZONE_COLS, "Overall"]
    x = np.arange(len(categories))
    width = 0.16

    fig, ax = plt.subplots(figsize=(13.5, 5.6))
    for idx, (label, sub_df, color) in enumerate(series_list):
        vals = [
            float(sub_df[sub_df["zone"] == z]["mape_percent"].mean()) for z in ZONE_COLS
        ] + [float(sub_df["mape_percent"].mean())]
        offset = (idx - 2.0) * width
        bars = ax.bar(x + offset, vals, width, label=label, color=color, alpha=0.88)
        for bar in bars:
            h_val = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h_val + 0.12,
                f"{h_val:.2f}%",
                ha="center",
                va="bottom",
                fontsize=7.2,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=10, fontweight="bold")
    ax.set_ylabel("Mean CV MAPE (%)")
    ax.set_title("3-Round Evolution (4-Fold CV): v1 -> v2 -> v3 by Zone", fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=8.2)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_fold_recovery_and_horizon(
    outputs_root: Path,
    v3_detail_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
) -> None:
    """Biểu đồ 2: Trái = phục hồi fold_1..4 của Cây (v2 vs v3); Phải = MAPE theo horizon."""
    v1_detail = pd.read_csv(outputs_root / "cv_detail.csv")
    v1_detail = v1_detail[
        (v1_detail["horizon"].isin(horizons)) & (v1_detail["feature_set"] != "baseline")
    ].copy()
    v1_detail["target_mode"] = "raw"

    v2_detail = pd.read_csv(outputs_root / "cv_v2" / "cv_v2_detail.csv")
    v2_detail = v2_detail[
        (v2_detail["horizon"].isin(horizons)) & (v2_detail["target_mode"] != "baseline")
    ]

    _, v1_fs, v1_md, v1_sub = _best_subset(v1_detail)
    v2_tm, v2_fs, v2_md, v2_sub = _best_subset(v2_detail)
    _, t2_fs, t2_md, t2_sub = _best_subset(
        v2_detail[
            (v2_detail["target_mode"] == "residual")
            & (v2_detail["model"].isin(TREE_MODELS))
        ]
    )
    _, r3_fs, r3_md, r3_sub = _best_subset(
        v3_detail_df[
            (v3_detail_df["target_mode"] == "residual") & (v3_detail_df["model"] == "ridge")
        ]
    )
    _, t3_fs, t3_md, t3_sub = _best_subset(
        v3_detail_df[
            (v3_detail_df["target_mode"] == "residual")
            & (v3_detail_df["model"].isin(TREE_MODELS))
        ]
    )
    naive_sub = v3_detail_df[v3_detail_df["model"] == "naive_24h"]

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.2))

    # Panel trái: Fold recovery (zone_3 để thấy rõ nhất, hoặc TB 3 zones)
    ax_left = axes[0]
    folds = sorted(v3_detail_df["fold"].unique())
    x_f = np.arange(len(folds))
    w = 0.24
    fold_series = [
        ("naive_24h", naive_sub, "#555555"),
        (f"v2 Tree ({t2_md}/{t2_fs})", t2_sub, "#ff7f0e"),
        (f"v3 Tree ({t3_md}/{t3_fs})", t3_sub, "#2ca02c"),
    ]
    for idx, (label, sub_df, color) in enumerate(fold_series):
        vals = [float(sub_df[sub_df["fold"] == f]["mape_percent"].mean()) for f in folds]
        bars = ax_left.bar(x_f + (idx - 1) * w, vals, w, label=label, color=color, alpha=0.88)
        for bar in bars:
            hv = bar.get_height()
            ax_left.text(
                bar.get_x() + bar.get_width() / 2,
                hv + 0.08,
                f"{hv:.2f}%",
                ha="center",
                va="bottom",
                fontsize=7.5,
            )
    ax_left.set_xticks(x_f)
    ax_left.set_xticklabels(folds)
    ax_left.set_xlabel("CV Fold")
    ax_left.set_ylabel("Mean MAPE (%) across 3 Zones")
    ax_left.set_title("Tree Recovery Across Folds (v2 vs v3 Residual)", fontsize=11, fontweight="bold")
    ax_left.grid(axis="y", alpha=0.25)
    ax_left.legend(fontsize=8)

    # Panel phải: MAPE theo horizon
    ax_right = axes[1]
    horizon_curves = [
        ("naive_24h", naive_sub, "#555555", "--"),
        (f"v1 best ({v1_md}/{v1_fs})", v1_sub, "#d62728", ":"),
        (f"v2 best ({v2_tm}/{v2_md}/{v2_fs})", v2_sub, "#ff7f0e", "-."),
        (f"v3 Ridge ({r3_fs})", r3_sub, "#1f77b4", "-"),
        (f"v3 best Tree ({t3_md}/{t3_fs})", t3_sub, "#2ca02c", "-"),
    ]
    for label, sub_df, color, ls in horizon_curves:
        by_h = sub_df.groupby("horizon")["mape_percent"].mean().reindex(horizons)
        ax_right.plot(
            list(horizons),
            by_h.to_numpy(),
            marker="o",
            markersize=3.5,
            linewidth=1.9,
            linestyle=ls,
            color=color,
            label=label,
        )
    ax_right.set_xticks(list(horizons))
    ax_right.set_xlabel("Forecast Horizon h (hours ahead)")
    ax_right.set_ylabel("Mean CV MAPE (%) across 3 Zones")
    ax_right.set_title("CV MAPE by Horizon: v1 -> v2 -> v3", fontsize=11, fontweight="bold")
    ax_right.grid(alpha=0.25)
    ax_right.legend(fontsize=8)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def run_cv_v3(is_smoke: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Chạy toàn bộ ma trận khảo nghiệm v3 (Residual Learning) và đối chứng v1 -> v2 -> v3."""
    t_start = time.perf_counter()
    horizons = SMOKE_HORIZONS if is_smoke else FULL_HORIZONS
    outputs_root = ROOT_DIR / "tetouan_3zones" / "outputs"
    out_dir = outputs_root / ("cv_v3_smoke" if is_smoke else "cv_v3")
    out_dir.mkdir(parents=True, exist_ok=True)

    df_hourly = pd.read_parquet(outputs_root / "hourly_clean.parquet")
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(
        df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24
    )
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    mode_label = "SMOKE (4 horizons)" if is_smoke else "FULL (24 horizons)"
    print(f"=== Chạy CV v3 [{mode_label}] | Xuất tại: {out_dir} ===", flush=True)

    rows = _evaluate_baselines(df_hourly, cv_splits, horizons)
    presets = get_v3_feature_presets()

    for feat_name, cfg_v3 in presets.items():
        for zone in ZONE_COLS:
            t_zone = time.perf_counter()
            bank_lin = build_origin_feature_bank_v3(
                df_hourly, zone, cfg_v3, model_family="linear"
            )
            bank_tree = build_origin_feature_bank_v3(
                df_hourly, zone, cfg_v3, model_family="tree"
            )

            for h in horizons:
                X_lin, y_lin = build_horizon_dataset_v3(
                    df_hourly,
                    zone,
                    h,
                    cfg_v3=cfg_v3,
                    model_family="linear",
                    origin_bank=bank_lin,
                )
                X_tree, y_tree = build_horizon_dataset_v3(
                    df_hourly,
                    zone,
                    h,
                    cfg_v3=cfg_v3,
                    model_family="tree",
                    origin_bank=bank_tree,
                )
                assert X_lin.index.equals(X_tree.index), (
                    f"Lệch origin index giữa linear và tree ({feat_name} | {zone} | h={h})!"
                )

                anchor_24 = df_hourly[zone].reindex(
                    X_tree.index + pd.Timedelta(hours=h - 24)
                )
                anchor_24.index = X_tree.index

                for split in cv_splits:
                    tr_mask = (X_tree.index >= split.train_start) & (
                        X_tree.index <= split.train_end
                    )
                    va_mask = (X_tree.index >= split.val_start) & (
                        X_tree.index <= split.val_end
                    )

                    anc_tr = anchor_24.loc[tr_mask]
                    anc_va = anchor_24.loc[va_mask]
                    assert not anc_tr.isna().any() and not anc_va.isna().any(), (
                        f"NaN ở anchor_24 ({feat_name} | {zone} | h={h} | {split.name})"
                    )

                    y_fit = y_tree.loc[tr_mask] - anc_tr
                    y_val = y_tree.loc[va_mask].to_numpy(dtype=float)
                    anc_va_arr = anc_va.to_numpy(dtype=float)

                    for model_name in MODEL_NAMES_V3:
                        if model_name == "ridge":
                            X_tr_m, X_va_m = X_lin.loc[tr_mask], X_lin.loc[va_mask]
                            estimator = build_model_v3(
                                model_name, feature_names=list(X_lin.columns)
                            )
                        else:
                            X_tr_m, X_va_m = X_tree.loc[tr_mask], X_tree.loc[va_mask]
                            estimator = build_model_v3(model_name)

                        estimator.fit(X_tr_m, y_fit)
                        y_pred = anc_va_arr + estimator.predict(X_va_m)

                        metrics = compute_metrics(y_val, y_pred)
                        rows.append({
                            "target_mode": "residual",
                            "feature_set": feat_name,
                            "model": model_name,
                            "fold": split.name,
                            "zone": zone,
                            "horizon": h,
                            "n_train": len(X_tr_m),
                            "n_val": len(X_va_m),
                            **metrics,
                        })

            print(
                f"  Xong [{feat_name} | {zone}] trong {time.perf_counter() - t_zone:.1f}s",
                flush=True,
            )

    detail_df = pd.DataFrame(rows)
    detail_df.to_csv(out_dir / "cv_v3_detail.csv", index=False)

    summary_overall = (
        detail_df.groupby(["target_mode", "feature_set", "model"], as_index=False)[
            ["mae", "rmse", "mape_percent"]
        ]
        .mean()
        .sort_values("mape_percent")
        .reset_index(drop=True)
    )
    summary_overall.to_csv(out_dir / "cv_v3_summary_overall.csv", index=False)

    summary_zone = (
        detail_df.groupby(
            ["target_mode", "feature_set", "model", "zone"], as_index=False
        )[["mae", "rmse", "mape_percent"]]
        .mean()
        .sort_values(["zone", "mape_percent"])
        .reset_index(drop=True)
    )
    summary_zone.to_csv(out_dir / "cv_v3_summary_by_zone.csv", index=False)

    by_fold = (
        detail_df.groupby(
            ["target_mode", "feature_set", "model", "zone", "fold"], as_index=False
        )[["mae", "rmse", "mape_percent"]]
        .mean()
        .sort_values(["zone", "fold", "mape_percent"])
        .reset_index(drop=True)
    )
    by_fold.to_csv(out_dir / "cv_v3_by_fold.csv", index=False)

    by_horizon = (
        detail_df.groupby(
            ["target_mode", "feature_set", "model", "horizon"], as_index=False
        )[["mae", "rmse", "mape_percent"]]
        .mean()
        .sort_values(["horizon", "mape_percent"])
        .reset_index(drop=True)
    )
    by_horizon.to_csv(out_dir / "cv_v3_by_horizon.csv", index=False)

    comparison_df = _build_3round_comparison(outputs_root, detail_df, horizons)
    comparison_df.to_csv(out_dir / "iteration_comparison_v1_v2_v3.csv", index=False)

    _plot_3round_by_zone(
        outputs_root, detail_df, horizons, out_dir / "v1_v2_v3_by_zone.png"
    )
    _plot_fold_recovery_and_horizon(
        outputs_root, detail_df, horizons, out_dir / "v3_fold_recovery_and_horizon.png"
    )

    print(f"\nHoàn tất CV v3 [{mode_label}] trong {time.perf_counter() - t_start:.1f}s!")
    print("\n=== BẢNG XẾP HẠNG CV v3 (TRUNG BÌNH 3 ZONES) ===")
    print(summary_overall.to_string(index=False))
    print("\n=== BẢNG XẾP HẠNG CV v3 THEO TỪNG ZONE ===")
    print(summary_zone.to_string(index=False))

    return detail_df, summary_overall, comparison_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy CV v3 (Tetouan 3 Zones)")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Chạy nhanh 4 horizons (1, 6, 12, 24) và xuất ra outputs/cv_v3_smoke/",
    )
    args = parser.parse_args()
    run_cv_v3(is_smoke=args.smoke)


if __name__ == "__main__":
    main()
