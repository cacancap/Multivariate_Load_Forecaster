"""Train Tetouan models using predefined temporal validation folds."""

import numpy as np
import pandas as pd

from src.tetouan.models import build_model, MODEL_NAMES
from pathlib import Path
import joblib


def train_validation(df, features, splits, seed=42):
    """
    Train all models for horizons 1..24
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

        # Train each model configuration
        for model_name in MODEL_NAMES:

            if model_name == "ridge_no_weather":
                features_columns = features["base"]
            else:
                features_columns = (
                    features["base"] + features["weather"]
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
                
                X_train = train_h[features_columns]
                y_train = train_h["y_true"]

                X_val = val_h[features_columns]

                if not (
                    np.isfinite(X_train.to_numpy(dtype=float)).all()
                    and np.isfinite(y_train.to_numpy(dtype=float)).all()
                    and np.isfinite(X_val.to_numpy(dtype=float)).all()
                ):
                    raise ValueError(
                        f"Non-finite values: fold={fold_idx}, "
                        f"model={model_name}, horizon={horizon}"
                    )

                # Create a fresh model and fit
                model = build_model(model_name, seed=seed)

                model.fit(X_train, y_train)

                # Predict validation data
                y_pred = model.predict(X_val)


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

    # Combine all prediction records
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


def train_final_models(df, features, splits, model_dir="models/zone1", seed=42):
    """
    Train final models using the predefined test training period.

    Trains one estimator for each model configuration and horizon.
    Saves all fitted models as joblib files.
    """

    df = df.copy()
    df["origin_time"] = pd.to_datetime(df["origin_time"])
    df["target_time"] = pd.to_datetime(df["target_time"])

    # Get the final training period
    test_split = splits["test"]

    train_start = pd.Timestamp(test_split["train_start"])
    train_end = pd.Timestamp(test_split["train_end"])

    train_df = df[
        df["origin_time"].between(train_start, train_end)
    ]

    if train_df.empty:
        raise ValueError("Final training dataset is empty.")

    print(f"Final training samples: {len(train_df)}")

    # Create model directory
    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)

    saved_models = []

    # Train each model configuration
    for model_name in MODEL_NAMES:

        if model_name == "ridge_no_weather":
            features_columns = features["base"]
        else:
            features_columns = (
                features["base"] + features["weather"]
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

            X_train = train_h[features_columns]
            y_train = train_h["y_true"]

            if not (
                np.isfinite(X_train.to_numpy(dtype=float)).all()
                and np.isfinite(y_train.to_numpy(dtype=float)).all()
            ):
                raise ValueError(
                    f"Non-finite values: "
                    f"model={model_name}, horizon={horizon}"
                )

            # Create and fit model
            model = build_model(model_name, seed=seed)
            model.fit(X_train, y_train)

            # Save fitted model
            model_path = (
                model_dir / f"{model_name}-h{horizon}"
            )

            joblib.dump(model, model_path)
            saved_models.append(model_path)

            print(
                f"  {model_name:18s} "
                f"horizon={horizon:02d} saved"
            )

    print(f"\nSaved {len(saved_models)} models to {model_dir}")

    return saved_models

