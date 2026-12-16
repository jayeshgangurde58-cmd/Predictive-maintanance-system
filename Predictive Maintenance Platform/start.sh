#!/bin/bash
set -e
echo "============================================================"
echo "  SENTINEL PdM — Predictive Maintenance Platform"
echo "============================================================"
echo

cd "$(dirname "$0")/backend"

if [ ! -d .venv ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

source .venv/bin/activate

echo "Installing dependencies..."
pip install -r requirements.txt -q

if [ ! -f ../ml_pipeline/artifacts/model_gradient_boosting.joblib ]; then
    echo
    echo "Training AI4I ML models..."
    python ../ml_pipeline/train_ai4i_models.py
fi

if [ ! -f ../ml_pipeline/artifacts/fleet_failure_model.joblib ]; then
    echo
    echo "Training Fleet Classifier and RUL Regressor..."
    python ../ml_pipeline/train_fleet_models.py
fi

if [ ! -f ../ml_pipeline/artifacts/family_models_metrics.json ]; then
    echo
    echo "Training Per-Family ML Classifiers and RUL Regressors..."
    python ../ml_pipeline/train_family_models.py
fi

echo
echo "Starting server..."
echo "Open http://localhost:5000 in your browser"
echo
python server.py
