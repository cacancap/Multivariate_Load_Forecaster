"""Bước 4C: Kiểm định Laplace vs Gaussian & Khảo nghiệm Hàm mất mát (L2 vs L1 vs Huber).

Chạy thuần túy trên tập Development + 4-fold Expanding Window CV (với Ramadan S2).
KHÔNG chạm Holdout Test và KHÔNG sửa bất kỳ module/kết quả nào đã có.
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
from scipy.stats import kstest, laplace, norm
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import HuberRegressor
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import ZONE_COLS
from tetouan_3zones.src.evaluation import (
    attach_stress_masks,
    compute_extended_metrics,
    compute_peak_24h_metrics,
    compute_train_ramp_thresholds,
    summarize_stress_scenarios,
)
from tetouan_3zones.src.features_v3 import (
    FeatureConfigV3,
    build_horizon_dataset_v3,
    build_origin_feature_bank_v3,
)
from tetouan_3zones.src.models import (
    _RidgeV3FeatureTransformer,
    build_model_v3,
    predict_seasonal_naive,
)
from tetouan_3zones.src.ramadan import ramadan_train_mask
from tetouan_3zones.src.splits import (
    make_expanding_cv_splits,
    make_holdout_split,
    validate_splits,
)

SMOKE_HORIZONS: tuple[int, ...] = (1, 6, 12, 24)
FULL_HORIZONS: tuple[int, ...] = tuple(range(1, 25))
RAMADAN_STRATEGY = "S2_exclude_boundaries_only"

MODEL_META: dict[str, tuple[str, str]] = {
    "naive_24h": ("Baseline", "Naive"),
    "xgb_l2_mse": ("XGBoost", "L2 (MSE)"),
    "xgb_l1_mae": ("XGBoost", "L1 (MAE)"),
    "xgb_huber": ("XGBoost", "Huber"),
    "hgb_l2_mse": ("HistGBM", "L2 (MSE)"),
    "hgb_l1_mae": ("HistGBM", "L1 (MAE)"),
    "linear_l2_ridge": ("Linear", "L2 (MSE)"),
    "linear_huber": ("Linear", "Huber"),
    "ens_l2": ("Ensemble 50/50", "L2 (MSE)"),
    "ens_l1_huber": ("Ensemble 50/50", "L1 + Huber"),
    "ens_huber": ("Ensemble 50/50", "Huber"),
    "ens_hybrid_ridge_xgb_l1": ("Ensemble 50/50", "Hybrid (L2 + L1 XGB)"),
    "ens_hybrid_ridge_hgb_l1": ("Ensemble 50/50", "Hybrid (L2 + L1 HGB)"),
    "ens_hybrid_3way": ("Ensemble 50/50", "Hybrid 3-way (L2 + L1)"),
}


# ==============================================================================
# PHẦN 1: KIỂM ĐỊNH ĐỘ KHỚP LAPLACE VS GAUSSIAN TRÊN DEVELOPMENT SET
# ==============================================================================
def run_distribution_fit(
    df_dev: pd.DataFrame,
    out_dir: Path,
) -> pd.DataFrame:
    """Kiểm định Laplace vs Gaussian trên chuỗi target_res24h của 3 Zone (chỉ Development)."""
    rows: list[dict] = []
    res_by_zone: dict[str, np.ndarray] = {}

    for zone in ZONE_COLS:
        s = df_dev[zone]
        res = (s - s.shift(24)).dropna()
        arr = res.to_numpy(dtype=float)
        res_by_zone[zone] = arr

        n_loc, n_scale = norm.fit(arr)
        l_loc, l_scale = laplace.fit(arr)

        n_loglik = float(np.sum(norm.logpdf(arr, loc=n_loc, scale=n_scale)))
        l_loglik = float(np.sum(laplace.logpdf(arr, loc=l_loc, scale=l_scale)))
        n_aic = 4.0 - 2.0 * n_loglik
        l_aic = 4.0 - 2.0 * l_loglik

        n_ks = float(kstest(arr, norm.cdf, args=(n_loc, n_scale)).statistic)
        l_ks = float(kstest(arr, laplace.cdf, args=(l_loc, l_scale)).statistic)

        rows.append({
            "zone": zone,
            "n_samples": int(len(arr)),
            "kurtosis_excess": float(res.kurtosis()),
            "skew": float(res.skew()),
            "norm_loc": float(n_loc),
            "norm_scale": float(n_scale),
            "norm_loglik": n_loglik,
            "norm_aic": n_aic,
            "norm_ks_stat": n_ks,
            "laplace_loc": float(l_loc),
            "laplace_scale": float(l_scale),
            "laplace_loglik": l_loglik,
            "laplace_aic": l_aic,
            "laplace_ks_stat": l_ks,
            "delta_aic_norm_minus_laplace": n_aic - l_aic,
            "winner_aic": "Laplace" if l_aic < n_aic else "Gaussian",
            "winner_ks": "Laplace" if l_ks < n_ks else "Gaussian",
        })

    fit_df = pd.DataFrame(rows)
    fit_df.to_csv(out_dir / "laplace_vs_gaussian_fit.csv", index=False)

    # Biểu đồ 1: Histogram thực nghiệm + Gaussian (nét đứt) vs Laplace (nét liền)
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8))
    for idx, zone in enumerate(ZONE_COLS):
        ax = axes[idx]
        arr = res_by_zone[zone]
        row = fit_df[fit_df["zone"] == zone].iloc[0]

        lo, hi = np.percentile(arr, [0.5, 99.5])
        x_grid = np.linspace(lo, hi, 400)
        ax.hist(
            arr[(arr >= lo) & (arr <= hi)],
            bins=55,
            density=True,
            alpha=0.45,
            color="#4c72b0",
            edgecolor="white",
            label="Empirical Δy₂₄ₕ",
        )
        ax.plot(
            x_grid,
            norm.pdf(x_grid, loc=row["norm_loc"], scale=row["norm_scale"]),
            linestyle="--",
            linewidth=2.0,
            color="#d62728",
            label="Gaussian fit (L2)",
        )
        ax.plot(
            x_grid,
            laplace.pdf(x_grid, loc=row["laplace_loc"], scale=row["laplace_scale"]),
            linestyle="-",
            linewidth=2.2,
            color="#2ca02c",
            label="Laplace fit (L1)",
        )
        ax.axvline(0.0, color="black", linestyle=":", linewidth=0.9)

        txt = (
            f"Kurtosis = {row['kurtosis_excess']:.2f}\n"
            f"ΔAIC (N−L) = {row['delta_aic_norm_minus_laplace']:,.0f}\n"
            f"KS: G={row['norm_ks_stat']:.4f} | L={row['laplace_ks_stat']:.4f}"
        )
        ax.text(
            0.97,
            0.95,
            txt,
            transform=ax.transAxes,
            ha="right",
            va="top",
            fontsize=8.2,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.88),
        )
        ax.set_title(zone, fontsize=11, fontweight="bold")
        ax.set_xlabel("Δy = y(t) − y(t − 24h)")
        if idx == 0:
            ax.set_ylabel("Density")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7.8, loc="upper left")

    fig.suptitle(
        "Empirical Residual Δy₂₄ₕ vs Theoretical Distributions (Development Set Only)",
        fontsize=12.5,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_dir / "01_residual_laplace_vs_gaussian_fit.png", dpi=150)
    plt.close(fig)
    return fit_df


# ==============================================================================
# PHẦN 2: KHẢO NGHIỆM 4-FOLD CV (L2 vs L1 vs HUBER, RAMADAN S2)
# ==============================================================================
def _prepare_v3_cache(
    df_hourly: pd.DataFrame,
    horizons: tuple[int, ...],
) -> dict[str, dict[int, dict[str, object]]]:
    """Tính trước bộ đặc trưng v3_base (linear & tree) và v3_weather (tree)."""
    cfg_base = FeatureConfigV3(include_weather=False)
    cfg_weather = FeatureConfigV3(include_weather=True)

    cache: dict[str, dict[int, dict[str, object]]] = {}
    for zone in ZONE_COLS:
        b_lin_base = build_origin_feature_bank_v3(df_hourly, zone, cfg_base, "linear")
        b_tree_base = build_origin_feature_bank_v3(df_hourly, zone, cfg_base, "tree")
        b_tree_w = build_origin_feature_bank_v3(df_hourly, zone, cfg_weather, "tree")

        z_dict: dict[int, dict[str, object]] = {}
        for h in horizons:
            X_lin_base, y_lin = build_horizon_dataset_v3(
                df_hourly, zone, h, cfg_v3=cfg_base, model_family="linear", origin_bank=b_lin_base
            )
            X_tree_base, y_tree_b = build_horizon_dataset_v3(
                df_hourly, zone, h, cfg_v3=cfg_base, model_family="tree", origin_bank=b_tree_base
            )
            X_tree_w, y_tree_w = build_horizon_dataset_v3(
                df_hourly, zone, h, cfg_v3=cfg_weather, model_family="tree", origin_bank=b_tree_w
            )
            assert X_lin_base.index.equals(X_tree_base.index) and X_lin_base.index.equals(X_tree_w.index)
            anchor_24 = df_hourly[zone].reindex(X_lin_base.index + pd.Timedelta(hours=h - 24))
            anchor_24.index = X_lin_base.index

            z_dict[h] = {
                "X_lin_base": X_lin_base,
                "X_tree_base": X_tree_base,
                "X_tree_w": X_tree_w,
                "y": y_tree_w,
                "anchor_24": anchor_24,
            }
        cache[zone] = z_dict
    return cache


def _build_xgb_loss(objective: str, huber_slope: float | None = None) -> XGBRegressor:
    kwargs: dict[str, object] = {
        "n_estimators": 120,
        "max_depth": 5,
        "learning_rate": 0.05,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "reg_lambda": 5.0,
        "tree_method": "hist",
        "n_jobs": 4,
        "random_state": 42,
        "verbosity": 0,
        "objective": objective,
    }
    if huber_slope is not None:
        kwargs["huber_slope"] = huber_slope
    return XGBRegressor(**kwargs)


def _build_hgb_loss(loss: str) -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(
        loss=loss,
        max_iter=120,
        learning_rate=0.06,
        max_leaf_nodes=31,
        min_samples_leaf=20,
        l2_regularization=1.0,
        random_state=42,
    )


def _build_linear_huber(feature_names: list[str]) -> Pipeline:
    return Pipeline([
        ("prep", _RidgeV3FeatureTransformer(feature_names)),
        ("regressor", HuberRegressor(epsilon=1.35, alpha=10.0, max_iter=500)),
    ])


def _run_cv_loss_ablation(
    df_hourly: pd.DataFrame,
    cv_splits,
    horizons: tuple[int, ...],
    cache: dict[str, dict[int, dict[str, object]]],
    with_hybrid: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Chạy 4-fold CV (với Ramadan S2) cho 7 mô hình đơn + 3 ensemble + naive_24h."""
    pred_parts: list[pd.DataFrame] = []
    masked_parts: list[pd.DataFrame] = []

    for split in cv_splits:
        t_fold = time.perf_counter()
        fold_frames: list[pd.DataFrame] = []

        for zone in ZONE_COLS:
            z_cache = cache[zone]
            for h in horizons:
                bundle = z_cache[h]
                X_lin_base: pd.DataFrame = bundle["X_lin_base"]  # type: ignore[assignment]
                X_tree_base: pd.DataFrame = bundle["X_tree_base"]  # type: ignore[assignment]
                X_tree_w: pd.DataFrame = bundle["X_tree_w"]  # type: ignore[assignment]
                y_all: pd.Series = bundle["y"]  # type: ignore[assignment]
                anchor_24: pd.Series = bundle["anchor_24"]  # type: ignore[assignment]

                tr_mask = np.asarray(
                    (X_lin_base.index >= split.train_start) & (X_lin_base.index <= split.train_end),
                    dtype=bool,
                )
                tr_mask = tr_mask & ramadan_train_mask(X_lin_base.index, h, RAMADAN_STRATEGY)
                va_mask = np.asarray(
                    (X_lin_base.index >= split.val_start) & (X_lin_base.index <= split.val_end),
                    dtype=bool,
                )

                anc_tr = anchor_24.iloc[tr_mask]
                anc_va = anchor_24.iloc[va_mask].to_numpy(dtype=float)
                assert not anc_tr.isna().any() and not np.isnan(anc_va).any()

                y_fit = y_all.iloc[tr_mask] - anc_tr
                y_val = y_all.iloc[va_mask].to_numpy(dtype=float)
                val_origins = X_lin_base.index[va_mask]
                target_times = val_origins + pd.Timedelta(hours=h)

                # huber_slope CHỈ tính trên y_fit của fold Train hiện tại (không rò rỉ)
                train_slope = max(float(np.std(y_fit.to_numpy(dtype=float))), 1.0)

                # 1. Baseline naive_24h
                preds_map: dict[str, np.ndarray] = {
                    "naive_24h": predict_seasonal_naive(df_hourly, val_origins, zone, h, lag_hours=24)
                }

                # 2. Nhánh XGBoost (v3_weather)
                X_tr_xw, X_va_xw = X_tree_w.iloc[tr_mask], X_tree_w.iloc[va_mask]
                for mid, obj, slope in (
                    ("xgb_l2_mse", "reg:squarederror", None),
                    ("xgb_l1_mae", "reg:absoluteerror", None),
                    ("xgb_huber", "reg:pseudohubererror", train_slope),
                ):
                    est = _build_xgb_loss(obj, huber_slope=slope)
                    est.fit(X_tr_xw, y_fit)
                    preds_map[mid] = anc_va + est.predict(X_va_xw)

                # 3. Nhánh HistGBM (v3_base)
                X_tr_hb, X_va_hb = X_tree_base.iloc[tr_mask], X_tree_base.iloc[va_mask]
                for mid, loss_name in (
                    ("hgb_l2_mse", "squared_error"),
                    ("hgb_l1_mae", "absolute_error"),
                ):
                    est = _build_hgb_loss(loss_name)
                    est.fit(X_tr_hb, y_fit)
                    preds_map[mid] = anc_va + est.predict(X_va_hb)

                # 4. Nhánh Linear (v3_base + _RidgeV3FeatureTransformer)
                X_tr_lb, X_va_lb = X_lin_base.iloc[tr_mask], X_lin_base.iloc[va_mask]
                lin_cols = list(X_lin_base.columns)

                est_ridge = build_model_v3("ridge", feature_names=lin_cols)
                est_ridge.fit(X_tr_lb, y_fit)
                preds_map["linear_l2_ridge"] = anc_va + est_ridge.predict(X_va_lb)

                est_lhuber = _build_linear_huber(lin_cols)
                est_lhuber.fit(X_tr_lb, y_fit)
                preds_map["linear_huber"] = anc_va + est_lhuber.predict(X_va_lb)

                # 5. 3 Ensemble 50/50 đối ứng
                preds_map["ens_l2"] = 0.5 * preds_map["linear_l2_ridge"] + 0.5 * preds_map["xgb_l2_mse"]
                preds_map["ens_l1_huber"] = 0.5 * preds_map["linear_huber"] + 0.5 * preds_map["xgb_l1_mae"]
                preds_map["ens_huber"] = 0.5 * preds_map["linear_huber"] + 0.5 * preds_map["xgb_huber"]

                # 6. 3 biến thể Hybrid-Loss (L2 Ridge + L1 Tree) khi bật --with-hybrid
                if with_hybrid:
                    preds_map["ens_hybrid_ridge_xgb_l1"] = (
                        0.5 * preds_map["linear_l2_ridge"] + 0.5 * preds_map["xgb_l1_mae"]
                    )
                    preds_map["ens_hybrid_ridge_hgb_l1"] = (
                        0.5 * preds_map["linear_l2_ridge"] + 0.5 * preds_map["hgb_l1_mae"]
                    )
                    preds_map["ens_hybrid_3way"] = (
                        preds_map["linear_l2_ridge"]
                        + preds_map["xgb_l1_mae"]
                        + preds_map["hgb_l1_mae"]
                    ) / 3.0

                for model_id, y_pred in preds_map.items():
                    fold_frames.append(
                        pd.DataFrame({
                            "fold": split.name,
                            "zone": zone,
                            "model_id": model_id,
                            "origin_time": val_origins,
                            "target_time": target_times,
                            "horizon": h,
                            "y_true": y_val,
                            "y_pred": y_pred,
                        })
                    )

        fold_df = pd.concat(fold_frames, ignore_index=True)
        pred_parts.append(fold_df)

        # Ngưỡng Stress Q95/Q90 chỉ tính trên tập Train của chính fold này
        fold_thresholds = compute_train_ramp_thresholds(df_hourly, split.train_end, ZONE_COLS)
        masked_parts.append(attach_stress_masks(fold_df, df_hourly, fold_thresholds))
        print(f"  Xong [{split.name}] trong {time.perf_counter() - t_fold:.1f}s", flush=True)

    return pd.concat(pred_parts, ignore_index=True), pd.concat(masked_parts, ignore_index=True)


def _summarize_overall_and_zone(
    preds_all: pd.DataFrame,
    out_dir: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tính bảng overall và by_zone kèm chênh lệch so với biến thể L2 cùng họ."""
    ov_rows: list[dict] = []
    for model_id, sub in preds_all.groupby("model_id", sort=False):
        fam, loss_t = MODEL_META[str(model_id)]
        m = compute_extended_metrics(sub["y_true"].to_numpy(), sub["y_pred"].to_numpy())
        ov_rows.append({
            "model_id": str(model_id),
            "family": fam,
            "loss_type": loss_t,
            "n_pairs": int(len(sub)),
            **m,
        })
    ov_df = pd.DataFrame(ov_rows)
    l2_ref = (
        ov_df[ov_df["loss_type"] == "L2 (MSE)"][["family", "mape_percent", "rmse"]]
        .rename(columns={"mape_percent": "_l2_mape", "rmse": "_l2_rmse"})
    )
    ov_df = ov_df.merge(l2_ref, on="family", how="left")
    ov_df["delta_mape_vs_l2_pp"] = ov_df["mape_percent"] - ov_df["_l2_mape"]
    ov_df["delta_rmse_vs_l2"] = ov_df["rmse"] - ov_df["_l2_rmse"]
    ov_df = ov_df.drop(columns=["_l2_mape", "_l2_rmse"]).sort_values("mape_percent").reset_index(drop=True)
    ov_df.to_csv(out_dir / "loss_ablation_overall.csv", index=False)

    z_rows: list[dict] = []
    for (zone, model_id), sub in preds_all.groupby(["zone", "model_id"], sort=False):
        fam, loss_t = MODEL_META[str(model_id)]
        m = compute_extended_metrics(sub["y_true"].to_numpy(), sub["y_pred"].to_numpy())
        z_rows.append({
            "zone": str(zone),
            "model_id": str(model_id),
            "family": fam,
            "loss_type": loss_t,
            **m,
        })
    z_df = pd.DataFrame(z_rows).sort_values(["zone", "mape_percent"]).reset_index(drop=True)
    z_df.to_csv(out_dir / "loss_ablation_by_zone.csv", index=False)
    return ov_df, z_df


def _summarize_peak_and_stress(
    preds_all: pd.DataFrame,
    masked_all: pd.DataFrame,
    horizons: tuple[int, ...],
    out_dir: Path,
) -> pd.DataFrame:
    """Tổng hợp Peak Error 24h & Stress-test trên 4-fold CV."""
    stress_df = summarize_stress_scenarios(masked_all)
    stress_piv = (
        stress_df.groupby(["model_id", "scenario"], as_index=False)["mape_percent"]
        .mean()
        .pivot(index="model_id", columns="scenario", values="mape_percent")
        .rename(columns={
            "normal_non_stress": "stress_normal_mape",
            "type1_day_shift_gt8pct": "stress_type1_mape",
            "type2_double_baseline_fail_gt8pct": "stress_type2_mape",
            "type3a_ramp_up_ge_q95": "stress_type3a_mape",
            "type3b_abs_ramp_ge_q90": "stress_type3b_mape",
        })
        .reset_index()
    )

    if len(horizons) == 24:
        pk_df = compute_peak_24h_metrics(preds_all)
        pk_agg = (
            pk_df.groupby("model_id", as_index=False)[
                ["peak_mae", "peak_mape_percent", "peak_signed_error", "peak_under_pred_pct", "peak_timing_error_h"]
            ]
            .mean()
        )
        merged = pk_agg.merge(stress_piv, on="model_id", how="outer")
    else:
        merged = stress_piv.copy()
        for col in ("peak_mae", "peak_mape_percent", "peak_signed_error", "peak_under_pred_pct", "peak_timing_error_h"):
            merged[col] = np.nan

    merged["family"] = merged["model_id"].map(lambda m: MODEL_META[m][0])
    merged["loss_type"] = merged["model_id"].map(lambda m: MODEL_META[m][1])
    merged = merged.sort_values(["family", "loss_type"]).reset_index(drop=True)
    merged.to_csv(out_dir / "loss_ablation_peak_and_stress.csv", index=False)
    return merged


def _plot_loss_ablation(
    ov_df: pd.DataFrame,
    ps_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
) -> None:
    """Biểu đồ 2: So sánh L2 vs L1 vs Huber trên MAPE%, RMSE và Peak MAE (hoặc MAE)."""
    merged = ov_df.merge(ps_df[["model_id", "peak_mae"]], on="model_id", how="left")
    families = ["XGBoost", "HistGBM", "Linear", "Ensemble 50/50"]
    slots = [
        ("L2 (MSE)", "#1f77b4", lambda fam: merged[(merged["family"] == fam) & (merged["loss_type"] == "L2 (MSE)")]),
        ("L1 (MAE / L1+Huber)", "#2ca02c", lambda fam: merged[(merged["family"] == fam) & (merged["loss_type"].isin(["L1 (MAE)", "L1 + Huber"]))]),
        ("Huber", "#ff7f0e", lambda fam: merged[(merged["family"] == fam) & (merged["loss_type"] == "Huber")]),
    ]

    use_peak = len(horizons) == 24 and not merged["peak_mae"].isna().all()
    panels = [
        ("mape_percent", "CV MAPE (%) — Accuracy", "MAPE (%)"),
        ("rmse", "CV RMSE — Tail / Shock Sensitivity", "RMSE"),
        ("peak_mae" if use_peak else "mae", "CV 24h Peak MAE" if use_peak else "CV MAE (Smoke)", "Peak MAE" if use_peak else "MAE"),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2))
    x = np.arange(len(families))
    width = 0.25

    for ax, (col, title, ylabel) in zip(axes, panels):
        for idx, (label, color, selector) in enumerate(slots):
            vals = []
            for fam in families:
                sub = selector(fam)
                vals.append(float(sub[col].iloc[0]) if not sub.empty else np.nan)
            offset = (idx - 1) * width
            bars = ax.bar(x + offset, vals, width, label=label, color=color, alpha=0.88)
            for bar, v in zip(bars, vals):
                if np.isnan(v):
                    continue
                fmt = f"{v:.2f}%" if col == "mape_percent" else f"{v:.0f}"
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    v + (0.04 if col == "mape_percent" else 12.0),
                    fmt,
                    ha="center",
                    va="bottom",
                    fontsize=7.2,
                    rotation=90,
                )

        if col == "mape_percent":
            nv = float(merged.loc[merged["model_id"] == "naive_24h", "mape_percent"].iloc[0])
            ax.axhline(nv, color="black", linestyle="--", linewidth=1.0, label=f"naive_24h ({nv:.2f}%)")
        ax.set_xticks(x)
        ax.set_xticklabels(families, fontsize=9, fontweight="bold")
        ax.set_ylabel(ylabel)
        ax.set_ylim(0, float(merged[col].max()) * 1.18)
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(fontsize=7.5)

    fig.suptitle(
        "Loss Function Ablation on 4-Fold CV (Ramadan S2): L2 (MSE) vs L1 (MAE) vs Huber",
        fontsize=12.5,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_hybrid_ensemble(
    ov_df: pd.DataFrame,
    ps_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
) -> None:
    """Biểu đồ 3: Đối chứng 8 đại diện (naive_24h, 3 single top, ens_l2 và 3 biến thể Hybrid-Loss)."""
    hybrid_order = [
        "naive_24h",
        "linear_l2_ridge",
        "hgb_l1_mae",
        "xgb_l1_mae",
        "ens_l2",
        "ens_hybrid_ridge_xgb_l1",
        "ens_hybrid_ridge_hgb_l1",
        "ens_hybrid_3way",
    ]
    colors = {
        "naive_24h": "#555555",
        "linear_l2_ridge": "#1f77b4",
        "hgb_l1_mae": "#17becf",
        "xgb_l1_mae": "#ff7f0e",
        "ens_l2": "#9467bd",
        "ens_hybrid_ridge_xgb_l1": "#2ca02c",
        "ens_hybrid_ridge_hgb_l1": "#8c564b",
        "ens_hybrid_3way": "#e377c2",
    }
    merged = ov_df.merge(
        ps_df[
            [
                "model_id",
                "peak_mae",
                "stress_normal_mape",
                "stress_type1_mape",
                "stress_type2_mape",
                "stress_type3a_mape",
            ]
        ],
        on="model_id",
        how="left",
    ).set_index("model_id").reindex(hybrid_order)

    use_peak = len(horizons) == 24 and not merged["peak_mae"].isna().all()
    fig, axes = plt.subplots(2, 2, figsize=(15.5, 9.8))
    x = np.arange(len(hybrid_order))
    short_labels = [
        "naive_24h",
        "ridge_L2",
        "hgb_L1",
        "xgb_L1",
        "ens_L2",
        "hyb_R+XGB",
        "hyb_R+HGB",
        "hyb_3way",
    ]
    bar_colors = [colors[m] for m in hybrid_order]

    # 3 panel đầu: MAPE%, RMSE, Peak MAE (hoặc MAE)
    for ax, col, title, ylabel, fmt in (
        (axes[0, 0], "mape_percent", "1. CV MAPE (%) — Overall Accuracy", "MAPE (%)", "{:.3f}%"),
        (axes[0, 1], "rmse", "2. CV RMSE — Tail Error Control", "RMSE", "{:.1f}"),
        (
            axes[1, 0],
            "peak_mae" if use_peak else "mae",
            "3. CV 24h Peak MAE" if use_peak else "3. CV MAE (Smoke)",
            "Peak MAE" if use_peak else "MAE",
            "{:.1f}",
        ),
    ):
        vals = merged[col].to_numpy(dtype=float)
        bars = ax.bar(x, vals, width=0.62, color=bar_colors, alpha=0.88)
        for bar, v in zip(bars, vals):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                v + float(np.nanmax(vals)) * 0.015,
                fmt.format(v),
                ha="center",
                va="bottom",
                fontsize=7.8,
                rotation=20,
            )
        ax.set_xticks(x)
        ax.set_xticklabels(short_labels, rotation=20, ha="right", fontsize=8.5, fontweight="bold")
        ax.set_ylabel(ylabel)
        ax.set_ylim(0, float(np.nanmax(vals)) * 1.18)
        ax.set_title(title, fontsize=10.5, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)

    # Panel 4: Stress-test MAPE (Normal, Type 1, Type 2, Type 3a)
    ax_s = axes[1, 1]
    stress_cols = [
        ("stress_normal_mape", "Normal"),
        ("stress_type1_mape", "Type 1 (>8%)"),
        ("stress_type2_mape", "Type 2 (Double)"),
        ("stress_type3a_mape", "Type 3a (Ramp Q95)"),
    ]
    sx = np.arange(len(stress_cols))
    s_width = 0.095
    for idx, (mid, slabel) in enumerate(zip(hybrid_order, short_labels)):
        s_vals = [float(merged.loc[mid, c]) for c, _ in stress_cols]
        offset = (idx - (len(hybrid_order) - 1) / 2.0) * s_width
        ax_s.bar(sx + offset, s_vals, s_width, label=slabel, color=colors[mid], alpha=0.88)

    ax_s.set_xticks(sx)
    ax_s.set_xticklabels([lbl for _, lbl in stress_cols], fontsize=9, fontweight="bold")
    ax_s.set_ylabel("CV MAPE (%)")
    ax_s.set_title("4. Stress-Test Scenarios (4-Fold CV, Train-Only Quantiles)", fontsize=10.5, fontweight="bold")
    ax_s.grid(axis="y", alpha=0.25)
    ax_s.legend(ncol=2, fontsize=7.5)

    fig.suptitle(
        "Hybrid-Loss Ensemble (L2 + L1) vs Pure L2 & Single L1 Models (4-Fold CV, Ramadan S2)",
        fontsize=12.5,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _build_summary_md(
    fit_df: pd.DataFrame,
    ov_df: pd.DataFrame,
    z_df: pd.DataFrame,
    ps_df: pd.DataFrame,
    horizons: tuple[int, ...],
    is_smoke: bool,
) -> str:
    """Sinh báo cáo tự động loss_ablation_summary.md."""
    lines: list[str] = [
        "# Báo cáo Bước 4C: Kiểm định Laplace vs Gaussian & Khảo nghiệm Hàm mất mát (CV Only)",
        "",
        f"- **Chế độ chạy:** `{'SMOKE (4 horizons)' if is_smoke else 'FULL (24 horizons)'}` | `horizons = {list(horizons)}`",
        f"- **Chiến lược Ramadan áp dụng trên Train:** `{RAMADAN_STRATEGY}`",
        "- **Lưu ý kỹ thuật XGBoost Huber:** `reg:pseudohubererror` mặc định `huber_slope=1.0` sẽ bị sụp về `0` với $\\Delta y$ thang nghìn kW; đã đặt `huber_slope = std(y_fit)` tính riêng trên tập Train của từng fold.",
        "",
        "## 1. Kiểm định độ khớp phân phối phần dư $\\Delta y_{24\\text{h}}$ (Development Set)",
        "",
        "| Zone | Kurtosis | Gaussian AIC | Laplace AIC | ΔAIC (Gauss − Lap) | Gaussian KS | Laplace KS | Kết luận |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for _, r in fit_df.iterrows():
        lines.append(
            f"| `{r['zone']}` | {r['kurtosis_excess']:.2f} | {r['norm_aic']:,.1f} | {r['laplace_aic']:,.1f} "
            f"| **{r['delta_aic_norm_minus_laplace']:+,.1f}** | {r['norm_ks_stat']:.4f} | {r['laplace_ks_stat']:.4f} | {r['winner_aic']} |"
        )

    lines.extend([
        "",
        "## 2. Đối chứng tổng thể trên 4-fold CV (`L2` vs `L1` vs `Huber`)",
        "",
        "| Model | Family | Loss | MAE | RMSE | MAPE (%) | ΔMAPE vs L2 | ΔRMSE vs L2 | Bias | Under-pred |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for _, r in ov_df.iterrows():
        d_m = f"{r['delta_mape_vs_l2_pp']:+.4f} pp" if pd.notna(r["delta_mape_vs_l2_pp"]) else "—"
        d_r = f"{r['delta_rmse_vs_l2']:+.2f}" if pd.notna(r["delta_rmse_vs_l2"]) else "—"
        lines.append(
            f"| `{r['model_id']}` | {r['family']} | {r['loss_type']} | {r['mae']:.2f} | {r['rmse']:.2f} "
            f"| {r['mape_percent']:.4f}% | {d_m} | {d_r} | {r['mean_signed_error']:+.2f} | {r['under_pred_pct']:.1f}% |"
        )

    lines.extend([
        "",
        "## 3. MAPE (%) theo từng Zone",
        "",
        "| Model | `zone_1` | `zone_2` | `zone_3` |",
        "|---|---:|---:|---:|",
    ])
    piv_z = z_df.pivot(index="model_id", columns="zone", values="mape_percent")
    for model_id in ov_df["model_id"]:
        lines.append(
            f"| `{model_id}` | {piv_z.loc[model_id, 'zone_1']:.3f}% | {piv_z.loc[model_id, 'zone_2']:.3f}% | {piv_z.loc[model_id, 'zone_3']:.3f}% |"
        )

    lines.extend([
        "",
        "## 4. Peak Error 24h & Stress-test 3 kịch bản trên 4-fold CV",
        "",
        "| Model | Peak MAE | Timing (h) | Normal | Type 1 (>8%) | Type 2 (Double >8%) | Type 3a (Ramp >=Q95) | Type 3b (|Ramp|>=Q90) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    ps_ordered = ps_df.set_index("model_id").reindex(ov_df["model_id"]).reset_index()
    for _, r in ps_ordered.iterrows():
        pk_s = f"{r['peak_mae']:.2f}" if pd.notna(r["peak_mae"]) else "N/A"
        tm_s = f"{r['peak_timing_error_h']:.2f}h" if pd.notna(r["peak_timing_error_h"]) else "N/A"
        lines.append(
            f"| `{r['model_id']}` | {pk_s} | {tm_s} | {r['stress_normal_mape']:.3f}% "
            f"| {r['stress_type1_mape']:.3f}% | {r['stress_type2_mape']:.3f}% "
            f"| {r['stress_type3a_mape']:.3f}% | {r['stress_type3b_mape']:.3f}% |"
        )

    return "\n".join(lines) + "\n"


def run_step4c(is_smoke: bool = False, with_hybrid: bool = False) -> Path:
    """Chạy kiểm định phân phối + Loss Function Ablation trên 4-fold CV."""
    t_start = time.perf_counter()
    horizons = SMOKE_HORIZONS if is_smoke else FULL_HORIZONS
    outputs_root = ROOT_DIR / "tetouan_3zones" / "outputs"
    if with_hybrid:
        folder = "loss_ablation_cv_hybrid_smoke" if is_smoke else "loss_ablation_cv_hybrid"
    else:
        folder = "loss_ablation_cv_smoke" if is_smoke else "loss_ablation_cv"
    out_dir = outputs_root / folder
    out_dir.mkdir(parents=True, exist_ok=True)

    df_hourly = pd.read_parquet(outputs_root / "hourly_clean.parquet")
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(
        df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24
    )
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    df_dev = df_hourly.loc[df_hourly.index < holdout_split.val_start].copy()
    assert df_dev.index.max() < holdout_split.val_start

    print("=== PHẦN 1: Kiểm định Laplace vs Gaussian trên Development Set ===", flush=True)
    fit_df = run_distribution_fit(df_dev, out_dir)
    print(fit_df[["zone", "kurtosis_excess", "norm_aic", "laplace_aic", "delta_aic_norm_minus_laplace", "norm_ks_stat", "laplace_ks_stat"]].to_string(index=False))

    print("\n=== PHẦN 2: Loss Ablation 4-fold CV (L2 vs L1 vs Huber, Ramadan S2) ===", flush=True)
    cache = _prepare_v3_cache(df_hourly, horizons)
    preds_all, masked_all = _run_cv_loss_ablation(
        df_hourly, cv_splits, horizons, cache, with_hybrid=with_hybrid
    )

    ov_df, z_df = _summarize_overall_and_zone(preds_all, out_dir)
    ps_df = _summarize_peak_and_stress(preds_all, masked_all, horizons, out_dir)
    _plot_loss_ablation(ov_df, ps_df, horizons, out_dir / "02_loss_ablation_l2_vs_l1_vs_huber.png")

    expected = [
        out_dir / "laplace_vs_gaussian_fit.csv",
        out_dir / "01_residual_laplace_vs_gaussian_fit.png",
        out_dir / "loss_ablation_overall.csv",
        out_dir / "loss_ablation_by_zone.csv",
        out_dir / "loss_ablation_peak_and_stress.csv",
        out_dir / "02_loss_ablation_l2_vs_l1_vs_huber.png",
    ]
    if with_hybrid:
        hybrid_png = out_dir / "03_hybrid_loss_ensemble_cv.png"
        _plot_hybrid_ensemble(ov_df, ps_df, horizons, hybrid_png)
        expected.append(hybrid_png)

    summary_md = out_dir / "loss_ablation_summary.md"
    summary_md.write_text(
        _build_summary_md(fit_df, ov_df, z_df, ps_df, horizons, is_smoke=is_smoke),
        encoding="utf-8",
    )
    expected.append(summary_md)

    for p in expected:
        assert p.exists() and p.stat().st_size > 0, f"Thiếu hoặc rỗng file: {p}"

    print(f"\nHoàn tất Bước 4C trong {time.perf_counter() - t_start:.1f}s! Lưu tại: {out_dir}")
    print("\n=== TỔNG HỢP LOSS ABLATION (4-FOLD CV) ===")
    print(ov_df[["model_id", "family", "loss_type", "mae", "rmse", "mape_percent", "delta_mape_vs_l2_pp", "delta_rmse_vs_l2"]].to_string(index=False))
    return summary_md


def main() -> None:
    parser = argparse.ArgumentParser(description="Bước 4C: Khảo nghiệm hàm mất mát (CV only)")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Chạy nhanh 4 horizons (1, 6, 12, 24) tại thư mục _smoke/",
    )
    parser.add_argument(
        "--with-hybrid",
        action="store_true",
        help="Thêm 3 biến thể Hybrid-Loss Ensemble (L2 + L1) và xuất ra loss_ablation_cv_hybrid/",
    )
    args = parser.parse_args()
    run_step4c(is_smoke=args.smoke, with_hybrid=args.with_hybrid)


if __name__ == "__main__":
    main()
