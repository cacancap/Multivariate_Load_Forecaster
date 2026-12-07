
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from sklearn.compose import TransformedTargetRegressor


# Các cấu hình mô hình sử dụng trong Giai đoạn 1
MODEL_NAMES = [
    "ridge",
    "random_forest",
    "svr",
    "ridge_no_weather"
]


def build_model(name, seed=42):
    """
    Build a fresh estimator for a specific model configuration.

    Parameters
    ----------
    name : str
        Model configuration name.
    seed : int
        Random seed for reproducibility.

    Returns
    -------
    estimator
        A new, unfitted sklearn estimator.
    """

    # Ridge: chuẩn hóa X trước khi huấn luyện
    if name in ["ridge", "ridge_no_weather"]:
        return make_pipeline(
            StandardScaler(),
            Ridge(alpha=100.0)
        )

    # Random Forest: không cần chuẩn hóa đặc trưng
    if name == "random_forest":
        return RandomForestRegressor(
            n_estimators=64,
            max_depth=12,
            min_samples_leaf=4,
            random_state=seed,
            n_jobs=4
        )

    # SVR: chuẩn hóa cả X và y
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
