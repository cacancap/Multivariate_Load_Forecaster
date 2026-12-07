
"""Load saved Tetouan models and generate predictions."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.tetouan.models import MODEL_NAMES


def predict_saved(model_dir, features_df, zone, model):
    """
    Load saved models for horizons 1..24 and generate predictions.
    """

    model_dir = Path(model_dir)
    features_df = features_df.copy()

    if model not in MODEL_NAMES:
        raise ValueError(f"Unknown model: {model}")

    if features_df.empty:
        raise ValueError("features_df is empty.")

    required_columns = {
        "origin_time",
        "target_time",
        "horizon"
    }

    missing = required_columns - set(features_df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    features_df["origin_time"] = pd.to_datetime(
        features_df["origin_time"]
    )
    features_df["target_time"] = pd.to_datetime(
        features_df["target_time"]
    )

    if not features_df["horizon"].between(1, 24).all():
        raise ValueError("Horizon must be between 1 and 24.")

    expected_target = (
        features_df["origin_time"]
        + pd.to_timedelta(features_df["horizon"], unit="h")
    )

    if not (features_df["target_time"] == expected_target).all():
        raise ValueError(
            "target_time must equal origin_time + horizon hours."
        )

    predictions = []

    for horizon in sorted(features_df["horizon"].unique()):

        horizon_df = features_df[
            features_df["horizon"] == horizon
        ].copy()

        model_path = model_dir / f"{model}-h{horizon}.joblib"

        if not model_path.exists():
            raise FileNotFoundError(
                f"Model file not found: {model_path}"
            )

        # Load model package.
        package = joblib.load(model_path)

        # Validate model metadata.
        if package["zone"] != zone:
            raise ValueError(
                f"Zone mismatch: expected {zone}, "
                f"got {package['zone']}"
            )

        if package["model"] != model:
            raise ValueError(
                f"Model mismatch: expected {model}, "
                f"got {package['model']}"
            )

        if package["horizon"] != horizon:
            raise ValueError(
                f"Horizon mismatch: expected {horizon}, "
                f"got {package['horizon']}"
            )

        estimator = package["estimator"]
        feature_columns = package["columns"]

        missing_columns = [
            col for col in feature_columns
            if col not in horizon_df.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing features: {missing_columns}"
            )

        X = horizon_df[feature_columns]

        if not np.isfinite(X.to_numpy(dtype=float)).all():
            raise ValueError(
                f"Non-finite features: model={model}, "
                f"horizon={horizon}"
            )

        # Check that prediction origins are after training labels.
        latest_train_target = pd.Timestamp(
            package["latest_train_target"]
        )

        if (horizon_df["origin_time"] <= latest_train_target).any():
            raise ValueError(
                f"Some origin_time values are not later than "
                f"latest_train_target for horizon {horizon}."
            )

        # Generate predictions.
        y_pred = estimator.predict(X)

        if not np.isfinite(y_pred).all():
            raise ValueError(
                f"Non-finite predictions: model={model}, "
                f"horizon={horizon}"
            )

        result_columns = [
            "origin_time",
            "target_time",
            "horizon"
        ]

        result = horizon_df[result_columns].copy()

        result["zone"] = zone
        result["model"] = model
        result["y_pred"] = y_pred

        predictions.append(result)

    predictions_df = pd.concat(
        predictions,
        ignore_index=True
    )

    output_columns = [
        "zone",
        "model",
        "origin_time",
        "target_time",
        "horizon",
        "y_pred"
    ]

    return predictions_df[output_columns]
