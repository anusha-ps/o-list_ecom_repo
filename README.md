# Retail Order Intelligence & Delivery Risk Analytics

Predicts which Olist orders will arrive after the promised delivery date, with a pipeline that runs every 2 minutes on a cloud VM and an API/dashboard for monitoring it.

## Business problem
About 8% of delivered Olist orders arrive late, and late orders average 2.6 review stars against 4.3 for on-time ones. Flagging high-risk orders at purchase time lets the marketplace set better delivery estimates or prioritise those shipments.

## Pipeline
| Step | Module | Assignment item |
|---|---|---|
| Ingestion | `member1_data_engineering/ingestion.py` | 1.2 |
| Preprocessing: summary stats, missing values (before/after), median imputation, dtypes, min-max normalisation | `member1_data_engineering/preprocessing.py` | 1.3 |
| EDA: Pearson/Spearman, Cramér's V, binning, one-hot/label encoding, mutual-information importance, univariate and bivariate charts | `member2_data_science/eda.py` | 1.4 |
| Model: random forest, `review_score` excluded because reviews are written after delivery | `member2_data_science/train_model.py` | 1.4 |
| Orchestration, per-step logging to SQLite and `logs/pipeline.log`, overlap lock | `member3_cloud_dataops/pipeline.py` | 1.5 |

## Dataset
Download https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce and place these CSVs in `data/raw/`
(`curl -L -o olist.zip https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce && unzip olist.zip -d data/raw`):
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
PYTHONPATH=. streamlit run member4_application/dashboard.py --server.port 8501
pytest
```
API docs: http://localhost:8000/docs

## Docker
```bash
cp .env.example .env
docker compose up --build -d
```
API port 8000; dashboard port 8501.

## Cloud deployment
The app runs on an AWS EC2 instance (Ubuntu 24.04, t3.small). The same steps work on an OCI Compute VM.

1. Launch an Ubuntu VM with a public IP. Allow inbound TCP 22, 8000 and 8501 from your own IP only.
2. SSH in and run:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/anusha-ps/o-list_ecom_repo/main/deploy/bootstrap.sh | bash
   ```
   This adds swap on small machines, installs Docker, clones the repo, downloads the dataset, starts both containers, runs the pipeline once and installs the cron job.
3. Open `http://<public-ip>:8000/docs` and `http://<public-ip>:8501`.

On AWS, set the instance metadata hop limit to 2 so the API container can reach the metadata service (`--metadata-options HttpTokens=required,HttpPutResponseHopLimit=2`).

## Two-minute schedule
The bootstrap script installs this cron entry:
```cron
*/2 * * * * /home/ubuntu/o-list_ecom_repo/member3_cloud_dataops/scheduler.sh
```
Every run does ingestion, preprocessing and EDA, and logs each step with its duration. Model training is skipped when the input CSVs haven't changed; use `--force` to retrain. If a run is still going when the next one starts, the new one is recorded as `SKIPPED`.

## API
| Endpoint | What it returns |
|---|---|
| `GET /health` | liveness |
| `GET /api/application` | name, version, host, deployment, uptime, schedule |
| `GET /api/pipeline/flow` | pipeline steps and owners |
| `GET /api/pipeline/status` | last run and which artefacts exist |
| `GET /api/pipeline/stats` | run counts, success/failure, average duration |
| `GET /api/pipeline/runs?limit=` | recent runs (400 if limit outside 1-100) |
| `GET /api/pipeline/runs/{id}` | one run with its step timings (404 if unknown) |
| `POST /api/pipeline/trigger?force=` | start a run in the background (202) |
| `GET /api/pipeline/logs?lines=` | tail of `pipeline.log` |
| `GET /api/data/preprocessing` | preprocessing report |
| `GET /api/analytics/summary` | EDA summary |
| `GET /api/model/metrics` | model metrics and top features |
| `GET /api/cloud/instance` | EC2 or OCI instance metadata: provider, instance type, region, zone (503 off-cloud) |

Import `member4_application/postman_collection.json` into Postman and run the collection. Each request checks its expected status code.

## Team ownership
- Member 1: `member1_data_engineering/` — ingestion, joins, cleaning and preprocessing.
- Member 2: `member2_data_science/` — EDA, features and model.
- Member 3: `member3_cloud_dataops/` — scheduling, logging, monitoring and cloud deployment.
- Member 4: `member4_application/` — FastAPI, Streamlit, API tests and documentation.
- All: integration, code review and final report/video.

## Modelling note
Target `late_delivery` is derived from actual vs estimated delivery dates. The actual delivery timestamp and `review_score` are kept out of the model because both are only known after delivery. Only delivered orders with both dates are used. Current test ROC-AUC is about 0.76.
