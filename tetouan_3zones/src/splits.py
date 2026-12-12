"""Bước 2B: Chia tập Holdout Test và Expanding Window CV chống rò rỉ thời gian."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pandas as pd


@dataclass(frozen=True)
class SplitWindow:
    """Biểu diễn một cặp cửa sổ Train / Eval (Validation hoặc Holdout Test) theo mốc origin T."""

    name: str
    train_start: pd.Timestamp
    train_end: pd.Timestamp
    val_start: pd.Timestamp
    val_end: pd.Timestamp

    def summary(self) -> str:
        """Trả về chuỗi tóm tắt ngắn gọn khoảng thời gian Train, Gap và Val/Test."""
        gap_hours = int((self.val_start - self.train_end).total_seconds() // 3600)
        return (
            f"{self.name}: train=[{self.train_start} .. {self.train_end}] | "
            f"gap={gap_hours}h | eval=[{self.val_start} .. {self.val_end}]"
        )


def make_holdout_split(
    hourly_index: pd.DatetimeIndex,
    holdout_days: int = 60,
    max_horizon: int = 24,
) -> SplitWindow:
    """Tạo cửa sổ Holdout Test ở cuối chuỗi (mặc định 60 ngày = 1.440 mốc origin)."""
    assert isinstance(hourly_index, pd.DatetimeIndex), "hourly_index phải là DatetimeIndex!"
    assert hourly_index.is_monotonic_increasing, "hourly_index phải tăng dần!"

    # 1. Mốc origin cuối cùng hợp lệ để vẫn có đủ nhãn tương lai y(T + max_horizon)
    test_end = hourly_index[-1] - pd.Timedelta(hours=max_horizon)

    # 2. Lùi lại đúng holdout_days * 24 giờ (cả hai đầu đều inclusive nên cộng thêm 1h)
    test_start = test_end - pd.Timedelta(days=holdout_days) + pd.Timedelta(hours=1)

    # 3. Chừa gap tối thiểu max_horizon + 1 giờ để nhãn xa nhất của Train đứng trước test_start
    train_start = hourly_index[0]
    train_end = test_start - pd.Timedelta(hours=max_horizon + 1)

    return SplitWindow(
        name="holdout_test",
        train_start=train_start,
        train_end=train_end,
        val_start=test_start,
        val_end=test_end,
    )


def make_expanding_cv_splits(
    hourly_index: pd.DatetimeIndex,
    holdout_split: SplitWindow,
    n_folds: int = 4,
    val_days: int = 30,
    max_horizon: int = 24,
) -> list[SplitWindow]:
    """Tạo `n_folds` cửa sổ Expanding Window CV trên phần Development (trước Holdout Test)."""
    # Chặn biên trên cho validation của fold cuối cùng để nhãn y(T + 24h) không chạm Holdout Test
    val_end = holdout_split.val_start - pd.Timedelta(hours=max_horizon + 1)

    folds_reversed: list[SplitWindow] = []
    for fold_idx in range(n_folds, 0, -1):
        val_start = val_end - pd.Timedelta(days=val_days) + pd.Timedelta(hours=1)
        train_start = hourly_index[0]
        train_end = val_start - pd.Timedelta(hours=max_horizon + 1)

        folds_reversed.append(
            SplitWindow(
                name=f"fold_{fold_idx}",
                train_start=train_start,
                train_end=train_end,
                val_start=val_start,
                val_end=val_end,
            )
        )
        # Lùi val_end cho fold đứng trước
        val_end = val_start - pd.Timedelta(hours=1)

    return list(reversed(folds_reversed))


def validate_splits(
    cv_splits: list[SplitWindow],
    holdout_split: SplitWindow,
    max_horizon: int = 24,
) -> None:
    """Kiểm tra nghiêm ngặt mọi điều kiện chống rò rỉ dữ liệu cho CV và Holdout."""
    horizon_delta = pd.Timedelta(hours=max_horizon)

    for split in [*cv_splits, holdout_split]:
        assert split.train_start < split.train_end, f"{split.name}: train_start >= train_end!"
        assert split.val_start < split.val_end, f"{split.name}: val_start >= val_end!"
        assert split.train_end + horizon_delta < split.val_start, (
            f"{split.name}: Nhãn Train chạm vào vùng eval!"
        )

    assert len(cv_splits) >= 1, "Phải có ít nhất 1 fold CV!"
    for prev, curr in zip(cv_splits, cv_splits[1:]):
        assert prev.train_end < curr.train_end, (
            f"Expanding window không tăng dần: {prev.name} vs {curr.name}"
        )
        assert prev.val_end < curr.val_start, (
            f"Validation bị chồng lấn hoặc sai thứ tự: {prev.name} vs {curr.name}"
        )

    assert cv_splits[-1].val_end + horizon_delta < holdout_split.val_start, (
        "Nhãn của fold CV cuối cùng chạm vào vùng Holdout Test!"
    )


if __name__ == "__main__":
    df_hourly = pd.read_parquet(Path("tetouan_3zones/outputs/hourly_clean.parquet"))
    holdout = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv = make_expanding_cv_splits(df_hourly.index, holdout, n_folds=4, val_days=30, max_horizon=24)
    validate_splits(cv, holdout, max_horizon=24)

    print("Validate splits: PASSED!")
    for s in [*cv, holdout]:
        n_train = int(((df_hourly.index >= s.train_start) & (df_hourly.index <= s.train_end)).sum())
        n_eval = int(((df_hourly.index >= s.val_start) & (df_hourly.index <= s.val_end)).sum())
        print(f"{s.summary()} | n_train={n_train}h, n_eval={n_eval}h")
