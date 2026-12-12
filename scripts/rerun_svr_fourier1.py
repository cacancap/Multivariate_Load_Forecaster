"""Rerun only svr_cd2 and svr_cd3 with 1st-order Fourier (hour_sin, hour_cos) on all 3 zones.

Preserves locked ridge_*, rf_*, and svr_cd1 predictions and parameters in outputs/tetouan_exp_9modes/,
updates test_predictions_{zone}.parquet, selection_9modes.json, and recomputes all 5 summary CSVs.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import experiment_9modes as exp
from load_forecaster.tetouan import ZONES
from load_forecaster.tetouan.evaluation.metrics import (
    _peak_hour_metrics,
    _ramp_hour_metrics,
    _train_thresholds,
    compute_metrics,
)

SVR_RERUN_CONFIGS = ("svr_cd2", "svr_cd3")


def _rerun_zone(zone: str) -> dict:
    t_zone = time.perf_counter()
    splits = json.loads((ROOT / "data/tetouan/splits.json").read_text(encoding="utf-8"))
    orig_features = json.loads((ROOT / "data/tetouan/features.json").read_text(encoding="utf-8"))

    horizons = list(range(1, 25))
    all_cfg_cols = sorted(set().union(*(spec["cols"] for spec in exp.CONFIG_SPECS.values())))
    eligibility_cols = list(
        dict.fromkeys([*orig_features["all"], *all_cfg_cols, "y_true", "day_lag", "week_lag"])
    )

    raw_samples = pd.read_parquet(ROOT / f"data/tetouan/samples_{zone}.parquet")
    samples = exp._add_derived_features(raw_samples)
    f = samples.loc[samples["horizon"].isin(horizons)].copy()
    f = f.loc[np.isfinite(f[eligibility_cols].to_numpy(dtype=float)).all(axis=1)]

    by_horizon = {
        int(h): group.set_index("origin_time", drop=False).sort_index()
        for h, group in f.groupby("horizon")
    }
    folds = {
        i: exp._fold_data(by_horizon, horizons, bounds, all_cfg_cols)
        for i, bounds in enumerate(splits["folds"], 1)
    }
    holdout = {0: exp._fold_data(by_horizon, horizons, splits["test"], all_cfg_cols)}

    test_parts = []
    new_sel = {}
    with threadpool_limits(limits=1):
        for cfg_name in SVR_RERUN_CONFIGS:
            best_params = exp._search_config(cfg_name, folds, all_cfg_cols)
            _, cv_mape, cv_secs = exp._run_config(
                cfg_name, folds, "validation", best_params, all_cfg_cols, zone
            )
            test_df, test_mape, test_secs = exp._run_config(
                cfg_name, holdout, "test", best_params, all_cfg_cols, zone
            )
            test_parts.append(test_df)
            new_sel[cfg_name] = {
                "mode": exp.CONFIG_SPECS[cfg_name]["mode"],
                "family": exp.CONFIG_SPECS[cfg_name]["family"],
                "residual": exp.CONFIG_SPECS[cfg_name]["residual"],
                "params": best_params,
                "cv_mape": cv_mape,
                "cv_seconds": cv_secs,
                "test_mape_raw": test_mape,
                "test_seconds": test_secs,
            }
            print(
                f"[{zone}] {cfg_name} (Fourier1): CV={cv_mape:.3f}% ({cv_secs:.1f}s) | Test={test_mape:.3f}% | params={best_params}",
                flush=True,
            )

    new_preds = pd.concat(test_parts, ignore_index=True)
    new_wide = new_preds.pivot(index=exp.KEY, columns="model", values="y_pred").reset_index()

    parquet_path = exp.OUT_DIR / f"test_predictions_{zone}.parquet"
    old_common = pd.read_parquet(parquet_path)
    if len(old_common) != 41376 or int(old_common["origin_time"].nunique()) != 1724:
        raise AssertionError(f"{zone}: unexpected existing parquet shape {old_common.shape}")

    merged = old_common.drop(columns=list(SVR_RERUN_CONFIGS)).merge(
        new_wide, on=exp.KEY, how="inner", validate="one_to_one"
    )
    if len(merged) != 41376 or int(merged["origin_time"].nunique()) != 1724:
        raise AssertionError(f"{zone}: merged shape mismatch {merged.shape}")

    # Restore exact column order
    merged = merged[old_common.columns]
    if not np.isfinite(merged[list(SVR_RERUN_CONFIGS)].to_numpy(dtype=float)).all():
        raise ValueError(f"{zone}: non-finite predictions in {SVR_RERUN_CONFIGS}")
    merged.to_parquet(parquet_path, index=False)

    # Recompute all test metrics for this zone using exact logic from experiment_9modes.py
    scheduled_origins = pd.date_range(splits["test"]["eval_start"], splits["test"]["eval_end"], freq="h")
    expected_n = len(scheduled_origins) * len(horizons)
    n_windows = int(merged["origin_time"].nunique())
    cov = float(len(merged) / expected_n)

    hourly_obs = (
        samples.loc[samples["horizon"] == 1, ["origin_time", "load_now"]]
        .drop_duplicates()
        .set_index("origin_time")["load_now"]
        .sort_index()
    )
    hourly_delta = hourly_obs - hourly_obs.reindex(hourly_obs.index - pd.Timedelta(hours=1)).to_numpy()
    thresh = _train_thresholds(samples, splits["test"], horizons, orig_features["all"])

    tr_end = pd.Timestamp(splits["test"]["train_end"])
    tr_start = pd.Timestamp(splits["test"]["train_start"])
    tr_abs_deltas = hourly_delta.loc[tr_start:tr_end].dropna().abs().to_numpy()
    q90_abs_delta = float(np.quantile(tr_abs_deltas, 0.90))

    common_deltas = hourly_delta.reindex(merged["target_time"]).to_numpy()
    day_rel = np.abs(merged["y_true"].to_numpy() - merged["day_prior"].to_numpy()) / merged["y_true"].to_numpy()
    week_rel = np.abs(merged["y_true"].to_numpy() - merged["week_prior"].to_numpy()) / merged["y_true"].to_numpy()

    stress_masks = {
        "high_day_diff_gt8pct": day_rel > 0.08,
        "double_baseline_fail_gt8pct": (day_rel > 0.08) & (week_rel > 0.08),
        "ramp_q95": np.isfinite(common_deltas) & (common_deltas >= thresh["ramp_q95"]),
        "top10_abs_1h_volatility": np.isfinite(common_deltas) & (np.abs(common_deltas) >= q90_abs_delta),
    }

    compare_models = [*exp.CONFIG_SPECS.keys(), "day_prior", "week_prior"]
    summary_rows, critical_rows, horizon_rows, stress_rows = [], [], [], []

    for m_name in compare_models:
        m_all = compute_metrics(merged["y_true"], merged[m_name])
        summary_rows.append(
            {
                "zone": zone,
                "model": m_name,
                "n_windows": n_windows,
                "expected_n": expected_n,
                "coverage": cov,
                **m_all,
            }
        )
        if zone == "zone1":
            for h, h_grp in merged.groupby("horizon"):
                mh = compute_metrics(h_grp["y_true"], h_grp[m_name])
                horizon_rows.append({"zone": zone, "horizon": int(h), "model": m_name, **mh})

        pk = _peak_hour_metrics(merged, m_name, horizons)
        critical_rows.append(
            {
                "zone": zone,
                "event_type": "peak_hour",
                "model": m_name,
                "threshold": np.nan,
                **pk,
            }
        )
        rm = _ramp_hour_metrics(merged, hourly_delta, m_name, thresh["ramp_q95"])
        critical_rows.append(
            {
                "zone": zone,
                "event_type": "ramp_hour",
                "model": m_name,
                "threshold": thresh["ramp_q95"],
                "n_windows": np.nan,
                **rm,
                "peak_timing_abs_hours_mean": np.nan,
            }
        )
        for slice_name, mask in stress_masks.items():
            sub = merged.loc[mask]
            ms = compute_metrics(sub["y_true"], sub[m_name])
            stress_rows.append(
                {
                    "zone": zone,
                    "stress_type": slice_name,
                    "model": m_name,
                    "n_distinct_targets": int(sub["target_time"].nunique()),
                    **ms,
                }
            )

    print(f"[{zone}] SVR Fourier1 rerun DONE in {time.perf_counter() - t_zone:.1f}s", flush=True)
    return {
        "zone": zone,
        "new_sel": new_sel,
        "summary_rows": summary_rows,
        "critical_rows": critical_rows,
        "horizon_rows": horizon_rows,
        "stress_rows": stress_rows,
    }


def main() -> None:
    t0 = time.perf_counter()
    sel_path = exp.OUT_DIR / "selection_9modes.json"
    selection_out = json.loads(sel_path.read_text(encoding="utf-8"))

    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(_rerun_zone, ZONES))

    for res in results:
        zone = res["zone"]
        for cfg_name, info in res["new_sel"].items():
            selection_out[zone]["configs"][cfg_name] = info

    sel_path.write_text(json.dumps(selection_out, indent=2, ensure_ascii=False), encoding="utf-8")

    summary_df = pd.DataFrame([r for res in results for r in res["summary_rows"]])
    critical_df = pd.DataFrame([r for res in results for r in res["critical_rows"]])
    horizon_df = pd.DataFrame([r for res in results for r in res["horizon_rows"]])
    stress_df = pd.DataFrame([r for res in results for r in res["stress_rows"]])

    summary_df.to_csv(exp.OUT_DIR / "summary_9modes.csv", index=False)
    critical_df.to_csv(exp.OUT_DIR / "critical_hours_9modes.csv", index=False)
    horizon_df.to_csv(exp.OUT_DIR / "horizons_zone1.csv", index=False)
    stress_df.to_csv(exp.OUT_DIR / "stress_test_3types.csv", index=False)

    ab_rows = []
    for zone in ZONES:
        sub = summary_df[summary_df["zone"] == zone].set_index("model")
        for fam, c2, c3 in (
            ("ridge", "ridge_cd2", "ridge_cd3"),
            ("random_forest", "rf_cd2", "rf_cd3"),
            ("svr", "svr_cd2", "svr_cd3"),
        ):
            ab_rows.append(
                {
                    "zone": zone,
                    "family": fam,
                    "cd2_mape": float(sub.loc[c2, "mape_percent"]),
                    "cd3_mape": float(sub.loc[c3, "mape_percent"]),
                    "delta_mape_pp": float(sub.loc[c3, "mape_percent"] - sub.loc[c2, "mape_percent"]),
                    "cd2_mae": float(sub.loc[c2, "mae"]),
                    "cd3_mae": float(sub.loc[c3, "mae"]),
                    "delta_mae": float(sub.loc[c3, "mae"] - sub.loc[c2, "mae"]),
                    "delta_rmse": float(sub.loc[c3, "rmse"] - sub.loc[c2, "rmse"]),
                }
            )
    ab_df = pd.DataFrame(ab_rows)
    ab_df.to_csv(exp.OUT_DIR / "weather_ablation_cd2_cd3.csv", index=False)

    print(f"\nALL ZONES COMPLETED in {time.perf_counter() - t0:.1f}s\n", flush=True)
    print("=== UPDATED SUMMARY (TEST) ===")
    print(
        summary_df[summary_df["model"].isin(["svr_cd2", "svr_cd3"])][
            ["zone", "model", "mae", "rmse", "mape_percent", "mean_signed_error", "under_prediction_rate"]
        ]
        .round(3)
        .to_string(index=False)
    )
    print("\n=== UPDATED WEATHER ABLATION ===")
    print(ab_df[ab_df["family"] == "svr"].round(3).to_string(index=False))
    print("\n=== UPDATED CRITICAL HOURS (SVR) ===")
    print(
        critical_df[critical_df["model"].isin(["svr_cd2", "svr_cd3"])][
            ["zone", "event_type", "model", "mae", "under_prediction_rate", "peak_timing_abs_hours_mean"]
        ]
        .round(3)
        .to_string(index=False)
    )
    print("\n=== UPDATED ZONE1 HORIZONS (SVR h=1,6,12,18,24) ===")
    print(
        horizon_df[horizon_df["model"].isin(["svr_cd2", "svr_cd3"]) & horizon_df["horizon"].isin([1, 6, 12, 18, 24])][
            ["horizon", "model", "mape_percent"]
        ]
        .pivot(index="model", columns="horizon", values="mape_percent")
        .round(3)
        .to_string()
    )
    print("\n=== UPDATED STRESS TEST (SVR) ===")
    print(
        stress_df[stress_df["model"].isin(["svr_cd2", "svr_cd3"])][
            ["zone", "stress_type", "model", "mape_percent"]
        ]
        .pivot(index=["zone", "model"], columns="stress_type", values="mape_percent")
        .round(3)
        .to_string()
    )


if __name__ == "__main__":
    main()
