"""Role B: Sample construction, causal feature extraction, and train/inference parity."""

from .samples import (
    BASE,
    FEATURE_DESCRIPTIONS,
    LOAD_FEATURES,
    MODEL_ENCODINGS,
    MODEL_FEATURES,
    WEATHER,
    WEATHER_SOURCE_COLS,
    build_samples,
    forecast_features,
    model_feature_columns,
    prepare_samples,
)

__all__ = [
    "BASE",
    "FEATURE_DESCRIPTIONS",
    "LOAD_FEATURES",
    "MODEL_ENCODINGS",
    "MODEL_FEATURES",
    "WEATHER",
    "WEATHER_SOURCE_COLS",
    "build_samples",
    "forecast_features",
    "model_feature_columns",
    "prepare_samples",
]
