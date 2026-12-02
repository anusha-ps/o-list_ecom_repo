import argparse
import fcntl
import hashlib
import json
import logging
import time
from shared.paths import RAW, PROCESSED, LOGS, MODEL_FILE
from shared.database import start_run, finish_run, log_step, now
from member1_data_engineering.ingestion import build_order_level
from member1_data_engineering.preprocessing import preprocess
from member2_data_science.eda import run_eda
from member2_data_science.train_model import train

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s",
                    handlers=[logging.FileHandler(LOGS / "pipeline.log"), logging.StreamHandler()])
logger = logging.getLogger("retail_pipeline")
MANIFEST = PROCESSED / "input_manifest.json"
LOCK = LOGS / "pipeline.lock"

FLOW = [
    {"step": "ingestion", "owner": "member1", "description": "Join Olist CSVs into one row per order"},
    {"step": "preprocessing", "owner": "member1",
     "description": "Target, date features, missing-value imputation, min-max normalisation"},
    {"step": "eda", "owner": "member2",
     "description": "Correlations, Cramer's V, binning, encoding, feature importance, charts"},
    {"step": "training", "owner": "member2",
     "description": "Random forest late-delivery model (only retrained when input CSVs change)"},
]


def fingerprint():
    csvs = sorted(RAW.glob("*.csv"))
    if not csvs:
        raise FileNotFoundError(f"No Olist CSV files found in {RAW}")
    h = hashlib.sha256()
    for f in csvs:
        st = f.stat()
        h.update(f"{f.name}|{st.st_size}|{st.st_mtime_ns}".encode())
    return h.hexdigest()


def step(run_id, name, fn, *args):
    started, t = now(), time.time()
    logger.info("[run %s] %s started", run_id, name)
    try:
        result = fn(*args)
    except Exception as e:
        log_step(run_id, name, "FAILED", started, time.time() - t, str(e))
        raise
    detail = f"{len(result):,} rows" if hasattr(result, "__len__") and not isinstance(result, dict) else ""
    log_step(run_id, name, "SUCCESS", started, time.time() - t, detail)
    logger.info("[run %s] %s finished in %.2fs %s", run_id, name, time.time() - t, detail)
    return result


def run(force=False, trigger="manual"):
    lock = open(LOCK, "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        run_id = start_run(trigger)
        msg = "Previous run still in progress; skipped"
        logger.warning("[run %s] %s", run_id, msg)
        finish_run(run_id, "SKIPPED", msg, 0, 0)
        return {"run_id": run_id, "status": "SKIPPED", "message": msg}

    run_id = start_run(trigger)
    start, rows = time.time(), 0
    try:
        fp = fingerprint()
        old = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {}
        retrain = force or old.get("fingerprint") != fp or not MODEL_FILE.exists()

        raw = step(run_id, "ingestion", build_order_level)
        clean = step(run_id, "preprocessing", preprocess, raw)
        rows = len(clean)
        step(run_id, "eda", run_eda)
        metrics = None
        if retrain:
            metrics = step(run_id, "training", train)
            MANIFEST.write_text(json.dumps({"fingerprint": fp}))
        else:
            log_step(run_id, "training", "SKIPPED", now(), 0, "Inputs unchanged; existing model kept")

        duration = time.time() - start
        msg = "Pipeline completed" + ("" if retrain else " (model reused)")
        finish_run(run_id, "SUCCESS", msg, rows, duration)
        logger.info("[run %s] %s: %d rows in %.2fs", run_id, msg, rows, duration)
        return {"run_id": run_id, "status": "SUCCESS", "rows_processed": rows,
                "duration_seconds": round(duration, 2), "retrained": retrain, "metrics": metrics}
    except Exception as e:
        logger.exception("[run %s] Pipeline failed", run_id)
        finish_run(run_id, "FAILED", str(e), rows, time.time() - start)
        raise
    finally:
        fcntl.flock(lock, fcntl.LOCK_UN)
        lock.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="retrain the model even if inputs are unchanged")
    parser.add_argument("--trigger", default="manual", help="label stored with the run, e.g. cron")
    args = parser.parse_args()
    print(json.dumps(run(force=args.force, trigger=args.trigger), indent=2, default=str))
