from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
LOGS = ROOT / "logs"
MODELS = ROOT / "member2_data_science" / "models"
for p in (RAW, PROCESSED, LOGS, MODELS):
    p.mkdir(parents=True, exist_ok=True)
FEATURES = PROCESSED / "retail_features.csv"
NORMALIZED = PROCESSED / "retail_features_normalized.csv"
PREPROCESSING_REPORT = PROCESSED / "preprocessing_report.json"
EDA_SUMMARY = PROCESSED / "eda_summary.json"
MODEL_METRICS = PROCESSED / "model_metrics.json"
MODEL_FILE = MODELS / "late_delivery_model.joblib"
