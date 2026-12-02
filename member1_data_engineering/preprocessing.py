import json
import pandas as pd
from shared.paths import PROCESSED, FEATURES, NORMALIZED, PREPROCESSING_REPORT
from member1_data_engineering.ingestion import build_order_level

NUMERIC = ["item_count", "total_price", "total_freight", "payment_value",
           "payment_installments", "review_score", "product_weight_g",
           "purchase_year", "purchase_month", "purchase_dayofweek",
           "purchase_hour", "estimated_delivery_days"]
CATEGORICAL = ["customer_state", "seller_state", "product_category_name"]
DATES = ["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]


def preprocess(df=None):
    if df is None:
        p = PROCESSED / "order_level_raw.csv"
        df = pd.read_csv(p) if p.exists() else build_order_level()
    df = df.copy()

    for col in DATES:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    df = df[df.order_status.eq("delivered") &
            df.order_delivered_customer_date.notna() &
            df.order_estimated_delivery_date.notna()].copy()

    df["late_delivery"] = (df.order_delivered_customer_date > df.order_estimated_delivery_date).astype(int)
    purchase = df.order_purchase_timestamp
    df["purchase_year"] = purchase.dt.year
    df["purchase_month"] = purchase.dt.month
    df["purchase_dayofweek"] = purchase.dt.dayofweek
    df["purchase_hour"] = purchase.dt.hour
    df["estimated_delivery_days"] = (df.order_estimated_delivery_date - purchase).dt.total_seconds() / 86400

    numeric = [c for c in NUMERIC if c in df]
    categorical = [c for c in CATEGORICAL if c in df]
    keep = numeric + categorical + ["late_delivery"]
    df = df[keep].copy()
    for col in numeric:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    missing_before = {k: int(v) for k, v in df.isna().sum().items()}
    imputed_with = {}
    for col in numeric:
        median = df[col].median()
        imputed_with[col] = float(median)
        df[col] = df[col].fillna(median)
    for col in categorical:
        df[col] = df[col].fillna("unknown").astype(str)

    normalized = df.copy()
    for col in numeric:
        lo, hi = df[col].min(), df[col].max()
        normalized[col] = (df[col] - lo) / (hi - lo) if hi > lo else 0.0

    report = {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "data_types": {k: str(v) for k, v in df.dtypes.items()},
        "missing_before_imputation": missing_before,
        "missing_after_imputation": {k: int(v) for k, v in df.isna().sum().items()},
        "imputed_with_median": imputed_with,
        "summary_statistics": json.loads(df[numeric].describe().round(3).to_json()),
        "normalization": "min-max scaling of numeric columns to [0, 1]",
    }
    PREPROCESSING_REPORT.write_text(json.dumps(report, indent=2))
    df.to_csv(FEATURES, index=False)
    normalized.to_csv(NORMALIZED, index=False)
    return df


if __name__ == "__main__":
    print(f"Saved {len(preprocess()):,} processed rows to {FEATURES}")
