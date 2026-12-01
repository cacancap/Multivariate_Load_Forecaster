"""Noise robustness evaluation and training contamination diagnostics for Tetouan."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .models import build_model
from .resources import ResourceRecorder
from .tetouan_data import _samples

KEY = ["origin_time", "target_time", "horizon"]
WEATHER_COLS = ["temperature", "humidity", "wind_speed", "general_diffuse", "diffuse"]
ALL_SENSOR_COLS = ["load", *WEATHER_COLS]
ML_MODELS = ["ridge", "ridge_no_weather", "random_forest", "svr"]
ALL_MODELS = [*ML_MODELS, "day_prior", "week_prior"]
TRAIN_CONTAM_MODELS = ["ridge", "random_forest", "svr", "huber"]


def _save_json(path: Path, obj: dict | list) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    tmp.replace(path)


def _derived_seed(*parts) -> int:
    token = "|".join(str(p) for p in parts).encode("utf-8")
    return int.from_bytes(hashlib.sha256(token).digest()[:8], "little")


def compute_extended_metrics(truth, pred, baseline_mae: float | None = None) -> dict[str, float]:
    """Compute average, tail, signed-bias, and skill metrics on aligned predictions."""
    y = np.asarray(truth, dtype=float)
    p = np.asarray(pred, dtype=float)
    if len(y) == 0:
        return {k: np.nan for k in (
            "n", "mae", "rmse", "mape_percent", "wape_percent",
            "p90_ae", "p95_ae", "p99_ae", "max_ae", "mbe_signed", "skill_vs_day_prior",
        )}
    error = p - y
    abs_err = np.abs(error)
    nz = y != 0
    abs_y_sum = float(np.abs(y).sum())
    mae = float(abs_err.mean())
    skill = float(1.0 - mae / baseline_mae) if baseline_mae and baseline_mae > 0 else np.nan
    return {
        "n": int(len(y)),
        "mae": mae,
        "rmse": float(np.sqrt(np.square(error).mean())),
        "mape_percent": float(100.0 * np.abs(error[nz] / y[nz]).mean()) if nz.any() else np.nan,
        "wape_percent": float(100.0 * abs_err.sum() / abs_y_sum) if abs_y_sum > 0 else np.nan,
        "p90_ae": float(np.percentile(abs_err, 90)),
        "p95_ae": float(np.percentile(abs_err, 95)),
        "p99_ae": float(np.percentile(abs_err, 99)),
        "max_ae": float(abs_err.max()),
        "mbe_signed": float(error.mean()),
        "skill_vs_day_prior": skill,
    }


def compute_clean_and_stability(out: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute extended clean test metrics and validation fold stability."""
    out = Path(out)
    preds = pd.read_parquet(out / "all_predictions.parquet")
    common = preds.loc[preds["on_common"].astype(bool)].copy()

    test_df = common.loc[common["split"].eq("test")]
    baseline_mae = None
    day_rows = test_df.loc[test_df["model"].eq("day_prior")]
    if not day_rows.empty:
        baseline_mae = float(np.abs(day_rows["y_pred"] - day_rows["y_true"]).mean())

    clean_rows = []
    for model in sorted(test_df["model"].unique()):
        part = test_df.loc[test_df["model"].eq(model)]
        clean_rows.append({"model": model, **compute_extended_metrics(part["y_true"], part["y_pred"], baseline_mae)})
    clean_ext = pd.DataFrame(clean_rows).sort_values("wape_percent", kind="mergesort").reset_index(drop=True)
    clean_ext.to_csv(out / "robustness_clean_extended.csv", index=False)

    val_df = common.loc[common["split"].eq("validation")]
    fold_rows = []
    for (model, fold), part in val_df.groupby(["model", "fold"]):
        fold_rows.append({"model": model, "fold": int(fold), **compute_extended_metrics(part["y_true"], part["y_pred"])})
    per_fold = pd.DataFrame(fold_rows)
    stab_rows = []
    for model, group in per_fold.groupby("model"):
        row = {"model": model, "n_folds": int(len(group))}
        for metric in ("mae", "mape_percent", "wape_percent", "p95_ae"):
            vals = group[metric].to_numpy(dtype=float)
            row[f"{metric}_mean"] = float(np.mean(vals))
            row[f"{metric}_std"] = float(np.std(vals, ddof=0))
            row[f"{metric}_min"] = float(np.min(vals))
            row[f"{metric}_max"] = float(np.max(vals))
        stab_rows.append(row)
    stability = pd.DataFrame(stab_rows).sort_values("wape_percent_mean", kind="mergesort").reset_index(drop=True)
    stability.to_csv(out / "robustness_fold_stability.csv", index=False)
    return clean_ext, stability


def compute_train_stds(obs: pd.DataFrame, splits: dict) -> dict[str, float]:
    """Compute sensor standard deviations strictly within the training window."""
    train_start = pd.Timestamp(splits["test"]["train_start"])
    train_end = pd.Timestamp(splits["test"]["train_end"])
    hourly = (obs.index == obs.index.floor("h")) & (obs.index >= train_start) & (obs.index <= train_end)
    train_obs = obs.loc[hourly]
    if train_obs.empty:
        raise ValueError("No hourly training observations found to compute sensor stds")
    return {
        col: float(train_obs[col].dropna().std(ddof=0))
        for col in ALL_SENSOR_COLS
        if col in train_obs.columns
    }


def perturb_gaussian(
    obs: pd.DataFrame,
    cols: list[str],
    sigma: float,
    train_stds: dict[str, float],
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Add zero-mean Gaussian noise scaled by train std on hourly observation rows."""
    out = obs.copy()
    if sigma == 0:
        return out
    hourly_mask = out.index == out.index.floor("h")
    n_hourly = int(hourly_mask.sum())
    for col in cols:
        scale = float(sigma) * float(train_stds[col])
        noise = rng.normal(0.0, scale, size=n_hourly)
        out.loc[hourly_mask, col] = out.loc[hourly_mask, col].to_numpy(dtype=float) + noise
    return out


def perturb_spikes(
    obs: pd.DataFrame,
    col: str,
    rate: float,
    magnitude_rel: float,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Inject random +/- relative spikes on a fraction of hourly observations."""
    out = obs.copy()
    if rate == 0:
        return out
    hourly_mask = out.index == out.index.floor("h")
    hourly_idx = out.index[hourly_mask]
    selected = rng.random(len(hourly_idx)) < rate
    n_sel = int(selected.sum())
    if n_sel == 0:
        return out
    signs = rng.choice(np.array([-1.0, 1.0]), size=n_sel)
    target_idx = hourly_idx[selected]
    out.loc[target_idx, col] = out.loc[target_idx, col].to_numpy(dtype=float) * (1.0 + signs * magnitude_rel)
    return out


def perturb_stale(obs: pd.DataFrame, cols: list[str], stale_hours: int) -> pd.DataFrame:
    """Simulate stale sensors by serving readings delayed by stale_hours."""
    out = obs.copy()
    if stale_hours == 0:
        return out
    shifted_index = out.index - pd.Timedelta(hours=int(stale_hours))
    for col in cols:
        out[col] = obs[col].reindex(shifted_index).to_numpy()
    return out


def _extract_fast_rbf(estimator):
    """Extract BLAS-vectorizable RBF SVR weights when applicable."""
    regressor = getattr(estimator, "regressor_", None)
    transformer = getattr(estimator, "transformer_", None)
    steps = getattr(regressor, "named_steps", None)
    if regressor is None or transformer is None or not steps:
        return None
    sx = steps.get("standardscaler")
    svr = steps.get("svr")
    if sx is None or svr is None or getattr(svr, "kernel", None) != "rbf":
        return None
    sv = np.asarray(svr.support_vectors_, dtype=float)
    return (
        sx,
        transformer,
        np.ascontiguousarray(sv.T),
        np.sum(sv * sv, axis=1),
        float(svr._gamma),
        svr.dual_coef_.ravel(),
        float(svr.intercept_[0]),
    )


def _load_saved_models(out: Path, models: list[str], horizons: list[int]) -> dict[tuple[str, int], dict]:
    cache: dict[tuple[str, int], dict] = {}
    models_dir = Path(out) / "models"
    for model in models:
        for h in horizons:
            state = joblib.load(models_dir / f"{model}-h{h}.joblib")
            if state["horizon"] != h or state["model"] != model:
                raise ValueError(f"Model metadata mismatch for {model} h={h}")
            fast_rbf = _extract_fast_rbf(state["estimator"])
            if fast_rbf is not None:
                state["_fast_rbf"] = fast_rbf
            cache[(model, h)] = state
    return cache


def _predict_cached(
    cache: dict[tuple[str, int], dict],
    rows: pd.DataFrame,
    model: str,
) -> np.ndarray:
    result = np.empty(len(rows), dtype=float)
    for h, group in rows.groupby("horizon"):
        state = cache[(model, int(h))]
        if group["origin_time"].le(state["latest_train_target"]).any():
            raise ValueError("Requested forecast precedes availability of training labels")
        x = group[state["columns"]].to_numpy(dtype=float)
        if not np.isfinite(x).all():
            raise ValueError(f"Non-finite perturbed features for {model} h={h}")
        fast_rbf = state.get("_fast_rbf")
        if fast_rbf is not None:
            sx, sy, sv_t, sv_norm2, gamma, coef, intercept = fast_rbf
            xs = sx.transform(x)
            sq = np.sum(xs * xs, axis=1, keepdims=True) + sv_norm2 - 2.0 * (xs @ sv_t)
            k = np.exp(-gamma * np.maximum(sq, 0.0))
            ys = k @ coef + intercept
            result[group.index] = sy.inverse_transform(ys.reshape(-1, 1)).ravel()
        else:
            result[group.index] = state["estimator"].predict(x)
    return result


def run_inference_stress_test(
    obs: pd.DataFrame,
    splits: dict,
    out: Path,
    seeds: tuple[int, ...] = (42, 43, 44, 45, 46),
    smoke: bool = False,
) -> pd.DataFrame:
    """Run sensor-level perturbation stress tests on saved models using clean y_true."""
    out = Path(out)
    all_preds = pd.read_parquet(out / "all_predictions.parquet")
    test_common = all_preds.loc[all_preds["split"].eq("test") & all_preds["on_common"].astype(bool)].copy()
    if test_common.empty:
        raise ValueError("No common test predictions found for inference stress test")

    clean_ref = (
        test_common[[*KEY, "y_true"]]
        .drop_duplicates(subset=KEY)
        .sort_values(KEY, kind="mergesort")
        .reset_index(drop=True)
    )
    clean_by_model = {
        m: test_common.loc[test_common["model"].eq(m), [*KEY, "y_pred"]]
        .sort_values(KEY, kind="mergesort")["y_pred"]
        .to_numpy(dtype=float)
        for m in test_common["model"].unique()
    }
    test_origins = pd.DatetimeIndex(clean_ref["origin_time"].drop_duplicates().sort_values())
    horizons = sorted(int(h) for h in clean_ref["horizon"].unique())
    available_ml = [m for m in ML_MODELS if m in clean_by_model]
    available_all = [*available_ml, *[m for m in ("day_prior", "week_prior") if m in clean_by_model]]

    cache = _load_saved_models(out, available_ml, horizons)
    train_stds = compute_train_stds(obs, splits)
    active_seeds = seeds[:1] if smoke else seeds

    scenarios = [
        ("gaussian_load", [0.0, 0.10] if smoke else [0.0, 0.02, 0.05, 0.10, 0.20], True),
        ("gaussian_weather", [0.0, 0.20] if smoke else [0.0, 0.05, 0.10, 0.20, 0.50], True),
        ("spike_load", [0.0, 0.05] if smoke else [0.0, 0.01, 0.03, 0.05, 0.10], True),
        ("stale_sensor", [0, 3] if smoke else [0, 1, 3, 6, 12], False),
    ]

    per_seed_rows = []
    with threadpool_limits(limits=1):
        for scenario, levels, stochastic in scenarios:
            for level in levels:
                run_seeds = active_seeds if (stochastic and level != 0) else active_seeds[:1]
                print(f"Tetouan robustness: {scenario} level={level:g} ({len(run_seeds)} seed)", flush=True)
                for seed in run_seeds:
                    rng = np.random.default_rng(_derived_seed(scenario, level, seed))
                    if scenario == "gaussian_load":
                        obs_noisy = perturb_gaussian(obs, ["load"], float(level), train_stds, rng)
                    elif scenario == "gaussian_weather":
                        obs_noisy = perturb_gaussian(obs, WEATHER_COLS, float(level), train_stds, rng)
                    elif scenario == "spike_load":
                        obs_noisy = perturb_spikes(obs, "load", float(level), 0.30, rng)
                    else:
                        obs_noisy = perturb_stale(obs, ALL_SENSOR_COLS, int(level))

                    perturbed_features = _samples(obs_noisy, test_origins, include_labels=False).drop(
                        columns=["y_true"], errors="ignore"
                    )
                    aligned = clean_ref.merge(perturbed_features, on=KEY, how="inner", validate="one_to_one")
                    if len(aligned) != len(clean_ref):
                        raise ValueError(f"Row count mismatch after perturbation in {scenario}={level}")
                    aligned = aligned.sort_values(KEY, kind="mergesort").reset_index(drop=True)
                    y_clean = aligned["y_true"].to_numpy(dtype=float)

                    pred_map: dict[str, np.ndarray] = {}
                    for model in available_ml:
                        pred_map[model] = _predict_cached(cache, aligned, model)
                    if "day_prior" in available_all:
                        pred_map["day_prior"] = aligned["day_lag"].to_numpy(dtype=float)
                    if "week_prior" in available_all:
                        pred_map["week_prior"] = aligned["week_lag"].to_numpy(dtype=float)

                    if level == 0:
                        for model in available_ml:
                            np.testing.assert_allclose(pred_map[model], clean_by_model[model], rtol=1e-7, atol=1e-6)

                    base_mae = float(np.abs(pred_map["day_prior"] - y_clean).mean()) if "day_prior" in pred_map else None
                    for model in available_all:
                        metrics_row = compute_extended_metrics(y_clean, pred_map[model], base_mae)
                        per_seed_rows.append({
                            "scenario": scenario,
                            "level": float(level),
                            "seed": int(seed),
                            "model": model,
                            **metrics_row,
                        })

    raw_df = pd.DataFrame(per_seed_rows)
    metric_cols = ["mae", "rmse", "mape_percent", "wape_percent", "p90_ae", "p95_ae", "p99_ae", "max_ae", "mbe_signed", "skill_vs_day_prior"]
    agg_rows = []
    for (scenario, level, model), group in raw_df.groupby(["scenario", "level", "model"], sort=False):
        row = {"scenario": scenario, "level": float(level), "model": model, "n": int(group["n"].iloc[0]), "n_seeds": int(len(group))}
        for col in metric_cols:
            vals = group[col].to_numpy(dtype=float)
            row[col] = float(np.mean(vals)) if np.isfinite(vals).any() else np.nan
            row[f"{col}_std"] = float(np.std(vals, ddof=0)) if np.isfinite(vals).any() else np.nan
        agg_rows.append(row)

    result = pd.DataFrame(agg_rows)
    clean_lookup = result.loc[result["level"] == 0.0].set_index(["scenario", "model"])
    delta_mae, delta_wape, delta_mape, delta_p95 = [], [], [], []
    for row in result.itertuples():
        base = clean_lookup.loc[(row.scenario, row.model)]
        delta_mae.append(100.0 * (row.mae - base["mae"]) / base["mae"] if base["mae"] > 0 else np.nan)
        delta_wape.append(row.wape_percent - base["wape_percent"])
        delta_mape.append(row.mape_percent - base["mape_percent"])
        delta_p95.append(100.0 * (row.p95_ae - base["p95_ae"]) / base["p95_ae"] if base["p95_ae"] > 0 else np.nan)
    result["delta_mae_pct"] = delta_mae
    result["delta_wape_pp"] = delta_wape
    result["delta_mape_pp"] = delta_mape
    result["delta_p95_pct"] = delta_p95
    result.to_csv(out / "robustness_inference.csv", index=False)
    return result


def _build_contamination_estimator(name: str, params: dict, seed: int = 42):
    if name == "huber":
        return make_pipeline(StandardScaler(), HuberRegressor(max_iter=1000))
    return build_model(name, params.get(name, {}), seed=seed, threads=4)


def run_train_contamination_test(
    samples: pd.DataFrame,
    features: dict,
    splits: dict,
    out: Path,
    rates: tuple[float, ...] = (0.0, 0.01, 0.03, 0.05),
    magnitude_rel: float = 0.30,
    horizons: tuple[int, ...] = (1, 6, 12, 24),
    seeds: tuple[int, ...] = (42, 43, 44),
    smoke: bool = False,
) -> pd.DataFrame:
    """Compare L2 and outlier-robust losses under contaminated training labels."""
    out = Path(out)
    selection = json.loads((out / "selection.json").read_text(encoding="utf-8"))
    frozen_params = selection["params"]
    columns = list(features["base"]) + list(features["weather"])
    required = list(dict.fromkeys([*columns, "y_true", "day_lag", "week_lag"]))

    active_rates = (0.0, 0.05) if smoke else rates
    active_horizons = tuple(h for h in ((1, 24) if smoke else horizons) if h in samples["horizon"].unique())
    active_seeds = seeds[:1] if smoke else seeds

    filtered = samples.loc[samples["horizon"].isin(active_horizons)].copy()
    filtered = filtered.loc[np.isfinite(filtered[required].to_numpy(dtype=float)).all(axis=1)]

    bounds = splits["test"]
    t_start, t_end = pd.Timestamp(bounds["train_start"]), pd.Timestamp(bounds["train_end"])
    e_start, e_end = pd.Timestamp(bounds["eval_start"]), pd.Timestamp(bounds["eval_end"])
    if e_start - t_end < pd.Timedelta(hours=24):
        raise ValueError("Train contamination test requires at least 24h embargo")

    blocks = {}
    for h in active_horizons:
        part = filtered.loc[filtered["horizon"].eq(h)].set_index("origin_time", drop=False).sort_index()
        tr = part.loc[t_start:t_end]
        te = part.loc[e_start:e_end]
        te = te.loc[te["target_time"] <= e_end]
        if tr.empty or te.empty:
            raise ValueError(f"Missing train/test rows for contamination horizon {h}")
        if tr["target_time"].ge(e_start).any():
            raise ValueError(f"Training label crosses test start for horizon {h}")
        blocks[h] = (
            tr[columns].to_numpy(dtype=float),
            tr["y_true"].to_numpy(dtype=float),
            te[columns].to_numpy(dtype=float),
            te["y_true"].to_numpy(dtype=float),
        )

    per_seed_rows = []
    with threadpool_limits(limits=1):
        for rate in active_rates:
            run_seeds = active_seeds if rate > 0 else active_seeds[:1]
            print(f"Tetouan contamination: rate={rate:g} ({len(run_seeds)} seed)", flush=True)
            for seed in run_seeds:
                corrupted_y = {}
                for h in active_horizons:
                    y_tr = blocks[h][1].copy()
                    if rate > 0:
                        rng = np.random.default_rng(_derived_seed("train_contam", rate, seed, h))
                        mask = rng.random(len(y_tr)) < rate
                        if mask.any():
                            signs = rng.choice(np.array([-1.0, 1.0]), size=int(mask.sum()))
                            y_tr[mask] = y_tr[mask] * (1.0 + signs * magnitude_rel)
                    corrupted_y[h] = y_tr

                for model in TRAIN_CONTAM_MODELS:
                    truths, preds = [], []
                    for h in active_horizons:
                        x_tr, _, x_te, y_te = blocks[h]
                        est = _build_contamination_estimator(model, frozen_params, seed=42)
                        est.fit(x_tr, corrupted_y[h])
                        preds.append(est.predict(x_te))
                        truths.append(y_te)
                    y_all = np.concatenate(truths)
                    p_all = np.concatenate(preds)
                    per_seed_rows.append({
                        "rate": float(rate),
                        "seed": int(seed),
                        "model": model,
                        **compute_extended_metrics(y_all, p_all),
                    })

    raw_df = pd.DataFrame(per_seed_rows)
    agg_rows = []
    for (rate, model), group in raw_df.groupby(["rate", "model"], sort=False):
        row = {"rate": float(rate), "model": model, "n": int(group["n"].iloc[0]), "n_seeds": int(len(group))}
        for col in ("mae", "rmse", "mape_percent", "wape_percent", "p95_ae", "p99_ae", "mbe_signed"):
            vals = group[col].to_numpy(dtype=float)
            row[col] = float(np.mean(vals))
            row[f"{col}_std"] = float(np.std(vals, ddof=0))
        agg_rows.append(row)

    result = pd.DataFrame(agg_rows)
    base_df = result.loc[result["rate"] == 0.0].set_index("model")
    result["delta_mae_pct"] = [100.0 * (r.mae - base_df.loc[r.model, "mae"]) / base_df.loc[r.model, "mae"] for r in result.itertuples()]
    result["delta_wape_pp"] = [r.wape_percent - base_df.loc[r.model, "wape_percent"] for r in result.itertuples()]
    result["delta_p95_pct"] = [100.0 * (r.p95_ae - base_df.loc[r.model, "p95_ae"]) / base_df.loc[r.model, "p95_ae"] for r in result.itertuples()]
    result.to_csv(out / "robustness_train_contamination.csv", index=False)
    return result


def _markdown_report(
    clean_ext: pd.DataFrame,
    stability: pd.DataFrame,
    inference_df: pd.DataFrame,
    contam_df: pd.DataFrame,
) -> str:
    lines = [
        "# Báo cáo kiểm tra sức chống nhiễu và lỗi đuôi (Tetouan Zone 1)",
        "",
        "## 1. Chỉ số mở rộng trên tập kiểm thử sạch",
        "",
        "| Mô hình | MAE | RMSE | MAPE (%) | WAPE (%) | P95 AE | P99 AE | Max AE | MBE (có dấu) | Skill vs Day Prior |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in clean_ext.itertuples():
        skill = f"{r.skill_vs_day_prior:+.3f}" if np.isfinite(r.skill_vs_day_prior) else "N/A"
        lines.append(
            f"| {r.model} | {r.mae:.1f} | {r.rmse:.1f} | {r.mape_percent:.3f} | {r.wape_percent:.3f} | "
            f"{r.p95_ae:.1f} | {r.p99_ae:.1f} | {r.max_ae:.1f} | {r.mbe_signed:+.1f} | {skill} |"
        )

    lines += [
        "",
        "## 2. Độ ổn định qua 3 fold kiểm định (Validation)",
        "",
        "| Mô hình | MAE TB ± Std | MAPE TB ± Std (%) | WAPE TB ± Std (%) | P95 AE TB ± Std |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in stability.itertuples():
        lines.append(
            f"| {r.model} | {r.mae_mean:.1f} ± {r.mae_std:.1f} | {r.mape_percent_mean:.3f} ± {r.mape_percent_std:.3f} | "
            f"{r.wape_percent_mean:.3f} ± {r.wape_percent_std:.3f} | {r.p95_ae_mean:.1f} ± {r.p95_ae_std:.1f} |"
        )

    lines += [
        "",
        "## 3. Suy giảm hiệu năng dưới nhiễu cảm biến lúc suy luận (mức cao nhất mỗi kịch bản)",
        "",
        "| Kịch bản | Mức nhiễu | Mô hình | WAPE (%) | Δ WAPE (đpt) | MAE | Δ MAE (%) | P95 AE | Δ P95 (%) |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for scenario, group in inference_df.groupby("scenario", sort=False):
        max_lvl = group["level"].max()
        sub = group.loc[group["level"] == max_lvl].sort_values("wape_percent")
        for r in sub.itertuples():
            lines.append(
                f"| {scenario} | {r.level:g} | {r.model} | {r.wape_percent:.3f} | {r.delta_wape_pp:+.3f} | "
                f"{r.mae:.1f} | {r.delta_mae_pct:+.1f}% | {r.p95_ae:.1f} | {r.delta_p95_pct:+.1f}% |"
            )

    max_rate = contam_df["rate"].max()
    lines += [
        "",
        f"## 4. Kháng nhiễu ngoại lai trong tập huấn luyện (h ∈ {{1, 6, 12, 24}}, mức nhiễm cao nhất {max_rate*100:.0f}%)",
        "",
        "| Mô hình | MAE sạch | MAE khi nhiễm | Δ MAE (%) | WAPE khi nhiễm (%) | P95 AE khi nhiễm | Δ P95 (%) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    clean_c = contam_df.loc[contam_df["rate"] == 0.0].set_index("model")
    noisy_c = contam_df.loc[contam_df["rate"] == max_rate].sort_values("mae")
    for r in noisy_c.itertuples():
        base_mae = clean_c.loc[r.model, "mae"]
        lines.append(
            f"| {r.model} | {base_mae:.1f} | {r.mae:.1f} | {r.delta_mae_pct:+.2f}% | "
            f"{r.wape_percent:.3f} | {r.p95_ae:.1f} | {r.delta_p95_pct:+.2f}% |"
        )
    return "\n".join(lines) + "\n"


def run_robustness_suite(root: Path, out: Path, smoke: bool = False) -> dict:
    """Execute extended clean metrics, inference perturbation, and train contamination tests."""
    root, out = Path(root), Path(out)
    obs = pd.read_parquet(root / "data/tetouan/observations.parquet")
    samples = pd.read_parquet(root / "data/tetouan/samples.parquet")
    features = json.loads((root / "data/tetouan/features.json").read_text(encoding="utf-8"))
    splits = json.loads((out / "splits.json").read_text(encoding="utf-8"))

    rec = ResourceRecorder()
    with rec.stage("clean_and_stability"):
        clean_ext, stability = compute_clean_and_stability(out)
    with rec.stage("inference_stress_test"):
        inference_df = run_inference_stress_test(obs, splits, out, smoke=smoke)
    with rec.stage("train_contamination_test"):
        contam_df = run_train_contamination_test(samples, features, splits, out, smoke=smoke)

    (out / "robustness_resources.json").write_text(
        json.dumps(rec.rows, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    scenario_summary = {}
    for scenario, group in inference_df.groupby("scenario", sort=False):
        max_lvl = float(group["level"].max())
        at_max = group.loc[group["level"] == max_lvl].sort_values("delta_mae_pct")
        scenario_summary[scenario] = {
            "max_level": max_lvl,
            "most_robust_by_delta_mae": str(at_max.iloc[0]["model"]),
            "lowest_wape_at_max": str(at_max.sort_values("wape_percent").iloc[0]["model"]),
            "records": at_max[["model", "mae", "wape_percent", "p95_ae", "delta_mae_pct", "delta_wape_pp", "delta_p95_pct"]].to_dict("records"),
        }

    max_rate = float(contam_df["rate"].max())
    contam_at_max = contam_df.loc[contam_df["rate"] == max_rate].sort_values("delta_mae_pct")
    summary = {
        "smoke": bool(smoke),
        "run_dir": str(out),
        "clean_leader_wape": str(clean_ext.iloc[0]["model"]),
        "inference_scenarios": scenario_summary,
        "train_contamination": {
            "max_rate": max_rate,
            "most_robust_by_delta_mae": str(contam_at_max.iloc[0]["model"]),
            "records": contam_at_max[["model", "mae", "wape_percent", "p95_ae", "delta_mae_pct", "delta_p95_pct"]].to_dict("records"),
        },
    }
    _save_json(out / "robustness_summary.json", summary)
    report_text = _markdown_report(clean_ext, stability, inference_df, contam_df)
    (out / "robustness_report.md").write_text(report_text, encoding="utf-8")
    return summary
