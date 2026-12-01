"""Unit tests for Stage-1 parallel I/O contracts and mock fixtures."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_contracts import (  # noqa: E402
    check_role_a,
    check_role_b,
    check_role_c,
    check_role_d,
    check_role_e,
)

MOCK_DIR = ROOT / "data/tetouan_mock"


def test_mock_fixtures_pass_all_five_roles():
    assert "Role A PASS" in check_role_a(MOCK_DIR)
    assert "Role B PASS" in check_role_b(MOCK_DIR, zone="zone1")
    assert "Role C PASS" in check_role_c(MOCK_DIR)
    assert "Role D PASS" in check_role_d(MOCK_DIR, MOCK_DIR)
    assert "Role E PASS" in check_role_e(MOCK_DIR)


def test_role_a_accepts_nullable_source_line_and_empty_or_nan_event_id(tmp_path):
    obs = pd.read_parquet(MOCK_DIR / "observations.parquet").copy()
    obs.iloc[0, obs.columns.get_loc("source_line")] = pd.NA
    obs["event_id"] = obs["event_id"].astype(object)
    obs.iloc[0, obs.columns.get_loc("event_id")] = ""
    obs.iloc[1, obs.columns.get_loc("event_id")] = None
    obs.iloc[2, obs.columns.get_loc("event_id")] = np.nan
    obs.to_parquet(tmp_path / "observations.parquet")
    assert "Role A PASS" in check_role_a(tmp_path)

    bad_line = obs.copy()
    bad_line.iloc[1, bad_line.columns.get_loc("source_line")] = 1
    bad_line.to_parquet(tmp_path / "observations.parquet")
    with pytest.raises(ValueError, match="source_line"):
        check_role_a(tmp_path)


def test_role_b_rejects_metadata_in_features_and_target_mismatch(tmp_path):
    shutil.copy2(MOCK_DIR / "samples_zone1.parquet", tmp_path / "samples_zone1.parquet")
    features = json.loads((MOCK_DIR / "features.json").read_text(encoding="utf-8"))
    features["base"].append("source_line")
    (tmp_path / "features.json").write_text(json.dumps(features), encoding="utf-8")
    with pytest.raises(ValueError, match="siêu dữ liệu"):
        check_role_b(tmp_path, zone="zone1")

    shutil.copy2(MOCK_DIR / "features.json", tmp_path / "features.json")
    samples = pd.read_parquet(tmp_path / "samples_zone1.parquet")
    samples.iloc[0, samples.columns.get_loc("target_time")] += pd.Timedelta(hours=1)
    samples.to_parquet(tmp_path / "samples_zone1.parquet", index=False)
    with pytest.raises(ValueError, match="target_time"):
        check_role_b(tmp_path, zone="zone1")


def test_role_c_rejects_nan_predictions_and_duplicate_keys(tmp_path):
    preds = pd.read_parquet(MOCK_DIR / "predictions.parquet").copy()
    preds.iloc[0, preds.columns.get_loc("y_pred")] = np.nan
    preds.to_parquet(tmp_path / "predictions.parquet", index=False)
    with pytest.raises(ValueError, match="y_pred"):
        check_role_c(tmp_path)

    preds = pd.read_parquet(MOCK_DIR / "predictions.parquet")
    pd.concat([preds, preds.iloc[[0]]], ignore_index=True).to_parquet(tmp_path / "predictions.parquet", index=False)
    with pytest.raises(ValueError, match="trùng khóa"):
        check_role_c(tmp_path)


def test_role_d_checks_only_splits_and_scores_and_enforces_embargo(tmp_path):
    # Role D does not require forecast.csv or predictions.parquet.
    shutil.copy2(MOCK_DIR / "splits.json", tmp_path / "splits.json")
    shutil.copy2(MOCK_DIR / "scores.csv", tmp_path / "scores.csv")
    assert "Role D PASS" in check_role_d(tmp_path, tmp_path)

    splits = json.loads((tmp_path / "splits.json").read_text(encoding="utf-8"))
    splits["test"]["train_end"] = splits["test"]["eval_start"]
    (tmp_path / "splits.json").write_text(json.dumps(splits), encoding="utf-8")
    with pytest.raises(ValueError, match="embargo"):
        check_role_d(tmp_path, tmp_path)


def test_role_e_checks_forecast_and_scores_and_requires_24_horizons(tmp_path):
    # Role E does not require splits.json.
    shutil.copy2(MOCK_DIR / "forecast.csv", tmp_path / "forecast.csv")
    shutil.copy2(MOCK_DIR / "scores.csv", tmp_path / "scores.csv")
    assert "Role E PASS" in check_role_e(tmp_path)

    fc = pd.read_csv(tmp_path / "forecast.csv").iloc[:-1]
    fc.to_csv(tmp_path / "forecast.csv", index=False)
    with pytest.raises(ValueError, match="24 bước"):
        check_role_e(tmp_path)
