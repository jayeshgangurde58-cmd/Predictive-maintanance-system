"""validate_equipment_data.py — Integrity validator for catalog and equipment knowledge profiles."""

import json
import os
import sys

EQUIPMENT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(EQUIPMENT_DIR)
CATALOG_PATH = os.path.join(EQUIPMENT_DIR, "catalog", "machines.json")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")

if EQUIPMENT_DIR not in sys.path:
    sys.path.insert(0, EQUIPMENT_DIR)

from equipment_knowledge import enrich_machine_profile


def validate():
    with open(CATALOG_PATH, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    machines = catalog.get("machines", [])
    assert len(machines) == 40, f"Expected 40 machines, got {len(machines)}"

    images_seen = {}
    errors = []

    for m in machines:
        mid = m["id"]
        rel_img = m.get("image", "").lstrip("./")
        img_path = os.path.join(FRONTEND_DIR, rel_img.replace("/", os.sep))
        if not os.path.isfile(img_path):
            errors.append(f"[{mid}] Missing photograph: {img_path}")
        if rel_img in images_seen:
            errors.append(f"[{mid}] Duplicate photograph shared with {images_seen[rel_img]}: {rel_img}")
        images_seen[rel_img] = mid

        sensors = m.get("sensor_schema", [])
        if len(sensors) < 8:
            errors.append(f"[{mid}] Sensor schema too small ({len(sensors)} parameters)")

        enriched = enrich_machine_profile(m)

        for required_key in [
            "subtype", "manufacturer_country", "record_type", "image_caption",
            "overview_narrative", "operating_principle", "technical_specifications",
            "major_components", "operating_conditions", "condition_monitoring_parameters",
            "common_faults", "normal_operation_reference", "maintenance_focus",
            "dataset_coverage", "ml_coverage", "prediction_readiness",
            "safety_warnings", "references",
        ]:
            val = enriched.get(required_key)
            if not val:
                errors.append(f"[{mid}] Empty profile section: {required_key}")

        refs = enriched.get("references", [])
        if not refs or any(not r.get("url") for r in refs):
            errors.append(f"[{mid}] Missing or incomplete source URL in references")

    if errors:
        print("VALIDATION FAILED:")
        for err in errors:
            print(" -", err)
        return 1

    print(f"Equipment catalog & profile validation passed: {len(machines)}/{len(machines)} models verified.")
    return 0


if __name__ == "__main__":
    sys.exit(validate())
