# Asset & Dataset Attributions

## Equipment Photographs (`frontend/assets/images/machines/*.png`)
Each of the 40 catalog models includes an OEM / authorized product photograph stored locally for reliable offline serving, with image provenance, caption, and source URL metadata recorded inside `equipment_data/catalog/machines.json` and `equipment_data/equipment_knowledge.py`.

## Benchmark Dataset (`ml_pipeline/data/ai4i2020.csv`)
- **Dataset**: UCI AI4I 2020 Predictive Maintenance Dataset (Dataset ID 601)
- **Source**: https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset
- **License**: CC BY 4.0

## Fleet Telemetry Sample (`frontend/assets/data/fleet-telemetry-1000.csv`)
- **Generator**: `ml_pipeline/train_fleet_models.py` (13 multi-family condition parameters and Remaining Useful Life benchmark records).
