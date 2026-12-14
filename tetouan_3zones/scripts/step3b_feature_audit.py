"""Script chạy Bước 3B: Khảo sát sâu 33 thuộc tính hiện tại trên tập Development.

Xuất 6 bảng CSV, 5 biểu đồ PNG (150 DPI) và báo cáo tóm tắt audit_summary.md
tại `tetouan_3zones/outputs/feature_audit/`. Không chạm Holdout Test.
"""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tetouan_3zones.src.data import ZONE_COLS
from tetouan_3zones.src.feature_audit import (
    compute_distribution_stats,
    compute_fold_shift_audit,
    compute_multicollinearity,
    compute_target_relevance,
    compute_zone_acf,
    slice_development_data,
)
from tetouan_3zones.src.features import FeatureConfig, build_horizon_dataset
from tetouan_3zones.src.splits import (
    make_expanding_cv_splits,
    make_holdout_split,
    validate_splits,
)

HORIZONS_AUDIT: tuple[int, ...] = (1, 6, 12, 18, 24)


def _plot_target_distributions(
    df_dev: pd.DataFrame,
    out_path: Path,
) -> None:
    """Biểu đồ 1: So sánh phân phối target gốc y vs phần dư Δy cho cả 3 Zone."""
    fig, axes = plt.subplots(2, 3, figsize=(15, 8))
    for col_idx, zone in enumerate(ZONE_COLS):
        s = df_dev[zone]
        y_raw = s.dropna()
        y_res = (s - s.shift(24)).dropna()

        for row_idx, (label, vals, color) in enumerate((
            (f"{zone} — Raw y(t)", y_raw, "#1f77b4"),
            (f"{zone} — Residual Δy = y(t) - y(t-24h)", y_res, "#d95f02"),
        )):
            ax = axes[row_idx, col_idx]
            ax.hist(vals.to_numpy(), bins=45, density=True, alpha=0.72, color=color, edgecolor="white")
            if row_idx == 1:
                ax.axvline(0.0, color="black", linestyle="--", linewidth=1.0)
            ax.set_title(label, fontsize=10, fontweight="bold")
            ax.set_ylabel("Density")
            ax.grid(alpha=0.25)
            txt = (
                f"mean={vals.mean():.0f}\n"
                f"std={vals.std():.0f}\n"
                f"skew={vals.skew():.2f}"
            )
            ax.text(
                0.97,
                0.95,
                txt,
                transform=ax.transAxes,
                ha="right",
                va="top",
                fontsize=8.5,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.85),
            )

    fig.suptitle(
        "Target Distribution on Development Set: Raw y vs 24h Residual Δy",
        fontsize=13,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_fold_shift_oor(
    shift_df: pd.DataFrame,
    out_path: Path,
) -> None:
    """Biểu đồ 2: So sánh Out-of-Range (%) qua 4 folds CV giữa raw_y và residual_dy."""
    agg = (
        shift_df.groupby(["zone", "fold", "target_type"], as_index=False)[
            "val_out_of_range_pct"
        ]
        .mean()
    )
    folds = sorted(agg["fold"].unique())
    x = np.arange(len(folds))
    width = 0.36

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), sharey=True)
    for idx, zone in enumerate(ZONE_COLS):
        ax = axes[idx]
        sub = agg[agg["zone"] == zone]
        raw_vals = [
            float(sub[(sub["fold"] == f) & (sub["target_type"] == "raw_y")]["val_out_of_range_pct"].iloc[0])
            for f in folds
        ]
        res_vals = [
            float(sub[(sub["fold"] == f) & (sub["target_type"] == "residual_dy")]["val_out_of_range_pct"].iloc[0])
            for f in folds
        ]

        bars_raw = ax.bar(x - width / 2, raw_vals, width, label="raw_y", color="#d62728", alpha=0.85)
        bars_res = ax.bar(x + width / 2, res_vals, width, label="residual_dy", color="#2ca02c", alpha=0.85)

        for bar in (*bars_raw, *bars_res):
            h_val = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                h_val + 0.6,
                f"{h_val:.1f}%",
                ha="center",
                va="bottom",
                fontsize=8,
            )

        ax.set_xticks(x)
        ax.set_xticklabels(folds)
        ax.set_title(zone, fontsize=11, fontweight="bold")
        ax.set_xlabel("CV Fold")
        if idx == 0:
            ax.set_ylabel("Validation Out-of-Range (%)")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(fontsize=8.5)

    max_y = max(float(agg["val_out_of_range_pct"].max()) * 1.18, 5.0)
    axes[0].set_ylim(0, max_y)
    fig.suptitle(
        "Distribution Shift Across CV Folds: Validation Samples Outside [Train Min, Train Max]",
        fontsize=12.5,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_relevance_heatmaps(
    rel_df: pd.DataFrame,
    out_path: Path,
) -> None:
    """Biểu đồ 3: Heatmap |Spearman rho| trung bình 3 zones theo các horizon h=1..24."""
    mean_rel = (
        rel_df.groupby(["target_type", "feature", "horizon"], as_index=False)[
            "abs_spearman_rho"
        ]
        .mean()
    )
    piv_raw = mean_rel[mean_rel["target_type"] == "raw_y"].pivot(
        index="feature", columns="horizon", values="abs_spearman_rho"
    )
    piv_res = mean_rel[mean_rel["target_type"] == "residual_dy"].pivot(
        index="feature", columns="horizon", values="abs_spearman_rho"
    )

    order = piv_raw.mean(axis=1).sort_values(ascending=False).index
    piv_raw = piv_raw.loc[order]
    piv_res = piv_res.loc[order]

    fig, axes = plt.subplots(1, 2, figsize=(14, 11.5), sharey=True)
    for ax, piv, title, vmax in (
        (axes[0], piv_raw, "Target = Raw y(T+h) | Mean |Spearman|", 1.0),
        (axes[1], piv_res, "Target = Residual Δy | Mean |Spearman|", max(0.55, float(piv_res.max().max()) * 1.05)),
    ):
        im = ax.imshow(piv.to_numpy(), aspect="auto", cmap="YlGnBu", vmin=0.0, vmax=vmax)
        ax.set_xticks(range(len(piv.columns)))
        ax.set_xticklabels([f"h={c}" for c in piv.columns], fontsize=9)
        ax.set_yticks(range(len(piv.index)))
        ax.set_yticklabels(piv.index, fontsize=8.5)
        ax.set_title(title, fontsize=11, fontweight="bold")
        ax.set_xlabel("Forecast Horizon")

        for i in range(piv.shape[0]):
            for j in range(piv.shape[1]):
                val = float(piv.iloc[i, j])
                txt_color = "white" if val > 0.6 * vmax else "black"
                ax.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=7.5, color=txt_color)

        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    fig.suptitle(
        "Feature Relevance Across Horizons (Averaged Across 3 Zones, Development Set)",
        fontsize=12.5,
        fontweight="bold",
    )
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_collinearity_heatmap(
    corr_matrix: pd.DataFrame,
    out_path: Path,
) -> None:
    """Biểu đồ 4: Heatmap ma trận tương quan Pearson 33x33 đặc trưng hiện tại."""
    cols = list(corr_matrix.columns)
    fig, ax = plt.subplots(figsize=(13, 11))
    im = ax.imshow(corr_matrix.to_numpy(), cmap="coolwarm", vmin=-1.0, vmax=1.0)
    ax.set_xticks(range(len(cols)))
    ax.set_yticks(range(len(cols)))
    ax.set_xticklabels(cols, rotation=60, ha="right", fontsize=7.5)
    ax.set_yticklabels(cols, fontsize=7.5)
    ax.set_title("Feature Collinearity Matrix (33 Current Features, Development Set)", fontsize=12, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_zone_acf(
    acf_df: pd.DataFrame,
    out_path: Path,
) -> None:
    """Biểu đồ 5: Đồ thị tự tương quan ACF 1..168h của cả 3 Zone."""
    fig, ax = plt.subplots(figsize=(12, 4.8))
    colors = {"zone_1": "#1f77b4", "zone_2": "#ff7f0e", "zone_3": "#2ca02c"}
    for zone in ZONE_COLS:
        ax.plot(acf_df["lag"], acf_df[zone], label=zone, linewidth=1.8, color=colors[zone])

    for mark_lag, label in ((24, "24h (1 day)"), (48, "48h (2 days)"), (168, "168h (7 days)")):
        ax.axvline(mark_lag, color="gray", linestyle="--", linewidth=1.0, alpha=0.8)
        ax.text(mark_lag + 1.2, 0.96, label, fontsize=8.5, color="dimgray", va="top")

    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.set_xlim(1, int(acf_df["lag"].max()))
    ax.set_ylim(-0.2, 1.02)
    ax.set_xlabel("Lag (hours)")
    ax.set_ylabel("Autocorrelation (ACF)")
    ax.set_title("Hourly Load Autocorrelation (1h to 168h) on Development Set", fontsize=12, fontweight="bold")
    ax.grid(alpha=0.25)
    ax.legend()
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def _build_audit_summary_md(
    df_dev: pd.DataFrame,
    holdout_split,
    dist_df: pd.DataFrame,
    shift_df: pd.DataFrame,
    rel_df: pd.DataFrame,
    high_pairs_df: pd.DataFrame,
    vif_df: pd.DataFrame,
    acf_df: pd.DataFrame,
) -> str:
    """Tạo file tóm tắt định lượng `audit_summary.md` từ các bảng kết quả."""
    lines: list[str] = [
        "# Tóm tắt Khảo sát Thuộc tính Hiện tại (Development Set Only)",
        "",
        f"- **Khoảng dữ liệu Development:** `{df_dev.index.min()}` → `{df_dev.index.max()}` ({len(df_dev):,} giờ)",
        f"- **Ranh giới Holdout Test (được khóa kín):** bắt đầu từ `{holdout_split.val_start}`",
        "",
        "## 1. Dịch chuyển phân phối qua 4 folds CV (Raw y vs Residual Δy)",
        "",
    ]

    oor_zone = (
        shift_df.groupby(["zone", "target_type"], as_index=False)["val_out_of_range_pct"]
        .mean()
        .pivot(index="zone", columns="target_type", values="val_out_of_range_pct")
    )
    oor_fold1 = (
        shift_df[shift_df["fold"] == "fold_1"]
        .groupby(["zone", "target_type"], as_index=False)["val_out_of_range_pct"]
        .mean()
        .pivot(index="zone", columns="target_type", values="val_out_of_range_pct")
    )
    lines.append("| Zone | TB 4 folds `raw_y` OOR% | TB 4 folds `residual_dy` OOR% | `fold_1` `raw_y` OOR% | `fold_1` `residual_dy` OOR% |")
    lines.append("|---|---:|---:|---:|---:|")
    for zone in ZONE_COLS:
        lines.append(
            f"| `{zone}` | {oor_zone.loc[zone, 'raw_y']:.2f}% | {oor_zone.loc[zone, 'residual_dy']:.2f}% "
            f"| {oor_fold1.loc[zone, 'raw_y']:.2f}% | {oor_fold1.loc[zone, 'residual_dy']:.2f}% |"
        )

    lines.extend(["", "## 2. Độ lệch phân phối & Ngoại lai đáng chú ý (Top Skew & IQR Outlier)", ""])
    top_skew = dist_df.assign(abs_skew=dist_df["skew"].abs()).sort_values("abs_skew", ascending=False).head(8)
    lines.append("| Feature / Target | Skew | Kurtosis | IQR Outlier % | Min | Max |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for _, r in top_skew.iterrows():
        lines.append(
            f"| `{r['feature']}` | {r['skew']:.2f} | {r['kurtosis']:.2f} | {r['iqr_outlier_pct']:.2f}% | {r['min']:.2f} | {r['max']:.2f} |"
        )

    lines.extend(["", "## 3. Độ liên quan theo Horizon (h=1, 12, 24 — trung bình 3 Zones)", ""])
    for target_type, title in (
        ("raw_y", "Target = Raw y(T+h)"),
        ("residual_dy", "Target = Residual Δy = y(T+h) - y(T+h-24h)"),
    ):
        lines.append(f"### {title} (Top 10 theo |Spearman| trung bình)")
        sub = rel_df[rel_df["target_type"] == target_type]
        piv_sp = sub.groupby(["feature", "horizon"])["abs_spearman_rho"].mean().unstack("horizon")
        piv_mi = sub.groupby("feature")["mutual_info"].mean()
        piv_sp["mean_abs_sp"] = piv_sp.mean(axis=1)
        piv_sp["mean_mi"] = piv_mi
        top10 = piv_sp.sort_values("mean_abs_sp", ascending=False).head(10)

        lines.append("| Feature | h=1 | h=6 | h=12 | h=18 | h=24 | Mean |Spearman| | Mean MI |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
        for feat, r in top10.iterrows():
            lines.append(
                f"| `{feat}` | {r[1]:.3f} | {r[6]:.3f} | {r[12]:.3f} | {r[18]:.3f} | {r[24]:.3f} | {r['mean_abs_sp']:.3f} | {r['mean_mi']:.3f} |"
            )
        lines.append("")

    lines.extend(["## 4. Đa cộng tuyến (High Collinearity & VIF)", ""])
    exact_combos = vif_df[vif_df["is_exact_linear_combo"]]["feature"].tolist()
    lines.append(f"- **Tổ hợp tuyến tính chính xác (`R² >= 1 - 1e-9`, VIF = ∞):** {exact_combos if exact_combos else 'Không có'}")
    lines.append(f"- **Số cặp đặc trưng có `|r| >= 0.85`:** {len(high_pairs_df)}")
    lines.append("")
    lines.append("**Top 10 cặp tương quan cao nhất:**")
    lines.append("| Feature A | Feature B | Pearson r |")
    lines.append("|---|---|---:|")
    for _, r in high_pairs_df.head(10).iterrows():
        lines.append(f"| `{r['feature_a']}` | `{r['feature_b']}` | {r['pearson_r']:.4f} |")

    lines.extend(["", "**Top 10 VIF cao nhất (loại các cột vô hạn nếu có hoặc liệt kê trực tiếp):**"])
    lines.append("| Feature | R² với các cột khác | VIF |")
    lines.append("|---|---:|---:|")
    for _, r in vif_df.head(10).iterrows():
        vif_str = "∞ (exact combo)" if np.isinf(r["vif"]) else f"{r['vif']:.2f}"
        lines.append(f"| `{r['feature']}` | {r['r2']:.6f} | {vif_str} |")

    lines.extend(["", "## 5. Tự tương quan ACF ở các mốc chu kỳ chính", ""])
    lines.append("| Lag | zone_1 | zone_2 | zone_3 |")
    lines.append("|---:|---:|---:|---:|")
    for lag in (1, 2, 12, 24, 48, 168):
        r = acf_df[acf_df["lag"] == lag].iloc[0]
        lines.append(f"| {lag}h | {r['zone_1']:.4f} | {r['zone_2']:.4f} | {r['zone_3']:.4f} |")

    return "\n".join(lines) + "\n"


def run_feature_audit() -> Path:
    """Chạy toàn bộ pipeline khảo sát thuộc tính trên tập Development."""
    base_dir = ROOT_DIR / "tetouan_3zones" / "outputs"
    audit_dir = base_dir / "feature_audit"
    audit_dir.mkdir(parents=True, exist_ok=True)

    df_hourly = pd.read_parquet(base_dir / "hourly_clean.parquet")
    holdout_split = make_holdout_split(df_hourly.index, holdout_days=60, max_horizon=24)
    cv_splits = make_expanding_cv_splits(
        df_hourly.index, holdout_split, n_folds=4, val_days=30, max_horizon=24
    )
    validate_splits(cv_splits, holdout_split, max_horizon=24)

    df_dev = slice_development_data(df_hourly, holdout_split)
    print(f"Development slice: {df_dev.index.min()} .. {df_dev.index.max()} ({len(df_dev)} giờ)")

    # 1. Phân phối của 33 thuộc tính hiện tại + 3 raw targets + 3 residual targets
    cfg_full = FeatureConfig(include_weather=True)
    X_sample, _ = build_horizon_dataset(df_dev, "zone_1", horizon=1, cfg=cfg_full)
    dist_input = X_sample.copy()
    for zone in ZONE_COLS:
        dist_input[f"target_raw_{zone}"] = df_dev[zone].reindex(dist_input.index)
        dist_input[f"target_res24h_{zone}"] = (df_dev[zone] - df_dev[zone].shift(24)).reindex(dist_input.index)

    dist_df = compute_distribution_stats(dist_input)
    dist_csv = audit_dir / "distribution_stats.csv"
    dist_df.to_csv(dist_csv, index=False)

    # 2. Dịch chuyển phân phối qua 4 folds CV (raw_y vs residual_dy)
    shift_df = compute_fold_shift_audit(
        df_dev, cv_splits, ZONE_COLS, horizons=HORIZONS_AUDIT
    )
    shift_csv = audit_dir / "fold_shift_raw_vs_residual.csv"
    shift_df.to_csv(shift_csv, index=False)

    # 3. Độ liên quan theo horizon (Pearson, Spearman, MI) kèm 2 ứng viên target_load_lag24h/168h
    print("Đang tính Pearson / Spearman / Mutual Information theo horizon...")
    rel_df = compute_target_relevance(
        df_dev,
        ZONE_COLS,
        horizons=HORIZONS_AUDIT,
        cfg=cfg_full,
        include_candidate_anchors=True,
    )
    rel_csv = audit_dir / "target_relevance_by_horizon.csv"
    rel_df.to_csv(rel_csv, index=False)

    # 4. Đa cộng tuyến (33 thuộc tính hiện tại)
    corr_matrix, high_pairs_df, vif_df = compute_multicollinearity(
        X_sample, corr_threshold=0.85
    )
    pairs_csv = audit_dir / "high_collinearity_pairs.csv"
    vif_csv = audit_dir / "feature_vif.csv"
    high_pairs_df.to_csv(pairs_csv, index=False)
    vif_df.to_csv(vif_csv, index=False)

    # 5. Tự tương quan ACF 1..168h
    acf_df = compute_zone_acf(df_dev, ZONE_COLS, max_lag=168)
    acf_csv = audit_dir / "zone_acf_168h.csv"
    acf_df.to_csv(acf_csv, index=False)

    # 6. Sinh 5 biểu đồ trực quan
    png_paths = [
        audit_dir / "01_target_raw_vs_residual_dist.png",
        audit_dir / "02_fold_shift_oor_comparison.png",
        audit_dir / "03_relevance_heatmap_horizons.png",
        audit_dir / "04_feature_collinearity_heatmap.png",
        audit_dir / "05_zone_acf_168h.png",
    ]
    _plot_target_distributions(df_dev, png_paths[0])
    _plot_fold_shift_oor(shift_df, png_paths[1])
    _plot_relevance_heatmaps(rel_df, png_paths[2])
    _plot_collinearity_heatmap(corr_matrix, png_paths[3])
    _plot_zone_acf(acf_df, png_paths[4])

    # 7. Xuất bản tóm tắt Markdown
    summary_md = audit_dir / "audit_summary.md"
    summary_text = _build_audit_summary_md(
        df_dev, holdout_split, dist_df, shift_df, rel_df, high_pairs_df, vif_df, acf_df
    )
    summary_md.write_text(summary_text, encoding="utf-8")

    # 8. Tự động kiểm chứng đầu ra
    assert df_dev.index.max() < holdout_split.val_start
    for name, df_check in (
        ("dist_df", dist_df),
        ("shift_df", shift_df),
        ("rel_df", rel_df),
        ("acf_df", acf_df),
    ):
        assert not df_check.isna().any().any(), f"{name} có giá trị NaN!"
    assert not vif_df["r2"].isna().any(), "vif_df['r2'] có giá trị NaN!"

    expected_files = [
        dist_csv,
        shift_csv,
        rel_csv,
        pairs_csv,
        vif_csv,
        acf_csv,
        *png_paths,
        summary_md,
    ]
    for p in expected_files:
        assert p.exists() and p.stat().st_size > 0, f"Thiếu hoặc rỗng file: {p}"

    print(f"Hoàn tất Feature Audit! Đã lưu {len(expected_files)} files tại: {audit_dir}")
    return summary_md


if __name__ == "__main__":
    run_feature_audit()
