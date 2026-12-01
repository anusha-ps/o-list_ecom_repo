import pandas as pd
from shared.paths import PROCESSED, FEATURES
from member1_data_engineering.ingestion import build_order_level

def preprocess(df=None):
    if df is None:
        p = PROCESSED / "order_level_raw.csv"
        df = pd.read_csv(p) if p.exists() else build_order_level()

    for col in ["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]:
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
    df["estimated_delivery_days"] = (
        df.order_estimated_delivery_date - purchase).dt.total_seconds() / 86400

    # Drop identifiers and outcome timestamps to prevent target leakage.
    drop = ["order_id", "customer_id", "product_id", "seller_id",
            "order_purchase_timestamp", "order_delivered_customer_date",
            "order_estimated_delivery_date"]
    df.drop(columns=[c for c in drop if c in df], inplace=True)

    numeric = ["item_count", "total_price", "total_freight", "payment_value",
               "payment_installments", "review_score", "product_weight_g",
               "purchase_year", "purchase_month", "purchase_dayofweek",
               "purchase_hour", "estimated_delivery_days"]
    categorical = ["customer_state", "seller_state", "product_category_name"]
    for col in numeric:
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df[col] = df[col].fillna(df[col].median())
    for col in categorical:
        if col in df:
            df[col] = df[col].fillna("unknown").astype(str)

    keep = [c for c in numeric + categorical + ["late_delivery"] if c in df]
    result = df[keep].copy()
    result.to_csv(FEATURES, index=False)
    return result

if __name__ == "__main__":
    print(f"Saved {len(preprocess()):,} processed rows to {FEATURES}")
