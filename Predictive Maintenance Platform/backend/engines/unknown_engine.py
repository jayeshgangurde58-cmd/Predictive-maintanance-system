"""unknown_engine.py — Explicit handling for unknown/uncataloged equipment IDs and arbitrary telemetry."""

from .base_engine import BaseEngine, get_risk_level

UNKNOWN_GENERIC_SCHEMA = [
    {"id": "vibration", "name": "Housing / Bearing Vibration", "unit": "mm/s", "type": "number", "normal_min": 0.0, "normal_max": 3.5, "warning_max": 5.5, "critical_max": 8.0},
    {"id": "temperature", "name": "Operating Temperature", "unit": "°C", "type": "number", "normal_min": 20.0, "normal_max": 85.0, "warning_max": 100.0, "critical_max": 120.0},
    {"id": "pressure", "name": "Process / Line Pressure", "unit": "bar", "type": "number", "normal_min": 1.0, "normal_max": 10.0, "warning_min": 0.4, "warning_max": 14.0, "critical_min": 0.1, "critical_max": 18.0},
    {"id": "current", "name": "Electrical / Drive Current", "unit": "A", "type": "number", "normal_min": 5.0, "normal_max": 150.0, "warning_max": 185.0, "critical_max": 220.0},
    {"id": "speed", "name": "Rotational Speed", "unit": "RPM", "type": "number", "normal_min": 500.0, "normal_max": 3000.0, "warning_max": 3400.0, "critical_max": 3800.0},
    {"id": "operating_hours", "name": "Cumulative Operating Hours", "unit": "hrs", "type": "number", "normal_min": 0.0, "normal_max": 10000.0, "warning_max": 15000.0, "critical_max": 20000.0},
]


def build_unknown_machine_profile(machine_id):
    return {
        "id": machine_id,
        "family": "unknown",
        "type": "unknown",
        "type_label": "Unknown / Uncataloged Equipment",
        "name": f"Unknown Machine ({machine_id})",
        "manufacturer": "Unknown Manufacturer",
        "model": machine_id,
        "is_unknown_machine": True,
        "unknown_notice": (
            f"Machine '{machine_id}' is not registered in SENTINEL's 40-model OEM catalog or 8 trained ML families. "
            "Exact OEM specifications, calibrated ML probability, and verified overhaul RUL limits are unavailable."
        ),
        "description": "Unregistered machine ID. Generic condition-screening fields shown for exploratory telemetry evaluation only.",
        "assessment_method": "unknown_machine_screening",
        "assessment_label": "Unknown Machine — Unverified Generic Screening",
        "sensor_schema": UNKNOWN_GENERIC_SCHEMA,
        "components": [
            {"id": "bearing_de", "name": "Unverified Mechanical / Bearing Assembly", "description": "Generic rotating or structural load assembly"},
            {"id": "casing", "name": "Unverified Enclosure / Thermal Frame", "description": "Generic equipment housing and cooling interface"},
        ],
        "diagnostic_rules": [],
    }


class UnknownMachineEngine(BaseEngine):
    def __init__(self, machine_id):
        super().__init__(build_unknown_machine_profile(machine_id))
        self.requested_id = machine_id

    def predict(self, values):
        # Accept any generic or arbitrary numeric parameters supplied
        schema_map = {s["id"]: s for s in UNKNOWN_GENERIC_SCHEMA}
        dynamic_schemas = list(UNKNOWN_GENERIC_SCHEMA)
        for k, v in (values or {}).items():
            if k not in schema_map and isinstance(v, (int, float)):
                dynamic_schemas.append({
                    "id": k,
                    "name": k.replace("_", " ").title(),
                    "unit": "",
                    "type": "number",
                    "normal_min": 0.0,
                    "normal_max": max(100.0, abs(float(v)) * 1.25 if float(v) > 100 else 100.0),
                })

        sensor_states = self.evaluate_sensors(values, dynamic_schemas)
        risk_score = self.compute_risk_score(sensor_states)
        health_score = max(0, round(100 - risk_score))
        guidance_list = self.build_risk_guidance(sensor_states)
        ood_warnings = self.detect_ood_sensors(values, dynamic_schemas)

        return {
            "machine_id": self.requested_id,
            "machine_type": "unknown",
            "machine_name": f"Unknown Machine ({self.requested_id})",
            "is_unknown_machine": True,
            "unknown_notice": (
                f"Unknown Machine Data: '{self.requested_id}' does not match any verified OEM model or trained ML family in SENTINEL. "
                "No ML failure classifier or OEM overhaul RUL baseline applies; values below reflect generic heuristic bounds only."
            ),
            "ood_warnings": ood_warnings,
            "assessment_method": "unknown_machine_screening",
            "assessment_label": "Unknown Machine — Unverified Generic Screening",
            "parameters_evaluated": len(sensor_states),
            "health_score": health_score,
            "risk_score": round(risk_score),
            "risk_level": get_risk_level(risk_score),
            "condition_status": f"Unknown Equipment ({get_risk_level(risk_score).upper()} Generic Screening)",
            "condition_summary": (
                f"Evaluated {len(sensor_states)} input channels using generic heuristic limits because '{self.requested_id}' is not in the verified OEM catalog."
            ),
            "rul": {
                "remaining_hours": None,
                "remaining_days": None,
                "remaining_shifts": None,
                "remaining_display": "Unavailable (Unknown Machine Model)",
                "status": "OEM Overhaul Horizon Unknown",
                "service_life_used_pct": None,
                "nominal_overhaul_hours": None,
                "basis": "Cannot compute OEM Remaining Useful Life for an uncataloged machine type without nominal duty baseline."
            },
            "top_factors": [s for s in sensor_states if s["deviation"] > 0][:5],
            "sensor_analysis": sensor_states,
            "parameter_risk_guidance": guidance_list,
            "predicted_component": {
                "id": "unknown",
                "name": "Unverified Assembly (Unknown Machine)",
                "confidence": "low"
            },
            "predicted_failure_mode": (
                f"Generic Threshold Anomaly ({guidance_list[0]['label']})"
                if guidance_list else "Unknown Machine — No Generic Limit Breached"
            ),
            "causes": (
                [f"{g['label']}: {g['why_risky']}" for g in guidance_list]
                if guidance_list else ["Machine model is unknown; generic heuristic thresholds were not breached."]
            ),
            "consequences": [
                "Exact failure physics cannot be verified until equipment type is matched to an OEM datasheet."
            ],
            "recommendations": [
                {"priority": "MEDIUM", "action": f"Identify OEM manufacturer/family for '{self.requested_id}' and map to a verified SENTINEL catalog family before trusting risk limits."},
                *([{"priority": "HIGH", "action": step} for g in guidance_list for step in g["how_to_overcome"][:1]])
            ]
        }
