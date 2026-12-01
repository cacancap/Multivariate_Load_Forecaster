"""Generate 7 lightweight contract-compliant mock files in data/tetouan_mock/."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
BASE_FEATURES = [
    "load_now", "load_lag1h", "load_lag2h", "load_lag24h", "load_lag168h",
    "load_mean24h", "load_max24h", "day_lag", "week_lag",
    "hour_sin", "hour_cos", "weekday_sin", "weekday_cos", "year_sin", "year_cos",
]
WEATHER_FEATURES = [
    "temperature_lag1h", "humidity_lag1h", "wind_speed_lag1h",
    "general_diffuse_lag1h", "diffuse_lag1h",
]


def _make_observations(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2017-01-01 00:00", "2017-02-04 23:50", freq="10min", name="observation_time")
    hours = np.arange(len(idx), dtype=float) / 6.0
    daily = np.sin(2.0 * np.pi * (hours - 10.0) / 24.0)
    weekly = np.cos(2.0 * np.pi * hours / 168.0)

    z1 = 32000.0 + 6000.0 * daily + 1200.0 * weekly + rng.normal(0.0, 220.0, len(idx))
    z2 = 19000.0 + 3500.0 * daily + 900.0 * weekly + rng.normal(0.0, 160.0, len(idx))
    z3 = 16000.0 + 4200.0 * daily + 400.0 * weekly + rng.normal(0.0, 150.0, len(idx))
    temp = 17.0 + 5.5 * daily + rng.normal(0.0, 0.4, len(idx))
    hum = np.clip(62.0 - 12.0 * daily + rng.normal(0.0, 1.5, len(idx)), 15.0, 95.0)
    wind = np.where(rng.random(len(idx)) > 0.3, 4.9, 0.08)
    gen_diff = np.maximum(0.0, 700.0 * np.sin(2.0 * np.pi * (hours - 6.0) / 24.0))
    diff = np.maximum(0.0, 0.35 * gen_diff + rng.normal(0.0, 8.0, len(idx)))

    obs = pd.DataFrame(
        {
            "source_line": pd.Series(np.arange(len(idx), dtype=np.int64) + 2, index=idx, dtype="Int64"),
            "zone1_load": z1,
            "zone2_load": z2,
            "zone3_load": z3,
            "temperature": temp,
            "humidity": hum,
            "wind_speed": wind,
            "general_diffuse": gen_diff,
            "diffuse": diff,
            "event_id": pd.Series("", index=idx, dtype="string"),
        },
        index=idx,
    )
    transfer = (idx >= pd.Timestamp("2017-01-12 12:00")) & (idx < pd.Timestamp("2017-01-13 00:00"))
    obs.loc[transfer, "event_id"] = "mock_transfer_20170112"
    return obs


def _make_splits() -> dict:
    return {
        "folds": [
            {
                "train_start": "2017-01-08T00:00:00",
                "train_end": "2017-01-16T22:00:00",
                "eval_start": "2017-01-18T00:00:00",
                "eval_end": "2017-01-19T23:00:00",
            },
            {
                "train_start": "2017-01-08T00:00:00",
                "train_end": "2017-01-19T22:00:00",
                "eval_start": "2017-01-21T00:00:00",
                "eval_end": "2017-01-22T23:00:00",
            },
            {
                "train_start": "2017-01-08T00:00:00",
                "train_end": "2017-01-22T22:00:00",
                "eval_start": "2017-01-24T00:00:00",
                "eval_end": "2017-01-25T23:00:00",
            },
        ],
        "test": {
            "train_start": "2017-01-08T00:00:00",
            "train_end": "2017-01-26T22:00:00",
            "eval_start": "2017-01-28T00:00:00",
            "eval_end": "2017-02-04T23:00:00",
        },
    }


def _make_samples(obs: pd.DataFrame, zone: str = "zone1") -> pd.DataFrame:
    load_col = f"{zone}_load"
    origins = pd.date_range(obs.index.min().ceil("h"), obs.index.max().floor("h"), freq="h")
    hour = pd.Timedelta(hours=1)
    history = pd.DataFrame(index=origins)
    for lag, key in [(0, "load_now"), (1, "load_lag1h"), (2, "load_lag2h"), (24, "load_lag24h"), (168, "load_lag168h")]:
        history[key] = obs[load_col].reindex(origins - lag * hour).to_numpy()
    past_24 = pd.DataFrame({lag: obs[load_col].reindex(origins - lag * hour).to_numpy() for lag in range(24)}, index=origins)
    history["load_mean24h"] = past_24.mean(axis=1, skipna=False)
    history["load_max24h"] = past_24.max(axis=1, skipna=False)
    for col in ("temperature", "humidity", "wind_speed", "general_diffuse", "diffuse"):
        history[f"{col}_lag1h"] = obs[col].reindex(origins - hour).to_numpy()

    frames = []
    for h in range(1, 25):
        target = origins + h * hour
        frame = history.copy()
        frame["zone"] = zone
        frame["origin_time"] = origins
        frame["target_time"] = target
        frame["horizon"] = h
        frame["day_lag"] = obs[load_col].reindex(target - 24 * hour).to_numpy()
        frame["week_lag"] = obs[load_col].reindex(target - 168 * hour).to_numpy()
        for key, phase in [
            ("hour", target.hour / 24.0),
            ("weekday", target.dayofweek / 7.0),
            ("year", (target.dayofyear - 1) / 365.25),
        ]:
            frame[f"{key}_sin"] = np.sin(2.0 * np.pi * phase)
            frame[f"{key}_cos"] = np.cos(2.0 * np.pi * phase)
        frame["y_true"] = obs[load_col].reindex(target).to_numpy()
        frames.append(frame)

    ordered = ["zone", "origin_time", "target_time", "horizon", *BASE_FEATURES, *WEATHER_FEATURES, "y_true"]
    return pd.concat(frames, ignore_index=True)[ordered].sort_values(["origin_time", "horizon"], ignore_index=True)


def _metric_row(zone: str, split: str, fold: int, model: str, slice_name: str, horizon: int, y: np.ndarray, p: np.ndarray, expected_n: int) -> dict:
    err = p - y
    abs_err = np.abs(err)
    nz = y != 0
    return {
        "zone": zone,
        "split": split,
        "fold": fold,
        "model": model,
        "slice": slice_name,
        "horizon": horizon,
        "n": int(len(y)),
        "mae": float(abs_err.mean()),
        "rmse": float(np.sqrt(np.square(err).mean())),
        "mape_percent": float(100.0 * np.abs(err[nz] / y[nz]).mean()),
        "expected_n": int(expected_n),
        "coverage": float(len(y) / expected_n),
    }


def _make_predictions_and_scores(samples: pd.DataFrame, splits: dict, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed + 100)
    required = list(dict.fromkeys([*BASE_FEATURES, *WEATHER_FEATURES, "y_true", "day_lag", "week_lag"]))
    plans = [("validation", i + 1, b) for i, b in enumerate(splits["folds"])] + [("test", 0, splits["test"])]

    pred_frames = []
    score_rows = []
    for split, fold, bounds in plans:
        e_start, e_end = pd.Timestamp(bounds["eval_start"]), pd.Timestamp(bounds["eval_end"])
        scheduled = samples.loc[samples["origin_time"].between(e_start, e_end)].copy()
        expected_total = len(scheduled)
        inside = scheduled["target_time"] <= e_end
        valid_mask = inside & np.isfinite(scheduled[required].to_numpy(dtype=float)).all(axis=1)
        common = scheduled.loc[valid_mask].copy()

        for model, scale in (("ridge", 420.0), ("ridge_no_weather", 450.0)):
            noise = rng.normal(0.0, scale * (0.7 + common["horizon"].to_numpy() / 24.0), len(common))
            pred_frames.append(
                common[["zone", "origin_time", "target_time", "horizon", "y_true"]].assign(
                    split=split,
                    fold=fold,
                    model=model,
                    y_pred=common["y_true"].to_numpy(dtype=float) + noise,
                )
            )
            common[model] = pred_frames[-1]["y_pred"].to_numpy(dtype=float)

        common["day_prior"] = common["day_lag"].to_numpy(dtype=float)
        common["week_prior"] = common["week_lag"].to_numpy(dtype=float)
        for model in ("ridge", "ridge_no_weather", "day_prior", "week_prior"):
            score_rows.append(
                _metric_row("zone1", split, fold, model, "overall", 0, common["y_true"].to_numpy(), common[model].to_numpy(), expected_total)
            )
            for h in range(1, 25):
                sub = common.loc[common["horizon"].eq(h)]
                exp_h = int(scheduled["horizon"].eq(h).sum())
                score_rows.append(
                    _metric_row("zone1", split, fold, model, "horizon", h, sub["y_true"].to_numpy(), sub[model].to_numpy(), exp_h)
                )

    preds = pd.concat(pred_frames, ignore_index=True)[
        ["zone", "split", "fold", "model", "origin_time", "target_time", "horizon", "y_true", "y_pred"]
    ]
    scores = pd.DataFrame(score_rows)
    return preds, scores


def generate(dest: Path, seed: int = 42) -> list[Path]:
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    obs = _make_observations(seed=seed)
    splits = _make_splits()
    features = {"base": BASE_FEATURES, "weather": WEATHER_FEATURES}
    samples = _make_samples(obs, zone="zone1")
    preds, scores = _make_predictions_and_scores(samples, splits, seed=seed)

    forecast_origin = pd.Timestamp("2017-02-01 12:00:00")
    forecast = (
        preds.loc[
            preds["split"].eq("test")
            & preds["model"].eq("ridge")
            & preds["origin_time"].eq(forecast_origin),
            ["zone", "origin_time", "target_time", "horizon", "model", "y_pred"],
        ]
        .sort_values("horizon")
        .reset_index(drop=True)
    )

    obs.to_parquet(dest / "observations.parquet")
    (dest / "splits.json").write_text(json.dumps(splits, indent=2), encoding="utf-8")
    samples.to_parquet(dest / "samples_zone1.parquet", index=False)
    (dest / "features.json").write_text(json.dumps(features, indent=2), encoding="utf-8")
    preds.to_parquet(dest / "predictions.parquet", index=False)
    scores.to_csv(dest / "scores.csv", index=False)
    forecast.to_csv(dest / "forecast.csv", index=False)

    return sorted(dest.iterdir())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=ROOT / "data/tetouan_mock")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    files = generate(args.dest, seed=args.seed)
    total_kb = sum(p.stat().st_size for p in files if p.is_file()) / 1024.0
    print(f"Generated {len(files)} mock contract files in {args.dest} ({total_kb:.1f} KiB):")
    for p in files:
        print(f"  - {p.name}: {p.stat().st_size} bytes")


if __name__ == "__main__":
    main()
