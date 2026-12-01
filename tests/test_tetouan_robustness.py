"""Unit tests for Tetouan noise robustness stress testing and anti-leakage checks."""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from load_forecaster.models import build_model
from load_forecaster.tetouan_data import BASE, WEATHER, _samples
from load_forecaster.tetouan_robustness import (
    compute_train_stds,
    perturb_gaussian,
    perturb_spikes,
    perturb_stale,
    run_inference_stress_test,
    run_train_contamination_test,
)


def _synthetic_workspace(tmp_path: Path):
    hours = pd.date_range("2017-01-01", periods=24 * 45, freq="h")
    t = np.arange(len(hours), dtype=float)
    obs = pd.DataFrame(
        {
            "load": 30000.0 + 3000.0 * np.sin(2 * np.pi * t / 24.0) + 10.0 * t,
            "temperature": 18.0 + 5.0 * np.sin(2 * np.pi * t / 24.0),
            "humidity": 60.0 + 10.0 * np.cos(2 * np.pi * t / 24.0),
            "wind_speed": 2.5 + 0.5 * np.sin(t / 5.0),
            "general_diffuse": 200.0 + 100.0 * np.maximum(0.0, np.sin(2 * np.pi * t / 24.0)),
            "diffuse": 80.0 + 40.0 * np.maximum(0.0, np.sin(2 * np.pi * t / 24.0)),
        },
        index=hours,
    )
    obs.index.name = "observation_time"
    samples = _samples(obs, hours, include_labels=True)
    features = {"base": list(BASE), "weather": list(WEATHER)}
    columns = list(BASE) + list(WEATHER)

    train_start = hours[0]
    train_end = hours[24 * 30 - 1]
    eval_start = hours[24 * 31]
    eval_end = hours[-25]
    splits = {
        "folds": [
            {
                "train_start": str(train_start),
                "train_end": str(hours[24 * 25 - 1]),
                "eval_start": str(hours[24 * 26]),
                "eval_end": str(hours[24 * 29]),
            }
        ],
        "test": {
            "train_start": str(train_start),
            "train_end": str(train_end),
            "eval_start": str(eval_start),
            "eval_end": str(eval_end),
        },
    }

    params = {
        "ridge": {"alpha": 1.0},
        "random_forest": {"n_estimators": 8, "max_depth": 6, "min_samples_leaf": 2},
        "svr": {"C": 1.0, "epsilon": 0.1, "gamma": "scale"},
    }
    (tmp_path / "selection.json").write_text(json.dumps({"params": params}), encoding="utf-8")
    models_dir = tmp_path / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    horizons = (1, 24)
    required = list(dict.fromkeys([*columns, "y_true", "day_lag", "week_lag"]))
    valid = samples.loc[samples["horizon"].isin(horizons)].copy()
    valid = valid.loc[np.isfinite(valid[required].to_numpy(dtype=float)).all(axis=1)]

    all_rows = []
    for h in horizons:
        part = valid.loc[valid["horizon"].eq(h)].set_index("origin_time", drop=False).sort_index()
        tr = part.loc[train_start:train_end]
        te = part.loc[eval_start:eval_end]
        te = te.loc[te["target_time"] <= eval_end]
        for model in ("ridge", "ridge_no_weather", "random_forest", "svr"):
            cols = list(BASE) if model == "ridge_no_weather" else columns
            family = "ridge" if model == "ridge_no_weather" else model
            est = build_model(family, params[family], seed=42, threads=1)
            est.fit(tr[cols].to_numpy(dtype=float), tr["y_true"].to_numpy(dtype=float))
            joblib.dump(
                {
                    "estimator": est,
                    "columns": cols,
                    "model": model,
                    "horizon": h,
                    "latest_train_target": tr["target_time"].max(),
                },
                models_dir / f"{model}-h{h}.joblib",
            )
            pred = est.predict(te[cols].to_numpy(dtype=float))
            all_rows.append(
                te[["origin_time", "target_time", "horizon", "y_true"]]
                .assign(on_common=True, model=model, y_pred=pred, split="test", fold=0)
            )
        all_rows.append(
            te[["origin_time", "target_time", "horizon", "y_true"]]
            .assign(on_common=True, model="day_prior", y_pred=te["day_lag"].to_numpy(dtype=float), split="test", fold=0)
        )
        all_rows.append(
            te[["origin_time", "target_time", "horizon", "y_true"]]
            .assign(on_common=True, model="week_prior", y_pred=te["week_lag"].to_numpy(dtype=float), split="test", fold=0)
        )

    pd.concat(all_rows, ignore_index=True).to_parquet(tmp_path / "all_predictions.parquet", index=False)
    return obs, samples, features, splits


def test_zero_noise_matches_clean_predictions(tmp_path):
    obs, _, _, splits = _synthetic_workspace(tmp_path)
    res = run_inference_stress_test(obs, splits, tmp_path, seeds=(42,), smoke=True)
    zero = res.loc[res["level"] == 0.0]
    assert not zero.empty
    assert (zero["delta_mae_pct"].abs() < 1e-9).all()
    assert (zero["delta_wape_pp"].abs() < 1e-9).all()


def test_weather_noise_leaves_no_weather_model_invariant(tmp_path):
    obs, _, _, splits = _synthetic_workspace(tmp_path)
    res = run_inference_stress_test(obs, splits, tmp_path, seeds=(42,), smoke=True)
    weather_no_w = res.loc[(res["scenario"] == "gaussian_weather") & (res["model"] == "ridge_no_weather")]
    assert not weather_no_w.empty
    assert (weather_no_w["delta_mae_pct"].abs() < 1e-12).all()
    assert (weather_no_w["delta_p95_pct"].abs() < 1e-12).all()
    weather_with_w = res.loc[(res["scenario"] == "gaussian_weather") & (res["model"] == "ridge") & (res["level"] > 0)]
    assert (weather_with_w["delta_mae_pct"].abs() > 0).all()


def test_train_stds_and_labels_prevent_leakage(tmp_path):
    obs, _, _, splits = _synthetic_workspace(tmp_path)
    stds_before = compute_train_stds(obs, splits)
    mutated = obs.copy()
    mutated.loc[mutated.index >= pd.Timestamp(splits["test"]["eval_start"]), :] = 1e9
    stds_after = compute_train_stds(mutated, splits)
    assert stds_before == pytest.approx(stds_after, rel=0, abs=0)

    obs_snapshot = obs.copy()
    rng = np.random.default_rng(42)
    _ = perturb_gaussian(obs, ["load"], 0.1, stds_before, rng)
    _ = perturb_spikes(obs, "load", 0.05, 0.30, rng)
    _ = perturb_stale(obs, ["load"], 3)
    pd.testing.assert_frame_equal(obs, obs_snapshot)


def test_train_contamination_deterministic_and_runs(tmp_path):
    _, samples, features, splits = _synthetic_workspace(tmp_path)
    first = run_train_contamination_test(
        samples, features, splits, tmp_path, rates=(0.0, 0.05), horizons=(1, 24), seeds=(42,), smoke=True
    )
    second = run_train_contamination_test(
        samples, features, splits, tmp_path, rates=(0.0, 0.05), horizons=(1, 24), seeds=(42,), smoke=True
    )
    pd.testing.assert_frame_equal(first, second)
    assert set(first["model"]) == {"ridge", "random_forest", "svr", "huber"}
    clean_rows = first.loc[first["rate"] == 0.0]
    assert (clean_rows["delta_mae_pct"].abs() < 1e-12).all()
