"""Isolated experiment: 9 configurations (3 models x 3 modes) on Tetouan 24h load forecasting.

Does NOT modify existing src/, outputs/tetouan/, or existing reports.
All outputs are written to outputs/tetouan_exp_9modes/.
"""
from __future__ import annotations

import argparse
import functools
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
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
    SEARCH_HORIZONS,
    SEED,
    _choose,
)

OUT_DIR = ROOT / "outputs" / "tetouan_exp_9modes"
RF_THREADS_WORKER = 2
RF_TEST_N_ESTIMATORS = 200

SVR_GRID = [
    {"C": c, "epsilon": e, "gamma": "scale"}
    for c in (0.1, 0.3, 1.0, 3.0)
    for e in (0.05, 0.1, 0.2)
] + [
    {"C": 3.0, "epsilon": 0.05, "gamma": 0.03},
    {"C": 5.0, "epsilon": 0.08, "gamma": 0.05},
]
EXP_GRID = {**GRID, "svr": SVR_GRID}

RAW_CD1_COLS = [
    "load_now",
    "load_lag1h",
    "load_lag2h",
    "load_lag24h",
    "load_lag168h",
    "load_mean24h",
    "load_max24h",
    "day_lag",
    "week_lag",
    "hour_sin",
    "hour_cos",
    "weekday_sin",
    "weekday_cos",
    "year_sin",
    "year_cos",
]

LOAD_LAGS_7 = [
    "load_now",
    "load_lag1h",
    "load_lag2h",
    "load_lag24h",
    "load_lag168h",
    "day_lag",
    "week_lag",
]

WEATHER_4 = [
    "temperature_lag1h",
    "humidity_lag1h",
    "general_diffuse_lag1h",
    "diffuse_lag1h",
]

WEATHER_5_RIDGE = [
    "temperature_lag1h",
    "cooling_deg",
    "humidity_lag1h",
    "general_diffuse_lag1h",
    "diffuse_lag1h",
]

CONFIG_SPECS: dict[str, dict] = {
    "ridge_cd1": {
        "family": "ridge",
        "mode": "CD1",
        "residual": False,
        "cols": list(RAW_CD1_COLS),
        "expected_dims": 15,
    },
    "ridge_cd2": {
        "family": "ridge",
        "mode": "CD2",
        "residual": True,
        "cols": [*LOAD_LAGS_7, "target_hour", "is_sunday", "is_monday"],
        "expected_dims": 78,
    },
    "ridge_cd3": {
        "family": "ridge",
        "mode": "CD3",
        "residual": True,
        "cols": [*LOAD_LAGS_7, "target_hour", "is_sunday", "is_monday", *WEATHER_5_RIDGE],
        "expected_dims": 83,
    },
    "rf_cd1": {
        "family": "random_forest",
        "mode": "CD1",
        "residual": False,
        "cols": list(RAW_CD1_COLS),
        "expected_dims": 15,
    },
    "rf_cd2": {
        "family": "random_forest",
        "mode": "CD2",
        "residual": True,
        "cols": [*LOAD_LAGS_7, "load_diff_1h", "load_diff_24h", "target_hour", "is_sunday", "is_monday"],
        "expected_dims": 12,
    },
    "rf_cd3": {
        "family": "random_forest",
        "mode": "CD3",
        "residual": True,
        "cols": [*LOAD_LAGS_7, "load_diff_1h", "load_diff_24h", "target_hour", "is_sunday", "is_monday", *WEATHER_4],
        "expected_dims": 16,
    },
    "svr_cd1": {
        "family": "svr",
        "mode": "CD1",
        "residual": False,
        "cols": list(RAW_CD1_COLS),
        "expected_dims": 15,
    },
    "svr_cd2": {
        "family": "svr",
        "mode": "CD2",
        "residual": True,
        "cols": [
            *LOAD_LAGS_7,
            "load_diff_1h",
            "load_diff_24h",
            "hour_sin",
            "hour_cos",
            "is_sunday",
            "is_monday",
        ],
        "expected_dims": 13,
    },
    "svr_cd3": {
        "family": "svr",
        "mode": "CD3",
        "residual": True,
        "cols": [
            *LOAD_LAGS_7,
            "load_diff_1h",
            "load_diff_24h",
            "hour_sin",
            "hour_cos",
            "is_sunday",
            "is_monday",
            *WEATHER_4,
        ],
        "expected_dims": 17,
    },
}


class RidgeInteractionPreprocessor(BaseEstimator, TransformerMixin):
    """Train-only scaler + OHE(target_hour, drop='first') + is_sunday/is_monday x hour_k interactions."""

    def __init__(self, used_cols: list[str]):
        self.used_cols = list(used_cols)

    def fit(self, X: np.ndarray, y=None):
        self.hour_idx_ = self.used_cols.index("target_hour")
        self.sun_idx_ = self.used_cols.index("is_sunday")
        self.mon_idx_ = self.used_cols.index("is_monday")
        handled = {self.hour_idx_, self.sun_idx_, self.mon_idx_}
        self.cont_idx_ = [i for i in range(len(self.used_cols)) if i not in handled]

        self.scaler_ = StandardScaler().fit(X[:, self.cont_idx_])
        self.ohe_ = OneHotEncoder(
            categories=[[float(h) for h in range(24)]],
            drop="first",
            sparse_output=False,
        ).fit(X[:, [self.hour_idx_]])
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        cont = self.scaler_.transform(X[:, self.cont_idx_])
        hour_ohe = self.ohe_.transform(X[:, [self.hour_idx_]])
        sun = X[:, [self.sun_idx_]]
        mon = X[:, [self.mon_idx_]]
        sun_inter = sun * hour_ohe
        mon_inter = mon * hour_ohe
        return np.hstack([cont, hour_ohe, sun, mon, sun_inter, mon_inter])


def _add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["cooling_deg"] = np.maximum(0.0, out["temperature_lag1h"].to_numpy(dtype=float) - 22.0)
    out["load_diff_1h"] = out["load_now"] - out["load_lag1h"]
    out["load_diff_24h"] = out["load_now"] - out["load_lag24h"]
    out["is_monday"] = (pd.to_datetime(out["target_time"]).dt.dayofweek == 0).astype(float)
    return out


def _build_estimator(cfg_name: str, params: dict):
    spec = CONFIG_SPECS[cfg_name]
    family = spec["family"]
    if family == "ridge":
        settings = {**DEFAULTS["ridge"], **(params or {})}
        if spec["mode"] == "CD1":
            return make_pipeline(StandardScaler(), Ridge(**settings))
        return make_pipeline(RidgeInteractionPreprocessor(spec["cols"]), Ridge(**settings))
    return build_model(family, params, seed=SEED, threads=RF_THREADS_WORKER)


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


def _fit_predict(
    cfg_name: str,
    params: dict,
    block: tuple,
    col_indices: list[int],
    verify_dims: bool = False,
):
    spec = CONFIG_SPECS[cfg_name]
    x_tr, y_tr, day_tr, x_ev, day_ev, keys = block
    target_tr = (y_tr - day_tr) if spec["residual"] else y_tr

    estimator = _build_estimator(cfg_name, params)
    estimator.fit(x_tr[:, col_indices], target_tr)

    if verify_dims:
        if spec["family"] == "ridge":
            x_trans = estimator[:-1].transform(x_tr[:5, col_indices])
            if x_trans.shape[1] != spec["expected_dims"]:
                raise AssertionError(
                    f"{cfg_name}: expected {spec['expected_dims']} transformed dims, got {x_trans.shape[1]}"
                )
        elif len(col_indices) != spec["expected_dims"]:
            raise AssertionError(
                f"{cfg_name}: expected {spec['expected_dims']} dims, got {len(col_indices)}"
            )

    raw_pred = estimator.predict(x_ev[:, col_indices])
    pred = (day_ev + raw_pred) if spec["residual"] else raw_pred

    yv = keys["y_true"].to_numpy(dtype=float)
    nz = yv != 0
    if not nz.any() or not np.isfinite(pred).all():
        raise ValueError("No finite percentage error available")
    mape = 100.0 * np.mean(np.abs((yv[nz] - pred[nz]) / yv[nz]))
    return pred, float(mape)


def _search_config(
    cfg_name: str,
    folds: dict[int, dict],
    all_cols: list[str],
    zone: str = "",
) -> tuple[dict, list[dict]]:
    spec = CONFIG_SPECS[cfg_name]
    family = spec["family"]
    col_indices = [all_cols.index(c) for c in spec["cols"]]
    summary = []
    for params in EXP_GRID[family]:
        t0 = time.perf_counter()
        mapes = []
        for fold_blocks in folds.values():
            for h in SEARCH_HORIZONS:
                _, mape = _fit_predict(cfg_name, params, fold_blocks[h], col_indices)
                mapes.append(mape)
        elapsed = time.perf_counter() - t0
        summary.append(
            {
                "mape": float(np.mean(mapes)),
                "seconds": float(elapsed),
                "_raw_params": params,
            }
        )
    chosen = _choose(summary)["_raw_params"]
    trial_rows = [
        {
            "zone": zone,
            "config": cfg_name,
            "family": family,
            "mode": spec["mode"],
            "C": row["_raw_params"].get("C"),
            "epsilon": row["_raw_params"].get("epsilon"),
            "gamma": str(row["_raw_params"].get("gamma")),
            "params": json.dumps(row["_raw_params"], sort_keys=True),
            "search_cv_mape": row["mape"],
            "search_seconds": row["seconds"],
            "selected": row["_raw_params"] == chosen,
        }
        for row in summary
    ]
    return chosen, trial_rows


def _run_config(
    cfg_name: str,
    folds: dict[int, dict],
    split_name: str,
    params: dict,
    all_cols: list[str],
    zone: str,
) -> tuple[pd.DataFrame, float, float]:
    col_indices = [all_cols.index(c) for c in CONFIG_SPECS[cfg_name]["cols"]]
    parts = []
    mapes = []
    verified = False
    t0 = time.perf_counter()
    for fold_id, fold_blocks in folds.items():
        for _, block in fold_blocks.items():
            pred, mape = _fit_predict(cfg_name, params, block, col_indices, verify_dims=not verified)
            verified = True
            mapes.append(mape)
            keys = block[5].copy()
            keys["zone"] = zone
            keys["split"] = split_name
            keys["fold"] = fold_id
            keys["model"] = cfg_name
            keys["y_pred"] = pred
            parts.append(keys)
    return pd.concat(parts, ignore_index=True), float(np.mean(mapes)), float(time.perf_counter() - t0)


def _load_zone_frames(zone: str, horizons: list[int]):
    splits = json.loads((ROOT / "data/tetouan/splits.json").read_text(encoding="utf-8"))
    orig_features = json.loads((ROOT / "data/tetouan/features.json").read_text(encoding="utf-8"))
    all_cfg_cols = sorted(set().union(*(spec["cols"] for spec in CONFIG_SPECS.values())))
    eligibility_cols = list(dict.fromkeys([*orig_features["all"], *all_cfg_cols, "y_true", "day_lag", "week_lag"]))

    raw_samples = pd.read_parquet(ROOT / f"data/tetouan/samples_{zone}.parquet")
    samples = _add_derived_features(raw_samples)
    f = samples.loc[samples["horizon"].isin(horizons)].copy()
    f = f.loc[np.isfinite(f[eligibility_cols].to_numpy(dtype=float)).all(axis=1)]
    by_horizon = {
        int(h): group.set_index("origin_time", drop=False).sort_index()
        for h, group in f.groupby("horizon")
    }
    return splits, orig_features, samples, all_cfg_cols, by_horizon


def _score_zone_common(
    zone: str,
    samples: pd.DataFrame,
    orig_features: dict,
    splits: dict,
    common: pd.DataFrame,
    horizons: list[int],
    compare_models: list[str],
    expected_n: int,
) -> dict:
    n_windows = int(common["origin_time"].nunique())
    cov = float(len(common) / expected_n)

    # Hourly delta series and train-only thresholds
    hourly_obs = (
        samples.loc[samples["horizon"] == 1, ["origin_time", "load_now"]]
        .drop_duplicates()
        .set_index("origin_time")["load_now"]
        .sort_index()
    )
    hourly_delta = hourly_obs - hourly_obs.reindex(hourly_obs.index - pd.Timedelta(hours=1)).to_numpy()
    thresh = _train_thresholds(samples, splits["test"], horizons, orig_features["all"])

    # Train-only Q90 of |hourly_delta| for Top 10% 1h volatility slice
    tr_end = pd.Timestamp(splits["test"]["train_end"])
    tr_start = pd.Timestamp(splits["test"]["train_start"])
    tr_abs_deltas = hourly_delta.loc[tr_start:tr_end].dropna().abs().to_numpy()
    q90_abs_delta = float(np.quantile(tr_abs_deltas, 0.90))

    common_deltas = hourly_delta.reindex(common["target_time"]).to_numpy()
    day_rel = np.abs(common["y_true"].to_numpy() - common["day_prior"].to_numpy()) / common["y_true"].to_numpy()
    week_rel = np.abs(common["y_true"].to_numpy() - common["week_prior"].to_numpy()) / common["y_true"].to_numpy()

    stress_masks = {
        "high_day_diff_gt8pct": day_rel > 0.08,
        "double_baseline_fail_gt8pct": (day_rel > 0.08) & (week_rel > 0.08),
        "ramp_q95": np.isfinite(common_deltas) & (common_deltas >= thresh["ramp_q95"]),
        "top10_abs_1h_volatility": np.isfinite(common_deltas) & (np.abs(common_deltas) >= q90_abs_delta),
    }

    summary_rows = []
    critical_rows = []
    horizon_rows = []
    stress_rows = []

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

        for slice_name, mask in stress_masks.items():
            sub = common.loc[mask]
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

    return {
        "summary_rows": summary_rows,
        "critical_rows": critical_rows,
        "horizon_rows": horizon_rows,
        "stress_rows": stress_rows,
        "thresholds": {**thresh, "q90_abs_delta": q90_abs_delta},
    }


def _run_svr_single(task: tuple[str, str]) -> dict:
    zone, cfg_name = task
    horizons = list(range(1, 25))
    splits, _, _, all_cfg_cols, by_horizon = _load_zone_frames(zone, horizons)
    folds = {i: _fold_data(by_horizon, horizons, bounds, all_cfg_cols) for i, bounds in enumerate(splits["folds"], 1)}
    holdout = {0: _fold_data(by_horizon, horizons, splits["test"], all_cfg_cols)}

    with threadpool_limits(limits=1):
        best_params, trial_rows = _search_config(cfg_name, folds, all_cfg_cols, zone=zone)
        _, cv_mape, cv_secs = _run_config(cfg_name, folds, "validation", best_params, all_cfg_cols, zone)
        test_df, test_mape, test_secs = _run_config(cfg_name, holdout, "test", best_params, all_cfg_cols, zone)

    print(
        f"[{zone}] {cfg_name} (SVR expanded): CV={cv_mape:.3f}% ({cv_secs:.1f}s) | "
        f"Test={test_mape:.3f}% ({test_secs:.1f}s) | params={best_params}",
        flush=True,
    )
    return {
        "zone": zone,
        "cfg_name": cfg_name,
        "selection": {
            "mode": CONFIG_SPECS[cfg_name]["mode"],
            "family": CONFIG_SPECS[cfg_name]["family"],
            "residual": CONFIG_SPECS[cfg_name]["residual"],
            "params": best_params,
            "test_params": dict(best_params),
            "cv_mape": cv_mape,
            "cv_seconds": cv_secs,
            "test_mape_raw": test_mape,
            "test_seconds": test_secs,
        },
        "test_df": test_df[[*KEY, "y_pred"]],
        "trials": trial_rows,
    }


def _run_zone(zone: str, rf_only: bool = False) -> dict:
    t_zone = time.perf_counter()
    horizons = list(range(1, 25))
    splits, orig_features, samples, all_cfg_cols, by_horizon = _load_zone_frames(zone, horizons)
    holdout = {0: _fold_data(by_horizon, horizons, splits["test"], all_cfg_cols)}
    scheduled_origins = pd.date_range(splits["test"]["eval_start"], splits["test"]["eval_end"], freq="h")
    expected_n = len(scheduled_origins) * len(horizons)
    compare_models = [*CONFIG_SPECS.keys(), "day_prior", "week_prior"]
    svr_trials = []

    if rf_only:
        existing_sel = json.loads((OUT_DIR / "selection_9modes.json").read_text(encoding="utf-8"))
        selection_info = existing_sel[zone]["configs"]
        common = pd.read_parquet(OUT_DIR / f"test_predictions_{zone}.parquet")
        n_windows = int(common["origin_time"].nunique())
        if len(common) != 41376 or n_windows != 1724:
            raise AssertionError(f"{zone}: expected 41376 / 1724, got {len(common)} / {n_windows}")

        common_key_index = pd.MultiIndex.from_frame(common[KEY])
        with threadpool_limits(limits=1):
            for cfg_name in ("rf_cd1", "rf_cd2", "rf_cd3"):
                best_params = dict(selection_info[cfg_name]["params"])
                test_params = {**best_params, "n_estimators": RF_TEST_N_ESTIMATORS}
                test_df, test_mape, test_secs = _run_config(
                    cfg_name, holdout, "test", test_params, all_cfg_cols, zone
                )
                aligned = test_df.set_index(KEY)["y_pred"].reindex(common_key_index).to_numpy(dtype=float)
                if not np.isfinite(aligned).all():
                    raise ValueError(f"{zone}/{cfg_name}: non-finite aligned RF predictions")
                common[cfg_name] = aligned
                selection_info[cfg_name]["test_params"] = test_params
                selection_info[cfg_name]["test_mape_raw"] = test_mape
                selection_info[cfg_name]["test_seconds"] = test_secs
                print(
                    f"[{zone}] {cfg_name} (RF refit n_estimators={RF_TEST_N_ESTIMATORS}): "
                    f"Test={test_mape:.3f}% ({test_secs:.1f}s)",
                    flush=True,
                )
    else:
        folds = {i: _fold_data(by_horizon, horizons, bounds, all_cfg_cols) for i, bounds in enumerate(splits["folds"], 1)}
        test_parts = []
        selection_info = {}

        with threadpool_limits(limits=1):
            for cfg_name in CONFIG_SPECS:
                best_params, trials = _search_config(cfg_name, folds, all_cfg_cols, zone=zone)
                if CONFIG_SPECS[cfg_name]["family"] == "svr":
                    svr_trials.extend(trials)
                _, cv_mape, cv_secs = _run_config(cfg_name, folds, "validation", best_params, all_cfg_cols, zone)
                test_params = (
                    {**best_params, "n_estimators": RF_TEST_N_ESTIMATORS}
                    if CONFIG_SPECS[cfg_name]["family"] == "random_forest"
                    else dict(best_params)
                )
                test_df, test_mape, test_secs = _run_config(
                    cfg_name, holdout, "test", test_params, all_cfg_cols, zone
                )
                test_parts.append(test_df)
                selection_info[cfg_name] = {
                    "mode": CONFIG_SPECS[cfg_name]["mode"],
                    "family": CONFIG_SPECS[cfg_name]["family"],
                    "residual": CONFIG_SPECS[cfg_name]["residual"],
                    "params": best_params,
                    "test_params": test_params,
                    "cv_mape": cv_mape,
                    "cv_seconds": cv_secs,
                    "test_mape_raw": test_mape,
                    "test_seconds": test_secs,
                }
                print(
                    f"[{zone}] {cfg_name}: CV={cv_mape:.3f}% ({cv_secs:.1f}s) | Test={test_mape:.3f}% | params={best_params}",
                    flush=True,
                )

        test_preds = pd.concat(test_parts, ignore_index=True)
        base_keys = samples.loc[samples["horizon"].isin(horizons), [*KEY, "y_true", "day_lag", "week_lag"]].copy()
        base_keys = base_keys.rename(columns={"day_lag": "day_prior", "week_lag": "week_prior"})
        wide = test_preds.pivot(index=KEY, columns="model", values="y_pred").reset_index()
        joined = wide.merge(base_keys, on=KEY, how="inner")

        req_cols = ["y_true", *compare_models]
        eligible = joined.loc[np.isfinite(joined[req_cols].to_numpy(dtype=float)).all(axis=1)].copy()
        win_counts = eligible.groupby("origin_time")["horizon"].transform("nunique")
        common = eligible.loc[win_counts == len(horizons)].copy()

        n_windows = int(common["origin_time"].nunique())
        if len(common) != 41376 or n_windows != 1724:
            raise AssertionError(f"{zone}: expected 41376 / 1724, got {len(common)} / {n_windows}")

    common.to_parquet(OUT_DIR / f"test_predictions_{zone}.parquet", index=False)
    scored = _score_zone_common(zone, samples, orig_features, splits, common, horizons, compare_models, expected_n)

    print(f"[{zone}] ALL 9 CONFIGS DONE in {time.perf_counter() - t_zone:.1f}s", flush=True)
    return {
        "zone": zone,
        "selection": selection_info,
        "svr_trials": svr_trials,
        **scored,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 9-mode Tetouan forecasting experiment.")
    parser.add_argument(
        "--rf-only",
        action="store_true",
        help="Refit only Random Forest (rf_cd1/cd2/cd3) on Test with n_estimators=200 using saved selection_9modes.json.",
    )
    parser.add_argument(
        "--svr-only",
        action="store_true",
        help="Re-run SVR (svr_cd1/cd2/cd3) CV grid search and Test refit with expanded SVR_GRID across all 3 zones.",
    )
    args = parser.parse_args()
    if args.rf_only and args.svr_only:
        raise ValueError("Specify at most one of --rf-only and --svr-only")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t_all = time.perf_counter()

    if args.svr_only:
        tasks = [(z, c) for z in ZONES for c in ("svr_cd1", "svr_cd2", "svr_cd3")]
        with ProcessPoolExecutor(max_workers=6) as pool:
            svr_outputs = list(pool.map(_run_svr_single, tasks))

        svr_trials = [row for out in svr_outputs for row in out["trials"]]
        pd.DataFrame(svr_trials).to_csv(OUT_DIR / "svr_grid_search.csv", index=False)

        existing_sel = json.loads((OUT_DIR / "selection_9modes.json").read_text(encoding="utf-8"))
        horizons = list(range(1, 25))
        compare_models = [*CONFIG_SPECS.keys(), "day_prior", "week_prior"]
        results = []
        for zone in ZONES:
            splits, orig_features, samples, _, _ = _load_zone_frames(zone, horizons)
            scheduled_origins = pd.date_range(splits["test"]["eval_start"], splits["test"]["eval_end"], freq="h")
            expected_n = len(scheduled_origins) * len(horizons)
            common = pd.read_parquet(OUT_DIR / f"test_predictions_{zone}.parquet")
            if len(common) != 41376 or int(common["origin_time"].nunique()) != 1724:
                raise AssertionError(f"{zone}: unexpected shape in saved test_predictions_{zone}.parquet")
            common_key_index = pd.MultiIndex.from_frame(common[KEY])
            selection_info = existing_sel[zone]["configs"]

            for out in svr_outputs:
                if out["zone"] != zone:
                    continue
                cfg_name = out["cfg_name"]
                aligned = out["test_df"].set_index(KEY)["y_pred"].reindex(common_key_index).to_numpy(dtype=float)
                if not np.isfinite(aligned).all():
                    raise ValueError(f"{zone}/{cfg_name}: non-finite aligned SVR predictions")
                common[cfg_name] = aligned
                selection_info[cfg_name] = out["selection"]

            common.to_parquet(OUT_DIR / f"test_predictions_{zone}.parquet", index=False)
            scored = _score_zone_common(
                zone, samples, orig_features, splits, common, horizons, compare_models, expected_n
            )
            results.append({"zone": zone, "selection": selection_info, **scored})
    else:
        worker = functools.partial(_run_zone, rf_only=args.rf_only)
        with ProcessPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(worker, ZONES))
        svr_trials = [row for res in results for row in res.get("svr_trials", [])]
        if svr_trials:
            pd.DataFrame(svr_trials).to_csv(OUT_DIR / "svr_grid_search.csv", index=False)

    summary_rows = [r for res in results for r in res["summary_rows"]]
    critical_rows = [r for res in results for r in res["critical_rows"]]
    horizon_rows = [r for res in results for r in res["horizon_rows"]]
    stress_rows = [r for res in results for r in res["stress_rows"]]

    selection_out = {
        res["zone"]: {"thresholds": res["thresholds"], "configs": res["selection"]} for res in results
    }

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(OUT_DIR / "summary_9modes.csv", index=False)
    pd.DataFrame(critical_rows).to_csv(OUT_DIR / "critical_hours_9modes.csv", index=False)
    pd.DataFrame(horizon_rows).to_csv(OUT_DIR / "horizons_zone1.csv", index=False)
    pd.DataFrame(stress_rows).to_csv(OUT_DIR / "stress_test_3types.csv", index=False)
    (OUT_DIR / "selection_9modes.json").write_text(
        json.dumps(selection_out, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Weather ablation CD3 - CD2 per family
    ab_rows = []
    for zone in ZONES:
        sub = summary_df[summary_df["zone"] == zone].set_index("model")
        for fam, c2, c3 in [
            ("ridge", "ridge_cd2", "ridge_cd3"),
            ("random_forest", "rf_cd2", "rf_cd3"),
            ("svr", "svr_cd2", "svr_cd3"),
        ]:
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
    pd.DataFrame(ab_rows).to_csv(OUT_DIR / "weather_ablation_cd2_cd3.csv", index=False)

    print(f"\nALL ZONES COMPLETED in {time.perf_counter() - t_all:.1f}s", flush=True)
    print("\n=== SUMMARY 9 MODES (TEST) ===")
    print(
        summary_df[["zone", "model", "mape_percent", "mae", "rmse", "mean_signed_error", "under_prediction_rate"]]
        .round(3)
        .to_string(index=False),
        flush=True,
    )


if __name__ == "__main__":
    main()
