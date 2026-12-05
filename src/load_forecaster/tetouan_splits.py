"""Role D (G2): Chronological train/validation/test splits for Tetouan."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .evaluation import temporal_folds

HOUR = pd.Timedelta(hours=1)
REQUIRED_BLOCK_KEYS = ("train_start", "train_end", "eval_start", "eval_end")


def extract_hourly_origins(obs: pd.DataFrame) -> pd.DatetimeIndex:
    """Extract a complete, gap-free HH:00 DatetimeIndex from observations."""
    if obs.empty:
        raise ValueError("observations table must not be empty")
    if not isinstance(obs.index, pd.DatetimeIndex):
        raise ValueError("observations.parquet must have a DatetimeIndex")
    if obs.index.tz is not None:
        raise ValueError("observations index must be naive (tz=None)")

    hourly = pd.DatetimeIndex(obs.index[obs.index.minute == 0]).sort_values().unique()
    if hourly.empty:
        raise ValueError("No on-hour (HH:00) timestamps found in observations")

    expected = pd.date_range(hourly.min(), hourly.max(), freq="h")
    if not hourly.equals(expected):
        raise ValueError("Hourly origin grid has gaps or irregular timestamps before splitting")
    return hourly


def _make_block(
    train_origins: pd.DatetimeIndex,
    eval_origins: pd.DatetimeIndex,
    gap_hours: int = 24,
) -> dict[str, str]:
    """Build one split block and enforce the minimum label embargo."""
    if len(train_origins) == 0 or len(eval_origins) == 0:
        raise ValueError("Train and evaluation origin blocks must be non-empty")

    train_start, train_end = train_origins[0], train_origins[-1]
    eval_start, eval_end = eval_origins[0], eval_origins[-1]

    if train_start > train_end or eval_start > eval_end:
        raise ValueError("Invalid split boundaries: start exceeds end")
    if train_end + gap_hours * HOUR >= eval_start:
        raise ValueError(
            f"Embargo >= {gap_hours}h violated: train_end={train_end}, eval_start={eval_start}"
        )

    return {
        "train_start": train_start.isoformat(),
        "train_end": train_end.isoformat(),
        "eval_start": eval_start.isoformat(),
        "eval_end": eval_end.isoformat(),
    }


def validate_splits(splits: dict, gap_hours: int = 24) -> dict:
    """Validate structure, chronological bounds, and >=24h embargo of splits."""
    if not isinstance(splits, dict) or not splits.get("folds") or "test" not in splits:
        raise ValueError("splits.json must contain non-empty 'folds' and 'test'")

    for idx, block in enumerate([*splits["folds"], splits["test"]]):
        for key in REQUIRED_BLOCK_KEYS:
            if key not in block:
                raise ValueError(f"Block #{idx} is missing required key {key!r}")
        t_start, t_end, e_start, e_end = (pd.Timestamp(block[k]) for k in REQUIRED_BLOCK_KEYS)
        if t_start > t_end or e_start > e_end:
            raise ValueError(f"Block #{idx} has invalid boundaries (start > end)")
        if t_end + gap_hours * HOUR >= e_start:
            raise ValueError(f"Block #{idx} violates embargo >= {gap_hours}h")
    return splits


def build_tetouan_splits(
    origins: pd.DatetimeIndex,
    n_folds: int = 3,
    val_days: int = 28,
    gap_hours: int = 24,
) -> dict:
    """Create 80/20 dev/test split with expanding validation folds and >=24h embargo."""
    if n_folds < 1 or val_days < 1 or gap_hours < 1:
        raise ValueError("n_folds, val_days, and gap_hours must be positive integers")

    origins = pd.DatetimeIndex(origins)
    cut = len(origins) * 4 // 5
    if cut <= gap_hours or cut >= len(origins):
        raise ValueError("Origin grid is too short for an 80/20 split with embargo")

    dev_origins = origins[:cut]
    test_eval_origins = origins[cut:]
    test_train_origins = origins[: cut - gap_hours]

    folds = [
        _make_block(train_idx, val_idx, gap_hours=gap_hours)
        for train_idx, val_idx in temporal_folds(
            dev_origins,
            n_splits=n_folds,
            test_size=val_days * 24,
            gap=gap_hours,
            max_horizon=gap_hours,
        )
    ]
    test_block = _make_block(test_train_origins, test_eval_origins, gap_hours=gap_hours)
    return validate_splits({"folds": folds, "test": test_block}, gap_hours=gap_hours)


def save_splits(splits: dict, out_path: Path | str) -> Path:
    """Validate and write splits.json with UTF-8 encoding."""
    validate_splits(splits)
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(splits, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return path


def load_splits(splits_path: Path | str, gap_hours: int = 24) -> dict:
    """Read and validate splits.json from disk."""
    splits = json.loads(Path(splits_path).read_text(encoding="utf-8"))
    return validate_splits(splits, gap_hours=gap_hours)


def generate_splits_from_observations(
    obs_path: Path | str,
    out_path: Path | str,
    n_folds: int = 3,
    val_days: int = 28,
    gap_hours: int = 24,
) -> dict:
    """Read observations.parquet, build chronological splits, and save splits.json."""
    obs = pd.read_parquet(obs_path)
    origins = extract_hourly_origins(obs)
    splits = build_tetouan_splits(
        origins,
        n_folds=n_folds,
        val_days=val_days,
        gap_hours=gap_hours,
    )
    save_splits(splits, out_path)
    return splits
