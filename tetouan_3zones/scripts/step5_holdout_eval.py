"""Bước 5B: Chốt mô hình trên CV (Pha A) & Kiểm thử độc lập Holdout Test 60 ngày cuối (Pha B).

Bảo toàn 100% toàn bộ mã nguồn và kết quả v1, feature_audit, v2, v3.
Xuất toàn bộ đầu ra vào `tetouan_3zones/outputs/holdout_v3/` (hoặc `holdout_v3_smoke/`).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

os.environ.setdefault("OMP_NUM_THREADS", "4")

import joblib
import matplotlib

matplotlib.use("Agg")
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import ZONE_COLS
from tetouan_3zones.src.evaluation import (
    SCENARIO_ORDER,
    attach_stress_masks,
    compute_extended_metrics,
    compute_peak_24h_metrics,
    compute_train_ramp_thresholds,
    evaluate_stress_scenarios,
    summarize_stress_scenarios,
)
from tetouan_3zones.src.features_v3 import (
    build_horizon_dataset_v3,
    build_origin_feature_bank_v3,
    get_v3_feature_presets,
)
from tetouan_3zones.src.models import (
    BASELINE_LAGS,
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
RAMADAN_STRATEGY_CHOICES: tuple[str, ...] = (
    "S0_keep_all",
    "S1_exclude_ramadan_train",
    "S2_exclude_boundaries_only",
)
OUT_DIR_MAP: dict[str, str] = {
    "S0_keep_all": "holdout_v3",
    "S1_exclude_ramadan_train": "holdout_v3_ramadan_s1",
    "S2_exclude_boundaries_only": "holdout_v3_ramadan_s2",
}
SAVE_MODEL_IDS_L2: tuple[str, ...] = ("ridge_v3_base", "xgboost_v3_weather")
SAVE_MODEL_IDS_HYBRID: tuple[str, ...] = ("ridge_v3_base", "hgb_l1_v3_base")
LOSS_MODE_CHOICES: tuple[str, ...] = ("l2", "hybrid_l1")

ML_CANDIDATES: tuple[tuple[str, str, str, str], ...] = (
    ("ridge_v3_base", "v3_base", "linear", "ridge"),
    ("ridge_v3_weather", "v3_weather", "linear", "ridge"),
    ("xgboost_v3_base", "v3_base", "tree", "xgboost"),
    ("xgboost_v3_weather", "v3_weather", "tree", "xgboost"),
)

ML_CANDIDATES_HYBRID_L1: tuple[tuple[str, str, str, str], ...] = (
    ("ridge_v3_base", "v3_base", "linear", "ridge"),
    ("hgb_l1_v3_base", "v3_base", "tree", "hist_gbm_l1"),
    ("xgb_l1_v3_weather", "v3_weather", "tree", "xgboost_l1"),
)

ALL_MODEL_ORDER: tuple[str, ...] = (
    "naive_24h",
    "naive_168h",
    "ridge_v3_base",
    "ridge_v3_weather",
    "xgboost_v3_base",
    "xgboost_v3_weather",
    "ensemble_50_50",
)

ALL_MODEL_ORDER_HYBRID_L1: tuple[str, ...] = (
    "naive_24h",
    "naive_168h",
    "ridge_v3_base",
    "hgb_l1_v3_base",
    "xgb_l1_v3_weather",
    "ens_hybrid_ridge_hgb_l1",
    "ens_hybrid_ridge_xgb_l1",
    "ens_hybrid_3way",
)

ENSEMBLE_IDS: set[str] = {
    "ensemble_50_50",
    "ens_hybrid_ridge_hgb_l1",
    "ens_hybrid_ridge_xgb_l1",
    "ens_hybrid_3way",
}

MODEL_COLORS: dict[str, str] = {
    "naive_24h": "#555555",
    "naive_168h": "#999999",
    "ridge_v3_base": "#1f77b4",
    "ridge_v3_weather": "#17becf",
    "xgboost_v3_base": "#ff7f0e",
    "xgboost_v3_weather": "#2ca02c",
    "ensemble_50_50": "#9467bd",
    "hgb_l1_v3_base": "#17becf",
    "xgb_l1_v3_weather": "#ff7f0e",
    "ens_hybrid_ridge_hgb_l1": "#2ca02c",
    "ens_hybrid_ridge_xgb_l1": "#9467bd",
    "ens_hybrid_3way": "#d62728",
}


def _prepare_zone_horizon_frames(
    df_hourly: pd.DataFrame,
    zone: str,
    horizons: tuple[int, ...],
) -> dict[tuple[str, int], dict[str, object]]:
    """Tính trước bảng đặc trưng (linear/tree) cho v3_base & v3_weather của 1 zone."""
    presets = get_v3_feature_presets()
    banks = {
        (feat_set, fam): build_origin_feature_bank_v3(
            df_hourly, zone, cfg, model_family=fam
        )
        for feat_set, cfg in presets.items()
        for fam in ("linear", "tree")
    }

    cache: dict[tuple[str, int], dict[str, object]] = {}
    for h in horizons:
        for feat_set, cfg in presets.items():
            X_lin, y_lin = build_horizon_dataset_v3(
                df_hourly,
                zone,
                h,
                cfg_v3=cfg,
                model_family="linear",
                origin_bank=banks[(feat_set, "linear")],
            )
            X_tree, y_tree = build_horizon_dataset_v3(
                df_hourly,
                zone,
                h,
                cfg_v3=cfg,
                model_family="tree",
                origin_bank=banks[(feat_set, "tree")],
            )
            assert X_lin.index.equals(X_tree.index), (
                f"Lệch origin index giữa linear và tree ({zone} | {feat_set} | h={h})!"
            )
            anchor_24 = df_hourly[zone].reindex(
                X_tree.index + pd.Timedelta(hours=h - 24)
            )
            anchor_24.index = X_tree.index
            cache[(feat_set, h)] = {
                "linear": X_lin,
                "tree": X_tree,
                "y": y_tree,
                "anchor_24": anchor_24,
            }
    return cache


def _predict_baselines_for_window(
    df_hourly: pd.DataFrame,
    origins: pd.DatetimeIndex,
    zone: str,
    horizons: tuple[int, ...],
) -> list[pd.DataFrame]:
    """Sinh DataFrame dự báo cho naive_24h và naive_168h trên cùng tập origins."""
    frames: list[pd.DataFrame] = []
    for h in horizons:
        target_times = origins + pd.Timedelta(hours=h)
        y_true = df_hourly[zone].reindex(target_times).to_numpy(dtype=float)
        assert not np.isnan(y_true).any(), f"y_true có NaN ở {zone} h={h}!"

        for base_name, lag_hours in BASELINE_LAGS.items():
            y_pred = predict_seasonal_naive(
                df_hourly, origins, zone, h, lag_hours=lag_hours
            )
            frames.append(
                pd.DataFrame({
                    "zone": zone,
                    "model_id": base_name,
                    "origin_time": origins,
                    "target_time": target_times,
                    "horizon": h,
                    "y_true": y_true,
                    "y_pred": y_pred,
                })
            )
    return frames


def _fit_predict_window(
    df_hourly: pd.DataFrame,
    split,
    horizons: tuple[int, ...],
    zone_cache: dict[str, dict[tuple[str, int], dict[str, object]]],
    ramadan_strategy: str = "S0_keep_all",
    save_models_dir: Path | None = None,
    loss_mode: str = "l2",
) -> pd.DataFrame:
    """Huấn luyện trên [split.train_start..train_end] và dự báo trên [split.val_start..val_end]."""
    frames: list[pd.DataFrame] = []
    eval_mask_idx = (df_hourly.index >= split.val_start) & (
        df_hourly.index <= split.val_end
    )
    eval_origins_ref = df_hourly.index[eval_mask_idx]

    if save_models_dir is not None:
        save_models_dir.mkdir(parents=True, exist_ok=True)

    candidates = ML_CANDIDATES_HYBRID_L1 if loss_mode == "hybrid_l1" else ML_CANDIDATES
    save_ids = SAVE_MODEL_IDS_HYBRID if loss_mode == "hybrid_l1" else SAVE_MODEL_IDS_L2

    for zone in ZONE_COLS:
        frames.extend(
            _predict_baselines_for_window(df_hourly, eval_origins_ref, zone, horizons)
        )
        z_cache = zone_cache[zone]

        for h in horizons:
            preds_by_model: dict[str, np.ndarray] = {}
            y_val_ref: np.ndarray | None = None
            eval_origins_h: pd.DatetimeIndex | None = None

            for model_id, feat_set, family, model_name in candidates:
                bundle = z_cache[(feat_set, h)]
                X_all: pd.DataFrame = bundle[family]  # type: ignore[assignment]
                y_all: pd.Series = bundle["y"]  # type: ignore[assignment]
                anchor_24: pd.Series = bundle["anchor_24"]  # type: ignore[assignment]

                tr_mask = np.asarray(
                    (X_all.index >= split.train_start) & (X_all.index <= split.train_end),
                    dtype=bool,
                )
                if ramadan_strategy != "S0_keep_all":
                    tr_mask = tr_mask & ramadan_train_mask(X_all.index, h, ramadan_strategy)

                va_mask = np.asarray(
                    (X_all.index >= split.val_start) & (X_all.index <= split.val_end),
                    dtype=bool,
                )

                X_train, y_train = X_all.iloc[tr_mask], y_all.iloc[tr_mask]
                X_val, y_val = X_all.iloc[va_mask], y_all.iloc[va_mask]
                anc_tr, anc_va = anchor_24.iloc[tr_mask], anchor_24.iloc[va_mask]

                assert X_val.index.equals(eval_origins_ref), (
                    f"Tập origin eval không khớp cho {model_id} | {zone} | h={h}!"
                )
                assert not anc_tr.isna().any() and not anc_va.isna().any(), (
                    f"NaN ở anchor_24 ({model_id} | {zone} | h={h} | {split.name})"
                )

                y_fit = y_train - anc_tr
                estimator = build_model_v3(
                    model_name, feature_names=list(X_all.columns)
                )
                estimator.fit(X_train, y_fit)
                if save_models_dir is not None and model_id in save_ids:
                    joblib.dump(estimator, save_models_dir / f"{model_id}_{zone}_h{h:02d}.joblib")
                y_pred = anc_va.to_numpy(dtype=float) + estimator.predict(X_val)

                preds_by_model[model_id] = y_pred
                if y_val_ref is None:
                    y_val_ref = y_val.to_numpy(dtype=float)
                    eval_origins_h = X_val.index

                frames.append(
                    pd.DataFrame({
                        "zone": zone,
                        "model_id": model_id,
                        "origin_time": eval_origins_h,
                        "target_time": eval_origins_h + pd.Timedelta(hours=h),
                        "horizon": h,
                        "y_true": y_val_ref,
                        "y_pred": y_pred,
                    })
                )

            assert eval_origins_h is not None and y_val_ref is not None
            if loss_mode == "hybrid_l1":
                ens_specs = (
                    (
                        "ens_hybrid_ridge_hgb_l1",
                        0.5 * preds_by_model["ridge_v3_base"] + 0.5 * preds_by_model["hgb_l1_v3_base"],
                    ),
                    (
                        "ens_hybrid_ridge_xgb_l1",
                        0.5 * preds_by_model["ridge_v3_base"] + 0.5 * preds_by_model["xgb_l1_v3_weather"],
                    ),
                    (
                        "ens_hybrid_3way",
                        (
                            preds_by_model["ridge_v3_base"]
                            + preds_by_model["hgb_l1_v3_base"]
                            + preds_by_model["xgb_l1_v3_weather"]
                        ) / 3.0,
                    ),
                )
            else:
                ens_specs = (
                    (
                        "ensemble_50_50",
                        0.5 * preds_by_model["ridge_v3_base"] + 0.5 * preds_by_model["xgboost_v3_weather"],
                    ),
                )

            for ens_id, ens_pred in ens_specs:
                frames.append(
                    pd.DataFrame({
                        "zone": zone,
                        "model_id": ens_id,
                        "origin_time": eval_origins_h,
                        "target_time": eval_origins_h + pd.Timedelta(hours=h),
                        "horizon": h,
                        "y_true": y_val_ref,
                        "y_pred": ens_pred,
                    })
                )

    return pd.concat(frames, ignore_index=True)


def _run_phase_a_cv_and_lock(
    df_hourly: pd.DataFrame,
    cv_splits,
    horizons: tuple[int, ...],
    zone_cache: dict[str, dict[tuple[str, int], dict[str, object]]],
    is_smoke: bool,
    ramadan_strategy: str = "S0_keep_all",
    loss_mode: str = "l2",
) -> tuple[pd.DataFrame, dict]:
    """Pha A: Chấm Peak Error & Stress-test trên 4 folds CV và khóa lựa chọn trước khi chạm Holdout."""
    print(
        f"=== PHA A [{ramadan_strategy} | {loss_mode}]: Đánh giá Peak & Stress-test 3 kịch bản trên 4-fold CV (Holdout khóa kín) ===",
        flush=True,
    )
    cv_pred_parts: list[pd.DataFrame] = []
    cv_masked_parts: list[pd.DataFrame] = []
    model_order = ALL_MODEL_ORDER_HYBRID_L1 if loss_mode == "hybrid_l1" else ALL_MODEL_ORDER

    for split in cv_splits:
        t_f = time.perf_counter()
        fold_preds = _fit_predict_window(
            df_hourly,
            split,
            horizons,
            zone_cache,
            ramadan_strategy=ramadan_strategy,
            loss_mode=loss_mode,
        )
        fold_preds["fold"] = split.name
        cv_pred_parts.append(fold_preds)

        # Quan trọng: ngưỡng Stress Q95/Q90 của từng fold CHỈ tính trên tập Train của chính fold đó!
        fold_thresholds = compute_train_ramp_thresholds(
            df_hourly, split.train_end, ZONE_COLS
        )
        fold_masked = attach_stress_masks(fold_preds, df_hourly, fold_thresholds)
        cv_masked_parts.append(fold_masked)
        print(f"  Xong Pha A [{split.name}] trong {time.perf_counter() - t_f:.1f}s", flush=True)

    cv_preds_all = pd.concat(cv_pred_parts, ignore_index=True)
    cv_masked_all = pd.concat(cv_masked_parts, ignore_index=True)

    # 1. Overall & By-zone metrics trên CV
    overall_rows: list[dict] = []
    zone_mapes: dict[tuple[str, str], float] = {}
    for (model_id, zone), sub in cv_preds_all.groupby(["model_id", "zone"]):
        m_z = compute_extended_metrics(sub["y_true"].to_numpy(), sub["y_pred"].to_numpy())
        zone_mapes[(str(model_id), str(zone))] = m_z["mape_percent"]

    for model_id in model_order:
        sub = cv_preds_all[cv_preds_all["model_id"] == model_id]
        m = compute_extended_metrics(sub["y_true"].to_numpy(), sub["y_pred"].to_numpy())
        beats_all = all(
            zone_mapes[(model_id, z)] < zone_mapes[("naive_24h", z)] for z in ZONE_COLS
        )
        overall_rows.append({
            "model_id": model_id,
            "cv_mae_overall": m["mae"],
            "cv_rmse_overall": m["rmse"],
            "cv_mape_overall": m["mape_percent"],
            "cv_mean_signed_error": m["mean_signed_error"],
            "cv_under_pred_pct": m["under_pred_pct"],
            "cv_mape_zone_1": zone_mapes[(model_id, "zone_1")],
            "cv_mape_zone_2": zone_mapes[(model_id, "zone_2")],
            "cv_mape_zone_3": zone_mapes[(model_id, "zone_3")],
            "beats_naive24_all_zones": beats_all,
        })

    sel_df = pd.DataFrame(overall_rows)

    # 2. Peak 24h trên CV (khi chạy đủ 24 horizons)
    if not is_smoke and len(horizons) == 24:
        cv_peak = compute_peak_24h_metrics(cv_preds_all)
        cv_peak_agg = (
            cv_peak.groupby("model_id", as_index=False)[
                ["peak_mae", "peak_mape_percent", "peak_timing_error_h"]
            ]
            .mean()
            .rename(columns={
                "peak_mae": "cv_peak_mae_overall",
                "peak_mape_percent": "cv_peak_mape_overall",
                "peak_timing_error_h": "cv_peak_timing_error_h",
            })
        )
        sel_df = sel_df.merge(cv_peak_agg, on="model_id", how="left")
    else:
        sel_df["cv_peak_mae_overall"] = np.nan
        sel_df["cv_peak_mape_overall"] = np.nan
        sel_df["cv_peak_timing_error_h"] = np.nan

    # 3. Stress-test 3 kịch bản trên CV (micro-averaged với ngưỡng train-only của từng fold)
    cv_stress = summarize_stress_scenarios(cv_masked_all)
    cv_stress_piv = (
        cv_stress.groupby(["model_id", "scenario"], as_index=False)["mape_percent"]
        .mean()
        .pivot(index="model_id", columns="scenario", values="mape_percent")
        .rename(columns={
            "type1_day_shift_gt8pct": "cv_stress_type1_mape",
            "type2_double_baseline_fail_gt8pct": "cv_stress_type2_mape",
            "type3a_ramp_up_ge_q95": "cv_stress_type3a_mape",
            "type3b_abs_ramp_ge_q90": "cv_stress_type3b_mape",
            "normal_non_stress": "cv_normal_non_stress_mape",
        })
        .reset_index()
    )
    sel_df = sel_df.merge(cv_stress_piv, on="model_id", how="left")
    sel_df = sel_df.sort_values("cv_mape_overall").reset_index(drop=True)

    # Quy tắc khóa lựa chọn mô hình trên CV (chỉ xét các ứng viên ML, không chọn baseline)
    ml_sel = sel_df[~sel_df["model_id"].isin(BASELINE_LAGS.keys())].copy()
    single_sel = ml_sel[~ml_sel["model_id"].isin(ENSEMBLE_IDS)].copy()

    def _apply_tiebreak_rule(cand_df: pd.DataFrame) -> pd.Series:
        ordered = cand_df.sort_values("cv_mape_overall").reset_index(drop=True)
        top = ordered.iloc[0]
        within_margin = ordered[
            ordered["cv_mape_overall"] <= float(top["cv_mape_overall"]) + 0.05
        ]
        # Nếu có mô hình đơn giản/nhanh hơn (ridge) hoặc RMSE thấp hơn rõ trong biên 0.05 pp
        if len(within_margin) > 1:
            return within_margin.sort_values(
                ["cv_rmse_overall", "cv_mape_overall"]
            ).iloc[0]
        return top

    best_single_row = _apply_tiebreak_rule(single_sel)
    primary_row = _apply_tiebreak_rule(ml_sel)
    primary_ens_name = "ens_hybrid_ridge_hgb_l1" if loss_mode == "hybrid_l1" else "ensemble_50_50"
    ens_row = ml_sel[ml_sel["model_id"] == primary_ens_name].iloc[0]

    locked = {
        "selection_phase": "Phase A - 4-fold Expanding CV (Holdout Locked)",
        "ramadan_strategy": ramadan_strategy,
        "loss_mode": loss_mode,
        "selection_rule": (
            "Lowest cv_mape_overall; if a candidate is within 0.05 pp MAPE "
            "and has strictly lower cv_rmse_overall, prefer the lower-RMSE candidate."
        ),
        "horizons": list(horizons),
        "selected_primary_model": str(primary_row["model_id"]),
        "best_single_model": str(best_single_row["model_id"]),
        "ensemble_model": primary_ens_name,
        "primary_cv_metrics": {
            k: (bool(v) if isinstance(v, (bool, np.bool_)) else (None if pd.isna(v) else float(v) if isinstance(v, (int, float, np.number)) else str(v)))
            for k, v in primary_row.items()
        },
        "best_single_cv_metrics": {
            k: (bool(v) if isinstance(v, (bool, np.bool_)) else (None if pd.isna(v) else float(v) if isinstance(v, (int, float, np.number)) else str(v)))
            for k, v in best_single_row.items()
        },
        "ensemble_cv_metrics": {
            k: (bool(v) if isinstance(v, (bool, np.bool_)) else (None if pd.isna(v) else float(v) if isinstance(v, (int, float, np.number)) else str(v)))
            for k, v in ens_row.items()
        },
    }
    return sel_df, locked


def _run_holdout_causality_check(
    df_hourly: pd.DataFrame,
    holdout_split,
    horizons: tuple[int, ...],
    zone_cache: dict[str, dict[tuple[str, int], dict[str, object]]],
    ramadan_strategy: str = "S0_keep_all",
    loss_mode: str = "l2",
) -> None:
    """Kiểm định bất biến tương lai 24/24 bước tại mốc giữa Holdout Test."""
    t_test = pd.Timestamp("2017-11-20 12:00:00")
    assert holdout_split.val_start <= t_test <= holdout_split.val_end

    df_mut = df_hourly.copy()
    df_mut.loc[df_mut.index > t_test, :] = -99999.0
    presets = get_v3_feature_presets()
    mut_banks = {
        (feat_set, fam): build_origin_feature_bank_v3(
            df_mut, "zone_1", presets[feat_set], fam
        )
        for feat_set in ("v3_base", "v3_weather")
        for fam in ("linear", "tree")
    }

    if loss_mode == "hybrid_l1":
        check_specs = (
            ("ridge", "v3_base", "linear"),
            ("hist_gbm_l1", "v3_base", "tree"),
            ("xgboost_l1", "v3_weather", "tree"),
        )
    else:
        check_specs = (
            ("ridge", "v3_weather", "linear"),
            ("xgboost", "v3_weather", "tree"),
        )

    z1_cache = zone_cache["zone_1"]
    for h in horizons:
        for model_name, feat_set, fam in check_specs:
            bundle = z1_cache[(feat_set, h)]
            y_all: pd.Series = bundle["y"]  # type: ignore[assignment]
            anchor_24: pd.Series = bundle["anchor_24"]  # type: ignore[assignment]
            tr_mask = np.asarray(
                (y_all.index >= holdout_split.train_start) & (y_all.index <= holdout_split.train_end),
                dtype=bool,
            )
            if ramadan_strategy != "S0_keep_all":
                tr_mask = tr_mask & ramadan_train_mask(y_all.index, h, ramadan_strategy)
            y_fit = y_all.iloc[tr_mask] - anchor_24.iloc[tr_mask]

            X_orig: pd.DataFrame = bundle[fam]  # type: ignore[assignment]
            est = build_model_v3(model_name, feature_names=list(X_orig.columns))
            est.fit(X_orig.iloc[tr_mask], y_fit)

            pred_orig = float(anchor_24.loc[t_test]) + float(
                est.predict(X_orig.loc[[t_test]])[0]
            )

            X_mut, _ = build_horizon_dataset_v3(
                df_mut,
                "zone_1",
                h,
                cfg_v3=presets[feat_set],
                model_family=fam,
                origin_bank=mut_banks[(feat_set, fam)],
            )
            anc_mut = float(df_mut["zone_1"].loc[t_test + pd.Timedelta(hours=h - 24)])
            pred_mut = anc_mut + float(est.predict(X_mut.loc[[t_test]])[0])

            assert np.allclose(pred_orig, pred_mut, rtol=1e-12, atol=1e-12), (
                f"RÒ RỈ TƯƠNG LAI trên Holdout ({model_name} | h={h})!"
            )

    print(
        f"Causality Check {len(horizons)}/{len(horizons)} "
        f"({', '.join(m for m, _, _ in check_specs)}): PASSED!",
        flush=True,
    )


def _plot_holdout_overall_by_zone(
    by_zone_df: pd.DataFrame,
    overall_df: pd.DataFrame,
    out_path: Path,
    model_order: tuple[str, ...] = ALL_MODEL_ORDER,
) -> None:
    """Biểu đồ 1: Holdout MAPE theo từng Zone và Overall."""
    categories = [*ZONE_COLS, "Overall"]
    x = np.arange(len(categories))
    width = 0.78 / len(model_order)

    fig, ax = plt.subplots(figsize=(14.5, 5.8))
    for idx, model_id in enumerate(model_order):
        vals = [
            float(
                by_zone_df[
                    (by_zone_df["model_id"] == model_id) & (by_zone_df["zone"] == z)
                ]["mape_percent"].iloc[0]
            )
            for z in ZONE_COLS
        ] + [
            float(overall_df[overall_df["model_id"] == model_id]["mape_percent"].iloc[0])
        ]
        offset = (idx - (len(model_order) - 1) / 2.0) * width
        bars = ax.bar(
            x + offset,
            vals,
            width,
            label=model_id,
            color=MODEL_COLORS[model_id],
            alpha=0.88,
        )
        for bar in bars:
            hv = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                hv + 0.1,
                f"{hv:.2f}",
                ha="center",
                va="bottom",
                fontsize=6.5,
                rotation=90,
            )

    ax.set_xticks(x)
    ax.set_xticklabels(categories, fontsize=10, fontweight="bold")
    ax.set_ylabel("Holdout MAPE (%)")
    ax.set_ylim(0, float(by_zone_df["mape_percent"].max()) * 1.18)
    ax.set_title("Holdout Test (60 Days): Overall & Per-Zone MAPE", fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=4, fontsize=8.2)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_holdout_mape_by_horizon(
    by_horizon_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
    model_order: tuple[str, ...] = ALL_MODEL_ORDER,
) -> None:
    """Biểu đồ 2: Đường cong Holdout MAPE theo horizon h=1..24."""
    fig, ax = plt.subplots(figsize=(12, 5.2))
    for model_id in model_order:
        if model_id == "naive_168h":
            continue
        sub = (
            by_horizon_df[by_horizon_df["model_id"] == model_id]
            .set_index("horizon")["mape_percent"]
            .reindex(horizons)
        )
        ls = "--" if model_id == "naive_24h" else "-"
        lw = 2.4 if model_id in ("ensemble_50_50", "ens_hybrid_ridge_hgb_l1") else 1.8
        ax.plot(
            list(horizons),
            sub.to_numpy(),
            marker="o",
            markersize=3.5,
            linewidth=lw,
            linestyle=ls,
            color=MODEL_COLORS[model_id],
            label=model_id,
        )

    ax.set_xticks(list(horizons))
    ax.set_xlabel("Forecast Horizon h (hours ahead)")
    ax.set_ylabel("Holdout MAPE (%) across 3 Zones")
    ax.set_title("Holdout Test: MAPE Trajectory by Forecast Horizon", fontsize=12, fontweight="bold")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_holdout_peak_and_bias(
    peak_df: pd.DataFrame,
    horizons: tuple[int, ...],
    out_path: Path,
    model_order: tuple[str, ...] = ALL_MODEL_ORDER,
) -> None:
    """Biểu đồ 3: Peak MAE & Peak Signed Error so trực diện với naive_24h."""
    models_plot = [m for m in model_order if m != "naive_168h"]
    if peak_df.empty or len(horizons) != 24:
        fig, ax = plt.subplots(figsize=(8, 3.5))
        ax.text(
            0.5,
            0.5,
            "Smoke mode (4 horizons): Peak 24h requires full 24 horizons.",
            ha="center",
            va="center",
            fontsize=11,
        )
        ax.axis("off")
        plt.tight_layout()
        plt.savefig(out_path, dpi=150)
        plt.close(fig)
        return

    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.2))
    x = np.arange(len(ZONE_COLS))
    width = 0.78 / len(models_plot)

    for ax, metric_col, title, ylabel in (
        (axes[0], "peak_mae", "24h Peak Load MAE vs naive_24h", "Peak MAE (kW / unit)"),
        (axes[1], "peak_signed_error", "24h Peak Mean Signed Error (Bias)", "Mean (y_pred[h*] - y_true[h*])"),
    ):
        for idx, model_id in enumerate(models_plot):
            vals = [
                float(
                    peak_df[
                        (peak_df["model_id"] == model_id) & (peak_df["zone"] == z)
                    ][metric_col].iloc[0]
                )
                for z in ZONE_COLS
            ]
            offset = (idx - (len(models_plot) - 1) / 2.0) * width
            bars = ax.bar(
                x + offset,
                vals,
                width,
                label=model_id,
                color=MODEL_COLORS[model_id],
                alpha=0.88,
            )
            for bar in bars:
                hv = bar.get_height()
                va = "bottom" if hv >= 0 else "top"
                pad = 25 if hv >= 0 else -25
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    hv + pad,
                    f"{hv:.0f}",
                    ha="center",
                    va=va,
                    fontsize=6.5,
                    rotation=90,
                )

        if metric_col == "peak_signed_error":
            ax.axhline(0.0, color="black", linewidth=0.9)
        ax.set_xticks(x)
        ax.set_xticklabels(ZONE_COLS, fontsize=10, fontweight="bold")
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(fontsize=7.5)

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_holdout_stress_test(
    stress_df: pd.DataFrame,
    out_path: Path,
    model_order: tuple[str, ...] = ALL_MODEL_ORDER,
) -> None:
    """Biểu đồ 4: Stress-test 3 kịch bản (trung bình 3 Zones) so với ngày bình thường."""
    scen_labels = {
        "normal_non_stress": "Normal\n(Non-stress)",
        "type1_day_shift_gt8pct": "Type 1\n(|Δ24h|>8%)",
        "type2_double_baseline_fail_gt8pct": "Type 2\n(Double >8%)",
        "type3a_ramp_up_ge_q95": "Type 3a\n(Ramp >=Q95)",
        "type3b_abs_ramp_ge_q90": "Type 3b\n(|Ramp|>=Q90)",
    }
    models_plot = [m for m in model_order if m != "naive_168h"]
    agg = (
        stress_df.groupby(["scenario", "model_id"], as_index=False)["mape_percent"]
        .mean()
    )

    scens = [
        "normal_non_stress",
        "type1_day_shift_gt8pct",
        "type2_double_baseline_fail_gt8pct",
        "type3a_ramp_up_ge_q95",
        "type3b_abs_ramp_ge_q90",
    ]
    x = np.arange(len(scens))
    width = 0.78 / len(models_plot)

    fig, ax = plt.subplots(figsize=(14.5, 5.6))
    for idx, model_id in enumerate(models_plot):
        vals = []
        for s in scens:
            sub = agg[(agg["scenario"] == s) & (agg["model_id"] == model_id)]
            vals.append(float(sub["mape_percent"].iloc[0]) if not sub.empty else 0.0)
        offset = (idx - (len(models_plot) - 1) / 2.0) * width
        bars = ax.bar(
            x + offset,
            vals,
            width,
            label=model_id,
            color=MODEL_COLORS[model_id],
            alpha=0.88,
        )
        for bar in bars:
            hv = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                hv + 0.12,
                f"{hv:.2f}",
                ha="center",
                va="bottom",
                fontsize=6.5,
                rotation=90,
            )

    ax.set_xticks(x)
    ax.set_xticklabels([scen_labels[s] for s in scens], fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Mean Holdout MAPE (%) across 3 Zones")
    ax.set_ylim(0, float(agg["mape_percent"].max()) * 1.18)
    ax.set_title("Holdout Stress-Test (3 Shock Scenarios vs Normal Hours, Train-Only Quantiles)", fontsize=12, fontweight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=3, fontsize=8.2)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _build_holdout_summary_md(
    holdout_split,
    locked: dict,
    overall_df: pd.DataFrame,
    by_zone_df: pd.DataFrame,
    peak_df: pd.DataFrame,
    stress_df: pd.DataFrame,
    thresholds: dict[str, dict[str, float]],
    is_smoke: bool,
) -> str:
    """Sinh báo cáo tự động holdout_summary.md."""
    lines: list[str] = [
        "# Báo cáo Bước 5: Chốt mô hình trên CV & Kiểm thử độc lập Holdout Test",
        "",
        f"- **Chế độ chạy:** `{'SMOKE (4 horizons)' if is_smoke else 'FULL (24 horizons)'}`",
        f"- **Chiến lược Ramadan:** `{locked.get('ramadan_strategy', 'S0_keep_all')}`",
        f"- **Chế độ hàm mất mát:** `{locked.get('loss_mode', 'l2')}`",
        f"- **Khoảng Train cuối cùng:** `{holdout_split.train_start}` → `{holdout_split.train_end}`",
        f"- **Embargo / Gap:** `{int((holdout_split.val_start - holdout_split.train_end).total_seconds() // 3600)}h`",
        f"- **Khoảng Holdout Test (60 ngày cuối):** `{holdout_split.val_start}` → `{holdout_split.val_end}`",
        "",
        "## 1. Lựa chọn đã khóa ở Pha A (trên 4-fold CV, trước khi mở Holdout)",
        "",
        f"- **Mô hình chính được khóa (`selected_primary_model`):** `{locked['selected_primary_model']}`",
        f"- **Mô hình đơn tốt nhất (`best_single_model`):** `{locked['best_single_model']}`",
        f"- **Ensemble đối chứng:** `{locked['ensemble_model']}`",
        f"- **Quy tắc chọn:** {locked['selection_rule']}",
        "",
        "## 2. Kết quả tổng thể trên Holdout Test (Trung bình 3 Zones)",
        "",
        "| Model | MAE | RMSE | MAPE (%) | Chênh với `naive_24h` | Mean Signed Error | Under-pred (%) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in overall_df.iterrows():
        lines.append(
            f"| `{r['model_id']}` | {r['mae']:.2f} | {r['rmse']:.2f} | {r['mape_percent']:.3f}% "
            f"| {r['delta_vs_naive24_pp']:+.3f} pp | {r['mean_signed_error']:+.2f} | {r['under_pred_pct']:.1f}% |"
        )

    lines.extend([
        "",
        "## 3. Chi tiết Holdout MAPE (%) theo từng Zone",
        "",
        "| Model | `zone_1` | `zone_2` | `zone_3` |",
        "|---|---:|---:|---:|",
    ])
    piv_z = by_zone_df.pivot(index="model_id", columns="zone", values="mape_percent")
    for model_id in overall_df["model_id"]:
        lines.append(
            f"| `{model_id}` | {piv_z.loc[model_id, 'zone_1']:.3f}% | {piv_z.loc[model_id, 'zone_2']:.3f}% | {piv_z.loc[model_id, 'zone_3']:.3f}% |"
        )

    lines.extend(["", "## 4. Peak Error 24h trên Holdout Test (Đối chứng trực diện với `naive_24h`)", ""])
    if peak_df.empty:
        lines.append("*Bỏ qua trong chế độ `--smoke` (cần đủ 24 horizons liên tiếp).*")
    else:
        pk_agg = (
            peak_df.groupby("model_id", as_index=False)[
                [
                    "peak_mae",
                    "peak_mape_percent",
                    "peak_signed_error",
                    "peak_under_pred_pct",
                    "peak_timing_error_h",
                    "delta_peak_mae_vs_naive24",
                    "delta_peak_timing_vs_naive24",
                ]
            ]
            .mean()
            .sort_values("peak_mae")
        )
        lines.append("| Model | Peak MAE | Δ Peak MAE vs `naive_24h` | Peak MAPE | Peak Bias | Under-pred (%) | Timing Error (h) | Δ Timing vs `naive_24h` |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
        for _, r in pk_agg.iterrows():
            lines.append(
                f"| `{r['model_id']}` | {r['peak_mae']:.2f} | {r['delta_peak_mae_vs_naive24']:+.2f} "
                f"| {r['peak_mape_percent']:.3f}% | {r['peak_signed_error']:+.2f} | {r['peak_under_pred_pct']:.1f}% "
                f"| {r['peak_timing_error_h']:.2f}h | {r['delta_peak_timing_vs_naive24']:+.2f}h |"
            )

    lines.extend([
        "",
        "## 5. Stress-test 3 kịch bản trên Holdout Test (Ngưỡng Q95/Q90 chỉ tính trên Train)",
        "",
        "**Ngưỡng Ramp 1h từ tập Train (`<= 2017-10-29 23:00`):**",
    ])
    for z in ZONE_COLS:
        lines.append(
            f"- `{z}`: `Q95_pos_ramp = {thresholds[z]['q95_pos_ramp']:.2f}`, "
            f"`Q90_abs_ramp = {thresholds[z]['q90_abs_ramp']:.2f}`"
        )

    lines.append("")
    st_agg = (
        stress_df.groupby(["model_id", "scenario"], as_index=False)["mape_percent"]
        .mean()
        .pivot(index="model_id", columns="scenario", values="mape_percent")
        .reindex(overall_df["model_id"])
    )
    lines.append("| Model | Normal | Type 1 (>8%) | Type 2 (Double >8%) | Type 3a (Ramp >=Q95) | Type 3b (|Ramp|>=Q90) |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for model_id, r in st_agg.iterrows():
        vals = [
            f"{r[c]:.3f}%" if c in st_agg.columns and pd.notna(r[c]) else "N/A"
            for c in (
                "normal_non_stress",
                "type1_day_shift_gt8pct",
                "type2_double_baseline_fail_gt8pct",
                "type3a_ramp_up_ge_q95",
                "type3b_abs_ramp_ge_q90",
            )
        ]
        lines.append(f"| `{model_id}` | {' | '.join(vals)} |")

    # Cờ cảnh báo cỡ mẫu nhỏ theo zone x scenario
    small_notes = stress_df[stress_df["small_sample_warning"]][
        ["zone", "scenario", "n_target_hours"]
    ].drop_duplicates()
    if not small_notes.empty:
        lines.extend(["", "**Cảnh báo cỡ mẫu nhỏ (`n_target_hours < 20`):**"])
        for _, r in small_notes.iterrows():
            lines.append(
                f"- `{r['zone']} | {r['scenario']}`: chỉ có `{int(r['n_target_hours'])}` giờ đích"
            )

    return "\n".join(lines) + "\n"


def _verify_saved_models(
    save_models_dir: Path,
    zone_cache: dict[str, dict[tuple[str, int], dict[str, object]]],
    holdout_preds: pd.DataFrame,
    horizons: tuple[int, ...],
    loss_mode: str = "l2",
) -> float:
    """Nạp lại toàn bộ file .joblib từ đĩa tại mốc kiểm tra 2017-11-20 12:00 và kiểm sai số < 1e-10."""
    save_ids = SAVE_MODEL_IDS_HYBRID if loss_mode == "hybrid_l1" else SAVE_MODEL_IDS_L2
    joblib_files = sorted(save_models_dir.glob("*.joblib"))
    expected_files = len(save_ids) * len(ZONE_COLS) * len(horizons)
    assert len(joblib_files) == expected_files, (
        f"Kỳ vọng {expected_files} file .joblib, thực tế {len(joblib_files)}"
    )

    t_verify = pd.Timestamp("2017-11-20 12:00:00")
    ref_df = holdout_preds[holdout_preds["origin_time"] == t_verify].set_index(
        ["zone", "model_id", "horizon"]
    )["y_pred"]

    if loss_mode == "hybrid_l1":
        cand_spec = {
            "ridge_v3_base": ("v3_base", "linear"),
            "hgb_l1_v3_base": ("v3_base", "tree"),
        }
        ens_name = "ens_hybrid_ridge_hgb_l1"
        comp_a, comp_b = "ridge_v3_base", "hgb_l1_v3_base"
    else:
        cand_spec = {
            "ridge_v3_base": ("v3_base", "linear"),
            "xgboost_v3_weather": ("v3_weather", "tree"),
        }
        ens_name = "ensemble_50_50"
        comp_a, comp_b = "ridge_v3_base", "xgboost_v3_weather"

    max_abs_diff = 0.0
    for zone in ZONE_COLS:
        z_cache = zone_cache[zone]
        for h in horizons:
            reloaded_preds: dict[str, float] = {}
            for model_id, (feat_set, fam) in cand_spec.items():
                bundle = z_cache[(feat_set, h)]
                X_row = bundle[fam].loc[[t_verify]]  # type: ignore[union-attr]
                anc = float(bundle["anchor_24"].loc[t_verify])  # type: ignore[union-attr]
                est = joblib.load(save_models_dir / f"{model_id}_{zone}_h{h:02d}.joblib")
                pred = anc + float(est.predict(X_row)[0])
                reloaded_preds[model_id] = pred
                max_abs_diff = max(max_abs_diff, abs(pred - float(ref_df.loc[(zone, model_id, h)])))

            ens_pred = 0.5 * reloaded_preds[comp_a] + 0.5 * reloaded_preds[comp_b]
            max_abs_diff = max(
                max_abs_diff,
                abs(ens_pred - float(ref_df.loc[(zone, ens_name, h)])),
            )

    assert max_abs_diff < 1e-10, f"Sai số nạp lại .joblib vượt ngưỡng 1e-10: {max_abs_diff}"
    print(
        f"Model reload verification ({expected_files} joblib files): PASSED! "
        f"(max_abs_diff={max_abs_diff:.2e})",
        flush=True,
    )
    return max_abs_diff


def _extract_milestone_row(
    label: str,
    model_id: str,
    ov_df: pd.DataFrame,
    z_df: pd.DataFrame,
    pk_df: pd.DataFrame,
    st_df: pd.DataFrame,
) -> dict:
    """Trích 1 dòng tổng hợp đủ Overall, Zone, Peak và Stress-test cho bảng 3 mốc."""
    r_ov = ov_df[ov_df["model_id"] == model_id].iloc[0]
    z_piv = z_df[z_df["model_id"] == model_id].set_index("zone")["mape_percent"]
    st_piv = (
        st_df[st_df["model_id"] == model_id]
        .groupby("scenario")["mape_percent"]
        .mean()
    )

    row: dict[str, object] = {
        "milestone": label,
        "model_id": model_id,
        "mae": float(r_ov["mae"]),
        "rmse": float(r_ov["rmse"]),
        "mape_percent": float(r_ov["mape_percent"]),
        "delta_vs_naive24_pp": float(r_ov["delta_vs_naive24_pp"]),
        "zone_1_mape": float(z_piv.loc["zone_1"]),
        "zone_2_mape": float(z_piv.loc["zone_2"]),
        "zone_3_mape": float(z_piv.loc["zone_3"]),
    }

    if not pk_df.empty and model_id in set(pk_df["model_id"]):
        pk_m = pk_df[pk_df["model_id"] == model_id]
        row["peak_mae"] = float(pk_m["peak_mae"].mean())
        row["peak_timing_error_h"] = float(pk_m["peak_timing_error_h"].mean())
    else:
        row["peak_mae"] = np.nan
        row["peak_timing_error_h"] = np.nan

    for scen, col_name in (
        ("normal_non_stress", "stress_normal_mape"),
        ("type1_day_shift_gt8pct", "stress_type1_mape"),
        ("type2_double_baseline_fail_gt8pct", "stress_type2_mape"),
        ("type3a_ramp_up_ge_q95", "stress_type3a_mape"),
        ("type3b_abs_ramp_ge_q90", "stress_type3b_mape"),
    ):
        row[col_name] = float(st_piv.loc[scen]) if scen in st_piv.index else np.nan
    return row


def _build_3milestones_comparison(
    outputs_root: Path,
    is_smoke: bool,
    cur_overall_df: pd.DataFrame,
    cur_zone_df: pd.DataFrame,
    cur_peak_df: pd.DataFrame,
    cur_stress_df: pd.DataFrame,
) -> pd.DataFrame | None:
    """Ghép bảng đối chứng 3 mốc tiến hóa: S0-L2 -> S2-L2 -> S2-Hybrid-L1."""
    s0_dir = outputs_root / ("holdout_v3_smoke" if is_smoke else "holdout_v3")
    s2_dir = outputs_root / ("holdout_v3_ramadan_s2_smoke" if is_smoke else "holdout_v3_ramadan_s2")
    required = [
        s0_dir / "holdout_overall_metrics.csv",
        s0_dir / "holdout_by_zone_metrics.csv",
        s0_dir / "holdout_stress_test.csv",
        s2_dir / "holdout_overall_metrics.csv",
        s2_dir / "holdout_by_zone_metrics.csv",
        s2_dir / "holdout_stress_test.csv",
    ]
    if not all(p.exists() for p in required):
        return None

    def _read_pk(d: Path) -> pd.DataFrame:
        p = d / "holdout_peak_metrics.csv"
        return pd.read_csv(p) if p.exists() else pd.DataFrame()

    s0_ov, s0_z, s0_pk, s0_st = (
        pd.read_csv(s0_dir / "holdout_overall_metrics.csv"),
        pd.read_csv(s0_dir / "holdout_by_zone_metrics.csv"),
        _read_pk(s0_dir),
        pd.read_csv(s0_dir / "holdout_stress_test.csv"),
    )
    s2_ov, s2_z, s2_pk, s2_st = (
        pd.read_csv(s2_dir / "holdout_overall_metrics.csv"),
        pd.read_csv(s2_dir / "holdout_by_zone_metrics.csv"),
        _read_pk(s2_dir),
        pd.read_csv(s2_dir / "holdout_stress_test.csv"),
    )

    rows = [
        _extract_milestone_row("Baseline", "naive_24h", s0_ov, s0_z, s0_pk, s0_st),
        _extract_milestone_row("Milestone 1 (S0-L2)", "ensemble_50_50", s0_ov, s0_z, s0_pk, s0_st),
        _extract_milestone_row("Milestone 2 (S2-L2)", "ensemble_50_50", s2_ov, s2_z, s2_pk, s2_st),
        _extract_milestone_row("Milestone 3 (S2-Hybrid-L1)", "ens_hybrid_ridge_hgb_l1", cur_overall_df, cur_zone_df, cur_peak_df, cur_stress_df),
        _extract_milestone_row("Milestone 3 (S2-Hybrid-L1)", "ens_hybrid_3way", cur_overall_df, cur_zone_df, cur_peak_df, cur_stress_df),
        _extract_milestone_row("Milestone 3 (S2-Hybrid-L1)", "ens_hybrid_ridge_xgb_l1", cur_overall_df, cur_zone_df, cur_peak_df, cur_stress_df),
    ]
    return pd.DataFrame(rows)


def _build_s0_vs_strategy_comparison(
    s0_dir: Path,
    ramadan_strategy: str,
    overall_df: pd.DataFrame,
    by_zone_df: pd.DataFrame,
    peak_df: pd.DataFrame,
) -> pd.DataFrame | None:
    """Ghép đối chứng Holdout giữa bản gốc S0_keep_all và chiến lược Ramadan mới."""
    s0_ov_path = s0_dir / "holdout_overall_metrics.csv"
    s0_z_path = s0_dir / "holdout_by_zone_metrics.csv"
    if not (s0_ov_path.exists() and s0_z_path.exists()):
        return None

    s0_ov = pd.read_csv(s0_ov_path)
    s0_z = pd.read_csv(s0_z_path).pivot(
        index="model_id", columns="zone", values="mape_percent"
    )
    cur_z = by_zone_df.pivot(index="model_id", columns="zone", values="mape_percent")

    s0_pk_path = s0_dir / "holdout_peak_metrics.csv"
    has_peak = (not peak_df.empty) and s0_pk_path.exists()
    if has_peak:
        s0_pk_df = pd.read_csv(s0_pk_path)
        has_peak = not s0_pk_df.empty
        if has_peak:
            s0_pk = s0_pk_df.groupby("model_id")["peak_mae"].mean()
            cur_pk = peak_df.groupby("model_id")["peak_mae"].mean()

    merged = s0_ov[["model_id", "mae", "rmse", "mape_percent"]].merge(
        overall_df[["model_id", "mae", "rmse", "mape_percent"]],
        on="model_id",
        suffixes=("_s0", "_new"),
    )
    merged["strategy_new"] = ramadan_strategy
    merged["delta_mae"] = merged["mae_new"] - merged["mae_s0"]
    merged["delta_rmse"] = merged["rmse_new"] - merged["rmse_s0"]
    merged["delta_mape_pp"] = merged["mape_percent_new"] - merged["mape_percent_s0"]

    for z in ZONE_COLS:
        merged[f"{z}_mape_s0"] = merged["model_id"].map(s0_z[z])
        merged[f"{z}_mape_new"] = merged["model_id"].map(cur_z[z])
        merged[f"delta_{z}_pp"] = merged[f"{z}_mape_new"] - merged[f"{z}_mape_s0"]

    if has_peak:
        merged["peak_mae_s0"] = merged["model_id"].map(s0_pk)
        merged["peak_mae_new"] = merged["model_id"].map(cur_pk)
        merged["delta_peak_mae"] = merged["peak_mae_new"] - merged["peak_mae_s0"]

    return merged.sort_values("mape_percent_new").reset_index(drop=True)


def run_step5(
    is_smoke: bool = False,
    ramadan_strategy: str = "S0_keep_all",
    save_models: bool = False,
    loss_mode: str = "l2",
) -> Path:
    """Chạy trọn vẹn Pha A (CV Lock) và Pha B (Holdout Test)."""
    assert ramadan_strategy in RAMADAN_STRATEGY_CHOICES, (
        f"ramadan_strategy không hợp lệ: {ramadan_strategy}"
    )
    assert loss_mode in LOSS_MODE_CHOICES, f"loss_mode không hợp lệ: {loss_mode}"

    t_start = time.perf_counter()
    horizons = SMOKE_HORIZONS if is_smoke else FULL_HORIZONS
    outputs_root = ROOT_DIR / "tetouan_3zones" / "outputs"
    base_folder = OUT_DIR_MAP[ramadan_strategy]
    if loss_mode == "hybrid_l1":
        base_folder = f"{base_folder}_hybrid_l1"
    out_dir = outputs_root / (f"{base_folder}_smoke" if is_smoke else base_folder)
    out_dir.mkdir(parents=True, exist_ok=True)
    save_models_dir = (out_dir / "saved_models") if (save_models and not is_smoke) else None
    model_order = ALL_MODEL_ORDER_HYBRID_L1 if loss_mode == "hybrid_l1" else ALL_MODEL_ORDER

    df_hourly = pd.read_parquet(outputs_root / "hourly_clean.parquet")
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(
        df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24
    )
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    print("Đang chuẩn bị đặc trưng v3 cho 3 Zones...", flush=True)
    zone_cache = {
        zone: _prepare_zone_horizon_frames(df_hourly, zone, horizons)
        for zone in ZONE_COLS
    }

    # --- PHA A ---
    cv_sel_df, locked = _run_phase_a_cv_and_lock(
        df_hourly,
        cv_splits,
        horizons,
        zone_cache,
        is_smoke=is_smoke,
        ramadan_strategy=ramadan_strategy,
        loss_mode=loss_mode,
    )
    cv_sel_path = out_dir / "cv_stress_and_peak_selection.csv"
    cv_sel_df.to_csv(cv_sel_path, index=False)

    locked_path = out_dir / "model_selection_locked.json"
    locked_path.write_text(json.dumps(locked, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Đã khóa lựa chọn CV tại: {locked_path} -> primary={locked['selected_primary_model']}", flush=True)

    # --- PHA B ---
    print(f"=== PHA B [{ramadan_strategy} | {loss_mode}]: Chấm 1 lần duy nhất trên Holdout Test 60 ngày cuối ===", flush=True)
    _run_holdout_causality_check(
        df_hourly,
        holdout_split,
        horizons,
        zone_cache,
        ramadan_strategy=ramadan_strategy,
        loss_mode=loss_mode,
    )

    holdout_preds = _fit_predict_window(
        df_hourly,
        holdout_split,
        horizons,
        zone_cache,
        ramadan_strategy=ramadan_strategy,
        save_models_dir=save_models_dir,
        loss_mode=loss_mode,
    )
    if save_models_dir is not None:
        _verify_saved_models(
            save_models_dir, zone_cache, holdout_preds, horizons, loss_mode=loss_mode
        )
    assert not holdout_preds.isna().any().any(), "test_predictions có NaN!"
    expected_per_zm = 1440 * len(horizons)
    counts = holdout_preds.groupby(["zone", "model_id"]).size()
    assert (counts == expected_per_zm).all(), (
        f"Số cặp Holdout không khớp kỳ vọng {expected_per_zm}: {counts.to_dict()}"
    )

    parquet_path = out_dir / "test_predictions.parquet"
    holdout_preds.to_parquet(parquet_path, index=False)

    # Bảng overall & by_zone & by_horizon
    overall_rows: list[dict] = []
    for model_id, sub in holdout_preds.groupby("model_id", sort=False):
        m = compute_extended_metrics(sub["y_true"].to_numpy(), sub["y_pred"].to_numpy())
        overall_rows.append({"model_id": str(model_id), "n_pairs": int(len(sub)), **m})
    overall_df = pd.DataFrame(overall_rows).sort_values("mape_percent").reset_index(drop=True)
    naive24_holdout = float(
        overall_df.loc[overall_df["model_id"] == "naive_24h", "mape_percent"].iloc[0]
    )
    overall_df["delta_vs_naive24_pp"] = overall_df["mape_percent"] - naive24_holdout
    overall_path = out_dir / "holdout_overall_metrics.csv"
    overall_df.to_csv(overall_path, index=False)

    zone_rows: list[dict] = []
    for (zone, model_id), sub in holdout_preds.groupby(["zone", "model_id"], sort=False):
        m = compute_extended_metrics(sub["y_true"].to_numpy(), sub["y_pred"].to_numpy())
        zone_rows.append({"zone": str(zone), "model_id": str(model_id), "n_pairs": int(len(sub)), **m})
    by_zone_df = pd.DataFrame(zone_rows).sort_values(["zone", "mape_percent"]).reset_index(drop=True)
    by_zone_path = out_dir / "holdout_by_zone_metrics.csv"
    by_zone_df.to_csv(by_zone_path, index=False)

    horizon_rows: list[dict] = []
    for (horizon, model_id), sub in holdout_preds.groupby(["horizon", "model_id"], sort=False):
        m = compute_extended_metrics(sub["y_true"].to_numpy(), sub["y_pred"].to_numpy())
        horizon_rows.append({"horizon": int(horizon), "model_id": str(model_id), **m})
    by_horizon_df = pd.DataFrame(horizon_rows).sort_values(["horizon", "mape_percent"]).reset_index(drop=True)
    by_horizon_path = out_dir / "holdout_by_horizon.csv"
    by_horizon_df.to_csv(by_horizon_path, index=False)

    # Peak 24h trên Holdout (kèm delta so với naive_24h)
    peak_df = compute_peak_24h_metrics(holdout_preds)
    if not peak_df.empty:
        assert (peak_df["n_windows"] == 1440).all(), "Peak windows không đủ 1.440 cửa sổ/zone!"
        naive_pk = peak_df[peak_df["model_id"] == "naive_24h"][
            ["zone", "peak_mae", "peak_timing_error_h"]
        ].rename(columns={
            "peak_mae": "_naive_peak_mae",
            "peak_timing_error_h": "_naive_peak_timing",
        })
        peak_df = peak_df.merge(naive_pk, on="zone", how="left")
        peak_df["delta_peak_mae_vs_naive24"] = peak_df["peak_mae"] - peak_df["_naive_peak_mae"]
        peak_df["delta_peak_timing_vs_naive24"] = (
            peak_df["peak_timing_error_h"] - peak_df["_naive_peak_timing"]
        )
        peak_df = peak_df.drop(columns=["_naive_peak_mae", "_naive_peak_timing"])
    peak_path = out_dir / "holdout_peak_metrics.csv"
    peak_df.to_csv(peak_path, index=False)

    # Stress-test 3 kịch bản (ngưỡng Q95/Q90 tính thuần túy trên Train <= holdout_split.train_end)
    holdout_thresholds = compute_train_ramp_thresholds(
        df_hourly, holdout_split.train_end, ZONE_COLS
    )
    stress_df = evaluate_stress_scenarios(holdout_preds, df_hourly, holdout_thresholds)
    stress_path = out_dir / "holdout_stress_test.csv"
    stress_df.to_csv(stress_path, index=False)

    # 4 biểu đồ PNG
    png_paths = [
        out_dir / "01_holdout_overall_by_zone.png",
        out_dir / "02_holdout_mape_by_horizon.png",
        out_dir / "03_holdout_peak_and_bias.png",
        out_dir / "04_holdout_stress_test_3types.png",
    ]
    _plot_holdout_overall_by_zone(by_zone_df, overall_df, png_paths[0], model_order=model_order)
    _plot_holdout_mape_by_horizon(by_horizon_df, horizons, png_paths[1], model_order=model_order)
    _plot_holdout_peak_and_bias(peak_df, horizons, png_paths[2], model_order=model_order)
    _plot_holdout_stress_test(stress_df, png_paths[3], model_order=model_order)

    # Báo cáo tóm tắt
    summary_md = out_dir / "holdout_summary.md"
    summary_md.write_text(
        _build_holdout_summary_md(
            holdout_split,
            locked,
            overall_df,
            by_zone_df,
            peak_df,
            stress_df,
            holdout_thresholds,
            is_smoke=is_smoke,
        ),
        encoding="utf-8",
    )

    expected_outputs = [
        cv_sel_path,
        locked_path,
        parquet_path,
        overall_path,
        by_zone_path,
        by_horizon_path,
        peak_path,
        stress_path,
        *png_paths,
        summary_md,
    ]
    for p in expected_outputs:
        assert p.exists() and p.stat().st_size > 0, f"Thiếu hoặc rỗng file: {p}"

    if loss_mode == "hybrid_l1":
        milestones_df = _build_3milestones_comparison(
            outputs_root, is_smoke, overall_df, by_zone_df, peak_df, stress_df
        )
        if milestones_df is not None:
            m_path = out_dir / "holdout_3milestones_comparison.csv"
            milestones_df.to_csv(m_path, index=False)
            print(f"\nĐã xuất bảng đối chứng 3 mốc tiến hóa: {m_path}")
    elif ramadan_strategy != "S0_keep_all":
        s0_dir = outputs_root / ("holdout_v3_smoke" if is_smoke else "holdout_v3")
        cmp_df = _build_s0_vs_strategy_comparison(
            s0_dir, ramadan_strategy, overall_df, by_zone_df, peak_df
        )
        if cmp_df is not None:
            cmp_path = out_dir / "holdout_s0_vs_s2_comparison.csv"
            cmp_df.to_csv(cmp_path, index=False)
            print(f"\nĐã xuất bảng đối chứng S0 vs {ramadan_strategy}: {cmp_path}")

    print(f"\nHoàn tất Bước 5 [{ramadan_strategy} | {loss_mode}] trong {time.perf_counter() - t_start:.1f}s! Lưu tại: {out_dir}")
    print("\n=== HOLDOUT TEST OVERALL ===")
    print(overall_df.to_string(index=False))
    return summary_md


def main() -> None:
    parser = argparse.ArgumentParser(description="Chạy Bước 5: CV Lock & Holdout Test")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Chạy nhanh 4 horizons (1, 6, 12, 24) và xuất ra thư mục _smoke/",
    )
    parser.add_argument(
        "--ramadan-strategy",
        choices=RAMADAN_STRATEGY_CHOICES,
        default="S0_keep_all",
        help="Chiến lược xử lý sự kiện Ramadan chỉ áp dụng trên tập Train.",
    )
    parser.add_argument(
        "--loss-mode",
        choices=LOSS_MODE_CHOICES,
        default="l2",
        help="Chế độ hàm mất mát ('l2' mặc định hoặc 'hybrid_l1' cho Ridge L2 + Tree L1).",
    )
    parser.add_argument(
        "--save-models",
        action="store_true",
        help="Lưu 144 mô hình .joblib và kiểm chứng nạp lại (chỉ bản full).",
    )
    args = parser.parse_args()
    run_step5(
        is_smoke=args.smoke,
        ramadan_strategy=args.ramadan_strategy,
        save_models=args.save_models,
        loss_mode=args.loss_mode,
    )


if __name__ == "__main__":
    main()
