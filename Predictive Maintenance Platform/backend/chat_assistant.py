"""chat_assistant.py — Fact-grounded Predictive Maintenance Q&A Assistant (zero guessing)."""

import json
import os
import re
from equipment_knowledge import enrich_machine_profile
from engines.base_engine import get_sensor_guidance

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(_BASE_DIR)
_ARTIFACTS_DIR = os.path.join(_ROOT_DIR, "ml_pipeline", "artifacts")
_CATALOG_PATH = os.path.join(_ROOT_DIR, "equipment_data", "catalog", "machines.json")

def _load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

_FAMILY_METRICS = _load_json(os.path.join(_ARTIFACTS_DIR, "family_models_metrics.json"), {})
_AI4I_METRICS = _load_json(os.path.join(_ARTIFACTS_DIR, "metrics.json"), {})
_FLEET_METRICS = _load_json(os.path.join(_ARTIFACTS_DIR, "fleet_metrics.json"), {})
_MACHINES_LIST = _load_json(_CATALOG_PATH, {}).get("machines", [])
_MACHINES_BY_ID = {m["id"]: m for m in _MACHINES_LIST if isinstance(m, dict) and "id" in m}

# Common synonyms users type when asking about specific sensors
SENSOR_SYNONYMS = {
    "vibration": ["vib", "vibration", "rms", "shake", "shaking", "oscillation"],
    "vibration_nde": ["nde vibration", "axial vibration", "non-drive-end vibration"],
    "vibration_output": ["output vibration", "output shaft vibration"],
    "acceleration_g": ["acceleration", "smart kit", "bearing acceleration", "g-force", "accel"],
    "gear_hf_g": ["gear mesh", "hf acceleration", "peak acceleration", "gear_hf"],
    "suction_pressure": ["suction", "inlet pressure", "npsh"],
    "discharge_pressure": ["discharge", "outlet pressure", "delivery pressure", "head pressure", "tp2", "tp3"],
    "reservoirs_pressure": ["reservoir", "reservoirs", "receiver", "tank pressure", "dryer pressure", "metropt"],
    "flow_rate": ["flow", "flowrate", "discharge flow"],
    "bearing_temp": ["bearing temp", "de bearing", "bearing heat"],
    "bearing_temp_de": ["de bearing temp", "drive-end bearing"],
    "bearing_temp_nde": ["nde bearing temp", "thrust bearing"],
    "bearing_temp_out": ["output bearing", "bull gear bearing"],
    "thrust_bearing_temp": ["thrust pad", "kingsbury", "thrust bearing"],
    "seal_temp": ["seal", "mechanical seal", "flush temp"],
    "casing_temp": ["casing", "volute"],
    "stator_temp": ["stator", "winding temp", "winding"],
    "alternator_temp": ["alternator", "generator winding"],
    "motor_current": ["motor current", "amps", "ampere", "current"],
    "current": ["phase current", "current", "amps", "ampere"],
    "supply_voltage": ["supply voltage", "terminal voltage", "line voltage", "voltage"],
    "voltage_output": ["output voltage", "alternator voltage", "voltage"],
    "voltage_imbalance_pct": ["imbalance", "unbalance", "phase unbalance"],
    "power_factor": ["power factor", "pf", "reactive"],
    "ambient_temp": ["ambient", "room temp", "intake temp"],
    "air_temperature": ["air temp", "ambient air", "air temperature"],
    "process_temperature": ["process temp", "cutting temp", "process temperature"],
    "rotational_speed": ["spindle speed", "rotational speed", "rpm", "speed"],
    "speed": ["speed", "rpm"],
    "input_speed": ["input speed", "pinion speed"],
    "torque": ["torque", "cutting torque"],
    "torque_load_pct": ["torque load", "torque %"],
    "tool_wear": ["tool wear", "insert wear", "tool life"],
    "spindle_vibration": ["spindle vibration", "chatter"],
    "spindle_bearing_temp": ["spindle bearing", "front bearing"],
    "coolant_pressure": ["coolant pressure", "coolant flow"],
    "coolant_temp": ["coolant temp", "radiator", "chiller"],
    "axis_servo_load_pct": ["servo", "axis load"],
    "airend_temp": ["airend", "discharge temp"],
    "separator_dp": ["separator", "delta-p", "delta p"],
    "oil_pressure": ["oil pressure", "lube pressure", "lubrication pressure"],
    "lube_oil_pressure": ["lube oil", "header pressure"],
    "fuel_pressure_bar": ["fuel pressure", "fuel rail", "fuel supply"],
    "oil_filter_dp": ["oil filter"],
    "oil_condition_pct": ["oil condition", "dielectric", "oil quality", "cleanliness"],
    "ferrous_debris_ppm": ["ferrous", "debris", "iron", "wear particle", "ppm"],
    "sump_temp": ["sump", "oil temp"],
    "dew_point_temp": ["dew point", "dryer", "moisture"],
    "load_pct": ["duty load", "load factor", "shaft load", "load"],
    "load_kw_pct": ["load factor", "electrical load", "kw"],
    "axial_displacement": ["axial displacement", "axial shift", "rotor shift"],
    "differential_expansion_mm": ["differential expansion", "expansion"],
    "steam_pressure": ["steam pressure", "throttle pressure"],
    "steam_temp": ["steam temp"],
    "exhaust_pressure": ["exhaust pressure", "condenser", "vacuum"],
    "drum_water_level": ["drum level", "water level", "drum"],
    "flue_gas_temp": ["flue gas", "stack temp", "exhaust gas"],
    "feedwater_temp": ["feedwater temp", "deaerator"],
    "feedwater_flow": ["feedwater flow", "mass flow"],
    "flue_o2_pct": ["o2", "oxygen", "excess air"],
    "co_ppm": ["co", "carbon monoxide"],
    "furnace_draft": ["draft", "furnace pressure"],
    "tds_ppm": ["tds", "dissolved solids", "conductivity"],
    "exhaust_temp": ["exhaust temp", "egt", "manifold"],
    "frequency_hz": ["frequency", "hz"],
    "battery_voltage": ["battery", "starter"],
    "operating_hours": ["operating hours", "runtime", "overhaul hours", "hours"],
}


def _find_matching_sensors(q, sensors):
    hits = []
    for s in sensors:
        sid = s.get("sensor", "").lower()
        lbl = (s.get("label") or "").lower()
        words = [w for w in sid.replace("_", " ").split() if len(w) > 2]
        syns = SENSOR_SYNONYMS.get(sid, [])
        if (sid and sid in q) or (lbl and lbl in q) or any(syn in q for syn in syns) or (words and all(w in q for w in words)):
            hits.append(s)
    return hits


def _limit_margin_text(s):
    val = float(s.get("value", 0))
    unit = f" {s.get('unit')}" if s.get("unit") else ""
    parts = [f"Normal: `{s.get('normal_min')} – {s.get('normal_max')}{unit}`"]
    if s.get("warning_min") is not None or s.get("warning_max") is not None:
        parts.append(f"Warning: `{s.get('warning_min', '—')} / {s.get('warning_max', '—')}{unit}`")
    if s.get("critical_min") is not None or s.get("critical_max") is not None:
        parts.append(f"Critical: `{s.get('critical_min', '—')} / {s.get('critical_max', '—')}{unit}`")

    margins = []
    if s.get("warning_max") is not None and val <= float(s["warning_max"]):
        margins.append(f"+{round(float(s['warning_max']) - val, 2)}{unit} below Warning")
    if s.get("warning_min") is not None and val >= float(s["warning_min"]):
        margins.append(f"+{round(val - float(s['warning_min']), 2)}{unit} above Low Warning")
    margin_str = f" ({', '.join(margins)})" if margins else ""
    return " · ".join(parts) + margin_str


def _try_what_if_simulation(q, machine_def, pred):
    """If user asks 'what if <sensor> becomes <number>', re-run live engine prediction."""
    is_whatif = any(k in q for k in ["what if", "suppose", "if ", "becomes", "changes to", "rises to", "drops to", "reaches", "increases to", "decreases to"])
    target_id = (machine_def or {}).get("id") or (pred or {}).get("machine_id")
    if not is_whatif or not target_id:
        return None
    sensors = pred.get("sensor_analysis") or []
    matched = _find_matching_sensors(q, sensors)
    nums = re.findall(r"-?\d+(?:\.\d+)?", q)
    if not matched or not nums:
        return None

    target_sensor = matched[0]
    new_val = float(nums[-1])
    base_values = {s["sensor"]: float(s["value"]) for s in sensors if s.get("sensor") is not None}
    if not base_values:
        return None
    base_values[target_sensor["sensor"]] = new_val

    try:
        from engines import get_engine
        eng = get_engine(target_id, allow_unknown=True)
        if not eng:
            return None
        sim = eng.predict(base_values)
        unit = f" {target_sensor.get('unit')}" if target_sensor.get("unit") else ""
        old_score = pred.get("risk_score", 0)
        new_score = sim.get("risk_score", 0)
        delta = round(new_score - old_score, 1)
        dir_str = f"+{delta}" if delta > 0 else f"{delta}"
        return (
            f"**Live Scenario Simulation — If {target_sensor.get('label')} changes from `{target_sensor.get('value')}{unit}` to `{new_val}{unit}`:**\n"
            f"- **Simulated Risk Score:** **`{new_score}/100` (`{(sim.get('risk_level') or 'low').upper()}`)** (change: `{dir_str}` pts from `{old_score}`)\n"
            f"- **Condition Status:** {sim.get('condition_status')}\n"
            f"- **Simulated Remaining Life (RUL):** **{sim.get('rul', {}).get('remaining_display', 'N/A')}**\n"
            f"- **Primary Mode:** {sim.get('predicted_failure_mode', 'Normal Operation')}"
        )
    except Exception:
        return None


def _search_catalog_for_query(q):
    """Find machines mentioned by manufacturer, family, or model ID/name inside user query."""
    hits = []
    for m in _MACHINES_LIST:
        mid = m.get("id", "").lower()
        name = m.get("name", "").lower()
        mfg = m.get("manufacturer", "").lower()
        fam = m.get("family", "").replace("_", " ").lower()
        if (mid and mid in q) or (mfg and len(mfg.split()[0]) > 2 and mfg.split()[0] in q) or any(tok in q for tok in name.split() if len(tok) > 4):
            hits.append(m)
            continue
        if fam and fam in q:
            hits.append(m)
    return hits


def _answer_project_and_platform(q, fleet_summary=None):
    """Handle project architecture, datasets, ML benchmarks, bulk CSV, catalog, and fleet-summary questions."""
    parts = []

    asks_arch = any(k in q for k in ["about sentinel", "what is sentinel", "what is this project", "project structure", "how does this project", "architecture", "folder", "4 module", "team", "feature of"])
    asks_datasets = any(k in q for k in ["dataset", "metropt", "ai4i", "kaggle", "mendeley", "hugging face", "iso ", "iec ", "api 610", "source", "training data"])
    asks_models = any(k in q for k in ["benchmark", "compare model", "compare algorithm", "best model", "best algorithm", "which algorithm", "xgboost", "random forest", "gradient boosting", "histgradient", "accuracy", "pr-auc", "roc-auc", "r2", "f1", "ml model", "how does ml"])
    asks_catalog = any(k in q for k in ["catalog", "how many machine", "list machine", "list model", "which machine", "equipment family", "all families", "supported machine"])
    asks_bulk = any(k in q for k in ["bulk", "csv", "upload", "fleet analysis", "fleet result", "summarize fleet", "summarize analysis", "my dataset"])
    asks_unknown = any(k in q for k in ["unknown machine", "unlisted", "uncataloged", "ood", "out of distribution", "unrecognized column"])

    # Active Bulk Fleet Analysis context if user has run /api/analyze
    if fleet_summary and asks_bulk:
        s = fleet_summary.get("summary") or {}
        top_crit = [r for r in (fleet_summary.get("records") or []) if r.get("riskLevel") in ("critical", "high")][:5]
        crit_lines = [f"- `{r.get('id')}` (**{r.get('type')}**): Risk `{r.get('riskScore')}/100` (`{r.get('riskLevel')}`), RUL `{r.get('rulHours') if r.get('rulHours') is not None else 'Unknown'}` hrs, Top Factor: *{r.get('topFactor')}*" for r in top_crit]
        parts.append(
            f"**Active Bulk Fleet Analysis Summary (`{fleet_summary.get('datasetName', 'uploaded.csv')}`):**\n"
            f"- **Detected Schema:** `{fleet_summary.get('detectedSchema', 'Multi-Machine Telemetry')}` | **Model:** `{fleet_summary.get('model', 'ML Pipeline')}`\n"
            f"- **Counts (`{s.get('analysed', 0)}` rows):** Critical `{s.get('critical', 0)}`, High `{s.get('high', 0)}`, Medium `{s.get('medium', 0)}`, Low `{s.get('low', 0)}`, Urgent RUL (<7d) `{s.get('shortRulCount', 0)}`, Median RUL `{s.get('medianRulHours', '—')}` hrs\n"
            f"- **Unknown Machine / OOD Flags:** Unknown rows `{s.get('unknownMachineCount', 0)}`, OOD telemetry rows `{s.get('oodRecordCount', 0)}`"
            + (f"\n**Highest Priority Units:**\n" + "\n".join(crit_lines) if crit_lines else "")
        )

    if asks_arch:
        parts.append(
            "**SENTINEL PdM — Platform Architecture (4 Core Modules):**\n"
            "- **`frontend/`**: Multi-page browser UI (`index.html` catalog + quick launcher, `profile.html` 9-section technical datasheet, `predict.html` multi-sensor predictor & charts, `upload.html` / `analysis.html` / `results.html` bulk CSV fleet analysis, `model-performance.html` live benchmarks, `chatbot-widget.js` floating AI assistant).\n"
            "- **`backend/`**: Flask API (`server.py`), 8-family hybrid physics+ML engines (`engines/`), unknown-equipment screener (`unknown_engine.py`), Q&A assistant (`chat_assistant.py`), and `pytest` suite.\n"
            "- **`ml_pipeline/`**: Training scripts (`train_ai4i_models.py`, `train_fleet_models.py`, `train_family_models.py`) producing `joblib` models, preprocessors, TreeSHAP-compatible trees, and JSON benchmarks.\n"
            "- **`equipment_data/`**: Verified catalog (`40` real OEM models across `8` families in `machines.json`) & engineering knowledge base (`equipment_knowledge.py`)."
        )

    if asks_datasets:
        parts.append(
            "**Verified Datasets & Engineering Standards Integrated:**\n"
            "- **UCI AI4I 2020 (`10,000` rows)**: Drives `cnc_milling` temperature (`Air [K]`, `Process [K]`), spindle speed (`rpm`), torque (`Nm`), and tool wear (`min`) models.\n"
            "- **UCI MetroPT-3 (ID 791)**: Drives `screw_compressor` `TP2`/`TP3` discharge pressure vs `Reservoirs` tank pressure divergence (`6.5–8.5` bar normal), dryer/oil thermal limits, and auto-mapped bulk MetroPT-3 CSV ingestion.\n"
            "- **Kaggle / Mendeley Data / Hugging Face PdM Benchmarks**: Informed smart-kit RMS pump bearing acceleration (`acceleration_g`), motor shaft load % (`load_pct`), gearbox peak mesh acceleration (`gear_hf_g`), and generator fuel rail pressure (`fuel_pressure_bar`).\n"
            "- **Engineering Limit Standards**: `ISO 20816-3 / 10816-3` (vibration), `IEC 60034-1 / NEMA MG 1` (motor thermal/unbalance), `API 610` (pumps), `AGMA` (gearboxes), `ASME` (boilers), and `ISO 8528` (generators)."
        )

    if asks_models:
        lines = ["**Verified ML Models & Evaluation Metrics (Ranked by PR-AUC):**"]
        if _FLEET_METRICS.get("models_evaluated"):
            lines.append("- **13-Feature Fleet Pipeline (`train_fleet_models.py`):** " + " | ".join(f"`{m['name']}` PR-AUC `{m['pr_auc']}` / ROC-AUC `{m['roc_auc']}`" for m in _FLEET_METRICS["models_evaluated"]) + f" (Deployed category-safe classifier: `{_FLEET_METRICS.get('production_classifier')}`; RUL `{_FLEET_METRICS.get('rul_regressor', {}).get('name')}` MAE `{_FLEET_METRICS.get('rul_regressor', {}).get('mae_hours')}h`, R² `{_FLEET_METRICS.get('rul_regressor', {}).get('r2')}`).")
        if _AI4I_METRICS.get("models"):
            top_ai4i = max(_AI4I_METRICS["models"], key=lambda x: x.get("prAuc", 0))
            lines.append(f"- **UCI AI4I 2020 Benchmark:** `{top_ai4i['name']}` leads with PR-AUC `{top_ai4i['prAuc']}`, ROC-AUC `{top_ai4i['rocAuc']}`, F1 `{top_ai4i['f1']}` across 4 algorithms.")
        if _FAMILY_METRICS:
            fam_top = [f"`{k}`: `{v['classifier']}` (PR-AUC `{v['pr_auc']}`, R² `{v['rul_r2']}`)" for k, v in _FAMILY_METRICS.items()]
            lines.append("- **Per-Family Single-Machine Models (8 Families, `11–13` params each + TreeSHAP):** " + "; ".join(fam_top) + ".")
        parts.append("\n".join(lines))

    if asks_bulk and not fleet_summary:
        parts.append(
            "**Bulk CSV Fleet Analysis Supported Formats (`/api/analyze`):**\n"
            "1. **13-Feature Fleet Telemetry CSV** (`Machine_Family`, `Operating_Hours`, `Sensor_Vibration_mm_s`, `Sensor_Temperature_C`, etc. — demo `fleet-telemetry-1000.csv` included).\n"
            "2. **UCI AI4I 2020 Milling CSV** (`Air temperature [K]`, `Process temperature [K]`, `Rotational speed [rpm]`, `Torque [Nm]`, `Tool wear [min]`).\n"
            "3. **UCI MetroPT-3 Raw Compressor CSV** (`TP2`, `TP3`, `Reservoirs`, `Oil_temperature`, `Motor_current`, `DV_pressure`) — auto-mapped.\n"
            "4. **Unknown / Custom Machine CSV**: Screened safely via `UnknownMachineEngine` with explicit Unknown Machine banners and unrecognized column reporting."
        )

    if asks_unknown:
        parts.append(
            "**How Unknown Machine & Out-of-Distribution (OOD) Data Are Handled:**\n"
            "- **Unlisted Machine IDs** (e.g., `hydraulic-crusher-999` or via Home -> *Unknown / Unlisted Machine*): Routed to `UnknownMachineEngine` (`is_unknown_machine: true`), displaying an explicit warning banner, generic mechanical/thermal screening, and `Unavailable (Unknown Machine Model)` RUL instead of inventing OEM specs.\n"
            "- **Bulk CSV Unknown Types / Columns**: Unknown `Machine_Family` rows increment `unknownMachineCount` with `Unknown Machine` table badges, and extra headers appear under `unrecognizedColumns`.\n"
            "- **OOD Telemetry**: Extreme values beyond trained calibration envelopes trigger explicit `ood_warnings` / `OOD` badges."
        )

    if asks_catalog:
        fam_counts = {}
        for m in _MACHINES_LIST:
            lbl = m.get("type_label") or m.get("family", "Unknown")
            fam_counts[lbl] = fam_counts.get(lbl, 0) + 1
        parts.append(
            f"**SENTINEL Verified OEM Catalog (`{len(_MACHINES_LIST)}` Models across `{len(fam_counts)}` Families):**\n"
            + "\n".join(f"- **{k}:** `{v}` models" for k, v in fam_counts.items())
            + "\nOpen any card on Home for **View Profile** (9 technical sections) or **Predict & Diagnose** (`11–13` sensors)."
        )

    # Check if user asked about a specific machine in the catalog (when no active single prediction dominates)
    if not parts and _MACHINES_LIST:
        cat_hits = _search_catalog_for_query(q)
        if cat_hits:
            lines = [f"**Matching OEM Machine(s) in Catalog (`{len(cat_hits)}` found):**"]
            for m in cat_hits[:4]:
                lines.append(f"- **{m['name']}** (`{m['id']}`) — {m.get('manufacturer')} · {m.get('type_label')} (`{len(m.get('sensor_schema', []))} parameters`). Open `predict.html?id={m['id']}` or `profile.html?id={m['id']}`.")
            parts.append("\n".join(lines))

    return parts


def answer_prediction_question(question, machine_def=None, prediction=None, fleet_summary=None):
    """
    Fact-grounded Predictive Maintenance assistant capable of live what-if simulation,
    multi-intent composition, TreeSHAP & ML metrics explanation, threshold margin
    analysis, OEM specification lookup, project/dataset/fleet knowledge, and honest out-of-scope boundaries.
    """
    raw_q = (question or "").strip()
    q = raw_q.lower()
    if not q:
        return {
            "answer": "Please ask any question about a machine prediction, OEM specs, TreeSHAP/ML benchmarks, datasets (MetroPT-3, AI4I 2020, Kaggle), bulk CSV uploads, unknown machine handling, or try a live *\"What if vibration rises to 6.5?\"* simulation.",
            "suggested_questions": [
                "What datasets and ML algorithms power SENTINEL PdM?",
                "Which machines and families are supported?",
                "How are unknown machines and OOD data handled?",
                "How does bulk CSV fleet analysis work?"
            ]
        }

    pred = prediction or {}
    has_prediction = bool(pred and (pred.get("sensor_analysis") or pred.get("risk_score") is not None))
    profile = enrich_machine_profile(machine_def) if machine_def else {}
    m_name = pred.get("machine_name") or (machine_def.get("name") if machine_def else "SENTINEL PdM Platform")
    fam_key = (machine_def or {}).get("family", pred.get("machine_type", "centrifugal_pump"))

    # Out-of-scope commercial/unrelated boundary
    if any(k in q for k in ["price", "cost", "rupee", "dollar", "salary", "weather", "cricket", "movie", "joke", "who made you", "buy spare"]):
        return {
            "answer": (
                f"I do not guess commercial pricing, external topics, or unmeasured plant inventory. "
                f"I answer strictly from verified OEM documentation, `{len(_MACHINES_LIST)}` catalog machines, trained ML benchmarks, and live telemetry/fleet data."
            ),
            "machine_name": m_name,
            "risk_score": pred.get("risk_score", 0) if has_prediction else None,
            "risk_level": (pred.get("risk_level") or "low").lower() if has_prediction else None,
            "suggested_questions": [
                "What datasets and ML algorithms power SENTINEL?",
                "How are unknown machines detected?",
                "Which equipment families are supported?"
            ]
        }

    # Check What-If live simulation when prediction context exists
    if has_prediction:
        sim_reply = _try_what_if_simulation(q, machine_def, pred)
        if sim_reply:
            return {
                "answer": sim_reply,
                "machine_name": m_name,
                "risk_score": pred.get("risk_score", 0),
                "risk_level": (pred.get("risk_level") or "low").lower(),
                "suggested_questions": [
                    "Why is risk at this level right now?",
                    "How do I overcome these risks step-by-step?",
                    "Is it safe to keep running for 24 hours?"
                ]
            }

    # Check if question explicitly targets project / datasets / benchmarks / bulk CSV / catalog / unknown handling
    proj_sections = _answer_project_and_platform(q, fleet_summary=fleet_summary)

    # If no active single-machine prediction exists (Home / Upload / Results / Model Performance / Profile view before Predict):
    if not has_prediction:
        sections = list(proj_sections)
        if machine_def and any(k in q for k in ["spec", "principle", "how does it work", "about", "overview", "fault", "maintenance", "safety", "sensor", "parameter", "component"]):
            ov = profile.get("overview_narrative", "") or machine_def.get("description", "")
            specs = (profile.get("technical_specifications") or [])[:5]
            spec_lines = "\n".join(f"- **{sp.get('parameter')}:** {sp.get('value')} {sp.get('unit', '')}".strip() for sp in specs)
            fault_lines = ", ".join(f["name"] for f in (profile.get("common_faults") or [])[:5])
            sens_names = ", ".join(s["name"] for s in (machine_def.get("sensor_schema") or [])[:8])
            sections.append(
                f"**{machine_def['name']}** (`{machine_def['id']}`) — {machine_def.get('manufacturer')} · {machine_def.get('type_label')}\n"
                f"{ov}\n\n"
                f"- **Monitored Sensors (`{len(machine_def.get('sensor_schema', []))}`):** {sens_names}...\n"
                + (f"- **Common Faults:** {fault_lines}\n" if fault_lines else "")
                + (f"\n**Key Verified Specifications:**\n{spec_lines}" if spec_lines else "")
            )

        if not sections:
            sections = [
                "**SENTINEL PdM Assistant Ready** — Ask me anything about:\n"
                "- **Machine Predictions & What-Ifs:** Open any machine (`Predict & Diagnose`) to inspect risk scores, TreeSHAP drivers, failure causes, recovery steps, and live *\"What if...\"* simulations.\n"
                "- **Datasets & Standards:** *\"Explain MetroPT-3, AI4I 2020, Kaggle & ISO standards used\"*\n"
                "- **ML Models & Benchmarks:** *\"Compare ML algorithms and show PR-AUC / R² benchmarks\"*\n"
                "- **Bulk CSV & Unknown Machines:** *\"How does bulk upload or unknown machine detection work?\"*\n"
                "- **OEM Catalog (`40` models / `8` families):** *\"Which machines are supported?\"* or name any manufacturer (Kirloskar, WEG, Atlas Copco, Flender, Haas, Siemens, Thermax, Cummins)."
            ]

        return {
            "answer": "\n\n".join(sections),
            "machine_name": m_name,
            "risk_score": None,
            "risk_level": None,
            "suggested_questions": [
                "What datasets and ML models power SENTINEL?",
                "How are unknown machines and OOD sensors handled?",
                "Show all 8 supported machine families",
                "Compare XGBoost, Random Forest, and HistGradientBoosting metrics"
            ]
        }

    # Prediction-context path (when active machine telemetry prediction is loaded)
    risk_score = pred.get("risk_score", 0)
    risk_level = (pred.get("risk_level") or "low").upper()
    health_score = pred.get("health_score", max(0, 100 - int(risk_score or 0)))
    cond_status = pred.get("condition_status", "Assessed")
    rul = pred.get("rul") or {}
    sensors = pred.get("sensor_analysis") or []
    guidance = pred.get("parameter_risk_guidance") or []
    if not guidance and machine_def:
        guidance = [
            get_sensor_guidance(s, machine_def)
            for s in sensors if s.get("status") in ("critical", "warning") or (s.get("deviation") or 0) >= 0.25
        ]

    risky_sensors = [s for s in sensors if s.get("status") in ("critical", "warning")]
    crit_sensors = [s for s in sensors if s.get("status") == "critical"]
    comp = pred.get("predicted_component") or {}
    failure_mode = pred.get("predicted_failure_mode") or "Normal Operation"

    # Multi-intent flags (non-exclusive so compound questions get complete answers!)
    asks_safe = any(k in q for k in ["safe", "keep running", "shut down", "shutdown", "stop the machine", "continue", "operate"])
    asks_why = any(k in q for k in ["why", "reason", "which parameter", "risky", "elevated", "abnormal", "high risk", "factor", "driver"])
    asks_causes = any(k in q for k in ["cause", "damage", "happen", "effect", "consequence", "impact", "fail", "breakdown", "defect"])
    asks_overcome = any(k in q for k in ["overcome", "fix", "solve", "reduce", "action", "mitigate", "recommend", "repair", "step", "what should i do", "prevent", "how to stop", "how to improve"])
    asks_rul = any(k in q for k in ["rul", "how long", "hour", "day", "life", "remaining", "extend", "overhaul"])
    asks_shap_ml = any(k in q for k in ["shap", "treesha", "algorithm", "ml ", "machine learning", "model", "accuracy", "roc", "pr-auc", "negative", "minus", "-0."])
    asks_compare_all = any(k in q for k in ["all parameter", "every parameter", "all sensor", "normal parameter", "healthy parameter", "margin", "compare", "closest"])
    asks_component = any(k in q for k in ["component", "part", "inspect", "check first", "subsystem"])
    asks_safety = any(k in q for k in ["safety", "hazard", "lockout", "loto", "precaution", "isolation"])
    asks_specs = any(k in q for k in ["spec", "principle", "how does it work", "about this machine", "overview", "manufacturer", "source", "reference", "dataset"])

    matched_sensors = _find_matching_sensors(q, sensors)
    sections = []

    if pred.get("is_unknown_machine") and pred.get("unknown_notice"):
        sections.append(f"**Unknown / Unverified Equipment Notice:** {pred['unknown_notice']}")
    if pred.get("ood_warnings"):
        ood_txt = "; ".join(w.get("reason", str(w)) if isinstance(w, dict) else str(w) for w in pred["ood_warnings"][:3])
        sections.append(f"**Out-Of-Distribution Telemetry Alert:** {ood_txt}")

    # Include any project/platform sections requested during active prediction
    if proj_sections:
        sections.extend(proj_sections)

    # 1. Specific sensor breakdown if user named specific sensor(s)
    if matched_sensors and not asks_compare_all:
        for ms in matched_sensors[:3]:
            g = next((x for x in guidance if x["sensor"] == ms["sensor"]), None) or get_sensor_guidance(ms, machine_def)
            unit = f" {ms.get('unit')}" if ms.get("unit") else ""
            shap_note = ""
            if isinstance(ms.get("shapValue"), (int, float)):
                sv = float(ms["shapValue"])
                shap_note = f" · TreeSHAP: `{'+' if sv >= 0 else ''}{sv:.3f}` ({'raises' if sv > 0 else 'reduces'} failure probability)"
            block = [
                f"**{ms.get('label', ms.get('sensor'))}** = **`{ms.get('value')}{unit}`** (`{(ms.get('status') or 'normal').upper()}`{shap_note})\n"
                f"- Thresholds: {_limit_margin_text(ms)}"
            ]
            if ms.get("status") in ("critical", "warning") or asks_why or asks_causes or asks_overcome:
                block.append(f"- **Why it matters:** {g['why_risky']}")
                block.append(f"- **Machine impact:** {g['machine_causes']}")
                block.append("- **How to stabilize/fix:** " + " | ".join(f"{i+1}) {st}" for i, st in enumerate(g["how_to_overcome"])))
            sections.append("\n".join(block))

    # 2. Safe to keep running verdict
    if asks_safe and not asks_safety:
        rem_h = rul.get("remaining_hours")
        rem_disp = f"~{rem_h} hrs" if rem_h is not None else rul.get("remaining_display", "Unavailable")
        if crit_sensors or risk_score >= 75:
            sections.append(
                f"**Operational Verdict — DO NOT RUN UNATTENDED:** **{m_name}** is in **`{risk_level}` (`{risk_score}/100`)** condition with **{len(crit_sensors)} critical limit breach(es)** "
                f"({', '.join(s['label'] for s in crit_sensors) or failure_mode}). Est. RUL window: **`{rem_disp}`**. Perform controlled inspection before continuing continuous load."
            )
        elif risk_score >= 45 or risky_sensors:
            sections.append(
                f"**Operational Verdict — RESTRICTED / MONITORED OPERATION ONLY:** Risk is **`{risk_score}/100` (`{risk_level}`)**; est. RUL is **`{rul.get('remaining_display', 'short window')}`**. "
                f"Schedule planned intervention within this window and do not leave elevated parameters unchecked."
            )
        else:
            sections.append(
                f"**Operational Verdict — SAFE FOR CONTINUOUS DUTY:** All `{len(sensors)}` sensors are within healthy limits (Risk **`{risk_score}/100`**, est. RUL **`{rul.get('remaining_display', 'full horizon')}`**)."
            )

    # 3. Why risk is at this level / risky parameters
    if asks_why and not matched_sensors:
        if not guidance:
            near = sorted(sensors, key=lambda x: x.get("deviation", 0), reverse=True)
            top_n = near[0] if near else None
            sections.append(
                f"**{m_name}** currently scores **LOW Risk (`{risk_score}/100`)** and Health Index **`{health_score}%`**. All `{len(sensors)}` parameters lie inside normal limits."
                + (f"\nClosest reading to boundary: **{top_n['label']}** = `{top_n['value']} {top_n.get('unit','')}` ({_limit_margin_text(top_n)})." if top_n else "")
            )
        else:
            lines = [f"**Why Risk Is {risk_level} (`{risk_score}/100`) — {len(guidance)} Flagged Parameter(s):**"]
            for g in guidance:
                lines.append(f"- **{g['label']}** = `{g['value']} {g['unit']}` (`{g['status'].upper()}`, Normal `{g['normal_range']}`): {g['why_risky']}")
            sections.append("\n".join(lines))

    # 4. Physical machine consequences / damage
    if asks_causes and not matched_sensors:
        if not guidance and risk_score < 20:
            fault_names = ", ".join(f["name"] for f in (profile.get("common_faults") or [])[:4]) or "bearing wear, thermal stress, and load anomalies"
            sections.append(
                f"No active damage is predicted at `{risk_score}/100` risk. Monitored failure modes for **{m_name}** include: {fault_names}."
            )
        else:
            lines = [f"**What Happens to {m_name}** (Primary Mode: **{failure_mode}**, Affected Subsystem: **{comp.get('name', 'Key Assembly')}**):"]
            for g in guidance:
                lines.append(f"- **From {g['label']}:** {g['machine_causes']}")
            sections.append("\n".join(lines))

    # 5. Step-by-step how to overcome / fix
    if asks_overcome and not matched_sensors:
        if not guidance and risk_score < 20:
            pm = profile.get("maintenance_focus", [])[:3]
            pm_lines = [f"{i}. **{p.get('interval', 'Check')}:** {p.get('actions', '')}" if isinstance(p, dict) else f"{i}. {p}" for i, p in enumerate(pm, 1)]
            sections.append(f"**No fault active (`{risk_score}/100`).** Recommended routine preventive checks:\n" + ("\n".join(pm_lines) if pm_lines else "1. Continue routine vibration, thermal, and lubrication inspections."))
        else:
            lines = [f"**Step-by-Step Recovery Plan ({risk_level} Risk on {m_name}):**"]
            for g in guidance:
                lines.append(f"\n*Target — {g['label']} (`{g['value']} {g['unit']}` → Normal `{g['normal_range']}`):*")
                for i, step in enumerate(g["how_to_overcome"], 1):
                    lines.append(f"{i}. {step}")
            sections.append("\n".join(lines))

    # 6. Compare all parameters & safety margins
    if asks_compare_all:
        lines = [f"**All {len(sensors)} Evaluated Parameters on {m_name}:**"]
        for s in sensors:
            lines.append(f"- **{s['label']}**: `{s['value']} {s.get('unit','')}` (`{(s.get('status') or 'normal').upper()}`) — {_limit_margin_text(s)}")
        sections.append("\n".join(lines))

    # 7. Remaining Useful Life (RUL) — safely guard None overhaul baseline on unknown machines!
    if asks_rul:
        nom_h = rul.get("nominal_overhaul_hours")
        nom_str = f"{nom_h:,} hrs" if isinstance(nom_h, (int, float)) else "Unknown (OEM baseline unavailable)"
        used_pct = rul.get("service_life_used_pct")
        used_str = f"{used_pct}%" if used_pct is not None else "N/A"
        sections.append(
            f"**Remaining Useful Life (RUL):** **{rul.get('remaining_display', 'N/A')}**\n"
            f"- Overhaul baseline consumed: **`{used_str}`** of `{nom_str}`\n"
            f"- Method: {rul.get('basis', 'Blended family ML RUL regressor and physical runtime checks.')}"
        )

    # 8. ML Algorithm & TreeSHAP explanation (strictly grounded in real metrics)
    if asks_shap_ml and not proj_sections:
        fm = _FAMILY_METRICS.get(fam_key)
        lines = [f"**How ML & TreeSHAP Scored {m_name}:**"]
        lines.append("- **Negative TreeSHAP values (blue bars, e.g. `-0.145`)** mean those sensor readings are inside healthy bands and actively *reduce* failure probability relative to the dataset baseline expectation. **Positive TreeSHAP values (red bars)** mean a sensor pushes failure probability *up*.")
        if fm and not pred.get("is_unknown_machine"):
            lines.append(
                f"- **Active Family Model (`{fam_key}`):** `{fm['classifier']}` (`{fm['feature_count']}` features, ROC-AUC `{fm['roc_auc']}`, PR-AUC `{fm['pr_auc']}`) + "
                f"`{fm['rul_regressor']}` (RUL R² `{fm['rul_r2']}`, MAE `{fm['rul_mae_hours']} hrs`), combined with ISO/OEM threshold overrides so critical limits are never missed."
            )
        if pred.get("assessment_label"):
            lines.append(f"- **Assessment Pipeline:** `{pred['assessment_label']}`.")
        sections.append("\n".join(lines))

    # 9. Priority Component Inspection
    if asks_component:
        comp_name = comp.get("name") or (guidance[0]["affected_component_name"] if guidance else "Primary Drive & Bearing Assembly")
        sections.append(
            f"**Priority Inspection Component:** **{comp_name}** (Confidence: `{(comp.get('confidence') or 'medium').upper()}`)\n"
            + (f"- First recommended action: {guidance[0]['how_to_overcome'][0]}" if guidance else "- No immediate subsystem distress detected.")
        )

    # 10. Safety / Lockout
    if asks_safety:
        safety = profile.get("safety_warnings") or [
            {"title": "Lockout / Tagout (LOTO)", "desc": "De-energize drive breakers and isolate fluid/pressure lines before physical inspection."},
            {"title": "Decision-Support Disclaimer", "desc": "Follow OEM manuals, plant SOPs, and qualified maintenance engineers."}
        ]
        s_lines = [f"- **{s.get('title', 'Safety')}:** {s.get('desc', '')}" if isinstance(s, dict) else f"- {s}" for s in safety[:4]]
        sections.append("**Safety & Lockout Precautions:**\n" + "\n".join(s_lines))

    # 11. Specs, Operating Principle, Sources
    if asks_specs and machine_def:
        ov = profile.get("overview_narrative", "")
        op_raw = profile.get("operating_principle", "")
        op = op_raw.get("mechanism", "") if isinstance(op_raw, dict) else str(op_raw)
        specs = (profile.get("technical_specifications") or [])[:5]
        spec_lines = "\n".join(f"- **{sp.get('parameter')}:** {sp.get('value')} {sp.get('unit', '')}".strip() for sp in specs)
        refs = (profile.get("references") or [])[:3]
        ref_lines = "\n".join(f"- {r.get('title')} ({r.get('url')})" for r in refs if r.get("url"))
        sections.append(
            f"**{m_name}** ({profile.get('subtype', '')})\n{ov}\n\n"
            f"**Operating Principle:** {op}\n\n"
            f"**Key Verified Specifications:**\n{spec_lines}"
            + (f"\n\n**Verified Sources:**\n{ref_lines}" if ref_lines else "")
        )

    # 12. Fallback executive summary if none of the specific intents fired
    if not sections:
        top3_sens = sorted(sensors, key=lambda x: abs(x.get("shapValue", x.get("deviation", 0))), reverse=True)[:4]
        sens_lines = [f"- **{s['label']}:** `{s['value']} {s.get('unit','')}` (`{(s.get('status') or 'normal').upper()}`)" for s in top3_sens]
        sections.append(
            f"**{m_name} Status Summary:** **{cond_status}** | Risk **`{risk_score}/100` (`{risk_level}`)** | "
            f"Health **`{health_score}%`** | Est. RUL: **{rul.get('remaining_display', 'N/A')}**\n\n"
            f"**Key Sensor Readings:**\n" + "\n".join(sens_lines)
        )
        if guidance:
            sections.append(f"**Top Risk Driver:** **{guidance[0]['label']}** — {guidance[0]['why_risky']} *Fix:* {guidance[0]['how_to_overcome'][0]}")
        sections.append("*Tip: Ask me \"What if vibration reaches 6.5?\" for a live simulation, or ask about project datasets & ML benchmarks!*")

    return {
        "answer": "\n\n".join(sections),
        "machine_name": m_name,
        "risk_score": risk_score,
        "risk_level": risk_level.lower(),
        "suggested_questions": [
            "Which parameters are risky and why?",
            "How do I overcome these risks step-by-step?",
            "Is it safe to keep running this machine?",
            "Why are TreeSHAP values negative?",
            "Compare all parameters and safety margins"
        ]
    }
