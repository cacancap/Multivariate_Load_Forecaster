"""Export portable Tetouan research tables, figures and a PDF from a completed run."""
import argparse
import json
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/tetouan"
COLORS = {"ridge":"#b45309","ridge_no_weather":"#4b5563","svr":"#176a59","random_forest":"#275ba4","huber":"#dc2626","day_prior":"#777982","week_prior":"#974e85"}
NAMES = {"ridge":"Ridge","svr":"SVR RBF","random_forest":"Random Forest","huber":"Huber (bền nhiễu)","day_prior":"Ngày trước","week_prior":"Tuần trước","ridge_no_weather":"Ridge bỏ thời tiết"}


def plot_demo(out,table,obs):
    fig, ax = plt.subplots(figsize=(8,3.6),layout="constrained")
    t = pd.DatetimeIndex(table.target_time)
    ax.plot(table.horizon, table.y_pred, label=NAMES[table.model.iloc[0]], color="#126553",lw=2.4)
    ax.plot(table.horizon, obs.load.reindex(t), label="Thực đo sau phát hành",color="#303b50",ls="--")
    ax.set(xlabel="Số giờ sau khi phát hành",ylabel="Phụ tải Zone 1 (đơn vị gốc)",
           title=f"Dự báo phát hành lúc {table.origin_time.iloc[0]:%H:%M ngày %d/%m/%Y}")
    ax.grid(axis="y",alpha=.2)
    ax.legend(frameon=False)
    fig.savefig(out/"demo.png",dpi=160)
    plt.close(fig)
    print(out/"demo.png")


def plot_robustness(out):
    out = Path(out)
    inf_path = out / "robustness_inference.csv"
    if inf_path.is_file():
        inf = pd.read_csv(inf_path)
        meta = [
            ("gaussian_load", "Nhiễu Gaussian lên tải (σ × std_train)", "Tỷ lệ σ"),
            ("gaussian_weather", "Nhiễu Gaussian lên thời tiết (σ × std_train)", "Tỷ lệ σ"),
            ("spike_load", "Nhiễu xung ±30% lên tải đầu vào", "Tỷ lệ giờ bị xung"),
            ("stale_sensor", "Cảm biến đứng im / chậm cập nhật", "Số giờ trễ thêm"),
        ]
        fig, axes = plt.subplots(2, 2, figsize=(10.5, 6.8), layout="constrained")
        for ax, (scenario, title, xlabel) in zip(axes.flat, meta):
            sub = inf[inf["scenario"] == scenario]
            for model in ["ridge", "ridge_no_weather", "random_forest", "svr", "day_prior", "week_prior"]:
                part = sub[sub["model"] == model].sort_values("level")
                if part.empty:
                    continue
                x = part["level"].to_numpy(dtype=float)
                y = part["wape_percent"].to_numpy(dtype=float)
                sd = part["wape_percent_std"].to_numpy(dtype=float)
                ls = "--" if model.endswith("prior") else ("-." if model == "ridge_no_weather" else "-")
                ax.plot(x, y, label=NAMES[model], color=COLORS[model], ls=ls, marker="o", ms=3.5, lw=1.7)
                if (sd > 0).any():
                    ax.fill_between(x, y - sd, y + sd, color=COLORS[model], alpha=0.12)
            ax.set(title=title, xlabel=xlabel, ylabel="WAPE (%)")
            ax.grid(axis="y", alpha=0.25)
        handles, labels = axes.flat[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.04), ncols=6, fontsize=8, frameon=False)
        fig.savefig(out / "robustness_degradation.png", dpi=180, bbox_inches="tight")
        plt.close(fig)

    cont_path = out / "robustness_train_contamination.csv"
    if cont_path.is_file():
        cont = pd.read_csv(cont_path)
        fig, axes = plt.subplots(1, 2, figsize=(10.0, 3.8), layout="constrained")
        for ax, metric, ylabel, title in [
            (axes[0], "mae", "MAE (đơn vị gốc)", "MAE trên tập test sạch"),
            (axes[1], "p95_ae", "P95 AE (đơn vị gốc)", "Sai số phân vị 95% trên tập test sạch"),
        ]:
            for model in ["ridge", "huber", "random_forest", "svr"]:
                part = cont[cont["model"] == model].sort_values("rate")
                if part.empty:
                    continue
                x = part["rate"].to_numpy(dtype=float) * 100.0
                y = part[metric].to_numpy(dtype=float)
                sd = part[f"{metric}_std"].to_numpy(dtype=float)
                ax.plot(x, y, label=NAMES[model], color=COLORS[model], marker="o", ms=4, lw=1.9)
                if (sd > 0).any():
                    ax.fill_between(x, y - sd, y + sd, color=COLORS[model], alpha=0.14)
            ax.set(title=title, xlabel="Tỷ lệ ngoại lai ±30% trong tập train (%)", ylabel=ylabel)
            ax.grid(axis="y", alpha=0.25)
        axes[0].legend(fontsize=8.5, frameon=False)
        fig.savefig(out / "robustness_train_contamination.png", dpi=180)
        plt.close(fig)


def export():
    ref = ROOT/"outputs/tetouan/full"
    run = ref/(ref/"latest.txt").read_text().strip()
    REPORT.mkdir(parents=True,exist_ok=True)
    for file in ["scores.csv","coverage.csv","confusion.csv","thresholds.csv","weather_ablation.csv",
                 "training_resources.csv","selection.json","splits.json","run_resources.json",
                 "verification.json","predictions.parquet","all_predictions.parquet","peak_windows.csv",
                 "inference_resources.json","demo.png","forecast.csv"]:
        shutil.copy2(run/file, REPORT/file)
    for file in ["tuning.csv","robustness_clean_extended.csv","robustness_fold_stability.csv",
                 "robustness_inference.csv","robustness_train_contamination.csv",
                 "robustness_summary.json","robustness_report.md","robustness_resources.json",
                 "robustness_degradation.png","robustness_train_contamination.png"]:
        if (run/file).is_file():
            shutil.copy2(run/file, REPORT/file)
    for file in ["features.json","audit.json","prepare_resources.json"]:
        shutil.copy2(ROOT/"data/tetouan"/file,REPORT/file)
    scores=pd.read_csv(REPORT/"scores.csv").query("split == 'test' and slice == 'horizon'")
    fig,ax=plt.subplots(figsize=(8.6,3.65),layout="constrained")
    for model,color in COLORS.items():
        s=scores[scores.model==model].sort_values("horizon")
        ax.plot(s.horizon,s.mape_percent,label=NAMES[model],color=color,
                ls="--" if model.endswith("prior") else "-",lw=1.8)
    ax.set(xlabel="Bước dự báo (giờ)",ylabel="MAPE (%)",title="Sai số trên tập kiểm thử theo khoảng cách dự báo")
    ax.set_xticks([1,4,8,12,16,20,24])
    ax.grid(axis="y",alpha=.25)
    ax.legend(ncols=3,fontsize=8,frameon=False)
    fig.savefig(REPORT/"horizons.png",dpi=180)
    plt.close(fig)
    val=pd.read_csv(REPORT/"weather_ablation.csv").query("slice == 'overall'")
    fig,ax=plt.subplots(figsize=(8.6,2.75),layout="constrained")
    tags=[f"Kiểm định {v.fold}" if v.split=="validation" else "Kiểm thử cuối" for v in val.itertuples()]
    ax.barh(tags,val.delta_mape_pp,color=["#176a59" if d<0 else "#b45309" for d in val.delta_mape_pp])
    ax.axvline(0,color="#444",lw=1)
    ax.set_xlabel("Chênh MAPE (có − bỏ thời tiết), điểm phần trăm")
    fig.savefig(REPORT/"weather.png",dpi=160)
    plt.close(fig)
    print(REPORT)


if __name__=="__main__":
    export()
