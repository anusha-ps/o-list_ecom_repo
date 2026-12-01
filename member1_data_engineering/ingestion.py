import pandas as pd
from shared.paths import RAW, PROCESSED

def read_csv(name):
    path = RAW / name
    if not path.exists():
        raise FileNotFoundError(f"Required file missing: {path}")
    return pd.read_csv(path)

def build_order_level():
    orders = read_csv("olist_orders_dataset.csv")
    items = read_csv("olist_order_items_dataset.csv")
    payments = read_csv("olist_order_payments_dataset.csv")
    reviews = read_csv("olist_order_reviews_dataset.csv")
    customers = read_csv("olist_customers_dataset.csv")
    products = read_csv("olist_products_dataset.csv")

    item_agg = items.groupby("order_id").agg(
        item_count=("order_item_id", "count"),
        total_price=("price", "sum"),
        total_freight=("freight_value", "sum"),
        product_id=("product_id", "first"),
        seller_id=("seller_id", "first")).reset_index()
    pay_agg = payments.groupby("order_id").agg(
        payment_value=("payment_value", "sum"),
        payment_installments=("payment_installments", "max")).reset_index()
    review_agg = reviews.groupby("order_id").agg(
        review_score=("review_score", "mean")).reset_index()

    df = orders.merge(item_agg, on="order_id", how="left")
    df = df.merge(pay_agg, on="order_id", how="left")
    df = df.merge(review_agg, on="order_id", how="left")
    df = df.merge(customers[["customer_id", "customer_state"]], on="customer_id", how="left")
    df = df.merge(products[["product_id", "product_category_name", "product_weight_g"]],
                  on="product_id", how="left")

    seller_file = RAW / "olist_sellers_dataset.csv"
    if seller_file.exists():
        sellers = pd.read_csv(seller_file)
        df = df.merge(sellers[["seller_id", "seller_state"]], on="seller_id", how="left")

    translation_file = RAW / "product_category_name_translation.csv"
    if translation_file.exists():
        tr = pd.read_csv(translation_file)
        df = df.merge(tr, on="product_category_name", how="left")
        if "product_category_name_english" in df:
            df["product_category_name"] = df["product_category_name_english"].fillna(df["product_category_name"])
            df.drop(columns="product_category_name_english", inplace=True)

    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED / "order_level_raw.csv", index=False)
    return df

if __name__ == "__main__":
    print(f"Created {len(build_order_level()):,} order-level rows")
