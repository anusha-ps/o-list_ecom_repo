# Retail Order Intelligence & Delivery Risk Analytics

Four-person OCI assignment starter using the Olist Brazilian E-Commerce dataset.

## Dataset
Download https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce and place these CSVs in `data/raw/`:
- olist_orders_dataset.csv
- olist_order_items_dataset.csv
- olist_order_payments_dataset.csv
- olist_order_reviews_dataset.csv
- olist_customers_dataset.csv
- olist_products_dataset.csv

Optional: `olist_sellers_dataset.csv`, `product_category_name_translation.csv`.
Do not commit the raw data to GitHub.

## Local run
Python 3.11 recommended.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m member3_cloud_dataops.pipeline --force
uvicorn member4_application.api:app --host 0.0.0.0 --port 8000
streamlit run member4_application.dashboard.py --server.port 8501
```
API docs: http://localhost:8000/docs

## Docker
```bash
cp .env.example .env
docker compose up --build -d
```
API port 8000; dashboard port 8501.

## Two-minute schedule
On the OCI VM, from the repository root:
```bash
crontab -e
```
Add:
```cron
*/2 * * * * cd /path/to/retail-intelligence-oci && /usr/bin/docker compose exec -T api python -m member3_cloud_dataops.pipeline >> logs/cron.log 2>&1
```
The pipeline records every scheduled run. It fingerprints the input CSVs and skips expensive rebuilds when inputs have not changed. Run once with `--force` after uploading or replacing the dataset.

## OCI deployment
1. Create an eligible OCI Compute VM and verify Always Free capacity/eligibility in your tenancy and region.
2. Install Docker Engine and Docker Compose using official instructions for your VM OS.
3. Clone the repository; copy CSVs into `data/raw/`.
4. Copy `.env.example` to `.env`.
5. Run `docker compose up --build -d`.
6. Test `curl http://localhost:8000/health`.
7. Restrict ingress to your team IPs. Do not expose the API/dashboard publicly without authentication.
8. Capture screenshots of `/docs`, API responses, dashboard, cron configuration and logs.

OCI free capacity and eligibility can vary. Check current terms; do not assume every shape or service is free.

## Team ownership
- Member 1: `member1_data_engineering/` — ingestion, joins, cleaning and preprocessing.
- Member 2: `member2_data_science/` — EDA, features and model.
- Member 3: `member3_cloud_dataops/` — scheduling, logging, monitoring and OCI deployment.
- Member 4: `member4_application/` — FastAPI, Streamlit, API tests and documentation.
- All: integration, code review and final report/video.

## Modelling note
Target `late_delivery` is derived from actual vs estimated delivery dates. Actual delivery timestamp is dropped before modelling to prevent target leakage. Only delivered orders with both dates are used for training.
