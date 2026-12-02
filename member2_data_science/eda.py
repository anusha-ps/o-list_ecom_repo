import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.feature_selection import mutual_info_classif
from shared.paths import FEATURES, PROCESSED, PREPROCESSING_REPORT, EDA_SUMMARY

CATEGORICAL = ["customer_state", "seller_state", "product_category_name"]


def cramers_v(a, b):
    table = pd.crosstab(a, b).to_numpy()
    n = table.sum()
    expected = table.sum(1, keepdims=True) @ table.sum(0, keepdims=True) / n
    chi2 = ((table - expected) ** 2 / expected).sum()
    r, k = table.shape
    return float(np.sqrt(chi2 / (n * max(min(r, k) - 1, 1))))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(PROCESSED / name)
    plt.close(fig)


def run_eda():
    if not FEATURES.exists():
        raise FileNotFoundError("Run Member 1 preprocessing first.")
    df = pd.read_csv(FEATURES)
    prep = json.loads(PREPROCESSING_REPORT.read_text()) if PREPROCESSING_REPORT.exists() else {}
    categorical = [c for c in CATEGORICAL if c in df]
    numeric = [c for c in df.select_dtypes("number").columns if c != "late_delivery"]

    df["delivery_window_bin"] = pd.cut(df.estimated_delivery_days, [0, 15, 25, 35, np.inf],
                                       labels=["<=15d", "16-25d", "26-35d", ">35d"])
    df["order_value_bin"] = pd.qcut(df.total_price, 4, labels=["low", "medium", "high", "very_high"])
    bins = {b: df.groupby(b, observed=True).late_delivery.agg(["count", "mean"]).round(4)
                 .rename(columns={"mean": "late_rate"}).to_dict("index")
            for b in ["delivery_window_bin", "order_value_bin"]}

    encoded = pd.get_dummies(df[categorical + ["delivery_window_bin", "order_value_bin"]].astype(str))
    label_codes = {c: int(df[c].astype("category").cat.codes.max() + 1) for c in categorical}

    pearson = df[numeric + ["late_delivery"]].corr()
    spearman = df[numeric + ["late_delivery"]].corr(method="spearman")
    cat_vs_target = {c: round(cramers_v(df[c], df.late_delivery), 4) for c in categorical}
    cat_vs_cat = {f"{a} ~ {b}": round(cramers_v(df[a], df[b]), 4)
                  for i, a in enumerate(categorical) for b in categorical[i + 1:]}

    sample = df.sample(min(len(df), 30000), random_state=42)
    X = sample[numeric].copy()
    for c in categorical:
        X[c] = sample[c].astype("category").cat.codes
    mi = mutual_info_classif(X, sample.late_delivery, discrete_features=[c in categorical for c in X.columns],
                             random_state=42)
    importance = pd.Series(mi, index=X.columns).sort_values(ascending=False).round(5)

    summary = {
        "rows": int(len(df)), "columns": int(len(pd.read_csv(FEATURES, nrows=0).columns)),
        "late_delivery_rate": float(df.late_delivery.mean()),
        "data_types": prep.get("data_types", {}),
        "missing_values": prep.get("missing_before_imputation", {}),
        "summary_statistics": prep.get("summary_statistics", {}),
        "correlation": pearson.round(3).to_dict(),
        "spearman_correlation_with_target": spearman.late_delivery.drop("late_delivery").round(4).to_dict(),
        "cramers_v_with_target": cat_vs_target,
        "cramers_v_between_categoricals": cat_vs_cat,
        "binning": bins,
        "encoding": {"one_hot_columns": int(encoded.shape[1]), "label_encoded_cardinality": label_codes},
        "feature_importance_mutual_info": importance.to_dict(),
    }
    EDA_SUMMARY.write_text(json.dumps(summary, indent=2, default=str))

    fig, ax = plt.subplots(figsize=(7, 4))
    df.late_delivery.value_counts().sort_index().plot(kind="bar", ax=ax)
    ax.set_title("On-time (0) vs Late (1) orders")
    save(fig, "delivery_target_distribution.png")

    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, col in zip(axes.flat, ["total_price", "total_freight", "estimated_delivery_days", "product_weight_g"]):
        df[col].clip(upper=df[col].quantile(.99)).plot(kind="hist", bins=40, ax=ax)
        ax.set_title(col)
    fig.suptitle("Univariate distributions (clipped at 99th percentile)")
    save(fig, "numeric_histograms.png")

    rates = df.groupby("product_category_name").late_delivery.agg(["mean", "count"])
    rates = rates[rates["count"] >= 100]["mean"].nlargest(12).sort_values()
    fig, ax = plt.subplots(figsize=(9, 5))
    rates.plot(kind="barh", ax=ax)
    ax.set_title("Late delivery rate by product category (>=100 orders)")
    save(fig, "late_delivery_by_category.png")

    fig, ax = plt.subplots(figsize=(9, 5))
    df.groupby("customer_state").late_delivery.mean().sort_values().plot(kind="bar", ax=ax)
    ax.set_title("Late delivery rate by customer state")
    save(fig, "late_delivery_by_state.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    df.boxplot(column="estimated_delivery_days", by="late_delivery", ax=ax, showfliers=False)
    ax.set_title("Estimated delivery days vs late delivery"); fig.suptitle("")
    save(fig, "delivery_days_boxplot.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    df.groupby("delivery_window_bin", observed=True).late_delivery.mean().plot(kind="bar", ax=ax)
    ax.set_title("Late delivery rate by estimated delivery window (binned)")
    save(fig, "late_rate_by_delivery_bin.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    df.groupby("late_delivery").review_score.mean().plot(kind="bar", ax=ax)
    ax.set_title("Average review score: on-time (0) vs late (1)")
    save(fig, "review_score_vs_late.png")

    fig, ax = plt.subplots(figsize=(9, 7))
    im = ax.imshow(pearson, aspect="auto", cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(pearson.columns))); ax.set_xticklabels(pearson.columns, rotation=90, fontsize=7)
    ax.set_yticks(range(len(pearson.columns))); ax.set_yticklabels(pearson.columns, fontsize=7)
    ax.set_title("Numeric feature correlation (Pearson)")
    fig.colorbar(im, ax=ax)
    save(fig, "correlation_heatmap.png")

    fig, ax = plt.subplots(figsize=(8, 5))
    importance.sort_values().plot(kind="barh", ax=ax)
    ax.set_title("Feature importance (mutual information with late_delivery)")
    save(fig, "feature_importance_mi.png")
    return summary


if __name__ == "__main__":
    print(json.dumps(run_eda(), indent=2, default=str)[:2000])
