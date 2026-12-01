"""Stage-1 I/O contract validator for parallel Tetouan development."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LOAD_COLS = ["zone1_load", "zone2_load", "zone3_load"]
WEATHER_COLS = ["temperature", "humidity", "wind_speed", "general_diffuse", "diffuse"]
NUMERIC_OBS_COLS = [*LOAD_COLS, *WEATHER_COLS]
FORBIDDEN_FEATURE_COLS = {"zone", "origin_time", "target_time", "horizon", "y_true", "source_line", "event_id"}
SCORES_REQUIRED_COLS = [
    "zone", "split", "fold", "model", "slice", "horizon",
    "n", "mae", "rmse", "mape_percent", "expected_n", "coverage",
]
FORECAST_REQUIRED_COLS = ["zone", "origin_time", "target_time", "horizon", "model", "y_pred"]


def _require_columns(df: pd.DataFrame, required: list[str], label: str) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"{label}: thiếu cột bắt buộc {missing}")


def _check_horizon_targets(df: pd.DataFrame, label: str) -> None:
    origins = pd.to_datetime(df["origin_time"], errors="raise")
    targets = pd.to_datetime(df["target_time"], errors="raise")
    horizons = pd.to_numeric(df["horizon"], errors="raise")
    if horizons.isna().any() or not np.array_equal(horizons.to_numpy(), horizons.astype(int).to_numpy()):
        raise ValueError(f"{label}: cột horizon phải là số nguyên")
    h_int = horizons.astype(int)
    if not h_int.between(1, 24).all():
        raise ValueError(f"{label}: horizon phải nằm trong khoảng 1..24")
    if not targets.eq(origins + pd.to_timedelta(h_int, unit="h")).all():
        raise ValueError(f"{label}: target_time phải bằng origin_time + horizon giờ")


def _check_scores(scores_path: Path) -> str:
    if not scores_path.is_file():
        raise FileNotFoundError(f"scores.csv: không tìm thấy tệp {scores_path}")
    df = pd.read_csv(scores_path)
    _require_columns(df, SCORES_REQUIRED_COLS, "scores.csv")
    if df.empty:
        raise ValueError("scores.csv: bảng điểm rỗng")
    key_cols = ["zone", "split", "fold", "model", "slice", "horizon"]
    if df.duplicated(key_cols).any():
        raise ValueError("scores.csv: trùng khóa (zone, split, fold, model, slice, horizon)")
    for col in ("mae", "rmse", "mape_percent"):
        vals = pd.to_numeric(df[col], errors="raise").to_numpy(dtype=float)
        if not np.isfinite(vals).all() or (vals < 0).any():
            raise ValueError(f"scores.csv: cột {col} chứa giá trị âm hoặc không hữu hạn")
    cov = pd.to_numeric(df["coverage"], errors="raise").dropna()
    if ((cov < 0) | (cov > 1)).any():
        raise ValueError("scores.csv: coverage phải nằm trong [0, 1]")
    return f"scores.csv ({len(df)} dòng)"


def check_role_a(data_dir: Path) -> str:
    """Validate G1: observations.parquet owned by Role A."""
    obs_path = Path(data_dir) / "observations.parquet"
    if not obs_path.is_file():
        raise FileNotFoundError(f"Role A: không tìm thấy {obs_path}")
    obs = pd.read_parquet(obs_path)
    if obs.empty:
        raise ValueError("Role A: observations.parquet rỗng")
    if obs.index.name != "observation_time":
        raise ValueError(f"Role A: index phải tên là 'observation_time', hiện là {obs.index.name!r}")
    if not isinstance(obs.index, pd.DatetimeIndex):
        raise ValueError("Role A: index observation_time phải là DatetimeIndex")
    if obs.index.tz is not None:
        raise ValueError("Role A: observation_time phải là naive timestamp (không timezone)")
    if not obs.index.is_unique or not obs.index.is_monotonic_increasing:
        raise ValueError("Role A: observation_time phải duy nhất và tăng dần")
    if not (obs.index == obs.index.floor("10min")).all():
        raise ValueError("Role A: observation_time phải khớp lưới 10 phút")

    _require_columns(obs, NUMERIC_OBS_COLS, "Role A (observations.parquet)")
    for col in NUMERIC_OBS_COLS:
        if not pd.api.types.is_numeric_dtype(obs[col].dtype):
            raise ValueError(f"Role A: cột {col} phải có kiểu số")
        arr = obs[col].to_numpy(dtype=float)
        if np.isinf(arr).any():
            raise ValueError(f"Role A: cột {col} chứa +/-inf")
    for col in LOAD_COLS:
        non_null = obs[col].dropna()
        if non_null.le(0).any():
            raise ValueError(f"Role A: cột tải {col} phải > 0")

    if "source_line" in obs.columns:
        sl = obs["source_line"]
        if not pd.api.types.is_integer_dtype(sl.dtype):
            raise ValueError(f"Role A: source_line phải là kiểu số nguyên (kể cả nullable Int64), hiện là {sl.dtype}")
        non_null_sl = sl.dropna()
        if non_null_sl.lt(2).any():
            raise ValueError("Role A: source_line hiện hữu phải >= 2")

    if "event_id" in obs.columns:
        ev = obs["event_id"]
        if not (pd.api.types.is_string_dtype(ev.dtype) or ev.dtype == object):
            raise ValueError(f"Role A: event_id phải là kiểu chuỗi/object, hiện là {ev.dtype}")
        if not all(isinstance(v, str) for v in ev.dropna()):
            raise ValueError("Role A: các giá trị không null của event_id phải là str")

    return f"Role A PASS: observations.parquet ({len(obs)} dòng, {len(obs.columns)} cột)"


def check_role_b(data_dir: Path, zone: str = "zone1") -> str:
    """Validate G3: samples_<zone>.parquet and features.json owned by Role B."""
    data_dir = Path(data_dir)
    feat_path = data_dir / "features.json"
    samples_path = data_dir / f"samples_{zone}.parquet"
    if not feat_path.is_file():
        raise FileNotFoundError(f"Role B: không tìm thấy {feat_path}")
    if not samples_path.is_file():
        raise FileNotFoundError(f"Role B: không tìm thấy {samples_path}")

    features = json.loads(feat_path.read_text(encoding="utf-8"))
    if not isinstance(features, dict) or "base" not in features or "weather" not in features:
        raise ValueError("Role B: features.json phải có khóa 'base' và 'weather'")
    base = list(features["base"])
    weather = list(features["weather"])
    if not base or not weather:
        raise ValueError("Role B: 'base' và 'weather' không được rỗng")
    if set(base) & set(weather):
        raise ValueError("Role B: 'base' và 'weather' không được trùng cột")
    all_feats = base + weather
    if len(set(all_feats)) != len(all_feats):
        raise ValueError("Role B: features.json chứa cột lặp")
    leaked = set(all_feats) & FORBIDDEN_FEATURE_COLS
    if leaked:
        raise ValueError(f"Role B: features.json không được chứa cột khóa/nhãn/siêu dữ liệu: {sorted(leaked)}")

    samples = pd.read_parquet(samples_path)
    if samples.empty:
        raise ValueError(f"Role B: {samples_path.name} rỗng")
    required = ["zone", "origin_time", "target_time", "horizon", "day_lag", "week_lag", "y_true", *all_feats]
    _require_columns(samples, required, f"Role B ({samples_path.name})")
    if not samples["zone"].eq(zone).all():
        raise ValueError(f"Role B: mọi dòng trong {samples_path.name} phải có zone == {zone!r}")
    _check_horizon_targets(samples, f"Role B ({samples_path.name})")
    if samples.duplicated(["zone", "origin_time", "target_time", "horizon"]).any():
        raise ValueError(f"Role B: trùng khóa (zone, origin_time, target_time, horizon) trong {samples_path.name}")

    return f"Role B PASS: {samples_path.name} ({len(samples)} dòng) + features.json ({len(all_feats)} đặc trưng)"


def check_role_c(run_dir: Path) -> str:
    """Validate G4: predictions.parquet owned by Role C."""
    pred_path = Path(run_dir) / "predictions.parquet"
    if not pred_path.is_file():
        raise FileNotFoundError(f"Role C: không tìm thấy {pred_path}")
    preds = pd.read_parquet(pred_path)
    if preds.empty:
        raise ValueError("Role C: predictions.parquet rỗng")
    required = ["zone", "split", "fold", "model", "origin_time", "target_time", "horizon", "y_true", "y_pred"]
    _require_columns(preds, required, "Role C (predictions.parquet)")
    if not preds["split"].isin(["validation", "test"]).all():
        raise ValueError("Role C: split chỉ nhận 'validation' hoặc 'test'")
    _check_horizon_targets(preds, "Role C (predictions.parquet)")
    key_cols = ["zone", "split", "fold", "model", "origin_time", "target_time", "horizon"]
    if preds.duplicated(key_cols).any():
        raise ValueError("Role C: trùng khóa dự báo trong predictions.parquet")
    for col in ("y_true", "y_pred"):
        arr = pd.to_numeric(preds[col], errors="raise").to_numpy(dtype=float)
        if not np.isfinite(arr).all():
            raise ValueError(f"Role C: cột {col} chứa NaN hoặc +/-inf")
    return f"Role C PASS: predictions.parquet ({len(preds)} dòng, {preds['model'].nunique()} mô hình)"


def check_role_d(data_dir: Path, run_dir: Path) -> str:
    """Validate G2 & G5: splits.json and scores.csv owned by Role D."""
    splits_path = Path(data_dir) / "splits.json"
    if not splits_path.is_file():
        raise FileNotFoundError(f"Role D: không tìm thấy {splits_path}")
    splits = json.loads(splits_path.read_text(encoding="utf-8"))
    if not isinstance(splits, dict) or not splits.get("folds") or "test" not in splits:
        raise ValueError("Role D: splits.json phải có 'folds' (không rỗng) và 'test'")
    hour24 = pd.Timedelta(hours=24)
    for idx, block in enumerate([*splits["folds"], splits["test"]]):
        for key in ("train_start", "train_end", "eval_start", "eval_end"):
            if key not in block:
                raise ValueError(f"Role D: block #{idx} trong splits.json thiếu khóa {key!r}")
        t_start, t_end, e_start, e_end = (pd.Timestamp(block[k]) for k in ("train_start", "train_end", "eval_start", "eval_end"))
        if t_start > t_end or e_start > e_end:
            raise ValueError(f"Role D: ranh giới thời gian không hợp lệ ở block #{idx}")
        if t_end + hour24 >= e_start:
            raise ValueError(f"Role D: vi phạm embargo >= 24h ở block #{idx} (train_end + 24h >= eval_start)")
    scores_info = _check_scores(Path(run_dir) / "scores.csv")
    return f"Role D PASS: splits.json ({len(splits['folds'])} folds + test) + {scores_info}"


def check_role_e(run_dir: Path) -> str:
    """Validate G6 (+ G5 consistency): forecast.csv and scores.csv for Role E."""
    run_dir = Path(run_dir)
    fc_path = run_dir / "forecast.csv"
    if not fc_path.is_file():
        raise FileNotFoundError(f"Role E: không tìm thấy {fc_path}")
    fc = pd.read_csv(fc_path)
    if fc.empty:
        raise ValueError("Role E: forecast.csv rỗng")
    _require_columns(fc, FORECAST_REQUIRED_COLS, "Role E (forecast.csv)")
    _check_horizon_targets(fc, "Role E (forecast.csv)")
    y_pred = pd.to_numeric(fc["y_pred"], errors="raise").to_numpy(dtype=float)
    if not np.isfinite(y_pred).all():
        raise ValueError("Role E: forecast.csv chứa y_pred không hữu hạn")
    expected_horizons = list(range(1, 25))
    for (zone, model, origin), group in fc.groupby(["zone", "model", "origin_time"]):
        got = sorted(pd.to_numeric(group["horizon"]).astype(int).tolist())
        if got != expected_horizons:
            raise ValueError(f"Role E: forecast ({zone}, {model}, {origin}) phải có đủ 24 bước 1..24, hiện có {len(got)} dòng")
    scores_info = _check_scores(run_dir / "scores.csv")
    return f"Role E PASS: forecast.csv ({len(fc)} dòng) + {scores_info}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=["A", "B", "C", "D", "E", "all"], default="all")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data/tetouan_mock")
    parser.add_argument("--run-dir", type=Path, default=ROOT / "data/tetouan_mock")
    parser.add_argument("--zone", default="zone1")
    args = parser.parse_args(argv)

    checks = {
        "A": lambda: check_role_a(args.data_dir),
        "B": lambda: check_role_b(args.data_dir, args.zone),
        "C": lambda: check_role_c(args.run_dir),
        "D": lambda: check_role_d(args.data_dir, args.run_dir),
        "E": lambda: check_role_e(args.run_dir),
    }
    selected = ["A", "B", "C", "D", "E"] if args.role == "all" else [args.role]
    try:
        for role in selected:
            print(checks[role]())
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"CONTRACT CHECK FAILED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
