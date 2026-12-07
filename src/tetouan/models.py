from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from sklearn.compose import TransformedTargetRegressor

MODEL_NAMES = [
    "ridge",
    "random_forest",
    "svr",
    "ridge_no_weather"
]

def build_model(name, seed=42):
    if name in ["ridge", "ridge_no_weather"]:
        return make_pipeline(
            StandardScaler(),
            Ridge(alpha=100.0)
        )

    if name == "random_forest":
        return RandomForestRegressor(
            n_estimators=64,
            max_depth=12,
            min_samples_leaf=4,
            random_state=seed,
            n_jobs=4
        )

    if name == "svr":
        return TransformedTargetRegressor(
            regressor=make_pipeline(
                StandardScaler(),
                SVR(
                    C=10.0,
                    epsilon=0.05,
                    gamma="scale",
                    cache_size=128
                )
            ),
            transformer=StandardScaler()
        )

    raise ValueError(f"Unknown model: {name}")