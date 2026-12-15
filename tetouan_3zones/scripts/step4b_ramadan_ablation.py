"""Script chạy Bước 4B: Khảo nghiệm Can thiệp Sự kiện Ramadan trên 4-fold CV.

Bảo toàn 100% mã nguồn & kết quả v1, v2, v3 và holdout_v3.
Xuất toàn bộ kết quả tại `tetouan_3zones/outputs/ramadan_ablation/` (hoặc `_smoke/`).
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
from tetouan_3zones.src.evaluation import compute_extended_metrics
from tetouan_3zones.src.features_v3 import (
    FeatureConfigV3,
    build_horizon_dataset_v3,
    build_origin_feature_bank_v3,
)
from tetouan_3zones.src.models import (
    build_model_v3,
    predict_seasonal_naive,
)
from tetouan_3zones.src.ramadan import (
    STRATEGIES,
    add_ramadan_intervention_dummy,
    build_ridge_ramadan_pipeline,
    compute_ramadan_eda_profile,
    ramadan_train_mask,
)
from tetouan_3zones.src.splits import (
    make_expanding_cv_splits,
    make_holdout_split,
    validate_splits,
)

SMOKE_HORIZONS: tuple[int, ...] = (1, 6, 12, 24)
FULL_HORIZONS: tuple[int, ...] = tuple(range(1, 25))
CHECK_HORIZONS: tuple[int, ...] = (1, 6, 12, 24)
MAIN_MODELS: tuple[str, ...] = ("ridge_v3_base", "xgboost_v3_weather", "ensemble_50_50")


def _prepare_v3_cache(
    df_hourly: pd.DataFrame,
    horizons: tuple[int, ...],
) -> dict[str, dict[int, dict[str, object]]]:
    """Tính trước bảng đặc trưng v3_base (linear) và v3_weather (tree) trên lưới liên tục."""
    cfg_base = FeatureConfigV3(include_weather=False)
    cfg_weather = FeatureConfigV3(include_weather=True)

    cache: dict[str, dict[int, dict[str, object]]] = {}
    for zone in ZONE_COLS:
        bank_lin = build_origin_feature_bank_v3(df_hourly, zone, cfg_base, "linear")
        bank_tree = build_origin_feature_bank_v3(df_hourly, zone, cfg_weather, "tree")
        z_dict: dict[int, dict[str, object]] = {}

        for h in horizons:
            X_lin, y_lin = build_horizon_dataset_v3(
                df_hourly, zone, h, cfg_v3=cfg_base, model_family="linear", origin_bank=bank_lin
            )
            X_tree, y_tree = build_horizon_dataset_v3(
                df_hourly, zone, h, cfg_v3=cfg_weather, model_family="tree", origin_bank=bank_tree
            )
            assert X_lin.index.equals(X_tree.index)
            anchor_24 = df_hourly[zone].reindex(X_tree.index + pd.Timedelta(hours=h - 24))
            anchor_24.index = X_tree.index

            z_dict[h] = {
                "X_lin": X_lin,
                "X_lin_s3": add_ramadan_intervention_dummy(X_lin, h),
                "X_tree": X_tree,
                "X_tree_s3": add_ramadan_intervention_dummy(X_tree, h),
                "y": y_tree,
                "anchor_24": anchor_24,
            }
        cache[zone] = z_dict
    return cache


def _run_cv_predictions(
    df_hourly: pd.DataFrame,
    cv_splits,
    horizons: tuple[int, ...],
    cache: dict[str, dict[int, dict[str, object]]],
    strategies: tuple[str, ...],
    target_mode: str,
) -> pd.DataFrame:
    """Chạy CV cho tập chiến lược Ramadan và target_mode ('residual' hoặc 'raw')."""
    frames: list[pd.DataFrame] = []

    for strategy in strategies:
        t_strat = time.perf_counter()
        use_dummy = strategy == "S3_intervention_dummy"

        for zone in ZONE_COLS:
            z_cache = cache[zone]
            for h in horizons:
                bundle = z_cache[h]
                X_lin = bundle["X_lin_s3" if use_dummy else "X_lin"]  # type: ignore[assignment]
                X_tree = bundle["X_tree_s3" if use_dummy else "X_tree"]  # type: ignore[assignment]
                y_all: pd.Series = bundle["y"]  # type: ignore[assignment]
                anchor_24: pd.Series = bundle["anchor_24"]  # type: ignore[assignment]

                for split in cv_splits:
                    tr_mask = np.asarray(
                        (X_tree.index >= split.train_start) & (X_tree.index <= split.train_end),
                        dtype=bool,
                    )
                    ram_mask = ramadan_train_mask(X_tree.index, h, strategy)
                    final_tr_mask = tr_mask & ram_mask
                    va_mask = np.asarray(
                        (X_tree.index >= split.val_start) & (X_tree.index <= split.val_end),
                        dtype=bool,
                    )

                    y_train = y_all.iloc[final_tr_mask]
                    y_val = y_all.iloc[va_mask].to_numpy(dtype=float)
                    val_origins = X_tree.index[va_mask]
                    target_times = val_origins + pd.Timedelta(hours=h)

                    if target_mode == "residual":
                        anc_tr = anchor_24.iloc[final_tr_mask]
                        anc_va = anchor_24.iloc[va_mask].to_numpy(dtype=float)
                        assert not anc_tr.isna().any() and not np.isnan(anc_va).any()
                        y_fit = y_train - anc_tr
                    else:
                        anc_va = None
                        y_fit = y_train

                    # 1. Ridge v3_base
                    X_tr_r = X_lin.iloc[final_tr_mask]
                    X_va_r = X_lin.iloc[va_mask]
                    if use_dummy:
                        est_r = build_ridge_ramadan_pipeline(list(X_lin.columns))
                    else:
                        est_r = build_model_v3("ridge", feature_names=list(X_lin.columns))
                    est_r.fit(X_tr_r, y_fit)
                    pred_r = est_r.predict(X_va_r)
                    if target_mode == "residual":
                        pred_r = anc_va + pred_r

                    # 2. XGBoost v3_weather
                    X_tr_x = X_tree.iloc[final_tr_mask]
                    X_va_x = X_tree.iloc[va_mask]
                    est_x = build_model_v3("xgboost")
                    est_x.fit(X_tr_x, y_fit)
                    pred_x = est_x.predict(X_va_x)
                    if target_mode == "residual":
                        pred_x = anc_va + pred_x

                    # 3. Ensemble 50/50
                    pred_e = 0.5 * pred_r + 0.5 * pred_x

                    for model_id, y_pred in (
                        ("ridge_v3_base", pred_r),
                        ("xgboost_v3_weather", pred_x),
                        ("ensemble_50_50", pred_e),
                    ):
                        frames.append(
                            pd.DataFrame({
                                "target_mode": target_mode,
                                "strategy": strategy,
                                "model_id": model_id,
                                "fold": split.name,
                                "zone": zone,
                                "horizon": h,
                                "origin_time": val_origins,
                                "target_time": target_times,
                                "n_train_rows": int(final_tr_mask.sum()),
                                "y_true": y_val,
                                "y_pred": y_pred,
                            })
                        )

        print(
            f"  Xong [{target_mode} | {strategy}] trong {time.perf_counter() - t_strat:.1f}s",
            flush=True,
        )

    return pd.concat(frames, ignore_index=True)


def _evaluate_naive24_cv(
    df_hourly: pd.DataFrame,
    cv_splits,
    horizons: tuple[int, ...],
) -> pd.DataFrame:
    """Chấm naive_24h trên đúng tập điểm CV để làm mốc đối chứng."""
    frames: list[pd.DataFrame] = []
    for zone in ZONE_COLS:
        for h in horizons:
            for split in cv_splits:
                va_mask = (df_hourly.index >= split.val_start) & (
                    df_hourly.index <= split.val_end
                )
                val_origins = df_hourly.index[va_mask]
                target_times = val_origins + pd.Timedelta(hours=h)
                y_true = df_hourly[zone].reindex(target_times).to_numpy(dtype=float)
                y_pred = predict_seasonal_naive(df_hourly, val_origins, zone, h, lag_hours=24)
                frames.append(
                    pd.DataFrame({
                        "target_mode": "baseline",
                        "strategy": "baseline",
                        "model_id": "naive_24h",
                        "fold": split.name,
                        "zone": zone,
                        "horizon": h,
                        "origin_time": val_origins,
                        "target_time": target_times,
                        "n_train_rows": 0,
                        "y_true": y_true,
                        "y_pred": y_pred,
                    })
                )
    return pd.concat(frames, ignore_index=True)


def _aggregate_ablation(
    pred_df: pd.DataFrame,
    group_cols: list[str],
    add_delta_vs_s0: bool = True,
) -> pd.DataFrame:
    """Tổng hợp metric và tính độ chênh lệch delta_vs_S0_pp theo từng model_id."""
    rows: list[dict] = []
    for keys, sub in pred_df.groupby(group_cols, sort=False):
        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        row = dict(zip(group_cols, key_tuple))
        m = compute_extended_metrics(
            sub["y_true"].to_numpy(dtype=float), sub["y_pred"].to_numpy(dtype=float)
        )
        row["n_pairs"] = int(len(sub))
        row["avg_train_rows"] = float(sub["n_train_rows"].mean())
        row.update(m)
        rows.append(row)

    out = pd.DataFrame(rows)
    if add_delta_vs_s0 and "strategy" in group_cols and "model_id" in group_cols:
        s0_cols = [c for c in group_cols if c != "strategy"]
        s0_ref = (
            out[out["strategy"] == "S0_keep_all"][[*s0_cols, "mape_percent"]]
            .rename(columns={"mape_percent": "_s0_mape"})
        )
        out = out.merge(s0_ref, on=s0_cols, how="left")
        out["delta_vs_S0_pp"] = out["mape_percent"] - out["_s0_mape"]
        out = out.drop(columns=["_s0_mape"])

    return out.sort_values(["model_id", "mape_percent"]).reset_index(drop=True)


def _plot_ramadan_profile(eda_df: pd.DataFrame, out_path: Path) -> None:
    """Biểu đồ 1: Đường tải trung bình 24 giờ trong Ramadan vs tháng liền trước của 3 Zone."""
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))
    for idx, zone in enumerate(ZONE_COLS):
        ax = axes[idx]
        sub = eda_df[eda_df["zone"] == zone].sort_values("hour")
        ax.plot(
            sub["hour"], sub["pre_mean"], marker="o", markersize=3.5, linewidth=2.0,
            color="#1f77b4", label="Pre-Ramadan (27/04–26/05)"
        )
        ax.plot(
            sub["hour"], sub["ramadan_mean"], marker="o", markersize=3.5, linewidth=2.0,
            color="#d62728", label="Ramadan (27/05–26/06)"
        )
        ax.axvspan(-0.3, 3.3, color="#ff9800", alpha=0.16, label="0h–3h (Suhoor surge)")

        night_pct = float(sub[sub["hour"].isin([0, 1, 2, 3])]["diff_pct"].mean())
        ax.text(
            0.04,
            0.94,
            f"0h–3h avg: {night_pct:+.1f}%",
            transform=ax.transAxes,
            va="top",
            fontsize=9,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.88),
        )
        ax.set_xticks(range(0, 24, 3))
        ax.set_xlabel("Hour of day")
        if idx == 0:
            ax.set_ylabel("Mean Hourly Load")
        ax.set_title(zone, fontsize=11, fontweight="bold")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7.8, loc="lower right")

    fig.suptitle(
        "Ramadan 2017 Behavioral Shift: Pre-Ramadan vs Ramadan 24h Profile (Development Set)",
        fontsize=12.5,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_ablation_comparison(
    overall_df: pd.DataFrame,
    night_df: pd.DataFrame,
    out_path: Path,
) -> None:
    """Biểu đồ 2: So sánh CV MAPE (Overall và 0h-3h) giữa S0, S1, S2, S3."""
    strat_colors = {
        "S0_keep_all": "#555555",
        "S1_exclude_ramadan_train": "#d62728",
        "S2_exclude_boundaries_only": "#ff7f0e",
        "S3_intervention_dummy": "#2ca02c",
    }

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.4))
    x = np.arange(len(MAIN_MODELS))
    width = 0.19

    for ax, df_src, title, ylabel in (
        (axes[0], overall_df, "Overall CV MAPE (All 24 Hours)", "CV MAPE (%)"),
        (axes[1], night_df, "Nighttime 0h–3h CV MAPE (Suhoor Window)", "CV MAPE (%) at 0h–3h"),
    ):
        sub_ml = df_src[df_src["model_id"].isin(MAIN_MODELS)]
        for idx, strat in enumerate(STRATEGIES):
            vals = [
                float(
                    sub_ml[(sub_ml["model_id"] == m) & (sub_ml["strategy"] == strat)][
                        "mape_percent"
                    ].iloc[0]
                )
                for m in MAIN_MODELS
            ]
            offset = (idx - 1.5) * width
            bars = ax.bar(
                x + offset, vals, width, label=strat, color=strat_colors[strat], alpha=0.88
            )
            for bar in bars:
                hv = bar.get_height()
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    hv + 0.04,
                    f"{hv:.2f}%",
                    ha="center",
                    va="bottom",
                    fontsize=7.2,
                    rotation=90,
                )

        naive_ref = df_src[df_src["model_id"] == "naive_24h"]
        if not naive_ref.empty:
            nv = float(naive_ref["mape_percent"].iloc[0])
            ax.axhline(nv, color="black", linestyle="--", linewidth=1.1, label=f"naive_24h ({nv:.2f}%)")

        ax.set_xticks(x)
        ax.set_xticklabels(MAIN_MODELS, fontsize=9.5, fontweight="bold")
        ax.set_ylabel(ylabel)
        ax.set_ylim(0, max(float(sub_ml["mape_percent"].max()), 5.0) * 1.22)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(fontsize=7.8)

    fig.suptitle(
        "Ramadan Intervention Ablation on 4-Fold CV (Residual Δy, Holdout Locked)",
        fontsize=12.5,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _build_summary_md(
    eda_df: pd.DataFrame,
    overall_df: pd.DataFrame,
    night_df: pd.DataFrame,
    mech_df: pd.DataFrame,
    horizons: tuple[int, ...],
    is_smoke: bool,
) -> str:
    """Sinh báo cáo tự động ramadan_ablation_summary.md."""
    lines: list[str] = [
        "# Báo cáo Khảo nghiệm Can thiệp Sự kiện Ramadan (4-fold CV)",
        "",
        f"- **Chế độ chạy:** `{'SMOKE (4 horizons)' if is_smoke else 'FULL (24 horizons)'}` | `horizons = {list(horizons)}`",
        "- **Nguyên tắc:** Toàn bộ đặc trưng v3 được tính trên lưới giờ liên tục trước khi lọc/gắn cờ trên `(X_train, y_train)`. Holdout Test được khóa kín 100%.",
        "",
        "## 1. Dấu vết hành vi Ramadan 2017 trên tập Development (27/05 – 26/06 vs 27/04 – 26/05)",
        "",
        "| Zone | TB 0h–3h Trước Ramadan | TB 0h–3h Trong Ramadan | Mức tăng 0h–3h | TB `|Δ24h|` Trước | TB `|Δ24h|` Ramadan |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    night_eda = eda_df[eda_df["hour"].isin([0, 1, 2, 3])].groupby("zone", as_index=False).mean()
    for _, r in night_eda.iterrows():
        lines.append(
            f"| `{r['zone']}` | {r['pre_mean']:.1f} | {r['ramadan_mean']:.1f} | {r['diff_pct']:+.2f}% "
            f"| {r['pre_abs_d24_mean']:.1f} | {r['ramadan_abs_d24_mean']:.1f} |"
        )

    lines.extend([
        "",
        "## 2. Kết quả chính (Residual Δy) — Toàn bộ giờ CV",
        "",
        "| Model | Strategy | Avg Train Rows | MAE | RMSE | MAPE (%) | Δ vs `S0_keep_all` |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for _, r in overall_df.iterrows():
        delta_str = f"{r['delta_vs_S0_pp']:+.4f} pp" if pd.notna(r.get("delta_vs_S0_pp")) else "—"
        lines.append(
            f"| `{r['model_id']}` | `{r['strategy']}` | {r['avg_train_rows']:.0f} "
            f"| {r['mae']:.2f} | {r['rmse']:.2f} | {r['mape_percent']:.4f}% | {delta_str} |"
        )

    lines.extend([
        "",
        "## 3. Lát cắt khung giờ đêm `0h–3h` (Nơi chịu ảnh hưởng Ramadan nặng nhất)",
        "",
        "| Model | Strategy | MAE (`0h–3h`) | MAPE (`0h–3h`) | Δ vs `S0_keep_all` |",
        "|---|---|---:|---:|---:|",
    ])
    for _, r in night_df.iterrows():
        delta_str = f"{r['delta_vs_S0_pp']:+.4f} pp" if pd.notna(r.get("delta_vs_S0_pp")) else "—"
        lines.append(
            f"| `{r['model_id']}` | `{r['strategy']}` | {r['mae']:.2f} | {r['mape_percent']:.4f}% | {delta_str} |"
        )

    lines.extend([
        "",
        "## 4. Thí nghiệm chứng minh cơ chế: `Raw y` vs `Residual Δy` (4 horizons: 1, 6, 12, 24)",
        "",
        "| Target Mode | Model | Strategy | Overall MAPE | Δ vs `S0` (Overall) | `0h–3h` MAPE | Δ vs `S0` (`0h–3h`) |",
        "|---|---|---|---:|---:|---:|---:|",
    ])
    for _, r in mech_df.iterrows():
        d_ov = f"{r['delta_vs_S0_overall_pp']:+.4f} pp" if pd.notna(r["delta_vs_S0_overall_pp"]) else "—"
        d_nt = f"{r['delta_vs_S0_0h_3h_pp']:+.4f} pp" if pd.notna(r["delta_vs_S0_0h_3h_pp"]) else "—"
        lines.append(
            f"| `{r['target_mode']}` | `{r['model_id']}` | `{r['strategy']}` "
            f"| {r['overall_mape_percent']:.4f}% | {d_ov} | {r['night_0h_3h_mape_percent']:.4f}% | {d_nt} |"
        )

    return "\n".join(lines) + "\n"


def run_ramadan_ablation(is_smoke: bool = False) -> Path:
    """Chạy trọn vẹn Ramadan Intervention Ablation Study trên 4-fold CV."""
    t_start = time.perf_counter()
    horizons = SMOKE_HORIZONS if is_smoke else FULL_HORIZONS
    outputs_root = ROOT_DIR / "tetouan_3zones" / "outputs"
    out_dir = outputs_root / ("ramadan_ablation_smoke" if is_smoke else "ramadan_ablation")
    out_dir.mkdir(parents=True, exist_ok=True)

    df_hourly = pd.read_parquet(outputs_root / "hourly_clean.parquet")
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(
        df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24
    )
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    # 1. EDA Profile trên tập Development (chỉ đọc < holdout_split.val_start)
    df_dev = df_hourly.loc[df_hourly.index < holdout_split.val_start].copy()
    assert df_dev.index.max() < holdout_split.val_start
    eda_df = compute_ramadan_eda_profile(df_dev, ZONE_COLS)
    eda_csv = out_dir / "ramadan_eda_profile.csv"
    eda_df.to_csv(eda_csv, index=False)

    print("Đang chuẩn bị đặc trưng v3 liên tục cho Ramadan Ablation...", flush=True)
    cache = _prepare_v3_cache(df_hourly, horizons)

    # 2. Thí nghiệm chính: Residual Δy cho S0..S3
    print("=== Thí nghiệm 1: Residual Δy (S0..S3) trên 4-fold CV ===", flush=True)
    main_preds = _run_cv_predictions(
        df_hourly, cv_splits, horizons, cache, STRATEGIES, target_mode="residual"
    )
    naive_preds = _evaluate_naive24_cv(df_hourly, cv_splits, horizons)
    all_main_preds = pd.concat([main_preds, naive_preds], ignore_index=True)

    overall_df = _aggregate_ablation(all_main_preds, ["strategy", "model_id"], add_delta_vs_s0=True)
    by_zone_df = _aggregate_ablation(
        all_main_preds, ["zone", "strategy", "model_id"], add_delta_vs_s0=True
    )

    night_mask = all_main_preds["target_time"].dt.hour.isin([0, 1, 2, 3])
    night_df = _aggregate_ablation(
        all_main_preds.loc[night_mask], ["strategy", "model_id"], add_delta_vs_s0=True
    )

    overall_csv = out_dir / "ramadan_cv_ablation_overall.csv"
    by_zone_csv = out_dir / "ramadan_cv_ablation_by_zone.csv"
    night_csv = out_dir / "ramadan_cv_ablation_0h_3h.csv"
    overall_df.to_csv(overall_csv, index=False)
    by_zone_df.to_csv(by_zone_csv, index=False)
    night_df.to_csv(night_csv, index=False)

    # 3. Thí nghiệm 2: Raw y vs Residual Δy (S0 vs S1 trên 4 horizons 1, 6, 12, 24)
    print("=== Thí nghiệm 2: Cơ chế Raw y vs Residual Δy (S0 vs S1, h=1,6,12,24) ===", flush=True)
    raw_preds = _run_cv_predictions(
        df_hourly,
        cv_splits,
        CHECK_HORIZONS,
        cache,
        ("S0_keep_all", "S1_exclude_ramadan_train"),
        target_mode="raw",
    )
    res_sub = main_preds[
        main_preds["horizon"].isin(CHECK_HORIZONS)
        & main_preds["strategy"].isin(["S0_keep_all", "S1_exclude_ramadan_train"])
    ]
    mech_preds = pd.concat([raw_preds, res_sub], ignore_index=True)

    mech_ov = _aggregate_ablation(
        mech_preds, ["target_mode", "strategy", "model_id"], add_delta_vs_s0=True
    ).rename(columns={"mape_percent": "overall_mape_percent", "delta_vs_S0_pp": "delta_vs_S0_overall_pp"})

    mech_night_preds = mech_preds[mech_preds["target_time"].dt.hour.isin([0, 1, 2, 3])]
    mech_nt = _aggregate_ablation(
        mech_night_preds, ["target_mode", "strategy", "model_id"], add_delta_vs_s0=True
    )[["target_mode", "strategy", "model_id", "mape_percent", "delta_vs_S0_pp"]].rename(
        columns={"mape_percent": "night_0h_3h_mape_percent", "delta_vs_S0_pp": "delta_vs_S0_0h_3h_pp"}
    )

    mech_df = mech_ov.merge(mech_nt, on=["target_mode", "strategy", "model_id"], how="left")
    mech_df = mech_df.sort_values(["target_mode", "model_id", "strategy"]).reset_index(drop=True)
    mech_csv = out_dir / "ramadan_raw_vs_residual_check.csv"
    mech_df.to_csv(mech_csv, index=False)

    # 4. Biểu đồ & Báo cáo
    png_profile = out_dir / "01_ramadan_hourly_profile_3zones.png"
    png_ablation = out_dir / "02_ramadan_ablation_cv_comparison.png"
    _plot_ramadan_profile(eda_df, png_profile)
    _plot_ablation_comparison(overall_df, night_df, png_ablation)

    summary_md = out_dir / "ramadan_ablation_summary.md"
    summary_md.write_text(
        _build_summary_md(eda_df, overall_df, night_df, mech_df, horizons, is_smoke=is_smoke),
        encoding="utf-8",
    )

    expected = [
        eda_csv,
        overall_csv,
        by_zone_csv,
        night_csv,
        mech_csv,
        png_profile,
        png_ablation,
        summary_md,
    ]
    for p in expected:
        assert p.exists() and p.stat().st_size > 0, f"Thiếu hoặc rỗng file: {p}"

    print(f"\nHoàn tất Ramadan Ablation trong {time.perf_counter() - t_start:.1f}s! Lưu tại: {out_dir}")
    print("\n=== OVERALL CV ABLATION (S0..S3) ===")
    print(overall_df[["model_id", "strategy", "mae", "rmse", "mape_percent", "delta_vs_S0_pp"]].to_string(index=False))
    print("\n=== NIGHTTIME 0h-3h CV ABLATION (S0..S3) ===")
    print(night_df[["model_id", "strategy", "mae", "mape_percent", "delta_vs_S0_pp"]].to_string(index=False))
    return summary_md


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy Ramadan Intervention Ablation trên CV")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Chạy nhanh 4 horizons (1, 6, 12, 24) tại outputs/ramadan_ablation_smoke/",
    )
    args = parser.parse_args()
    run_ramadan_ablation(is_smoke=args.smoke)


if __name__ == "__main__":
    main()
