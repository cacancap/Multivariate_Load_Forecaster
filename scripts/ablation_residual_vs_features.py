"""Validation ablation separating Residual Learning vs model-specific Feature Engineering (CD1 -> CD1+Residual -> CD2).

Runs strictly on the 3 expanding Validation folds (no Test evaluation).
Saves results to outputs/tetouan_exp_9modes/ablation_residual_vs_features_val.csv.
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

OUT_CSV = exp.OUT_DIR / "ablation_residual_vs_features_val.csv"
SELECTION_JSON = exp.OUT_DIR / "selection_9modes.json"

# Register intermediate CD1 + Residual configurations (same 15 raw CD1 features, residual target)
exp.CONFIG_SPECS["ridge_cd1_res"] = {
    "family": "ridge",
    "mode": "CD1",
    "residual": True,
    "cols": list(exp.RAW_CD1_COLS),
    "expected_dims": 15,
}
exp.CONFIG_SPECS["rf_cd1_res"] = {
    "family": "random_forest",
    "mode": "CD1",
    "residual": True,
    "cols": list(exp.RAW_CD1_COLS),
    "expected_dims": 15,
}

ABLATION_CONFIGS = [
    "ridge_cd1",
    "ridge_cd1_res",
    "ridge_cd2",
    "rf_cd1",
    "rf_cd1_res",
    "rf_cd2",
]


def _run_zone_ablation(zone: str) -> dict:
    saved = json.loads(SELECTION_JSON.read_text(encoding="utf-8"))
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

    zone_res = {}
    with threadpool_limits(limits=1):
        for cfg_name in ABLATION_CONFIGS:
            if cfg_name in saved[zone]["configs"]:
                best_params = saved[zone]["configs"][cfg_name]["params"]
            else:
                best_params = exp._search_config(cfg_name, folds, all_cfg_cols)
            _, cv_mape, cv_secs = exp._run_config(
                cfg_name, folds, "validation", best_params, all_cfg_cols, zone
            )
            zone_res[cfg_name] = {
                "cv_mape": cv_mape,
                "cv_seconds": cv_secs,
                "params": best_params,
            }
            print(
                f"[{zone}] {cfg_name}: CV={cv_mape:.3f}% ({cv_secs:.2f}s) | params={best_params}",
                flush=True,
            )
    return {"zone": zone, "configs": zone_res}


def main() -> None:
    t0 = time.perf_counter()
    saved = json.loads(SELECTION_JSON.read_text(encoding="utf-8"))

    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(_run_zone_ablation, ZONES))

    rows = []
    for res in results:
        zone = res["zone"]
        cfgs = res["configs"]
        # Verify exact match with selection_9modes.json for CD1 and CD2
        for base_cfg in ("ridge_cd1", "ridge_cd2", "rf_cd1", "rf_cd2"):
            ref = saved[zone]["configs"][base_cfg]["cv_mape"]
            got = cfgs[base_cfg]["cv_mape"]
            if abs(ref - got) > 1e-6:
                raise AssertionError(
                    f"{zone}/{base_cfg} mismatch vs selection_9modes.json: ref={ref}, got={got}"
                )

        for family, c1, c1_res, c2 in (
            ("ridge", "ridge_cd1", "ridge_cd1_res", "ridge_cd2"),
            ("random_forest", "rf_cd1", "rf_cd1_res", "rf_cd2"),
        ):
            m1 = cfgs[c1]["cv_mape"]
            m1r = cfgs[c1_res]["cv_mape"]
            m2 = cfgs[c2]["cv_mape"]
            d_res = m1r - m1
            d_feat = m2 - m1r
            d_tot = m2 - m1
            rows.append(
                {
                    "zone": zone,
                    "family": family,
                    "cd1_mape": m1,
                    "cd1_res_mape": m1r,
                    "cd2_mape": m2,
                    "delta_residual_pp": d_res,
                    "delta_features_pp": d_feat,
                    "delta_total_pp": d_tot,
                    "share_residual_pct": 100.0 * d_res / d_tot if d_tot != 0 else np.nan,
                    "share_features_pct": 100.0 * d_feat / d_tot if d_tot != 0 else np.nan,
                    "cd1_params": json.dumps(cfgs[c1]["params"]),
                    "cd1_res_params": json.dumps(cfgs[c1_res]["params"]),
                    "cd2_params": json.dumps(cfgs[c2]["params"]),
                    "cd1_res_cv_seconds": cfgs[c1_res]["cv_seconds"],
                }
            )

    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False)
    print(f"\nSaved {OUT_CSV} in {time.perf_counter() - t0:.1f}s\n")
    print(
        df[
            [
                "zone",
                "family",
                "cd1_mape",
                "cd1_res_mape",
                "cd2_mape",
                "delta_residual_pp",
                "delta_features_pp",
                "delta_total_pp",
                "share_residual_pct",
                "share_features_pct",
            ]
        ]
        .round(3)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
