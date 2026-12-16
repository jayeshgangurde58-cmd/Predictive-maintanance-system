import os
import sys
import json
import uuid
import datetime
import math
import warnings
import pandas as pd
import numpy as np
import joblib
import shap
from flask import Flask, request, jsonify, send_from_directory, abort
from flask_cors import CORS
from werkzeug.utils import secure_filename

# --- Configuration & Paths ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)
EQUIPMENT_DIR = os.path.join(ROOT_DIR, 'equipment_data')
if EQUIPMENT_DIR not in sys.path:
    sys.path.insert(0, EQUIPMENT_DIR)

from engines import get_engine, build_unknown_machine_profile, UnknownMachineEngine
from equipment_knowledge import enrich_machine_profile
from chat_assistant import answer_prediction_question

# Filter scikit-learn unpickle warnings
warnings.filterwarnings("ignore", category=UserWarning)

app = Flask(__name__, static_folder='../frontend')
CORS(app)

ML_DIR = os.path.join(ROOT_DIR, 'ml_pipeline', 'artifacts')
FRONTEND_DIR = os.path.join(ROOT_DIR, 'frontend')
DEMO_CSV = os.path.join(FRONTEND_DIR, 'assets', 'data', 'fleet-telemetry-1000.csv')
DEMO_DATA_JSON = os.path.join(EQUIPMENT_DIR, 'reference', 'fault_modes_reference.json')

CATALOG_FILE = os.path.join(EQUIPMENT_DIR, 'catalog', 'machines.json')
try:
    with open(CATALOG_FILE, 'r', encoding='utf-8') as f:
        MACHINE_CATALOG = json.load(f)
    MACHINES = {m['id']: m for m in MACHINE_CATALOG['machines']}
except Exception as e:
    print(f'Warning: Could not load machine catalog: {e}')
    MACHINES = {}

# Define feature sets
MULTI_FEATURE_COLS = [
    'Machine_Family', 'Age_Days', 'Operating_Hours', 'Power_kW', 'Load_Percent',
    'Sensor_Vibration_mm_s', 'Sensor_Temperature_C', 'Ambient_Temp_C',
    'Sensor_Pressure_bar', 'Sensor_Current_A', 'Sensor_Speed_RPM',
    'Oil_Condition_Index', 'Acoustic_dB'
]
MULTI_DEFAULTS = {
    'Operating_Hours': 4500.0,
    'Load_Percent': 72.0,
    'Ambient_Temp_C': 30.0,
    'Oil_Condition_Index': 80.0,
    'Acoustic_dB': 69.0
}
AI4I_FEATURE_COLS = [
    'Air temperature [K]', 'Process temperature [K]', 'Rotational speed [rpm]',
    'Torque [Nm]', 'Tool wear [min]'
]

# --- Load ML Artifacts ---
try:
    with open(os.path.join(ML_DIR, 'metrics.json'), 'r') as f:
        METRICS = json.load(f)
except Exception:
    METRICS = {}

try:
    with open(os.path.join(ML_DIR, 'fleet_metrics.json'), 'r') as f:
        FLEET_METRICS = json.load(f)
except Exception:
    FLEET_METRICS = None

try:
    with open(os.path.join(ML_DIR, 'family_models_metrics.json'), 'r') as f:
        FAMILY_METRICS = json.load(f)
except Exception:
    FAMILY_METRICS = None

try:
    with open(os.path.join(ML_DIR, 'feature_names.json'), 'r') as f:
        FEATURE_NAMES_CONF = json.load(f)
except Exception:
    FEATURE_NAMES_CONF = {}

AI4I_FEATURE_COLS = FEATURE_NAMES_CONF.get('feature_columns', AI4I_FEATURE_COLS)
AI4I_MODE_COLS = FEATURE_NAMES_CONF.get('mode_columns', ['TWF', 'HDF', 'PWF', 'OSF', 'RNF'])
AI4I_ID_COLS = FEATURE_NAMES_CONF.get('id_columns', ['UDI', 'Product ID', 'Type'])

# Load models
selected_model_name = METRICS.get('selected_model', 'Gradient Boosting')
sel_key = METRICS.get('selected_key', 'gradient_boosting')

try:
    ai4i_model = joblib.load(os.path.join(ML_DIR, f'model_{sel_key}.joblib'))
except Exception:
    ai4i_model = None

try:
    ai4i_preprocessor = joblib.load(os.path.join(ML_DIR, 'preprocessor.joblib'))
except Exception:
    ai4i_preprocessor = None

try:
    realistic_model = joblib.load(os.path.join(ML_DIR, 'fleet_failure_model.joblib'))
except Exception as e:
    print(f"Warning: fleet_failure_model.joblib could not be loaded: {e}")
    realistic_model = None

try:
    rul_model = joblib.load(os.path.join(ML_DIR, 'fleet_rul_model.joblib'))
except Exception as e:
    print(f"Warning: fleet_rul_model.joblib could not be loaded: {e}")
    rul_model = None

selected_model = realistic_model if realistic_model is not None else ai4i_model
preprocessor = ai4i_preprocessor

# --- Load Demo Mode Content ---
try:
    with open(DEMO_DATA_JSON, 'r', encoding='utf-8') as f:
        DEMO_CONTENT = json.load(f)
        MODE_CONTENT = DEMO_CONTENT.get('modeContent', {})
except Exception:
    MODE_CONTENT = {}

FACTOR_MAPPING = {
    'Torque [Nm]': {'label': 'Torque', 'interpretation': 'Elevated mechanical load', 'area': 'drive_assembly', 'area_label': 'Drive / Tool Assembly'},
    'Rotational speed [rpm]': {'label': 'Rotational speed', 'interpretation': 'Rotational stress', 'area': 'spindle', 'area_label': 'Spindle'},
    'Tool wear [min]': {'label': 'Tool wear', 'interpretation': 'Tool degradation', 'area': 'tool_holder', 'area_label': 'Tool Holder'},
    'Air temperature [K]': {'label': 'Air temperature', 'interpretation': 'Ambient thermal stress', 'area': 'coolant_line', 'area_label': 'Coolant Line'},
    'Process temperature [K]': {'label': 'Process temperature', 'interpretation': 'Process thermal stress', 'area': 'motor', 'area_label': 'Drive Motor'},
    'Machine_Family': {'label': 'Machine Type', 'interpretation': 'Equipment family baseline', 'area': 'system', 'area_label': 'General System'},
    'Age_Days': {'label': 'Asset Service Age (Days)', 'interpretation': 'Cumulative calendar age', 'area': 'system', 'area_label': 'General System'},
    'Operating_Hours': {'label': 'Operating Hours', 'interpretation': 'Cumulative mechanical runtime fatigue', 'area': 'bearing', 'area_label': 'Wear & Bearings'},
    'Power_kW': {'label': 'Rated Power (kW)', 'interpretation': 'Heavy rated capacity load', 'area': 'motor', 'area_label': 'Drive Motor'},
    'Load_Percent': {'label': 'Applied Load (%)', 'interpretation': 'Sustained mechanical/electrical overload', 'area': 'motor', 'area_label': 'Drive / Transmission'},
    'Sensor_Vibration_mm_s': {'label': 'Vibration (mm/s)', 'interpretation': 'Mechanical imbalance or bearing wear', 'area': 'bearing', 'area_label': 'Bearings & Rotor'},
    'Sensor_Temperature_C': {'label': 'Operating Temp (°C)', 'interpretation': 'Thermal overload or friction heating', 'area': 'cooling', 'area_label': 'Cooling / Bearing Housing'},
    'Ambient_Temp_C': {'label': 'Ambient Temp (°C)', 'interpretation': 'Elevated plant cooling air temperature', 'area': 'cooling', 'area_label': 'Cooling System'},
    'Sensor_Pressure_bar': {'label': 'Pressure (bar)', 'interpretation': 'Fluid/steam pressure anomaly or cavitation', 'area': 'impeller', 'area_label': 'Impeller / Pressure Vessel'},
    'Sensor_Current_A': {'label': 'Motor Current (A)', 'interpretation': 'Electrical overcurrent / mechanical binding', 'area': 'motor', 'area_label': 'Stator & Drive Motor'},
    'Sensor_Speed_RPM': {'label': 'Shaft Speed (RPM)', 'interpretation': 'Rotational speed / slip anomaly', 'area': 'shaft', 'area_label': 'Main Shaft & Drive'},
    'Oil_Condition_Index': {'label': 'Oil / Lube Index (%)', 'interpretation': 'Lubricant oxidation or contamination breakdown', 'area': 'bearing', 'area_label': 'Lubrication & Seals'},
    'Acoustic_dB': {'label': 'Acoustic Level (dB)', 'interpretation': 'High-frequency bearing distress or cavitation noise', 'area': 'bearing', 'area_label': 'Bearings & Moving Parts'}
}

def resolve_machine(machine_id):
    if not machine_id:
        return None
    if machine_id in MACHINES:
        return MACHINES[machine_id]
        
    alias_map = {
        'pump': 'centrifugal_pump',
        'motor': 'induction_motor',
        'cnc': 'cnc_milling',
        'compressor': 'screw_compressor',
        'gearbox': 'industrial_gearbox',
        'turbine': 'steam_turbine',
        'boiler': 'industrial_boiler',
        'generator': 'generator'
    }
    prefix = machine_id.split('-')[0].lower()
    target_fam = alias_map.get(prefix)
    if target_fam:
        for m in MACHINES.values():
            if m.get('family') == target_fam or m.get('type') == target_fam:
                res = dict(m)
                res['id'] = machine_id
                return res
                
    for m in MACHINES.values():
        if machine_id in m['id']:
            return m
    return None

def get_risk_level(score):
    if score < 20: return "low"
    if score < 45: return "medium"
    if score < 75: return "high"
    return "critical"

def get_model_status(level):
    if level in ["low", "medium"]: return "Normal Operation"
    return "At Risk"

def get_explainer(model, X_transformed):
    try:
        return shap.TreeExplainer(model)
    except Exception:
        try:
            masker = shap.maskers.Independent(X_transformed)
            return shap.LinearExplainer(model, masker)
        except Exception:
            return None

def compute_shap_batch(df_features, model=None, preprocessor_obj=None):
    if model is None:
        model = realistic_model if realistic_model is not None else selected_model
        
    # If HistGradientBoosting with categorical column
    if 'Machine_Family' in df_features.columns:
        X_enc = df_features.copy()
        X_enc['Machine_Family'] = X_enc['Machine_Family'].astype('category').cat.codes.astype('float64')
        try:
            exp = shap.TreeExplainer(model)
            sv = exp.shap_values(X_enc)
            if isinstance(sv, list):
                sv = sv[1]
            exp_val = exp.expected_value
            if isinstance(exp_val, (list, np.ndarray)):
                exp_val = float(exp_val[0])
            return sv, exp_val
        except Exception as e:
            print(f"SHAP tree explainer warning: {e}")
            return np.zeros(X_enc.shape), 0.0

    X_transformed = df_features
    if preprocessor_obj:
        X_transformed = preprocessor_obj.transform(df_features)
        
    explainer = get_explainer(model, X_transformed)
    if explainer is None:
        return np.zeros(X_transformed.shape), 0.0
        
    shap_values = explainer.shap_values(X_transformed)
    if isinstance(shap_values, list):
        shap_values = shap_values[1]
        
    exp_val = explainer.expected_value
    if isinstance(exp_val, (list, np.ndarray)):
        exp_val = float(exp_val[0])
    return shap_values, exp_val


@app.route('/api/machines', methods=['GET'])
def get_machines():
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 1000))
    start = (page - 1) * limit
    
    by_family = {}
    for m in MACHINES.values():
        fam = m.get('family', m.get('type', 'other'))
        by_family.setdefault(fam, []).append({
            "id": m["id"],
            "name": m["name"],
            "family": fam,
            "type": m["type"],
            "type_label": m["type_label"],
            "manufacturer": m["manufacturer"],
            "model": m["model"],
            "description": m.get("description", ""),
            "image": m["image"],
            "parameter_count": len(m.get("sensor_schema", [])),
            "assessment_method": m["assessment_method"]
        })
    
    summary = []
    max_len = max(len(lst) for lst in by_family.values()) if by_family else 0
    for idx in range(max_len):
        for fam_list in by_family.values():
            if idx < len(fam_list):
                summary.append(fam_list[idx])
    
    total = len(summary)
    summary = summary[start:start+limit]
    return jsonify({"machines": summary, "total": total, "page": page, "limit": limit})

@app.route('/api/machines/search', methods=['GET'])
def search_machines():
    query = request.args.get('q', '').lower()
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 50))
    start = (page - 1) * limit
    
    results = []
    for m in MACHINES.values():
        searchable_text = f"{m['name']} {m.get('family', '')} {m['type']} {m['manufacturer']} {m['model']} {m['id']} {' '.join(m.get('application', []))}".lower()
        if not query or query in searchable_text:
            results.append({
                "id": m["id"],
                "name": m["name"],
                "family": m.get("family", m["type"]),
                "type": m["type"],
                "type_label": m["type_label"],
                "manufacturer": m["manufacturer"],
                "model": m["model"],
                "description": m.get("description", ""),
                "image": m["image"],
                "parameter_count": len(m.get("sensor_schema", [])),
                "assessment_method": m["assessment_method"]
            })
            
    total = len(results)
    results = results[start:start+limit]
    return jsonify({"machines": results, "total": total, "page": page, "limit": limit})

KNOWN_FLEET_FAMILIES = {
    'kirloskar centrifugal pump', 'weg induction motor', 'atlas copco screw compressor',
    'flender industrial gearbox', 'haas cnc milling', 'siemens steam turbine',
    'thermax industrial boiler', 'cummins diesel generator',
    'centrifugal_pump', 'induction_motor', 'screw_compressor', 'industrial_gearbox',
    'cnc_milling', 'steam_turbine', 'industrial_boiler', 'generator',
    'pump', 'motor', 'compressor', 'gearbox', 'cnc', 'turbine', 'boiler'
}

def _is_known_fleet_family(name):
    s = str(name or '').strip().lower()
    if not s:
        return False
    if s in KNOWN_FLEET_FAMILIES:
        return True
    return any(k in s for k in ('pump', 'motor', 'compressor', 'gearbox', 'cnc', 'milling', 'turbine', 'boiler', 'generator'))

@app.route('/api/machines/<machine_id>', methods=['GET'])
def get_machine(machine_id):
    if machine_id in MACHINES:
        res = enrich_machine_profile(MACHINES[machine_id])
        res['is_unknown_machine'] = False
        return jsonify(res)
    m = resolve_machine(machine_id)
    if m:
        res = enrich_machine_profile(m)
        res['is_unknown_machine'] = True
        res['unknown_notice'] = f"Exact ID '{machine_id}' not found in OEM catalog; displaying closest family profile ({m.get('type_label', m.get('family'))})."
        return jsonify(res)
    return jsonify(build_unknown_machine_profile(machine_id))

@app.route('/api/predict', methods=['POST'])
def predict():
    data = request.get_json()
    if not data or 'machine_id' not in data or 'values' not in data:
        return jsonify({"error": "Missing machine_id or values"}), 400
        
    machine_id = data['machine_id']
    values = data['values']
    
    engine = get_engine(machine_id, allow_unknown=True)
    if not engine:
        return jsonify({"error": "Diagnostic engine unavailable"}), 500
        
    try:
        response = engine.predict(values)
        return jsonify(response)
    except Exception as e:
        return jsonify({"error": f"Prediction failed: {str(e)}"}), 500

@app.route('/api/analyze', methods=['POST'])
def analyze():
    is_demo = False
    filename = "unknown.csv"
    
    # Check if demo
    if request.is_json and request.get_json().get('demo'):
        is_demo = True
        filename = "fleet-telemetry-1000.csv"
        try:
            df = pd.read_csv(DEMO_CSV)
        except Exception as e:
            return jsonify({"error": f"Could not read demo file: {e}"}), 500
    else:
        if 'file' not in request.files:
            # Fallback check JSON
            if request.is_json and request.get_json().get('demo'):
                is_demo = True
                df = pd.read_csv(DEMO_CSV)
            else:
                return jsonify({"error": "No file uploaded"}), 400
        else:
            file = request.files['file']
            if file.filename == '':
                return jsonify({"error": "Empty filename"}), 400
                
            if not file.filename.endswith('.csv'):
                return jsonify({"error": "Invalid file type. Only CSV is allowed."}), 400
                
            filename = secure_filename(file.filename)
            try:
                df = pd.read_csv(file)
            except Exception as e:
                return jsonify({"error": f"Error parsing CSV: {e}"}), 400

    if df.empty:
        return jsonify({"error": "The uploaded file is empty."}), 400

    # Auto-detect schema: Multi-Machine (13-feature), AI4I 2020 (5-feature), UCI MetroPT-3, or Unknown Schema
    is_multi_machine = any(c in df.columns for c in ['Machine_Family', 'Sensor_Vibration_mm_s', 'Power_kW'])
    is_metropt3 = (not is_multi_machine) and sum(1 for c in ['TP2', 'TP3', 'Oil_temperature', 'Motor_current', 'Reservoirs', 'DV_pressure'] if c in df.columns) >= 3
    is_ai4i = (not is_multi_machine) and (not is_metropt3) and all(c in df.columns for c in AI4I_FEATURE_COLS)
    detected_schema_label = "Multi-Machine 13-Feature Telemetry"

    if is_metropt3:
        is_multi_machine = True
        detected_schema_label = "UCI MetroPT-3 Air Production Unit (Auto-Mapped to Screw Compressor)"
        df['Machine_Family'] = 'Atlas Copco Screw Compressor'
        tp3_vals = pd.to_numeric(df['TP3'], errors='coerce').fillna(7.5) if 'TP3' in df.columns else pd.to_numeric(df['TP2'], errors='coerce').fillna(7.5)
        res_vals = pd.to_numeric(df['Reservoirs'], errors='coerce').fillna(tp3_vals) if 'Reservoirs' in df.columns else tp3_vals
        oil_t = pd.to_numeric(df['Oil_temperature'], errors='coerce').fillna(76.0) if 'Oil_temperature' in df.columns else 76.0
        dv_p = pd.to_numeric(df['DV_pressure'], errors='coerce').fillna(0.0) if 'DV_pressure' in df.columns else 0.0
        m_curr = pd.to_numeric(df['Motor_current'], errors='coerce').fillna(5.5) if 'Motor_current' in df.columns else 5.5
        df['Sensor_Pressure_bar'] = tp3_vals
        df['Sensor_Temperature_C'] = oil_t
        df['Sensor_Current_A'] = m_curr
        df['Power_kW'] = np.round(np.maximum(15.0, m_curr * 6.5), 1)
        df['Sensor_Speed_RPM'] = 2950.0
        df['Age_Days'] = 450
        df['Operating_Hours'] = 5400.0
        # Map dryer pressure drop / reservoir leak onto Oil_Condition_Index and vibration proxy
        dp_gap = np.abs(tp3_vals - res_vals)
        df['Oil_Condition_Index'] = np.round(np.clip(92.0 - dp_gap * 24.0 - np.maximum(0.0, dv_p) * 18.0, 15.0, 99.0), 1)
        df['Sensor_Vibration_mm_s'] = np.round(np.clip(1.6 + dp_gap * 1.8 + np.maximum(0.0, oil_t - 82.0) * 0.14, 0.4, 9.5), 2)
        for col_name, default_val in MULTI_DEFAULTS.items():
            if col_name not in df.columns:
                df[col_name] = default_val
        active_feature_cols = MULTI_FEATURE_COLS
        mode_cols = ['Failure_Mode']
        active_model = realistic_model
        active_model_name = "Multi-Machine HistGradientBoosting (MetroPT-3 Mapped + RUL)"
        use_preprocessor = None
    elif is_multi_machine:
        feature_cols = [c for c in MULTI_FEATURE_COLS if c in df.columns]
        if len(feature_cols) < 5:
            return jsonify({"error": f"Missing required multi-machine columns. Expected at least 5 of: {', '.join(MULTI_FEATURE_COLS)}"}), 400
        for col_name, default_val in MULTI_DEFAULTS.items():
            if col_name not in df.columns:
                if col_name == 'Operating_Hours' and 'Age_Days' in df.columns:
                    df[col_name] = pd.to_numeric(df['Age_Days'], errors='coerce').fillna(300) * 12.0
                else:
                    df[col_name] = default_val
        active_feature_cols = MULTI_FEATURE_COLS
        mode_cols = ['Failure_Mode']
        active_model = realistic_model
        active_model_name = "Multi-Machine HistGradientBoosting (13-Feature + RUL)"
        use_preprocessor = None
    elif is_ai4i:
        detected_schema_label = "UCI AI4I 2020 Milling Benchmark"
        active_feature_cols = AI4I_FEATURE_COLS
        mode_cols = AI4I_MODE_COLS
        active_model = ai4i_model
        active_model_name = selected_model_name
        use_preprocessor = ai4i_preprocessor
    else:
        # Unknown machine / unrecognized schema CSV -> explicit UnknownMachineEngine generic screening
        if len(df) > 1000:
            return jsonify({"error": "Exceeded maximum of 1000 records. Please upload a smaller dataset."}), 400
        numeric_cols_found = [c for c in df.columns if pd.api.types.is_numeric_dtype(pd.to_numeric(df[c], errors='coerce')) and not df[c].isna().all()]
        if not numeric_cols_found:
            return jsonify({"error": "CSV schema is unrecognized and contains no numeric telemetry columns to screen."}), 400

        analysis_id = f"an-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
        records = []
        summary = {
            "analysed": len(df), "critical": 0, "high": 0, "medium": 0, "low": 0,
            "shortRulCount": 0, "unknownMachineCount": len(df), "oodRecordCount": 0,
            "unknownSchemaDetected": True
        }
        unknown_types_seen = set()
        alias_rules = [
            ('vibration', ('vib', 'accel', 'rms')),
            ('temperature', ('temp', 'thermal', 'heat')),
            ('pressure', ('press', 'bar', 'psi', 'pa')),
            ('current', ('curr', 'amp', 'load')),
            ('speed', ('speed', 'rpm', 'freq')),
            ('operating_hours', ('hour', 'runtime', 'age')),
        ]

        id_col = next((c for c in ['Machine_ID', 'Product ID', 'Equipment_ID', 'ID', 'UDI'] if c in df.columns), None)
        type_col = next((c for c in ['Machine_Family', 'Machine_Type', 'Type', 'Equipment_Type', 'Category'] if c in df.columns), None)

        for idx, row in df.iterrows():
            equip_id = str(row[id_col]) if id_col and pd.notna(row[id_col]) else f"UNK-{idx+1}"
            equip_type = str(row[type_col]) if type_col and pd.notna(row[type_col]) else "Unknown Unlisted Schema"
            unknown_types_seen.add(equip_type)

            row_vals = {}
            rec_values = {}
            for col in numeric_cols_found:
                try:
                    num_v = float(pd.to_numeric(row[col], errors='coerce'))
                    if math.isnan(num_v):
                        continue
                except Exception:
                    continue
                rec_values[col] = round(num_v, 3)
                cl = col.lower()
                mapped_key = None
                for target_k, pats in alias_rules:
                    if any(p in cl for p in pats) and target_k not in row_vals:
                        mapped_key = target_k
                        break
                row_vals[mapped_key or col.lower().replace(' ', '_')] = num_v

            eng = UnknownMachineEngine(f"{equip_type} ({equip_id})")
            pred = eng.predict(row_vals)
            risk_score = float(pred['risk_score'])
            risk_level = pred['risk_level']
            summary[risk_level] += 1
            ood_list = [f"{w['label']}: {w['reason']}" for w in pred.get('ood_warnings', [])]
            if ood_list:
                summary["oodRecordCount"] += 1

            top_fac = (pred.get('top_factors') or [{}])[0]
            top_label = top_fac.get('label', numeric_cols_found[0]) if top_fac else numeric_cols_found[0]
            records.append({
                "id": equip_id,
                "type": equip_type,
                "isUnknownMachine": True,
                "unknownNotice": pred['unknown_notice'],
                "isOOD": len(ood_list) > 0,
                "oodWarnings": ood_list,
                "probability": round(risk_score / 100.0, 4),
                "riskScore": risk_score,
                "riskLevel": risk_level,
                "modelStatus": get_model_status(risk_level),
                "conditionStatus": f"Unknown Machine · {pred['condition_status']}",
                "rulHours": None,
                "rulDays": None,
                "rulStatus": "OEM Overhaul Horizon Unknown",
                "observedFailureMode": pred.get('predicted_failure_mode'),
                "factors": [
                    {
                        "feature": s['sensor'],
                        "label": s['label'],
                        "contribution": round(s.get('deviation', 0), 3),
                        "direction": "raises" if s.get('status') != 'normal' else "lowers",
                        "shapValue": round(s.get('deviation', 0), 3),
                        "actualValue": s.get('value')
                    } for s in pred.get('sensor_analysis', [])
                ],
                "topFactor": top_label,
                "inspectionArea": "unknown",
                "inspectionAreaLabel": "Unverified Equipment Assembly",
                "interpretation": "Generic heuristic threshold screening on uncataloged machine columns.",
                "consequence": (pred.get('consequences') or [""])[0],
                "recommendation": {"immediate": (pred.get('recommendations') or [{}])[0].get('action', ''), "shortTerm": "Map machine to verified OEM family."},
                "values": rec_values,
                "features": rec_values
            })

        return jsonify({
            "analysisId": analysis_id,
            "datasetName": filename,
            "isDemo": is_demo,
            "detectedSchema": "Unknown / Uncataloged CSV Schema (Generic Heuristic Screening)",
            "featureCount": len(numeric_cols_found),
            "featureColumns": numeric_cols_found,
            "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
            "model": "UnknownMachineEngine — Unverified Generic Heuristic Screening",
            "summary": summary,
            "unknownMachineTypes": sorted(unknown_types_seen),
            "unrecognizedColumns": [c for c in df.columns if c not in {id_col, type_col} and c not in {'Machine_ID', 'Machine_Family', 'Machine_Type', 'Type', 'UDI', 'Product ID'}],
            "riskDistribution": [
                {"level": "critical", "label": "Critical", "count": summary["critical"]},
                {"level": "high", "label": "High", "count": summary["high"]},
                {"level": "medium", "label": "Medium", "count": summary["medium"]},
                {"level": "low", "label": "Low", "count": summary["low"]}
            ],
            "records": records,
            "models": METRICS.get("models", []),
            "selection": {
                "selected": selected_model_name,
                "criterion": METRICS.get("selection_criterion", "highest PR-AUC"),
                "criterionKey": METRICS.get("selection_criterion_key", "prAuc")
            }
        })

    if is_demo and len(df) > 1000:
        df = df.head(1000)
    elif len(df) > 1000:
        return jsonify({"error": "Exceeded maximum of 1000 records. Please upload a smaller dataset."}), 400

    # Validate numeric columns
    num_cols = [c for c in active_feature_cols if c != 'Machine_Family']
    for col in num_cols:
        if col in df.columns and not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = pd.to_numeric(df[col], errors='coerce')
    
    if df[num_cols].isna().any().any():
        return jsonify({"error": "Dataset contains non-numeric or missing values in numeric feature columns."}), 400

    df_features = df[active_feature_cols].copy()
    if 'Machine_Family' in df_features.columns:
        df_features['Machine_Family'] = df_features['Machine_Family'].astype('category')

    # Allow custom model strategy selection if specified
    req_model = request.form.get('model') or (request.get_json().get('model') if request.is_json else None) or 'auto'
    if req_model and req_model != 'auto' and not is_multi_machine:
        for m in METRICS.get('models', []):
            if m['name'] == req_model:
                try:
                    active_model = joblib.load(os.path.join(ML_DIR, f"model_{m.get('key') or m.get('id')}.joblib"))
                    active_model_name = req_model
                except Exception as e:
                    return jsonify({"error": f"Requested model artifact unavailable: {e}"}), 400
                break

    # Predict probabilities & RUL
    if is_multi_machine:
        probas = active_model.predict_proba(df_features)[:, 1]
        if rul_model is not None:
            rul_preds = np.maximum(8.0, rul_model.predict(df_features))
        else:
            rul_preds = np.maximum(12.0, (1.0 - probas) * 18000.0)
    else:
        X_trans = use_preprocessor.transform(df_features) if use_preprocessor else df_features
        probas = active_model.predict_proba(X_trans)[:, 1]
        rul_preds = np.maximum(12.0, (1.0 - probas) * 14000.0)

    # Calculate SHAP in batch
    try:
        shap_values_batch, expected_value = compute_shap_batch(df_features, active_model, use_preprocessor)
    except Exception as e:
        print(f"Error computing SHAP: {e}")
        shap_values_batch = np.zeros((len(df), len(active_feature_cols)))

    analysis_id = f"an-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    
    records = []
    summary = {"analysed": len(df), "critical": 0, "high": 0, "medium": 0, "low": 0, "shortRulCount": 0, "unknownMachineCount": 0, "oodRecordCount": 0}
    unknown_types_seen = set()
    known_csv_cols = (
        set(MULTI_FEATURE_COLS)
        | set(AI4I_FEATURE_COLS)
        | set(AI4I_ID_COLS)
        | set(AI4I_MODE_COLS)
        | {'Machine failure', 'Machine_Failure', 'Failure_Mode', 'RUL_Hours'}
        | {'TP2', 'TP3', 'H1', 'DV_pressure', 'Reservoirs', 'Oil_temperature', 'Motor_current', 'Oil_level', 'Caudal_impulses', 'COMP', 'DV_eletric', 'Towers', 'MPG', 'LPS', 'Pressure_switch', 'timestamp'}
    )
    unrecognized_cols = [c for c in df.columns if c not in known_csv_cols]
    
    for idx, row in df.iterrows():
        prob = float(probas[idx])
        risk_score = round(prob * 100, 1)
        risk_level = get_risk_level(risk_score)
        
        summary[risk_level] += 1

        raw_rul = float(rul_preds[idx])
        if risk_level == 'critical':
            est_rul_hours = round(min(raw_rul, max(8.0, 96.0 * (1.0 - prob))), 0)
            cond_label = "Critical Distress"
            rul_band = "Critical (< 2 days)"
        elif risk_level == 'high':
            est_rul_hours = round(min(raw_rul, max(36.0, 480.0 * (1.0 - prob * 0.5))), 0)
            cond_label = "At Risk — Active Fault"
            rul_band = "Short Window (< 20 days)"
        elif risk_level == 'medium':
            est_rul_hours = round(min(raw_rul, max(180.0, raw_rul * 0.55)), 0)
            cond_label = "Watch — Early Wear"
            rul_band = "Monitor Closely"
        else:
            est_rul_hours = round(max(240.0, raw_rul), 0)
            cond_label = "Healthy Normal"
            rul_band = "Healthy Horizon"

        est_rul_days = round(est_rul_hours / 24.0, 1)
        if est_rul_hours < 168:  # under 7 days
            summary["shortRulCount"] += 1
        
        # ID logic
        equip_id = f"EQ-{idx+1}"
        if 'Product ID' in row and pd.notna(row['Product ID']):
            equip_id = str(row['Product ID'])
        elif 'UDI' in row and pd.notna(row['UDI']):
            equip_id = str(row['UDI'])
            
        equip_type = str(row.get('Machine_Family', row.get('Type', 'Industrial Equipment')))
        is_unknown_fam = False
        unknown_notice = None
        if is_multi_machine and not _is_known_fleet_family(equip_type):
            is_unknown_fam = True
            summary["unknownMachineCount"] += 1
            unknown_types_seen.add(equip_type)
            unknown_notice = f"Unknown machine family '{equip_type}' — not in SENTINEL's 8 trained equipment families; risk score is generalized screening only."
            cond_label = f"Unknown Machine · {cond_label}"

        # Out-of-Distribution (OOD) telemetry check on bulk row
        ood_row_warnings = []
        if is_multi_machine:
            try:
                v_val = float(row.get('Sensor_Vibration_mm_s', 0))
                t_val = float(row.get('Sensor_Temperature_C', 40))
                p_val = float(row.get('Sensor_Pressure_bar', 5))
                s_val_rpm = float(row.get('Sensor_Speed_RPM', 1500))
                if v_val < 0 or v_val > 14.0:
                    ood_row_warnings.append(f"Vibration={v_val} mm/s out of trained range [0..14]")
                if t_val < -20 or t_val > 280:
                    ood_row_warnings.append(f"Temperature={t_val} °C out of trained range [-20..280]")
                if p_val < 0 or p_val > 120:
                    ood_row_warnings.append(f"Pressure={p_val} bar out of trained range [0..120]")
                if s_val_rpm < 0 or s_val_rpm > 7000:
                    ood_row_warnings.append(f"Speed={s_val_rpm} RPM out of trained range [0..7000]")
            except Exception:
                pass
        if ood_row_warnings:
            summary["oodRecordCount"] += 1
        
        # Observed mode logic
        observed_mode = None
        for mode in mode_cols:
            if mode in row and pd.notna(row[mode]):
                val = row[mode]
                try:
                    if float(val) == 1.0:
                        observed_mode = mode
                        break
                except:
                    if isinstance(val, str) and val.lower() not in ['none', '0', 'false', '']:
                        observed_mode = val
                        break
                
        # SHAP processing
        s_vals = shap_values_batch[idx]
        
        factors = []
        for i, col in enumerate(active_feature_cols):
            s_val = float(s_vals[i])
            try: actual_val = float(row[col])
            except: actual_val = row[col]
            
            factors.append({
                "feature": col,
                "label": FACTOR_MAPPING.get(col, {}).get('label', col),
                "contribution": abs(s_val),
                "direction": "raises" if s_val > 0 else "lowers",
                "shapValue": s_val,
                "actualValue": actual_val
            })
            
        factors = sorted(factors, key=lambda x: x['contribution'], reverse=True)
        top_factor = factors[0]
        
        # Mode content
        use_mode = observed_mode if observed_mode else 'none'
        mod_info = MODE_CONTENT.get(use_mode, MODE_CONTENT.get('none', {}))
        
        rec_values = {
            col: (float(row[col]) if isinstance(row[col], (int, float)) or (isinstance(row[col], str) and row[col].replace('.','',1).isdigit()) else row[col]) 
            for col in active_feature_cols
        }
        
        records.append({
            "id": equip_id,
            "type": equip_type,
            "isUnknownMachine": is_unknown_fam,
            "unknownNotice": unknown_notice,
            "isOOD": len(ood_row_warnings) > 0,
            "oodWarnings": ood_row_warnings,
            "probability": prob,
            "riskScore": risk_score,
            "riskLevel": risk_level,
            "modelStatus": get_model_status(risk_level),
            "conditionStatus": cond_label,
            "rulHours": int(est_rul_hours),
            "rulDays": est_rul_days,
            "rulStatus": rul_band,
            "observedFailureMode": observed_mode,
            "factors": factors,
            "topFactor": top_factor['label'],
            "inspectionArea": FACTOR_MAPPING.get(top_factor['feature'], {}).get('area', 'unknown'),
            "inspectionAreaLabel": FACTOR_MAPPING.get(top_factor['feature'], {}).get('area_label', 'Unknown Area'),
            "interpretation": FACTOR_MAPPING.get(top_factor['feature'], {}).get('interpretation', 'Unknown issue'),
            "consequence": mod_info.get("consequence", ""),
            "recommendation": mod_info.get("recommendation", {}),
            "values": rec_values,
            "features": rec_values  # Safe alias for frontend consistency
        })

    risk_dist = [
        {"level": "critical", "label": "Critical", "count": summary["critical"]},
        {"level": "high", "label": "High", "count": summary["high"]},
        {"level": "medium", "label": "Medium", "count": summary["medium"]},
        {"level": "low", "label": "Low", "count": summary["low"]}
    ]

    all_ruls = [r["rulHours"] for r in records]
    summary["medianRulHours"] = int(np.median(all_ruls)) if all_ruls else 0

    return jsonify({
        "analysisId": analysis_id,
        "datasetName": filename,
        "isDemo": is_demo,
        "detectedSchema": detected_schema_label,
        "featureCount": len(active_feature_cols),
        "featureColumns": active_feature_cols,
        "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        "model": active_model_name,
        "summary": summary,
        "unknownMachineTypes": sorted(unknown_types_seen),
        "unrecognizedColumns": unrecognized_cols,
        "riskDistribution": risk_dist,
        "records": records,
        "models": METRICS.get("models", []),
        "selection": {
            "selected": selected_model_name,
            "criterion": METRICS.get("selection_criterion", "highest PR-AUC"),
            "criterionKey": METRICS.get("selection_criterion_key", "prAuc")
        }
    })

@app.route('/api/explain', methods=['POST'])
def explain():
    data = request.get_json()
    if not data or 'values' not in data:
        return jsonify({"error": "Missing 'values' in payload"}), 400
        
    values = dict(data['values'])
    is_multi = 'Machine_Family' in values or any(k in values for k in MULTI_FEATURE_COLS[1:])
    feature_cols = MULTI_FEATURE_COLS if is_multi else AI4I_FEATURE_COLS

    if is_multi:
        for col_name, default_val in MULTI_DEFAULTS.items():
            if col_name not in values:
                values[col_name] = float(values.get('Age_Days', 300)) * 12.0 if col_name == 'Operating_Hours' else default_val

    for col in feature_cols:
        if col not in values:
            return jsonify({"error": f"Missing feature: {col}"}), 400
            
    df_features = pd.DataFrame([values])[feature_cols]
    if 'Machine_Family' in df_features.columns:
        df_features['Machine_Family'] = df_features['Machine_Family'].astype('category')
    
    num_cols = [c for c in feature_cols if c != 'Machine_Family']
    for col in num_cols:
        df_features[col] = pd.to_numeric(df_features[col], errors='coerce')
        if pd.isna(df_features[col]).any():
            return jsonify({"error": f"Invalid numeric value for {col}"}), 400
            
    if is_multi:
        active_model = realistic_model
        prob = active_model.predict_proba(df_features)[0, 1]
        shap_values_batch, exp_val = compute_shap_batch(df_features, active_model, None)
        est_rul_hours = int(round(max(8.0, float(rul_model.predict(df_features)[0])))) if rul_model is not None else int(round(max(12.0, (1.0 - prob) * 18000.0)))
    else:
        active_model = ai4i_model
        X_trans = ai4i_preprocessor.transform(df_features) if ai4i_preprocessor else df_features
        prob = active_model.predict_proba(X_trans)[0, 1]
        shap_values_batch, exp_val = compute_shap_batch(df_features, active_model, ai4i_preprocessor)
        est_rul_hours = int(round(max(12.0, (1.0 - prob) * 14000.0)))
        
    s_vals = shap_values_batch[0]

    factors = []
    for i, col in enumerate(feature_cols):
        s_val = float(s_vals[i])
        actual_val = df_features[col].iloc[0]
        actual_val = float(actual_val) if isinstance(actual_val, (int, float, np.number)) else str(actual_val)
        factors.append({
            "feature": col,
            "label": FACTOR_MAPPING.get(col, {}).get('label', col),
            "contribution": abs(s_val),
            "direction": "raises" if s_val > 0 else "lowers",
            "shapValue": s_val,
            "actualValue": actual_val
        })
        
    factors = sorted(factors, key=lambda x: x['contribution'], reverse=True)
    top_factor = factors[0]

    risk_score = round(float(prob) * 100, 1)
    risk_level = get_risk_level(risk_score)
    mod_info = MODE_CONTENT.get('none', {})
    
    rec_values = {
        col: (float(df_features[col].iloc[0]) if isinstance(df_features[col].iloc[0], (int, float, np.number)) else str(df_features[col].iloc[0]))
        for col in feature_cols
    }
    
    res = {
        "probability": float(prob),
        "riskScore": risk_score,
        "riskLevel": risk_level,
        "modelStatus": get_model_status(risk_level),
        "rulHours": est_rul_hours,
        "rulDays": round(est_rul_hours / 24.0, 1),
        "factors": factors,
        "expected_value": float(exp_val),
        "topFactor": top_factor['label'],
        "inspectionArea": FACTOR_MAPPING.get(top_factor['feature'], {}).get('area', 'unknown'),
        "inspectionAreaLabel": FACTOR_MAPPING.get(top_factor['feature'], {}).get('area_label', 'Unknown Area'),
        "interpretation": FACTOR_MAPPING.get(top_factor['feature'], {}).get('interpretation', 'Unknown issue'),
        "consequence": mod_info.get("consequence", ""),
        "recommendation": mod_info.get("recommendation", {}),
        "values": rec_values,
        "features": rec_values
    }
    
    return jsonify(res)

@app.route('/api/simulate', methods=['POST'])
def simulate():
    data = request.get_json()
    if not data or 'baseline' not in data or 'scenario' not in data:
        return jsonify({"error": "Missing baseline or scenario in payload"}), 400
        
    baseline = dict(data['baseline'])
    scenario = dict(data['scenario'])
    
    is_multi = 'Machine_Family' in baseline or any(k in baseline for k in MULTI_FEATURE_COLS[1:])
    feature_cols = MULTI_FEATURE_COLS if is_multi else AI4I_FEATURE_COLS

    if is_multi:
        for d in (baseline, scenario):
            for col_name, default_val in MULTI_DEFAULTS.items():
                if col_name not in d:
                    d[col_name] = float(d.get('Age_Days', 300)) * 12.0 if col_name == 'Operating_Hours' else default_val
    
    df_baseline = pd.DataFrame([baseline])[feature_cols]
    df_scenario = pd.DataFrame([scenario])[feature_cols]
    
    if 'Machine_Family' in df_baseline.columns:
        df_baseline['Machine_Family'] = df_baseline['Machine_Family'].astype('category')
        df_scenario['Machine_Family'] = df_scenario['Machine_Family'].astype('category')
        
    num_cols = [c for c in feature_cols if c != 'Machine_Family']
    for df_tmp, name in [(df_baseline, 'baseline'), (df_scenario, 'scenario')]:
        for col in num_cols:
            df_tmp[col] = pd.to_numeric(df_tmp[col], errors='coerce')
            if pd.isna(df_tmp[col]).any():
                return jsonify({"error": f"Invalid numeric value for {col} in {name}"}), 400

    if is_multi:
        base_prob = realistic_model.predict_proba(df_baseline)[0, 1]
        scen_prob = realistic_model.predict_proba(df_scenario)[0, 1]
    else:
        req_model = data.get('model', 'auto')
        active_model = ai4i_model
        if req_model and req_model != 'auto':
            for m in METRICS.get('models', []):
                if m['name'] == req_model:
                    try:
                        active_model = joblib.load(os.path.join(ML_DIR, f"model_{m.get('key') or m.get('id')}.joblib"))
                    except:
                        pass
                    break
        X_base = ai4i_preprocessor.transform(df_baseline) if ai4i_preprocessor else df_baseline
        X_scen = ai4i_preprocessor.transform(df_scenario) if ai4i_preprocessor else df_scenario
        base_prob = active_model.predict_proba(X_base)[0, 1]
        scen_prob = active_model.predict_proba(X_scen)[0, 1]
    
    base_score = round(float(base_prob) * 100, 1)
    scen_score = round(float(scen_prob) * 100, 1)
    
    change = round(scen_score - base_score, 1)
    direction = "increase" if change > 0 else "decrease" if change < 0 else "no change"
    
    return jsonify({
        "baselineScore": base_score,
        "baselineLevel": get_risk_level(base_score),
        "scenarioScore": scen_score,
        "scenarioLevel": get_risk_level(scen_score),
        "change": abs(change),
        "changeDirection": direction
    })

@app.route('/api/model-info', methods=['GET'])
def model_info():
    payload = dict(METRICS)
    if FLEET_METRICS:
        payload['fleet_metrics'] = FLEET_METRICS
    if FAMILY_METRICS:
        payload['family_metrics'] = FAMILY_METRICS
    return jsonify(payload)

@app.route('/api/firebase-config', methods=['GET'])
def firebase_config():
    config_str = os.environ.get('FIREBASE_CONFIG')
    if config_str:
        try:
            return jsonify(json.loads(config_str))
        except:
            return jsonify({"configured": False})
    return jsonify({"configured": False})

@app.route('/api/chat', methods=['POST'])
def chat_prediction():
    data = request.get_json() or {}
    machine_id = data.get('machine_id', '')
    question = data.get('question', '')
    prediction = data.get('prediction') or {}
    fleet_summary = data.get('fleet_summary')

    machine_def = None
    if not prediction.get('is_unknown_machine'):
        machine_def = MACHINES.get(machine_id)
        if not machine_def and machine_id:
            prefix = str(machine_id).split('-')[0].lower()
            known_prefixes = {'pump', 'motor', 'cnc', 'compressor', 'gearbox', 'turbine', 'boiler', 'generator'}
            if prefix in known_prefixes:
                for mid, mrec in MACHINES.items():
                    if prefix in mid or mrec.get('family', '') == prefix:
                        machine_def = mrec
                        break

    reply = answer_prediction_question(question, machine_def, prediction, fleet_summary=fleet_summary)
    return jsonify(reply)

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({
        "status": "ok",
        "model": selected_model_name,
        "features": len(AI4I_FEATURE_COLS)
    })

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_frontend(path):
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    else:
        return send_from_directory(app.static_folder, 'index.html')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
