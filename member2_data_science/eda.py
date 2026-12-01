import json
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shared.paths import FEATURES, PROCESSED

def run_eda():
    if not FEATURES.exists():
        raise FileNotFoundError("Run Member 1 preprocessing first.")
    df = pd.read_csv(FEATURES)
    summary = {
        "rows": int(len(df)), "columns": int(len(df.columns)),
        "missing_values": {k: int(v) for k, v in df.isna().sum().items()},
        "data_types": {k: str(v) for k, v in df.dtypes.items()},
        "late_delivery_rate": float(df.late_delivery.mean()),
        "correlation": df.select_dtypes("number").corr().round(3).to_dict(),
        "summary_statistics": json.loads(df.describe(include="all").fillna("").to_json())
    }
    (PROCESSED / "eda_summary.json").write_text(json.dumps(summary, indent=2))

    fig, ax = plt.subplots(figsize=(7, 4))
    df.late_delivery.value_counts().sort_index().plot(kind="bar", ax=ax)
    ax.set_title("On-time (0) vs Late (1) orders")
    fig.tight_layout()
    fig.savefig(PROCESSED / "delivery_target_distribution.png")
    plt.close(fig)

    if "product_category_name" in df:
        rates = df.groupby("product_category_name").late_delivery.mean().nlargest(12).sort_values()
        fig, ax = plt.subplots(figsize=(9, 5))
        rates.plot(kind="barh", ax=ax)
        ax.set_title("Late delivery rate by product category")
        fig.tight_layout()
        fig.savefig(PROCESSED / "late_delivery_by_category.png")
        plt.close(fig)

    corr = df.select_dtypes("number").corr()
    fig, ax = plt.subplots(figsize=(9, 7))
    im = ax.imshow(corr, aspect="auto")
    ax.set_xticks(range(len(corr.columns))); ax.set_xticklabels(corr.columns, rotation=90, fontsize=7)
    ax.set_yticks(range(len(corr.columns))); ax.set_yticklabels(corr.columns, fontsize=7)
    ax.set_title("Numeric feature correlation")
    fig.colorbar(im, ax=ax); fig.tight_layout()
    fig.savefig(PROCESSED / "correlation_heatmap.png")
    plt.close(fig)
    return summary

if __name__ == "__main__":
    print(run_eda())
