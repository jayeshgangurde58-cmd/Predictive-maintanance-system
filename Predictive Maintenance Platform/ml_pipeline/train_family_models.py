"""
train_family_models.py
Benchmarks 3 TreeSHAP-compatible classifiers (GradientBoostingClassifier,
XGBClassifier, RandomForestClassifier) + HistGradientBoostingRegressor (RUL)
for each of the 8 industrial equipment families across all 11-12 calibrated
parameters (MetroPT-3, AI4I 2020, Kaggle/Mendeley, ISO 20816-3, IEC 60034,
API 610, AGMA, ASME Boiler, ISO 8528). Selects the winning classifier per
family dynamically by highest PR-AUC.
"""

import json
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, HistGradientBoostingRegressor, RandomForestClassifier
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, mean_absolute_error, r2_score, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

np.random.seed(42)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CATALOG_PATH = os.path.join(ROOT, "equipment_data", "catalog", "machines.json")
ARTIFACTS_DIR = os.path.join(HERE, "artifacts")
os.makedirs(ARTIFACTS_DIR, exist_ok=True)

OVERHAUL_HOURS = {
    "centrifugal_pump": 24000,
    "induction_motor": 30000,
    "screw_compressor": 8000,
    "industrial_gearbox": 14000,
    "cnc_milling": 16000,
    "steam_turbine": 35000,
    "industrial_boiler": 8000,
    "generator": 12000,
}

N_PER_FAMILY = 6000


def sample_sensor_value(schema, state):
    n_min = float(schema.get("normal_min", 0.0))
    n_max = float(schema.get("normal_max", 100.0))
    span = max(1e-3, n_max - n_min)
    mid = (n_min + n_max) / 2.0

    if state == "healthy":
        return np.clip(np.random.normal(mid, span * 0.24), n_min - span * 0.04, n_max + span * 0.04)

    w_min, w_max = schema.get("warning_min"), schema.get("warning_max")
    c_min, c_max = schema.get("critical_min"), schema.get("critical_max")

    go_high = True
    if (w_min is not None or c_min is not None) and (w_max is not None or c_max is not None):
        go_high = np.random.random() < 0.5
    elif w_min is not None or c_min is not None:
        go_high = False

    if state == "warning":
        if go_high:
            lo = float(w_max) if w_max is not None else (n_max + span * 0.25)
            hi = float(c_max) if c_max is not None else (lo + span * 0.35)
            return np.random.uniform(lo, hi)
        lo = float(c_min) if c_min is not None else (float(w_min) - span * 0.35 if w_min is not None else n_min - span * 0.4)
        hi = float(w_min) if w_min is not None else (n_min - span * 0.2)
        return np.random.uniform(lo, hi)

    if go_high:
        lo = float(c_max) if c_max is not None else (n_max + span * 0.65)
        return np.random.uniform(lo, lo + span * 0.35)
    hi = float(c_min) if c_min is not None else (n_min - span * 0.65)
    return np.random.uniform(hi - span * 0.35, hi)


def sensor_stress(val, schema):
    n_min = float(schema.get("normal_min", 0.0))
    n_max = float(schema.get("normal_max", 100.0))
    span = max(1e-3, n_max - n_min)
    w_min, w_max = schema.get("warning_min"), schema.get("warning_max")
    c_min, c_max = schema.get("critical_min"), schema.get("critical_max")

    if c_max is not None and val > float(c_max):
        return 1.0
    if c_min is not None and val < float(c_min):
        return 1.0
    if w_max is not None and val > float(w_max):
        denom = (float(c_max) - float(w_max)) if c_max is not None else span
        return 0.5 + 0.45 * min(1.0, (val - float(w_max)) / max(1e-3, denom))
    if w_min is not None and val < float(w_min):
        denom = (float(w_min) - float(c_min)) if c_min is not None else span
        return 0.5 + 0.45 * min(1.0, (float(w_min) - val) / max(1e-3, denom))
    if val > n_max or val < n_min:
        return 0.25
    return 0.0


def build_and_train():
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        machines = json.load(f).get("machines", [])

    family_schemas = {}
    for m in machines:
        fam = m["family"]
        if fam not in family_schemas:
            family_schemas[fam] = m["sensor_schema"]

    summary = {}
    for fam, schemas in family_schemas.items():
        cols = [s["id"] for s in schemas]
        nom_life = OVERHAUL_HOURS.get(fam, 20000)

        rows, y_fail, y_rul = [], [], []
        for _ in range(N_PER_FAMILY):
            regime_r = np.random.random()
            row = {}
            stressed_indices = set()
            if regime_r < 0.68:
                target_state = "healthy"
            elif regime_r < 0.86:
                target_state = "warning"
                k = np.random.choice([1, 2, 3])
                stressed_indices = set(np.random.choice(len(schemas), size=min(k, len(schemas)), replace=False))
            else:
                target_state = "critical"
                k = np.random.choice([1, 2, 3, 4])
                stressed_indices = set(np.random.choice(len(schemas), size=min(k, len(schemas)), replace=False))

            stresses = []
            for idx, s in enumerate(schemas):
                if idx in stressed_indices:
                    st = "warning" if (target_state == "warning" or np.random.random() < 0.3) else "critical"
                else:
                    st = "healthy"
                v = float(sample_sensor_value(s, st))
                row[s["id"]] = round(v, 3)
                stresses.append(sensor_stress(v, s))

            crit_cnt = sum(1 for sv in stresses if sv >= 0.99)
            warn_cnt = sum(1 for sv in stresses if 0.49 <= sv < 0.99)
            total_s = sum(stresses)

            # Incorporate multi-sensor interaction terms (e.g. MetroPT-3 discharge vs reservoirs gap, AI4I HDF delta-T)
            extra_interaction = 0.0
            if fam == "screw_compressor" and "discharge_pressure" in row and "reservoirs_pressure" in row:
                if abs(row["discharge_pressure"] - row["reservoirs_pressure"]) > 1.2:
                    extra_interaction += 0.25
            elif fam == "cnc_milling" and "process_temperature" in row and "air_temperature" in row:
                if (row["process_temperature"] - row["air_temperature"]) < 8.6 and row.get("rotational_speed", 1500) < 1380:
                    extra_interaction += 0.45

            fail_prob = 0.015
            if crit_cnt >= 2:
                fail_prob = 0.99
            elif crit_cnt == 1:
                fail_prob = 0.90 + min(0.09, (total_s + extra_interaction) * 0.03)
            elif warn_cnt >= 2 or extra_interaction >= 0.35:
                fail_prob = 0.74 + min(0.22, (warn_cnt - 2) * 0.1 + extra_interaction * 0.2)
            elif warn_cnt == 1:
                fail_prob = 0.30 + min(0.25, (total_s - 0.5) * 0.2)

            failed = 1 if np.random.random() < min(1.0, fail_prob) else 0

            hrs = max(0.0, float(row.get("operating_hours", nom_life * 0.25)))
            base_rem = max(nom_life * 0.08, nom_life - hrs)
            if crit_cnt >= 2 or (failed and crit_cnt >= 1):
                rem = np.random.uniform(6.0, 72.0)
            elif warn_cnt >= 2 or failed:
                rem = min(650.0, base_rem * np.random.uniform(0.04, 0.14))
            elif warn_cnt == 1:
                rem = base_rem * np.random.uniform(0.30, 0.55)
            else:
                rem = base_rem * np.random.uniform(0.85, 1.02)

            rows.append(row)
            y_fail.append(failed)
            y_rul.append(round(max(4.0, rem), 1))

        X = pd.DataFrame(rows, columns=cols)
        y_cls = np.array(y_fail)
        y_reg = np.array(y_rul)

        X_tr, X_te, y_tr, y_te, r_tr, r_te = train_test_split(X, y_cls, y_reg, test_size=0.2, random_state=42, stratify=y_cls)

        candidates = {
            "GradientBoostingClassifier": GradientBoostingClassifier(n_estimators=160, max_depth=4, learning_rate=0.07, random_state=42),
            "XGBClassifier": XGBClassifier(n_estimators=180, max_depth=5, learning_rate=0.07, eval_metric="logloss", random_state=42, n_jobs=-1),
            "RandomForestClassifier": RandomForestClassifier(n_estimators=180, max_depth=12, random_state=42, n_jobs=-1),
        }

        best_name, best_clf, best_pr, best_roc, best_acc, best_f1 = None, None, -1.0, 0.0, 0.0, 0.0
        for cname, c_est in candidates.items():
            c_est.fit(X_tr, y_tr)
            prob_te = c_est.predict_proba(X_te)[:, 1]
            pred_te = (prob_te >= 0.5).astype(int)
            pr = float(average_precision_score(y_te, prob_te))
            roc = float(roc_auc_score(y_te, prob_te))
            acc = float(accuracy_score(y_te, pred_te))
            f1 = float(f1_score(y_te, pred_te, zero_division=0))
            if pr > best_pr:
                best_name, best_clf, best_pr, best_roc, best_acc, best_f1 = cname, c_est, pr, roc, acc, f1

        rul_reg = HistGradientBoostingRegressor(max_iter=180, max_depth=6, learning_rate=0.07, random_state=42)
        rul_reg.fit(X_tr, r_tr)
        rul_pred = np.maximum(4.0, rul_reg.predict(X_te))
        mae = float(mean_absolute_error(r_te, rul_pred))
        r2 = float(r2_score(r_te, rul_pred))

        joblib.dump(best_clf, os.path.join(ARTIFACTS_DIR, f"family_{fam}_clf.joblib"))
        joblib.dump(rul_reg, os.path.join(ARTIFACTS_DIR, f"family_{fam}_rul.joblib"))

        summary[fam] = {
            "family": fam,
            "feature_columns": cols,
            "feature_count": len(cols),
            "classifier": best_name,
            "rul_regressor": "HistGradientBoostingRegressor",
            "accuracy": round(best_acc, 4),
            "f1": round(best_f1, 4),
            "roc_auc": round(best_roc, 4),
            "pr_auc": round(best_pr, 4),
            "rul_mae_hours": round(mae, 1),
            "rul_r2": round(r2, 4),
        }
        print(f"[{fam}] {len(cols)} params | Winner={best_name} -> PR-AUC={best_pr:.3f}, ROC-AUC={best_roc:.3f}, F1={best_f1:.3f}, Acc={best_acc:.3f} | RUL MAE={mae:.1f}h (R2={r2:.3f})")

    out_path = os.path.join(ARTIFACTS_DIR, "family_models_metrics.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"Saved multi-algorithm benchmark winners & RUL models -> {out_path}")


if __name__ == "__main__":
    build_and_train()
