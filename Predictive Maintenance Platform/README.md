# SENTINEL PdM — Predictive Maintenance Platform

Industrial equipment condition monitoring, fault diagnosis, and Remaining Useful Life (RUL) analytics platform covering **40 OEM industrial machine models** across **8 equipment families**, combining machine-specific multi-parameter telemetry (**11–13 parameters per model**) calibrated against **UCI AI4I 2020**, **UCI MetroPT-3 (ID 791)**, and **Kaggle / Mendeley / Hugging Face** benchmarks with supervised ML, **TreeSHAP** explainability, interactive **Ask AI** Q&A, and explicit **Unknown Machine / OOD** screening.

---

## Project Architecture (4-Member Team Ownership)

The codebase is organized into four self-contained top-level modules so each team member can own, present, and maintain one core subsystem:

| Module | Owner | Scope & Responsibilities | Key Files |
|---|---|---|---|
| **`frontend/`** | Member 1 | Web UI, industrial telemetry profiler, SVG diagnostic visualizations (gauges, bullet operating-band plots, TreeSHAP diverging charts), machine profile pages, and floating AI assistant widget | `index.html`, `profile.html`, `predict.html`, `upload.html`, `analysis.html`, `results.html`, `machine.html`, `model-performance.html`, `history.html`, `js/`, `css/`, `assets/` |
| **`backend/`** | Member 2 | Flask REST API (`server.py`), physics + ML diagnostic engines (`engines/`), `UnknownMachineEngine` & OOD handling, grounded `chat_assistant.py`, MetroPT-3 / CSV ingestion, and `pytest` suite | `server.py`, `chat_assistant.py`, `engines/*.py`, `tests/test_api.py`, `tests/test_diagnostics.py`, `requirements.txt` |
| **`ml_pipeline/`** | Member 3 | Dataset acquisition, preprocessing pipelines, AI4I 2020 4-model comparison, 13-feature Fleet 4-model benchmark + RUL regressor, and per-family ML classifiers + RUL regressors across all 8 equipment families | `fetch_dataset.py`, `train_ai4i_models.py`, `train_fleet_models.py`, `train_family_models.py`, `data/ai4i2020.csv`, `artifacts/*.joblib`, `artifacts/*.json` |
| **`equipment_data/`** | Member 4 | Curated 40-model OEM catalog builder (`8 families × 5 real models`), verified specs, safety/maintenance knowledge base, fault references, and catalog integrity validation | `build_catalog.py`, `equipment_knowledge.py`, `validate_equipment_data.py`, `catalog/machines.json`, `reference/fault_modes_reference.json` |

---

## Folder Tree

```text
Predictive Maintenance Platform/
├── frontend/                      # [Member 1] UI, Charts, Chatbot & Static Assets
│   ├── *.html                     # 9 application views (Catalog, Profile, Predict, Bulk Upload, Results, Diagnostic, Models, History)
│   ├── css/                       # Design system & responsive styles
│   ├── js/                        # API client, interactive SVG charts, telemetry CSV profiler, floating AI chatbot, store
│   └── assets/
│       ├── config/                # machine-profiles.json
│       ├── data/                  # fleet-telemetry-1000.csv (13-feature bulk benchmark dataset)
│       └── images/machines/       # 40 verified OEM machine photographs
│
├── backend/                       # [Member 2] Flask API, Diagnostic Engines & Chatbot
│   ├── server.py                  # REST API, MetroPT-3 & unknown CSV ingestion (:5000)
│   ├── chat_assistant.py          # Grounded Q&A & live what-if simulation assistant
│   ├── engines/                   # base, pump, motor, compressor, gearbox, cnc, and unknown engines
│   ├── tests/                     # pytest API & diagnostic engine suite
│   └── requirements.txt           # Python dependencies
│
├── ml_pipeline/                   # [Member 3] Training & Evaluation Pipeline
│   ├── fetch_dataset.py           # UCI AI4I 2020 dataset downloader
│   ├── train_ai4i_models.py       # 4-model AI4I pipeline (selected by PR-AUC)
│   ├── train_fleet_models.py      # 13-feature 4-model fleet benchmark + RUL regressor
│   ├── train_family_models.py     # Per-family XGBoost/GB/RF classifier + RUL regressor across all 8 families
│   ├── data/                      # ai4i2020.csv
│   └── artifacts/                 # *.joblib models, preprocessors & evaluation metrics JSON
│
├── equipment_data/                # [Member 4] OEM Catalog & Engineering Knowledge
│   ├── build_catalog.py           # Builds 40 real OEM machine schemas (11–13 params) & specs
│   ├── equipment_knowledge.py     # Operating principles, faults, limits, ML coverage & sources
│   ├── validate_equipment_data.py # Automated integrity verifier for all 40 profiles
│   ├── catalog/machines.json      # Compiled catalog consumed by backend & frontend
│   └── reference/                 # fault_modes_reference.json
│
├── start.bat                      # Windows one-click setup & launch
└── start.sh                       # Linux/macOS setup & launch
```

---

## Quick Start

### Windows
```bat
start.bat
```

### Linux / macOS
```bash
chmod +x start.sh
./start.sh
```

Open `http://localhost:5000` in your browser.

---

## Verification & Testing

Run automated backend & diagnostic tests:
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest
```

Validate all 40 machine catalog schemas, photographs, and engineering profiles:
```bash
.\.venv\Scripts\python.exe ..\equipment_data\validate_equipment_data.py
```

---

## Risk Policy & Engineering Disclaimer
- Failure Risk Scores (`0–100`) map to operational triage bands: **LOW (< 20)**, **MEDIUM (20–45)**, **HIGH (45–75)**, and **CRITICAL (≥ 75)**.
- Machine information and predictive results are decision-support references. Follow manufacturer documentation, plant procedures, applicable standards, and qualified maintenance personnel.
