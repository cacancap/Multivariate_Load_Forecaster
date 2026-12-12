"""Isolated experiment: 3 model-specific 16-feature designs + Residual Learning (y - day_lag).

Does NOT modify existing pipeline code, outputs/tetouan, or reports/tetouan.
All outputs are written to outputs/tetouan_exp_residual_16f/.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from load_forecaster.models import DEFAULTS, build_model
from load_forecaster.tetouan import ZONES
from load_forecaster.tetouan.evaluation.metrics import (
    _peak_hour_metrics,
    _ramp_hour_metrics,
    _train_thresholds,
    compute_metrics,
)
from load_forecaster.tetouan.models.train import (
    GRID,
    IDENTITY,
    KEY,
    RF_THREADS,
    SEARCH_HORIZONS,
    SEED,
    _choose,
)

OUT_DIR = ROOT / "outputs" / "tetouan_exp_residual_16f"

# Exact feature specifications from user's 3 tables (+ ridge_no_weather ablation)
MODEL_FEATURES_EXP: dict[str, list[str]] = {
    "ridge": [
        # 9 load lags -> StandardScaler
        "load_now",
        "load_lag1h",
        "load_lag2h",
        "load_lag24h",
        "load_lag168h",
        "load_mean24h",
        "load_max24h",
        "day_lag",
        "week_lag",
        # 1 hour -> OneHotEncoder(drop='first') -> 23 dims
        "target_hour",
        # 1 calendar -> passthrough
        "is_sunday",
        # 5 weather (T-1h) -> StandardScaler
        "temperature_lag1h",
        "cooling_deg",
        "humidity_lag1h",
        "general_diffuse_lag1h",
        "diffuse_lag1h",
    ],
    "ridge_no_weather": [
        "load_now",
        "load_lag1h",
        "load_lag2h",
        "load_lag24h",
        "load_lag168h",
        "load_mean24h",
        "load_max24h",
        "day_lag",
        "week_lag",
        "target_hour",
        "is_sunday",
    ],
    "random_forest": [
        # 9 load & slope -> raw
        "load_now",
        "load_diff_1h",
        "load_diff_24h",
        "load_lag2h",
        "load_lag168h",
        "load_mean24h",
        "load_max24h",
        "day_lag",
        "week_lag",
        # 3 discrete calendar -> raw
        "target_hour",
        "target_dayofweek",
        "is_sunday",
        # 4 weather (T-1h) -> raw
        "temperature_lag1h",
        "humidity_lag1h",
        "general_diffuse_lag1h",
        "diffuse_lag1h",
    ],
    "svr": [
        # 9 load & slope -> StandardScaler
        "load_now",
        "load_diff_1h",
        "load_diff_24h",
        "load_lag2h",
        "load_lag168h",
        "load_mean24h",
        "load_max24h",
        "day_lag",
        "week_lag",
        # 3 hour & calendar -> StandardScaler
        "hour_sin",
        "hour_cos",
        "is_sunday",
        # 4 weather (T-1h) -> StandardScaler
        "temperature_lag1h",
        "humidity_lag1h",
        "general_diffuse_lag1h",
        "diffuse_lag1h",
    ],
}

EXPECTED_INPUT_COLS = {
    "load_now",
    "load_lag1h",
    "load_lag2h",
    "load_lag24h",
    "load_lag168h",
    "load_mean24h",
    "load_max24h",
    "day_lag",
    "week_lag",
    "target_hour",
    "target_dayofweek",
    "is_sunday",
    "hour_sin",
    "hour_cos",
    "temperature_lag1h",
    "humidity_lag1h",
    "general_diffuse_lag1h",
    "diffuse_lag1h",
}


def _add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    missing = sorted(EXPECTED_INPUT_COLS - set(df.columns))
    if missing:
        raise ValueError(f"Missing expected columns in samples parquet: {missing}")
    out = df.copy()
    out["cooling_deg"] = np.maximum(0.0, out["temperature_lag1h"].to_numpy(dtype=float) - 22.0)
    out["load_diff_1h"] = out["load_now"] - out["load_lag1h"]
    out["load_diff_24h"] = out["load_now"] - out["load_lag24h"]
    return out


def _build_estimator(model: str, params: dict, used_cols: list[str]):
    family = "ridge" if model == "ridge_no_weather" else model
    if family != "ridge":
        return build_model(family, params, seed=SEED, threads=RF_THREADS)

    settings = {**DEFAULTS["ridge"], **(params or {})}
    transformers = []
    handled: set[int] = set()
    if "target_hour" in used_cols:
        hour_idx = used_cols.index("target_hour")
        handled.add(hour_idx)
        transformers.append(
            (
                "hour_ohe",
                OneHotEncoder(
                    categories=[[float(h) for h in range(24)]],
                    drop="first",
                    sparse_output=False,
                ),
                [hour_idx],
            )
        )
    if "is_sunday" in used_cols:
        sun_idx = used_cols.index("is_sunday")
        handled.add(sun_idx)
        transformers.append(("binary", "passthrough", [sun_idx]))
    numeric_indices = [i for i in range(len(used_cols)) if i not in handled]
    if numeric_indices:
        transformers.append(("num", StandardScaler(), numeric_indices))
    return make_pipeline(ColumnTransformer(transformers), Ridge(**settings))


def _fold_data(
    by_horizon: dict[int, pd.DataFrame],
    horizons: list[int],
    ranges: dict,
    columns: list[str],
) -> dict:
    start, end, first, last = [
        pd.Timestamp(ranges[name]) for name in ("train_start", "train_end", "eval_start", "eval_end")
    ]
    if first - end < pd.Timedelta(hours=24) or start > end or first > last:
        raise ValueError("Invalid temporal fold or gap below 24 hours")
    blocks = {}
    for h in horizons:
        frame = by_horizon[h]
        train = frame.loc[start:end]
        if train.target_time.ge(first).any():
            raise ValueError(f"Training label reaches evaluation for horizon {h}")
        valid = frame.loc[first:last]
        valid = valid.loc[valid.target_time <= last]
        if valid.empty or train.empty:
            raise ValueError(f"No complete train/evaluation rows for horizon {h}")
        blocks[h] = (
            train[columns].to_numpy(dtype=float),
            train["y_true"].to_numpy(dtype=float),
            train["day_lag"].to_numpy(dtype=float),
            valid[columns].to_numpy(dtype=float),
            valid["day_lag"].to_numpy(dtype=float),
            valid[IDENTITY].reset_index(drop=True),
        )
    return blocks


def _fit_predict_residual(
    model: str,
    params: dict,
    block: tuple,
    col_indices: list[int],
    used_cols: list[str],
    verify_dims: bool = False,
):
    x_tr, y_tr, day_tr, x_ev, day_ev, keys = block
    y_res_tr = y_tr - day_tr
    estimator = _build_estimator(model, params, used_cols)
    estimator.fit(x_tr[:, col_indices], y_res_tr)

    if verify_dims and model == "ridge":
        x_trans = estimator[:-1].transform(x_tr[:5, col_indices])
        if x_trans.shape[1] != 38:
            raise AssertionError(f"Expected 38 transformed dims for ridge, got {x_trans.shape[1]}")

    res_pred = estimator.predict(x_ev[:, col_indices])
    pred = day_ev + res_pred

    yv = keys["y_true"].to_numpy(dtype=float)
    nz = yv != 0
    if not nz.any() or not np.isfinite(pred).all():
        raise ValueError("No finite percentage error available")
    mape = 100.0 * np.mean(np.abs((yv[nz] - pred[nz]) / yv[nz]))
    return pred, float(mape)


def _search(
    folds: dict[int, dict],
    columns: list[str],
) -> tuple[dict[str, dict], list[dict]]:
    best: dict[str, dict] = {}
    trial_log: list[dict] = []
    for model, candidates in GRID.items():
        used_cols = MODEL_FEATURES_EXP[model]
        col_indices = [columns.index(c) for c in used_cols]
        summary = []
        for idx, params in enumerate(candidates):
            t0 = time.perf_counter()
            mapes = []
            for fold_blocks in folds.values():
                for h in SEARCH_HORIZONS:
                    _, mape = _fit_predict_residual(model, params, fold_blocks[h], col_indices, used_cols)
                    mapes.append(mape)
            elapsed = time.perf_counter() - t0
            row = {
                "model": model,
                "candidate_id": idx,
                "params": json.dumps(params, sort_keys=True),
                "mape": float(np.mean(mapes)),
                "seconds": float(elapsed),
                "_raw_params": params,
            }
            summary.append(row)
            trial_log.append({k: v for k, v in row.items() if k != "_raw_params"})
        chosen = _choose(summary)
        best[model] = chosen["_raw_params"]
    return best, trial_log


def _run_models(
    folds: dict[int, dict],
    split_name: str,
    models: list[str],
    params: dict[str, dict],
    columns: list[str],
    zone: str,
) -> tuple[pd.DataFrame, list[dict]]:
    parts = []
    ranking = []
    verified_ridge_dims = False
    for model in models:
        family = "ridge" if model == "ridge_no_weather" else model
        used_cols = MODEL_FEATURES_EXP[model]
        col_indices = [columns.index(c) for c in used_cols]
        mapes = []
        t0 = time.perf_counter()
        for fold_id, fold_blocks in folds.items():
            for h, block in fold_blocks.items():
                verify_now = (not verified_ridge_dims) and (model == "ridge")
                pred, mape = _fit_predict_residual(
                    model, params[family], block, col_indices, used_cols, verify_dims=verify_now
                )
                if verify_now:
                    verified_ridge_dims = True
                mapes.append(mape)
                keys = block[5].copy()
                keys["zone"] = zone
                keys["split"] = split_name
                keys["fold"] = fold_id
                keys["model"] = model
                keys["y_pred"] = pred
                parts.append(keys)
        ranking.append(
            {
                "model": model,
                "mape": float(np.mean(mapes)),
                "seconds": float(time.perf_counter() - t0),
            }
        )
    return pd.concat(parts, ignore_index=True), ranking


def main() -> None:
    # Sanity checks on feature counts
    assert len(MODEL_FEATURES_EXP["ridge"]) == 16
    assert len(MODEL_FEATURES_EXP["random_forest"]) == 16
    assert len(MODEL_FEATURES_EXP["svr"]) == 16
    assert len(MODEL_FEATURES_EXP["ridge_no_weather"]) == 11

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    splits = json.loads((ROOT / "data/tetouan/splits.json").read_text(encoding="utf-8"))
    orig_features = json.loads((ROOT / "data/tetouan/features.json").read_text(encoding="utf-8"))

    horizons = list(range(1, 25))
    models = [*GRID, "ridge_no_weather"]
    all_exp_cols = sorted(set().union(*MODEL_FEATURES_EXP.values()))
    eligibility_cols = list(dict.fromkeys([*orig_features["all"], *all_exp_cols, "y_true", "day_lag", "week_lag"]))

    summary_rows = []
    critical_rows = []
    horizon_rows = []
    selection_summary = {}

    for zone in ZONES:
        t_zone = time.perf_counter()
        raw_samples = pd.read_parquet(ROOT / f"data/tetouan/samples_{zone}.parquet")
        samples = _add_derived_features(raw_samples)
        f = samples.loc[samples["horizon"].isin(horizons)].copy()
        f = f.loc[np.isfinite(f[eligibility_cols].to_numpy(dtype=float)).all(axis=1)]

        by_horizon = {
            int(h): group.set_index("origin_time", drop=False).sort_index()
            for h, group in f.groupby("horizon")
        }
        folds = {i: _fold_data(by_horizon, horizons, bounds, all_exp_cols) for i, bounds in enumerate(splits["folds"], 1)}
        holdout = {0: _fold_data(by_horizon, horizons, splits["test"], all_exp_cols)}

        with threadpool_limits(limits=1):
            best_params, _ = _search(folds, all_exp_cols)
            _, val_ranking = _run_models(folds, "validation", models, best_params, all_exp_cols, zone)
            test_preds, _ = _run_models(holdout, "test", models, best_params, all_exp_cols, zone)

        winner = _choose([r for r in val_ranking if r["model"] != "ridge_no_weather"])
        selection_summary[zone] = {
            "best_model": winner["model"],
            "params": best_params,
            "validation_ranking": val_ranking,
        }

        # Pivot & merge with baselines on exact common complete 24h windows
        base_keys = samples.loc[samples["horizon"].isin(horizons), [*KEY, "y_true", "day_lag", "week_lag"]].copy()
        base_keys = base_keys.rename(columns={"day_lag": "day_prior", "week_lag": "week_prior"})
        wide = test_preds.pivot(index=KEY, columns="model", values="y_pred").reset_index()
        joined = wide.merge(base_keys, on=KEY, how="inner")

        compare_models = [*models, "day_prior", "week_prior"]
        req_cols = ["y_true", *compare_models]
        eligible = joined.loc[np.isfinite(joined[req_cols].to_numpy(dtype=float)).all(axis=1)].copy()
        win_counts = eligible.groupby("origin_time")["horizon"].transform("nunique")
        common = eligible.loc[win_counts == len(horizons)].copy()

        scheduled_origins = pd.date_range(splits["test"]["eval_start"], splits["test"]["eval_end"], freq="h")
        expected_n = len(scheduled_origins) * len(horizons)
        n_windows = int(common["origin_time"].nunique())
        cov = float(len(common) / expected_n)

        if len(common) != 41376 or n_windows != 1724:
            raise AssertionError(
                f"{zone}: expected 41376 pairs / 1724 windows, got {len(common)} / {n_windows}"
            )

        common.to_parquet(OUT_DIR / f"test_predictions_{zone}.parquet", index=False)

        # Compute hourly delta & training Q95 ramp threshold
        hourly_obs = (
            samples.loc[samples["horizon"] == 1, ["origin_time", "load_now"]]
            .drop_duplicates()
            .set_index("origin_time")["load_now"]
            .sort_index()
        )
        hourly_delta = hourly_obs - hourly_obs.reindex(hourly_obs.index - pd.Timedelta(hours=1)).to_numpy()
        thresh = _train_thresholds(samples, splits["test"], horizons, orig_features["all"])

        for m_name in compare_models:
            m_all = compute_metrics(common["y_true"], common[m_name])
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
                for h, h_grp in common.groupby("horizon"):
                    mh = compute_metrics(h_grp["y_true"], h_grp[m_name])
                    horizon_rows.append({"zone": zone, "horizon": int(h), "model": m_name, **mh})

            pk = _peak_hour_metrics(common, m_name, horizons)
            critical_rows.append(
                {
                    "zone": zone,
                    "event_type": "peak_hour",
                    "model": m_name,
                    "threshold": np.nan,
                    **pk,
                }
            )
            rm = _ramp_hour_metrics(common, hourly_delta, m_name, thresh["ramp_q95"])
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

        print(f"[{zone}] completed in {time.perf_counter() - t_zone:.1f}s | CV winner: {winner['model']} ({winner['mape']:.3f}%)")

    new_summary = pd.DataFrame(summary_rows)
    new_summary.to_csv(OUT_DIR / "summary_all_zones.csv", index=False)
    new_crit = pd.DataFrame(critical_rows)
    new_crit.to_csv(OUT_DIR / "critical_hours.csv", index=False)
    new_hor = pd.DataFrame(horizon_rows)
    new_hor.to_csv(OUT_DIR / "zone1_horizons.csv", index=False)
    (OUT_DIR / "selection_summary.json").write_text(
        json.dumps(selection_summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Side-by-side comparison vs baseline reports/tetouan
    old_summary = pd.read_csv(ROOT / "reports/tetouan/summary_all_zones.csv")
    comp_overall = old_summary[
        ["zone", "model", "mae", "rmse", "mape_percent", "mean_signed_error", "under_prediction_rate"]
    ].merge(
        new_summary[
            ["zone", "model", "mae", "rmse", "mape_percent", "mean_signed_error", "under_prediction_rate"]
        ],
        on=["zone", "model"],
        suffixes=("_old", "_new"),
    )
    comp_overall["delta_mape_pp"] = comp_overall["mape_percent_new"] - comp_overall["mape_percent_old"]
    comp_overall["delta_mae"] = comp_overall["mae_new"] - comp_overall["mae_old"]
    comp_overall["delta_rmse"] = comp_overall["rmse_new"] - comp_overall["rmse_old"]
    comp_overall.to_csv(OUT_DIR / "comparison_overall.csv", index=False)

    old_crit_parts = [pd.read_csv(ROOT / f"reports/tetouan/{z}/critical_hours.csv") for z in ZONES]
    old_crit = pd.concat(old_crit_parts, ignore_index=True)
    old_crit = old_crit[old_crit["split"] == "test"]
    comp_crit = old_crit[
        ["zone", "event_type", "model", "mae", "mean_signed_error", "under_prediction_rate", "peak_timing_abs_hours_mean"]
    ].merge(
        new_crit[
            ["zone", "event_type", "model", "mae", "mean_signed_error", "under_prediction_rate", "peak_timing_abs_hours_mean"]
        ],
        on=["zone", "event_type", "model"],
        suffixes=("_old", "_new"),
    )
    comp_crit["delta_mae"] = comp_crit["mae_new"] - comp_crit["mae_old"]
    comp_crit.to_csv(OUT_DIR / "comparison_critical_hours.csv", index=False)

    old_scores = pd.read_csv(ROOT / "reports/tetouan/scores.csv")
    old_hor = old_scores[(old_scores["zone"] == "zone1") & (old_scores["split"] == "test") & (old_scores["slice"] == "horizon")]
    comp_hor = old_hor[["zone", "horizon", "model", "mape_percent", "mae"]].merge(
        new_hor[["zone", "horizon", "model", "mape_percent", "mae"]],
        on=["zone", "horizon", "model"],
        suffixes=("_old", "_new"),
    )
    comp_hor["delta_mape_pp"] = comp_hor["mape_percent_new"] - comp_hor["mape_percent_old"]
    comp_hor.to_csv(OUT_DIR / "comparison_zone1_horizons.csv", index=False)

    print("\n=== OVERALL TEST COMPARISON (Old Direct vs New 16f + Residual) ===")
    print(
        comp_overall[
            ["zone", "model", "mape_percent_old", "mape_percent_new", "delta_mape_pp", "mae_old", "mae_new", "under_prediction_rate_old", "under_prediction_rate_new"]
        ].round(3).to_string(index=False)
    )

    print("\n=== CRITICAL HOURS TEST COMPARISON (Peak & Ramp Q95) ===")
    print(
        comp_crit[
            comp_crit["model"].isin(["ridge", "random_forest", "svr", "day_prior"])
        ][["zone", "event_type", "model", "mae_old", "mae_new", "delta_mae", "under_prediction_rate_old", "under_prediction_rate_new"]].round(3).to_string(index=False)
    )

    print("\n=== ZONE 1 HORIZON COMPARISON (h=1,6,12,18,24) ===")
    sub_h = comp_hor[comp_hor["horizon"].isin([1, 6, 12, 18, 24])]
    print(sub_h[["horizon", "model", "mape_percent_old", "mape_percent_new", "delta_mape_pp"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
