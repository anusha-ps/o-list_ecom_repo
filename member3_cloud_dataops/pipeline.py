import argparse
import hashlib
import json
import logging
import time
from shared.paths import RAW, PROCESSED, FEATURES, LOGS
from shared.database import start_run, finish_run
from member1_data_engineering.ingestion import build_order_level
from member1_data_engineering.preprocessing import preprocess
from member2_data_science.eda import run_eda
from member2_data_science.train_model import train

LOGS.mkdir(exist_ok=True)
logging.basicConfig(filename=LOGS / "pipeline.log", level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("retail_pipeline")
MANIFEST = PROCESSED / "input_manifest.json"

def fingerprint():
    csvs = sorted(RAW.glob("*.csv"))
    if not csvs:
        raise FileNotFoundError(f"No Olist CSV files found in {RAW}")
    h = hashlib.sha256()
    for f in csvs:
        h.update(f.name.encode()); h.update(str(f.stat().st_size).encode())
        h.update(str(f.stat().st_mtime_ns).encode())
    return h.hexdigest()

def run(force=False):
    run_id = start_run(); start = time.time(); rows = 0
    try:
        fp = fingerprint()
        old = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
        if not force and old.get("fingerprint") == fp and FEATURES.exists():
            msg = "Inputs unchanged; scheduled check completed without rebuilding."
            logger.info(msg)
            finish_run(run_id, "SUCCESS", msg, 0, time.time()-start)
            return {"run_id": run_id, "status": "SUCCESS", "message": msg}

        logger.info("Ingestion started")
        raw = build_order_level()
        logger.info("Ingestion complete: %d rows", len(raw))
        clean = preprocess(raw); rows = len(clean)
        logger.info("Preprocessing complete: %d eligible delivered orders", rows)
        run_eda(); logger.info("EDA complete")
        metrics = train(); logger.info("Model training complete: ROC-AUC %.4f", metrics["roc_auc"])
        MANIFEST.write_text(json.dumps({"fingerprint": fp}))
        duration = time.time()-start
        finish_run(run_id, "SUCCESS", "pipeline_completed", rows, duration)
        return {"run_id": run_id, "status": "SUCCESS", "rows_processed": rows,
                "duration_seconds": round(duration, 2), "metrics": metrics}
    except Exception as e:
        duration = time.time()-start
        logger.exception("Pipeline failed")
        finish_run(run_id, "FAILED", str(e), rows, duration)
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    print(run(force=args.force))
