"""Role D (G5): Fair common-pair evaluation and naive baselines for Tetouan."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .tetouan_splits import HOUR, load_splits, validate_splits

PAIR_KEY = ["zone", "origin_time", "target_time", "horizon"]
PRED_KEY = ["zone", "split", "fold", "model", "origin_time", "target_time", "horizon"]
SCORES_COLUMNS = [
    "zone",
    "split",
    "fold",
    "model",
    "slice",
    "horizon",
    "n",
    "mae",
    "rmse",
    "mape_percent",
    "expected_n",
    "coverage",
]
DEFAULT_HORIZONS = list(range(1, 25))


def _check_horizon_targets(df: pd.DataFrame, label: str) -> pd.DataFrame:
    """Normalize timestamps/horizons and enforce target_time == origin_time + horizon * 1h."""
    out = df.copy()
    out["origin_time"] = pd.to_datetime(out["origin_time"], errors="raise")
    out["target_time"] = pd.to_datetime(out["target_time"], errors="raise")
    horizons = pd.to_numeric(out["horizon"], errors="raise")
    if horizons.isna().any() or not np.array_equal(horizons.to_numpy(), horizons.astype(int).to_numpy()):
        raise ValueError(f"{label}: horizon must be an integer")
    out["horizon"] = horizons.astype(int)
    if not out["horizon"].between(1, 24).all():
        raise ValueError(f"{label}: horizon must lie in 1..24")
    expected_targets = out["origin_time"] + pd.to_timedelta(out["horizon"], unit="h")
    if not out["target_time"].eq(expected_targets).all():
        raise ValueError(f"{label}: target_time must equal origin_time + horizon hours")
    return out


def validate_samples(samples: pd.DataFrame, zone: str | None = None) -> pd.DataFrame:
    """Validate required Role B columns, unique keys, and target timestamps."""
    required = ["zone", "origin_time", "target_time", "horizon", "day_lag", "week_lag", "y_true"]
    missing = [col for col in required if col not in samples.columns]
    if missing:
        raise ValueError(f"samples missing required columns: {missing}")
    if samples.empty:
        raise ValueError("samples table must not be empty")

    df = _check_horizon_targets(samples, "samples")
    if zone is not None:
        df = df.loc[df["zone"].eq(zone)].copy()
        if df.empty:
            raise ValueError(f"samples has no rows for zone={zone!r}")
    if df.duplicated(PAIR_KEY).any():
        raise ValueError("samples contains duplicate (zone, origin_time, target_time, horizon) keys")
    return df


def validate_predictions(preds: pd.DataFrame, zone: str | None = None) -> pd.DataFrame:
    """Validate required Role C columns, finite values, unique keys, and target timestamps."""
    required = [*PRED_KEY, "y_true", "y_pred"]
    missing = [col for col in required if col not in preds.columns]
    if missing:
        raise ValueError(f"predictions missing required columns: {missing}")
    if preds.empty:
        raise ValueError("predictions table must not be empty")

    df = _check_horizon_targets(preds, "predictions")
    if zone is not None:
        df = df.loc[df["zone"].eq(zone)].copy()
        if df.empty:
            raise ValueError(f"predictions has no rows for zone={zone!r}")
    if not df["split"].isin(["validation", "test"]).all():
        raise ValueError("predictions split must be 'validation' or 'test'")
    if df.duplicated(PRED_KEY).any():
        raise ValueError("predictions contains duplicate forecast keys")

    for col in ("y_true", "y_pred"):
        vals = pd.to_numeric(df[col], errors="raise").to_numpy(dtype=float)
        if not np.isfinite(vals).all():
            raise ValueError(f"predictions column {col} contains NaN or +/-inf")
        df[col] = vals
    return df


def compute_core_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    expected_n: int,
) -> dict[str, float | int]:
    """Compute Stage-1 G5 error and coverage metrics on aligned non-empty arrays."""
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(y_pred, dtype=float)
    if len(y) == 0 or expected_n <= 0:
        raise ValueError("Metrics require non-empty aligned pairs and positive expected_n")
    if not np.isfinite(y).all() or not np.isfinite(p).all() or (y <= 0).any():
        raise ValueError("Metrics require positive finite y_true and finite y_pred")

    err = p - y
    abs_err = np.abs(err)
    return {
        "n": int(len(y)),
        "mae": float(abs_err.mean()),
        "rmse": float(np.sqrt(np.square(err).mean())),
        "mape_percent": float(100.0 * np.abs(err / y).mean()),
        "expected_n": int(expected_n),
        "coverage": float(len(y) / expected_n),
    }


def align_common_pairs(
    observed: pd.DataFrame,
    preds_block: pd.DataFrame,
    ml_models: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    """Verify label agreement and keep only pairs valid across all models and baselines."""
    if observed.empty:
        raise ValueError("No valid observed in-block pairs found for evaluation")
    if preds_block.empty:
        raise ValueError("No predictions found for evaluation block")

    checked = preds_block.merge(
        observed[[*PAIR_KEY, "y_true"]],
        on=PAIR_KEY,
        how="left",
        validate="many_to_one",
        suffixes=("", "_observed"),
    )
    if checked["y_true_observed"].isna().any():
        raise ValueError("Predictions contain pairs outside valid observed evaluation targets")
    if not np.allclose(checked["y_true"], checked["y_true_observed"], rtol=1e-9, atol=1e-9):
        raise ValueError("Prediction y_true disagrees with Role B sample y_true")

    pivoted = preds_block.pivot(index=PAIR_KEY, columns="model", values="y_pred")
    wide = observed.merge(pivoted, on=PAIR_KEY, how="left", validate="one_to_one").rename(
        columns={"day_lag": "day_prior", "week_lag": "week_prior"}
    )

    all_models = [*ml_models, "day_prior", "week_prior"]
    for col in all_models:
        if col not in wide.columns:
            wide[col] = np.nan

    values = wide[all_models].to_numpy(dtype=float)
    common_mask = np.isfinite(values).all(axis=1)
    common = wide.loc[common_mask].copy()
    if common.empty:
        raise ValueError("Zero common valid pairs across models and naive baselines")
    return common, all_models


def score_zone_predictions(
    samples: pd.DataFrame,
    preds: pd.DataFrame,
    splits: dict,
    zone: str = "zone1",
    horizons: list[int] | None = None,
) -> pd.DataFrame:
    """Evaluate all ML models and day_prior/week_prior fairly on common pairs for one zone."""
    validate_splits(splits)
    horizons = list(DEFAULT_HORIZONS if horizons is None else horizons)
    samples_z = validate_samples(samples, zone=zone)
    preds_z = validate_predictions(preds, zone=zone)

    plans = [("validation", i + 1, block) for i, block in enumerate(splits["folds"])] + [
        ("test", 0, splits["test"])
    ]
    expected_blocks = {(split, fold) for split, fold, _ in plans}
    actual_blocks = {
        (str(split), int(fold))
        for split, fold in preds_z[["split", "fold"]].drop_duplicates().itertuples(index=False, name=None)
    }
    if actual_blocks != expected_blocks:
        raise ValueError(
            f"Prediction blocks for {zone!r} do not match splits.json: "
            f"expected={sorted(expected_blocks)}, got={sorted(actual_blocks)}"
        )

    ml_models = list(dict.fromkeys(preds_z["model"].astype(str).tolist()))
    rows: list[dict] = []

    for split, fold, bounds in plans:
        e_start = pd.Timestamp(bounds["eval_start"])
        e_end = pd.Timestamp(bounds["eval_end"])
        scheduled_origins = int((e_end - e_start) / HOUR) + 1
        expected_total = scheduled_origins * len(horizons)

        scheduled = samples_z.loc[
            samples_z["origin_time"].between(e_start, e_end)
            & samples_z["horizon"].isin(horizons),
            [*PAIR_KEY, "y_true", "day_lag", "week_lag"],
        ].copy()

        y_vals = pd.to_numeric(scheduled["y_true"], errors="coerce").to_numpy(dtype=float)
        observed_mask = (
            scheduled["target_time"].le(e_end).to_numpy()
            & np.isfinite(y_vals)
            & (y_vals > 0)
        )
        observed = scheduled.loc[observed_mask].copy()

        preds_block = preds_z.loc[preds_z["split"].eq(split) & preds_z["fold"].eq(fold)].copy()
        common, all_models = align_common_pairs(observed, preds_block, ml_models)

        for model in all_models:
            rows.append(
                {
                    "zone": zone,
                    "split": split,
                    "fold": fold,
                    "model": model,
                    "slice": "overall",
                    "horizon": 0,
                    **compute_core_metrics(
                        common["y_true"].to_numpy(dtype=float),
                        common[model].to_numpy(dtype=float),
                        expected_n=expected_total,
                    ),
                }
            )
            for h in horizons:
                sub = common.loc[common["horizon"].eq(h)]
                if sub.empty:
                    raise ValueError(f"No common valid pairs for {zone} {split} fold={fold} h={h}")
                rows.append(
                    {
                        "zone": zone,
                        "split": split,
                        "fold": fold,
                        "model": model,
                        "slice": "horizon",
                        "horizon": h,
                        **compute_core_metrics(
                            sub["y_true"].to_numpy(dtype=float),
                            sub[model].to_numpy(dtype=float),
                            expected_n=scheduled_origins,
                        ),
                    }
                )

    return pd.DataFrame(rows)[SCORES_COLUMNS]


def save_scores(scores: pd.DataFrame, out_path: Path | str) -> Path:
    """Write scores.csv in strict G5 column order."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    scores[SCORES_COLUMNS].to_csv(path, index=False)
    return path


def evaluate_run(
    data_dir: Path | str,
    run_dir: Path | str,
    zones: list[str] | None = None,
    out_path: Path | str | None = None,
) -> pd.DataFrame:
    """Load Role B/C/D artifacts from directories, score fairly, and optionally save scores.csv."""
    data_dir = Path(data_dir)
    run_dir = Path(run_dir)
    splits = load_splits(data_dir / "splits.json")
    preds = pd.read_parquet(run_dir / "predictions.parquet")

    target_zones = (
        list(zones)
        if zones is not None
        else list(dict.fromkeys(preds["zone"].astype(str).tolist()))
    )
    if not target_zones:
        raise ValueError("No zones found to evaluate")

    frames = []
    for zone in target_zones:
        samples_path = data_dir / f"samples_{zone}.parquet"
        if not samples_path.is_file():
            raise FileNotFoundError(f"Missing sample file for {zone!r}: {samples_path}")
        samples = pd.read_parquet(samples_path)
        frames.append(score_zone_predictions(samples, preds, splits, zone=zone))

    scores = pd.concat(frames, ignore_index=True)[SCORES_COLUMNS]
    if out_path is not None:
        save_scores(scores, out_path)
    return scores
