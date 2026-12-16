@echo off
echo ============================================================
echo   SENTINEL PdM — Predictive Maintenance Platform
echo ============================================================
echo.

cd /d "%~dp0backend"

if not exist .venv (
    echo Creating virtual environment...
    python -m venv --system-site-packages .venv
)

call .venv\Scripts\activate.bat

echo Installing dependencies...
pip install -r requirements.txt -q

if not exist ..\ml_pipeline\artifacts\model_gradient_boosting.joblib (
    echo.
    echo Training AI4I ML models...
    python ..\ml_pipeline\train_ai4i_models.py
)

if not exist ..\ml_pipeline\artifacts\fleet_failure_model.joblib (
    echo.
    echo Training Fleet Classifier and RUL Regressor...
    python ..\ml_pipeline\train_fleet_models.py
)

if not exist ..\ml_pipeline\artifacts\family_models_metrics.json (
    echo.
    echo Training Per-Family ML Classifiers and RUL Regressors...
    python ..\ml_pipeline\train_family_models.py
)

echo.
echo Starting server...
echo Open http://localhost:5000 in your browser
echo.
python server.py

