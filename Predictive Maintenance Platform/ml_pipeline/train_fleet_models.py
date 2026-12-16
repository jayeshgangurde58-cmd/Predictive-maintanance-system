"""
train_fleet_models.py
Generates the 13-feature multi-machine industrial predictive maintenance
dataset (`fleet-telemetry-1000.csv`) and trains:
  1. `fleet_failure_model.joblib` (HistGradientBoostingClassifier for failure risk)
  2. `fleet_rul_model.joblib` (HistGradientBoostingRegressor for Remaining Useful Life in hours)
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import (
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
)
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from xgboost import XGBClassifier

np.random.seed(42)
N = 10000

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ML_DIR = os.path.join(BASE_DIR, "artifacts")
DATA_DIR = os.path.join(BASE_DIR, "..", "frontend", "assets", "data")
os.makedirs(ML_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

FAMILIES = [
    "Kirloskar Centrifugal Pump",
    "WEG Induction Motor",
    "Atlas Copco Screw Compressor",
    "Flender Industrial Gearbox",
    "Haas CNC Milling",
    "Siemens Steam Turbine",
    "Thermax Industrial Boiler",
    "Cummins Diesel Generator",
]

NOMINAL_LIFE_HRS = {
    "Kirloskar Centrifugal Pump": 24000,
    "WEG Induction Motor": 30000,
    "Atlas Copco Screw Compressor": 12000,
    "Flender Industrial Gearbox": 22000,
    "Haas CNC Milling": 18000,
    "Siemens Steam Turbine": 40000,
    "Thermax Industrial Boiler": 15000,
    "Cummins Diesel Generator": 16000,
}

FEATURE_COLS = [
    "Machine_Family",
    "Age_Days",
    "Operating_Hours",
    "Power_kW",
    "Load_Percent",
    "Sensor_Vibration_mm_s",
    "Sensor_Temperature_C",
    "Ambient_Temp_C",
    "Sensor_Pressure_bar",
    "Sensor_Current_A",
    "Sensor_Speed_RPM",
    "Oil_Condition_Index",
    "Acoustic_dB",
]

fam_arr = np.random.choice(FAMILIES, N)
age_days = np.random.randint(30, 4200, N)
# Operating hours correlated with age & duty cycle
op_hours = np.round(age_days * np.random.uniform(6, 18, N), 1)
power_kw = np.round(np.random.uniform(15, 500, N), 1)
load_pct = np.round(np.clip(np.random.normal(72, 16, N), 15, 118), 1)

# Family-realistic physical baselines matching ISO 20816-3, IEC 60034, API 610, ASME, ISO 8528
FAMILY_BASE_TEMP = {
    "Kirloskar Centrifugal Pump": 55.0,
    "WEG Induction Motor": 78.0,
    "Atlas Copco Screw Compressor": 86.0,
    "Flender Industrial Gearbox": 68.0,
    "Haas CNC Milling": 42.0,
    "Siemens Steam Turbine": 82.0,
    "Thermax Industrial Boiler": 185.0,
    "Cummins Diesel Generator": 88.0,
}
FAMILY_BASE_PRESS = {
    "Kirloskar Centrifugal Pump": 6.0,
    "WEG Induction Motor": 1.0,
    "Atlas Copco Screw Compressor": 7.5,
    "Flender Industrial Gearbox": 3.0,
    "Haas CNC Milling": 5.5,
    "Siemens Steam Turbine": 55.0,
    "Thermax Industrial Boiler": 14.0,
    "Cummins Diesel Generator": 4.4,
}
FAMILY_BASE_SPEED = {
    "Kirloskar Centrifugal Pump": 1465.0,
    "WEG Induction Motor": 1480.0,
    "Atlas Copco Screw Compressor": 2950.0,
    "Flender Industrial Gearbox": 1475.0,
    "Haas CNC Milling": 1650.0,
    "Siemens Steam Turbine": 4200.0,
    "Thermax Industrial Boiler": 1450.0,
    "Cummins Diesel Generator": 1500.0,
}

# Sensors with family-calibrated industrial distributions + ~18% degraded/anomalous slice
is_stressed = np.random.random(N) < 0.18

vib = np.where(is_stressed, np.random.uniform(3.2, 10.2, N), np.random.normal(1.6, 0.65, N))
vib = np.round(np.clip(vib, 0.2, 12.5), 2)

ambient_c = np.round(np.clip(np.random.normal(30, 5.5, N), 14, 48), 1)
base_temp_arr = np.array([FAMILY_BASE_TEMP[f] for f in fam_arr])
temp_c = np.where(
    is_stressed,
    base_temp_arr + np.random.uniform(22, 55, N),
    base_temp_arr + (ambient_c - 30.0) * 0.4 + np.random.normal(0, 6.5, N)
)
temp_c = np.round(np.clip(temp_c, 22, 265), 1)

base_press_arr = np.array([FAMILY_BASE_PRESS[f] for f in fam_arr])
press_bar = np.where(
    is_stressed,
    np.where(np.isin(fam_arr, ["Thermax Industrial Boiler", "Siemens Steam Turbine"]), base_press_arr * np.random.uniform(1.22, 1.48, N), base_press_arr * np.random.uniform(0.15, 0.55, N)),
    base_press_arr * np.random.normal(1.0, 0.12, N)
)
press_bar = np.round(np.clip(press_bar, 0.05, 110.0), 2)

expected_curr = power_kw * (load_pct / 100.0) * 1.65
current_a = np.where(is_stressed, expected_curr * np.random.uniform(1.16, 1.48, N), expected_curr * np.random.normal(1.0, 0.07, N))
current_a = np.round(np.clip(current_a, 5, 1200), 1)

base_spd_arr = np.array([FAMILY_BASE_SPEED[f] for f in fam_arr])
speed_rpm = np.round(np.clip(base_spd_arr * np.random.normal(1.0, 0.035, N), 600, 6400), 0)
oil_index = np.where(is_stressed, np.random.uniform(22, 58, N), np.random.uniform(74, 99, N))
oil_index = np.round(oil_index, 1)

acoustic_db = np.where(is_stressed, np.random.uniform(79, 98, N), np.random.normal(68, 4.5, N))
acoustic_db = np.round(np.clip(acoustic_db, 52, 105), 1)

failure = np.zeros(N, dtype=int)
failure_mode = np.array(["None"] * N, dtype=object)
rul_hours = np.zeros(N, dtype=float)

for i in range(N):
    fam = fam_arr[i]
    nom_life = NOMINAL_LIFE_HRS[fam]
    base_t = FAMILY_BASE_TEMP[fam]
    base_p = FAMILY_BASE_PRESS[fam]
    v = vib[i]
    t = temp_c[i]
    p = press_bar[i]
    c = current_a[i]
    exp_c = expected_curr[i]
    oil = oil_index[i]
    ac = acoustic_db[i]
    lp = load_pct[i]
    hrs = op_hours[i]

    stress = 0.0
    mode = "None"

    # ISO 10816-3 Zone C/D vibration check + family thermal/pressure envelopes
    if v > 4.5 or (v > 3.2 and ac > 84):
        failure[i] = 1
        mode = "Bearing / Rotor Degradation (ISO 20816 Zone C/D)"
        stress += 0.85
    elif (t - base_t) > 28.0 or (ambient_c[i] > 45.0 and (t - base_t) > 18.0):
        failure[i] = 1
        mode = "Thermal Overload"
        stress += 0.80
    elif ("Pump" in fam or "Compressor" in fam) and p < base_p * 0.45:
        failure[i] = 1
        mode = "Cavitation / Suction Pressure Loss"
        stress += 0.78
    elif ("Boiler" in fam or "Turbine" in fam) and p > base_p * 1.32:
        failure[i] = 1
        mode = "Steam Overpressure Excursion"
        stress += 0.82
    elif oil < 42.0:
        failure[i] = 1
        mode = "Lubricant / Seal Breakdown"
        stress += 0.72
    elif c > exp_c * 1.32 or lp > 105.0:
        failure[i] = 1
        mode = "Electrical / Mechanical Overload"
        stress += 0.75
    else:
        risk_score = (
            max(0, (v - 2.4) * 0.12)
            + max(0, (t - base_t - 12.0) * 0.02)
            + max(0, (68 - oil) * 0.014)
            + max(0, (ac - 76) * 0.025)
            + (hrs / (nom_life * 2.5))
        )
        stress = min(0.95, risk_score)
        if np.random.random() < min(0.85, risk_score * 0.45):
            failure[i] = 1
            mode = "Cumulative Wear Anomaly"

    base_rem = max(400.0, nom_life - (hrs % (nom_life * 0.85)))
    if failure[i] == 1:
        rul = np.random.uniform(12.0, 260.0)
    else:
        rul = base_rem * max(0.12, 1.0 - stress * 0.85) + np.random.normal(0, 120)
    rul_hours[i] = round(max(8.0, rul), 1)
    failure_mode[i] = mode

df = pd.DataFrame({
    "UDI": np.arange(1, N + 1),
    "Machine_Family": fam_arr,
    "Age_Days": age_days,
    "Operating_Hours": op_hours,
    "Power_kW": power_kw,
    "Load_Percent": load_pct,
    "Sensor_Vibration_mm_s": vib,
    "Sensor_Temperature_C": temp_c,
    "Ambient_Temp_C": ambient_c,
    "Sensor_Pressure_bar": press_bar,
    "Sensor_Current_A": current_a,
    "Sensor_Speed_RPM": speed_rpm,
    "Oil_Condition_Index": oil_index,
    "Acoustic_dB": acoustic_db,
    "Machine_Failure": failure,
    "Failure_Mode": failure_mode,
    "RUL_Hours": rul_hours,
})

# Save 1000-row sample CSV for fast bulk demo upload
demo_csv_path = os.path.join(DATA_DIR, "fleet-telemetry-1000.csv")
df.head(1000).to_csv(demo_csv_path, index=False)
print(f"Saved {demo_csv_path} with {len(FEATURE_COLS)} feature columns (1,000 rows).")

# Train Failure Classifiers (4-algorithm PR-AUC comparison) & RUL Regressor
X = df[FEATURE_COLS].copy()
X["Machine_Family"] = X["Machine_Family"].astype("category")
y_cls = df["Machine_Failure"]
y_rul = df["RUL_Hours"]

X_train, X_test, y_cls_train, y_cls_test, y_rul_train, y_rul_test = train_test_split(
    X, y_cls, y_rul, test_size=0.2, random_state=42, stratify=y_cls
)

# Encoded view for tree ensembles that require numeric category codes
fam_code_map = {fam: idx for idx, fam in enumerate(FAMILIES)}
X_train_num = X_train.copy()
X_test_num = X_test.copy()
X_train_num["Machine_Family"] = X_train_num["Machine_Family"].map(fam_code_map).fillna(-1).astype(float)
X_test_num["Machine_Family"] = X_test_num["Machine_Family"].map(fam_code_map).fillna(-1).astype(float)

benchmarks = []

# 1. HistGradientBoostingClassifier (natively supports unseen categories at inference)
hgb_clf = HistGradientBoostingClassifier(
    categorical_features=[0], max_iter=260, max_depth=8, learning_rate=0.07, l2_regularization=1.0, random_state=42
)
hgb_clf.fit(X_train, y_cls_train)
hgb_prob = hgb_clf.predict_proba(X_test)[:, 1]
hgb_pred = (hgb_prob >= 0.5).astype(int)
benchmarks.append({
    "name": "HistGradientBoostingClassifier",
    "accuracy": round(float(accuracy_score(y_cls_test, hgb_pred)), 4),
    "precision": round(float(precision_score(y_cls_test, hgb_pred, zero_division=0)), 4),
    "recall": round(float(recall_score(y_cls_test, hgb_pred, zero_division=0)), 4),
    "f1": round(float(f1_score(y_cls_test, hgb_pred, zero_division=0)), 4),
    "roc_auc": round(float(roc_auc_score(y_cls_test, hgb_prob)), 4),
    "pr_auc": round(float(average_precision_score(y_cls_test, hgb_prob)), 4),
})

# 2. XGBClassifier, GradientBoostingClassifier, RandomForestClassifier benchmarks
neg_cnt = int((y_cls_train == 0).sum())
pos_cnt = max(1, int((y_cls_train == 1).sum()))
spw = min(5.0, max(1.0, neg_cnt / pos_cnt))

extra_candidates = [
    ("XGBClassifier", XGBClassifier(
        n_estimators=240, max_depth=6, learning_rate=0.07,
        subsample=0.88, colsample_bytree=0.88, scale_pos_weight=round(spw * 0.55, 2),
        eval_metric="logloss", random_state=42, n_jobs=1
    )),
    ("GradientBoostingClassifier", GradientBoostingClassifier(
        n_estimators=220, max_depth=5, learning_rate=0.07, subsample=0.9, random_state=42
    )),
    ("RandomForestClassifier", RandomForestClassifier(
        n_estimators=220, max_depth=14, class_weight="balanced_subsample", random_state=42, n_jobs=-1
    )),
]

for cname, est in extra_candidates:
    est.fit(X_train_num, y_cls_train)
    c_prob = est.predict_proba(X_test_num)[:, 1]
    c_pred = (c_prob >= 0.5).astype(int)
    benchmarks.append({
        "name": cname,
        "accuracy": round(float(accuracy_score(y_cls_test, c_pred)), 4),
        "precision": round(float(precision_score(y_cls_test, c_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_cls_test, c_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_cls_test, c_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_cls_test, c_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_cls_test, c_prob)), 4),
    })

benchmarks.sort(key=lambda b: b["pr_auc"], reverse=True)
top_bench = benchmarks[0]
# Production inference artifact uses category-safe HistGradientBoostingClassifier so unseen Machine_Family strings never fail
hgb_metrics = next(b for b in benchmarks if b["name"] == "HistGradientBoostingClassifier")

rul_reg = HistGradientBoostingRegressor(
    categorical_features=[0], max_iter=240, max_depth=8, learning_rate=0.07, random_state=42
)
rul_reg.fit(X_train, y_rul_train)
y_rul_pred = np.maximum(8.0, rul_reg.predict(X_test))

mae = mean_absolute_error(y_rul_test, y_rul_pred)
r2 = r2_score(y_rul_test, y_rul_pred)

print("\n4-Model Fleet Comparison (ranked by PR-AUC):")
for b in benchmarks:
    print(f"  {b['name']:30s} PR-AUC={b['pr_auc']:.4f} ROC-AUC={b['roc_auc']:.4f} F1={b['f1']:.4f} Acc={b['accuracy']:.4f}")
print(f"RUL Regressor (13 features): MAE={mae:.1f} hrs, R2={r2:.4f}")

joblib.dump(hgb_clf, os.path.join(ML_DIR, "fleet_failure_model.joblib"))
joblib.dump(rul_reg, os.path.join(ML_DIR, "fleet_rul_model.joblib"))

with open(os.path.join(ML_DIR, "fleet_metrics.json"), "w") as f:
    json.dump({
        "features": FEATURE_COLS,
        "feature_count": len(FEATURE_COLS),
        "production_classifier": "HistGradientBoostingClassifier",
        "highest_pr_auc_benchmark": top_bench["name"],
        "classifier": hgb_metrics,
        "models_evaluated": benchmarks,
        "rul_regressor": {"name": "HistGradientBoostingRegressor", "mae_hours": round(mae, 1), "r2": round(r2, 4)},
    }, f, indent=2)

print("Saved fleet_failure_model.joblib, fleet_rul_model.joblib, and fleet_metrics.json.")
