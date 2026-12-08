
"""Train Tetouan models using predefined temporal splits."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.tetouan.models import build_model, MODEL_NAMES


def _get_feature_columns(features, model_name):
    """Get input columns for a model configuration."""

    if model_name == "ridge_no_weather":
        columns = features["base"]
    else:
        columns = features["base"] + features["weather"]

    if not columns:
        raise ValueError(f"No features defined for {model_name}")

    return list(columns)


def _check_finite(X, y, context):
    """Raise an error if input features or targets contain NaN/inf."""

    if not np.isfinite(X.to_numpy(dtype=float)).all():
        raise ValueError(f"Non-finite features: {context}")

    if y is not None:
        if not np.isfinite(y.to_numpy(dtype=float)).all():
            raise ValueError(f"Non-finite target: {context}")


def train_validation(df, features, splits, seed=42):
    """
    Train all model configurations for horizons 1..24
    across the predefined validation folds.

    Returns:
        DataFrame containing validation predictions.
    """

    df = df.copy()
    df["origin_time"] = pd.to_datetime(df["origin_time"])
    df["target_time"] = pd.to_datetime(df["target_time"])

    predictions = []

    # Train each validation fold
    for fold_idx, fold in enumerate(splits["folds"], start=1):

        train_start = pd.Timestamp(fold["train_start"])
        train_end = pd.Timestamp(fold["train_end"])
        eval_start = pd.Timestamp(fold["eval_start"])
        eval_end = pd.Timestamp(fold["eval_end"])

        train_df = df[
            df["origin_time"].between(train_start, train_end)
        ]

        val_df = df[
            df["origin_time"].between(eval_start, eval_end)
        ]

        print(f"\nFold {fold_idx}")
        print(f"Train samples: {len(train_df)}")
        print(f"Validation samples: {len(val_df)}")

        if train_df.empty or val_df.empty:
            raise ValueError(f"Empty train/validation data in fold {fold_idx}")

        # Train each model configuration
        for model_name in MODEL_NAMES:

            feature_columns = _get_feature_columns(
                features, model_name
            )

            # Train one estimator for each horizon
            for horizon in range(1, 25):

                train_h = train_df[
                    train_df["horizon"] == horizon
                ]

                val_h = val_df[
                    val_df["horizon"] == horizon
                ]

                if train_h.empty or val_h.empty:
                    raise ValueError(
                        f"Empty data: fold={fold_idx}, "
                        f"model={model_name}, horizon={horizon}"
                    )

                X_train = train_h[feature_columns]
                y_train = train_h["y_true"]
                X_val = val_h[feature_columns]
                y_val = val_h["y_true"]

                context = (
                    f"fold={fold_idx}, "
                    f"model={model_name}, horizon={horizon}"
                )

                _check_finite(X_train, y_train, context)
                _check_finite(X_val, y_val, context)

                # Create a fresh estimator and fit on training data only
                model = build_model(model_name, seed=seed)
                model.fit(X_train, y_train)

                # Predict validation data
                y_pred = model.predict(X_val)

                if not np.isfinite(y_pred).all():
                    raise ValueError(
                        f"Non-finite predictions: {context}"
                    )

                # Save prediction records
                result = val_h[
                    [
                        "zone",
                        "origin_time",
                        "target_time",
                        "horizon",
                        "y_true"
                    ]
                ].copy()

                result["split"] = "validation"
                result["fold"] = fold_idx
                result["model"] = model_name
                result["y_pred"] = y_pred

                predictions.append(result)

                print(
                    f"  {model_name:18s} "
                    f"horizon={horizon:02d} completed"
                )

    predictions_df = pd.concat(
        predictions,
        ignore_index=True
    )

    # Arrange columns according to Role C contract
    predictions_df = predictions_df[
        [
            "zone",
            "split",
            "fold",
            "model",
            "origin_time",
            "target_time",
            "horizon",
            "y_true",
            "y_pred"
        ]
    ]

    return predictions_df


def train_final_models(df, features, splits, run_dir="outputs/tetouan/zone1_v1", zone="zone1", seed=42):
    """
    Train final models using the training window in splits["test"].

    Saves one model per configuration and horizon, including metadata.

    Model path:
        outputs/tetouan/<run>/models/<zone>/<model>-h<h>.joblib
    """

    df = df.copy()
    df["origin_time"] = pd.to_datetime(df["origin_time"])
    df["target_time"] = pd.to_datetime(df["target_time"])

    # Keep only the requested zone
    zone_df = df[df["zone"] == zone].copy()

    if zone_df.empty:
        raise ValueError(f"No training data found for zone={zone}")

    # Get the final training period
    test_split = splits["test"]

    train_start = pd.Timestamp(test_split["train_start"])
    train_end = pd.Timestamp(test_split["train_end"])

    train_df = zone_df[
        zone_df["origin_time"].between(train_start, train_end)
    ]

    if train_df.empty:
        raise ValueError("Final training dataset is empty.")

    print(f"Final training samples ({zone}): {len(train_df)}")

    # Create model directory according to G4
    model_dir = Path(run_dir) / "models" / zone
    model_dir.mkdir(parents=True, exist_ok=True)

    saved_models = []

    # Train each model configuration
    for model_name in MODEL_NAMES:

        feature_columns = _get_feature_columns(
            features, model_name
        )

        # Train one estimator for each horizon
        for horizon in range(1, 25):

            train_h = train_df[
                train_df["horizon"] == horizon
            ]

            if train_h.empty:
                raise ValueError(
                    f"Empty training data: "
                    f"model={model_name}, horizon={horizon}"
                )

            X_train = train_h[feature_columns]
            y_train = train_h["y_true"]

            context = (
                f"model={model_name}, horizon={horizon}"
            )

            _check_finite(X_train, y_train, context)

            # Create and fit a fresh estimator
            model = build_model(model_name, seed=seed)
            model.fit(X_train, y_train)

            # Metadata required by the G4 contract
            model_package = {
                "estimator": model,
                "columns": feature_columns,
                "zone": zone,
                "model": model_name,
                "horizon": horizon,
                "latest_train_target": train_h["target_time"].max()
            }

            # Save estimator and metadata together
            model_path = (
                model_dir / f"{model_name}-h{horizon}.joblib"
            )

            joblib.dump(model_package, model_path)
            saved_models.append(model_path)

            print(
                f"  {model_name:18s} "
                f"horizon={horizon:02d} saved"
            )

    print(f"\nSaved {len(saved_models)} models to {model_dir}")

    return saved_models


def predict_test(df, splits, run_dir="outputs/tetouan/zone1_v1", zone="zone1"): 
    """
    Generate predictions on the held-out test period.

    Uses final models trained by train_final_models().
    Test labels are retained only for later evaluation.
    """

    df = df.copy()
    df["origin_time"] = pd.to_datetime(df["origin_time"])
    df["target_time"] = pd.to_datetime(df["target_time"])

    zone_df = df[df["zone"] == zone].copy()

    test_split = splits["test"]

    eval_start = pd.Timestamp(test_split["eval_start"])
    eval_end = pd.Timestamp(test_split["eval_end"])

    test_df = zone_df[
        zone_df["origin_time"].between(eval_start, eval_end)
    ]

    if test_df.empty:
        raise ValueError(f"Test dataset is empty for zone={zone}")

    model_dir = Path(run_dir) / "models" / zone

    if not model_dir.exists():
        raise FileNotFoundError(
            f"Model directory not found: {model_dir}"
        )

    predictions = []

    for model_name in MODEL_NAMES:

        for horizon in range(1, 25):

            test_h = test_df[
                test_df["horizon"] == horizon
            ].copy()

            if test_h.empty:
                raise ValueError(
                    f"Empty test data: "
                    f"model={model_name}, horizon={horizon}"
                )

            model_path = (
                model_dir / f"{model_name}-h{horizon}.joblib"
            )

            if not model_path.exists():
                raise FileNotFoundError(
                    f"Model file not found: {model_path}"
                )

            # Load estimator and metadata
            saved = joblib.load(model_path)

            if (
                saved["zone"] != zone
                or saved["model"] != model_name
                or saved["horizon"] != horizon
            ):
                raise ValueError(
                    f"Model metadata mismatch: {model_path}"
                )

            feature_columns = saved["columns"]
            estimator = saved["estimator"]

            latest_train_target = pd.Timestamp(
                saved["latest_train_target"]
            )

            if (test_h["origin_time"] <= latest_train_target).any():
                raise ValueError(
                    f"Test data overlaps training labels: "
                    f"model={model_name}, horizon={horizon}"
            )

            missing_columns = [
                col for col in feature_columns
                if col not in test_h.columns
            ]

            if missing_columns:
                raise ValueError(
                    f"Missing test features: {missing_columns}"
                )

            X_test = test_h[feature_columns]
            y_test = test_h["y_true"]

            context = (
                f"split=test, model={model_name}, "
                f"horizon={horizon}"
            )

            _check_finite(X_test, y_test, context)

            y_pred = estimator.predict(X_test)

            if not np.isfinite(y_pred).all():
                raise ValueError(
                    f"Non-finite predictions: {context}"
                )

            result = test_h[
                [
                    "zone",
                    "origin_time",
                    "target_time",
                    "horizon",
                    "y_true"
                ]
            ].copy()

            result["split"] = "test"
            result["fold"] = 0
            result["model"] = model_name
            result["y_pred"] = y_pred

            predictions.append(result)

            print(
                f"  {model_name:18s} "
                f"horizon={horizon:02d} test completed"
            )

    predictions_df = pd.concat(
        predictions,
        ignore_index=True
    )

    predictions_df = predictions_df[
        [
            "zone",
            "split",
            "fold",
            "model",
            "origin_time",
            "target_time",
            "horizon",
            "y_true",
            "y_pred"
        ]
    ]

    return predictions_df


def save_predictions(validation_predictions, test_predictions, run_dir="outputs/tetouan/zone1_v1"):
    """
    Combine validation and test predictions and save predictions.parquet.
    """

    predictions_df = pd.concat(
        [validation_predictions, test_predictions],
        ignore_index=True
    )

    required_columns = [
            "zone",
            "split",
            "fold",
            "model",
            "origin_time",
            "target_time",
            "horizon",
            "y_true",
            "y_pred"
        ]
    
    missing = set(required_columns) - set(predictions_df.columns)
    
    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    # Check primary key uniqueness required by G4
    key_columns = [
        "zone",
        "split",
        "fold",
        "model",
        "origin_time",
        "target_time",
        "horizon"
    ]

    if predictions_df.duplicated(key_columns).any():
        raise ValueError("Duplicate prediction keys found.")

    # Check required values
    if predictions_df[
        ["y_true", "y_pred"]
    ].isna().any().any():
        raise ValueError("Missing y_true or y_pred values.")

    if not np.isfinite(
        predictions_df[["y_true", "y_pred"]].to_numpy(dtype=float)
    ).all():
        raise ValueError("Non-finite y_true or y_pred values.")

    output_dir = Path(run_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / "predictions.parquet"

    predictions_df.to_parquet(
        output_path,
        index=False
    )

    print(f"Saved predictions to {output_path}")
    print(f"Total prediction rows: {len(predictions_df)}")

    return predictions_df
