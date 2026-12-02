import json
import pandas as pd
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from shared.paths import FEATURES, MODELS, MODEL_FILE, MODEL_METRICS

LEAKY = ["review_score"]

def train():
    df = pd.read_csv(FEATURES)
    if len(df) > 60000:
        df = df.sample(60000, random_state=42)
    y = df.pop("late_delivery").astype(int)
    X = df.drop(columns=[c for c in LEAKY if c in df])
    numeric = X.select_dtypes("number").columns.tolist()
    categorical = X.select_dtypes(exclude="number").columns.tolist()
    if y.nunique() < 2:
        raise ValueError("Need both target classes to train.")
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=.2, random_state=42, stratify=y)
    num_pipe = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scale", StandardScaler())])
    cat_pipe = Pipeline([("imputer", SimpleImputer(strategy="most_frequent")),
                         ("onehot", OneHotEncoder(handle_unknown="ignore"))])
    prep = ColumnTransformer([("num", num_pipe, numeric), ("cat", cat_pipe, categorical)])
    model = Pipeline([("prep", prep), ("rf", RandomForestClassifier(
        n_estimators=120, max_depth=14, min_samples_leaf=3,
        class_weight="balanced", random_state=42, n_jobs=-1))])
    model.fit(Xtr, ytr)
    pred = model.predict(Xte); prob = model.predict_proba(Xte)[:, 1]
    metrics = {"train_rows": len(Xtr), "test_rows": len(Xte),
               "accuracy": accuracy_score(yte, pred),
               "precision": precision_score(yte, pred, zero_division=0),
               "recall": recall_score(yte, pred, zero_division=0),
               "f1": f1_score(yte, pred, zero_division=0),
               "roc_auc": roc_auc_score(yte, prob),
               "excluded_features": LEAKY}
    names = model.named_steps["prep"].get_feature_names_out()
    importances = pd.Series(model.named_steps["rf"].feature_importances_, index=names)
    importances.index = importances.index.str.replace(r"^(num|cat)__", "", regex=True)
    metrics["top_feature_importances"] = importances.nlargest(15).round(4).to_dict()
    MODELS.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_FILE)
    MODEL_METRICS.write_text(json.dumps(metrics, indent=2))
    return metrics

if __name__ == "__main__":
    print(train())
