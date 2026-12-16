import os
import joblib
import pandas as pd
import numpy as np
import shap
from .base_engine import BaseEngine, get_risk_level, compute_condition_and_rul, get_sensor_guidance, _get_family_ml

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_DIR = os.path.dirname(BASE_DIR)
ML_DIR = os.path.join(ROOT_DIR, 'ml_pipeline', 'artifacts')

SENSOR_TO_FEATURE = {
    'air_temperature': 'Air temperature [K]',
    'process_temperature': 'Process temperature [K]',
    'rotational_speed': 'Rotational speed [rpm]',
    'torque': 'Torque [Nm]',
    'tool_wear': 'Tool wear [min]'
}

FACTOR_MAPPING = {
    'Torque [Nm]': {'label': 'Spindle Cutting Torque', 'interpretation': 'Elevated Mechanical Cutting Load / Overstrain (OSF)', 'area': 'drive_motor', 'area_label': 'Spindle & Drive Motor'},
    'Rotational speed [rpm]': {'label': 'Spindle Speed', 'interpretation': 'High-RPM Spindle Power / Vibration Stress (PWF)', 'area': 'spindle', 'area_label': 'Main Cartridge Spindle'},
    'Tool wear [min]': {'label': 'Tool Wear Time', 'interpretation': 'Cutting Insert Edge Degradation (TWF)', 'area': 'tool_holder', 'area_label': 'Tool Holder & Insert'},
    'Air temperature [K]': {'label': 'Ambient Air Temp', 'interpretation': 'Thermal Heat Dissipation Stress (HDF)', 'area': 'coolant_system', 'area_label': 'Coolant & Enclosure'},
    'Process temperature [K]': {'label': 'Process Temp', 'interpretation': 'Cutting Zone Heat Dissipation Stress (HDF)', 'area': 'drive_motor', 'area_label': 'Spindle Thermal Envelope'}
}


class CNCEngine(BaseEngine):
    def __init__(self, machine_def):
        super().__init__(machine_def)
        self.preprocessor = None
        self.model = None
        self._load_ml_artifacts()

    def _load_ml_artifacts(self):
        try:
            self.preprocessor = joblib.load(os.path.join(ML_DIR, 'preprocessor_cnc.joblib'))
            self.model = joblib.load(os.path.join(ML_DIR, 'model_gradient_boosting.joblib'))
        except Exception as e:
            print(f"Error loading ML artifacts in CNCEngine: {e}")

    def get_explainer(self, model, X_transformed):
        try:
            return shap.TreeExplainer(model)
        except Exception:
            masker = shap.maskers.Independent(X_transformed)
            return shap.LinearExplainer(model, masker)

    def predict(self, values):
        if not self.model or not self.preprocessor:
            return super().predict(values)

        feature_vals = {}
        for sensor_id, feat_name in SENSOR_TO_FEATURE.items():
            feature_vals[feat_name] = float(values.get(sensor_id, 0.0))

        df_features = pd.DataFrame([feature_vals])
        X_transformed = self.preprocessor.transform(df_features)
        prob = float(self.model.predict_proba(X_transformed)[0, 1])

        try:
            explainer = self.get_explainer(self.model, X_transformed)
            shap_values = explainer.shap_values(X_transformed)
            if isinstance(shap_values, list):
                shap_values = shap_values[1]
            s_vals = shap_values[0]
        except Exception as e:
            print(f"SHAP Error: {e}")
            s_vals = np.zeros(len(SENSOR_TO_FEATURE))

        shap_by_sensor = {
            next(k for k, v in SENSOR_TO_FEATURE.items() if v == col): float(s_vals[i])
            for i, col in enumerate(df_features.columns)
        }

        # Evaluate ALL 10 CNC parameters against OEM thresholds using uniform BaseEngine rules
        all_sensor_states = self.evaluate_sensors(values, self.machine_def.get('sensor_schema', []))
        for st in all_sensor_states:
            sid = st['sensor']
            if sid in shap_by_sensor:
                sv = shap_by_sensor[sid]
                st['shapValue'] = sv
                st['contribution'] = abs(sv)
                if sv > 0.35 and st['status'] == 'normal':
                    st['status'] = 'warning'
                    st['deviation'] = max(st['deviation'], 0.52)

        all_sensor_states = sorted(
            all_sensor_states,
            key=lambda x: (2 if x['status'] == 'critical' else 1 if x['status'] == 'warning' else 0, x['deviation'], x.get('contribution', 0.0)),
            reverse=True
        )

        # Combine ML failure probability with physical OEM threshold risk so severe threshold breaches are never under-scored
        sensor_risk = self.compute_risk_score(all_sensor_states)
        ml_risk = round(prob * 100.0, 1)
        risk_score = round(min(100.0, max(ml_risk, sensor_risk)), 1)
        health_score = max(0, round(100.0 - risk_score))

        # Top driver selection
        guidance_list = self.build_risk_guidance(all_sensor_states)
        crit_or_warn = [s for s in all_sensor_states if s['status'] in ('critical', 'warning')]

        if crit_or_warn and sensor_risk >= ml_risk:
            worst = crit_or_warn[0]
            top_guide = guidance_list[0] if guidance_list else get_sensor_guidance(worst, self.machine_def)
            comp_id = top_guide['affected_component_id']
            comp_name = top_guide['affected_component_name']
            failure_mode = FACTOR_MAPPING.get(SENSOR_TO_FEATURE.get(worst['sensor'], ''), {}).get(
                'interpretation',
                f"Abnormal {worst['label']} ({worst['status'].upper()})"
            )
        else:
            ml_factors = [s for s in all_sensor_states if 'contribution' in s]
            top_ml = max(ml_factors, key=lambda x: x['contribution']) if ml_factors else all_sensor_states[0]
            feat_name = SENSOR_TO_FEATURE.get(top_ml['sensor'], 'Torque [Nm]')
            comp_id = FACTOR_MAPPING[feat_name]['area']
            comp = next((c for c in self.machine_def['components'] if c['id'] == comp_id), {})
            comp_name = comp.get('name', FACTOR_MAPPING[feat_name]['area_label'])
            failure_mode = FACTOR_MAPPING[feat_name]['interpretation'] if risk_score >= 20 else "Normal Operation"

        cond_rul = compute_condition_and_rul("cnc_milling", risk_score, all_sensor_states, values)
        _, fam_rul_reg = _get_family_ml("cnc_milling")
        if fam_rul_reg is not None:
            try:
                schemas = self.machine_def.get('sensor_schema', [])
                fcols = [s['id'] for s in schemas]
                frow = {
                    s['id']: float(values.get(s['id'], (float(s.get('normal_min', 0)) + float(s.get('normal_max', 100))) / 2.0))
                    for s in schemas
                }
                ml_rul_val = float(max(4.0, fam_rul_reg.predict(pd.DataFrame([frow], columns=fcols))[0]))
                rule_rul = cond_rul["rul"]["remaining_hours"]
                crit_cnt = sum(1 for s in all_sensor_states if s.get('status') == 'critical')
                blended_rul = int(round(min(rule_rul, ml_rul_val))) if crit_cnt > 0 else int(round(max(12.0, 0.55 * ml_rul_val + 0.45 * rule_rul)))
                cond_rul["rul"]["remaining_hours"] = blended_rul
                cond_rul["rul"]["remaining_days"] = round(blended_rul / 24.0, 1)
                cond_rul["rul"]["remaining_shifts"] = round(blended_rul / 8.0, 1)
                cond_rul["rul"]["basis"] += " Blended with 11-parameter CNC ML RUL regressor."
            except Exception as re_err:
                print(f"CNC RUL regressor warning: {re_err}")

        if risk_score >= 20:
            causes = [f"{g['label']} ({g['value']} {g['unit']} vs {g['normal_range']}): {g['why_risky']}" for g in guidance_list]
            if not causes:
                ml_top = max([s for s in all_sensor_states if 'contribution' in s], key=lambda x: x['contribution'])
                causes = [f"TreeSHAP ML attribution flagged combined stress on {ml_top['label']} ({ml_top['value']} {ml_top['unit']})."]
            consequences = [g['machine_causes'] for g in guidance_list] or ["Tool breakage, degraded surface finish, or spindle thermal overload."]
            recommendations = [
                {"priority": "HIGH" if g['status'] == 'critical' else "MEDIUM", "action": step}
                for g in guidance_list for step in g['how_to_overcome'][:2]
            ] or [{"priority": "HIGH", "action": f"Inspect {comp_name}, verify coolant pressure, and replace worn cutting tool."}]
        else:
            causes = ["AI4I ML classifier & all 10 CNC sensors are within safe machining tolerances."]
            consequences = ["No abnormal cutting overload, thermal drift, or spindle degradation expected."]
            recommendations = [
                {"priority": "LOW", "action": "Continue scheduled machining cycle and monitor cutting tool wear timer."},
                {"priority": "LOW", "action": "Maintain coolant concentration and spindle chiller setpoint."}
            ]

        ood_warnings = self.detect_ood_sensors(values, self.machine_def.get('sensor_schema', []))

        return {
            "machine_id": self.machine_def['id'],
            "machine_type": self.machine_def['type'],
            "machine_name": self.machine_def['name'],
            "is_unknown_machine": bool(self.machine_def.get('_family_fallback', False)),
            "unknown_notice": (
                f"Machine ID '{self.machine_def.get('_requested_id', self.machine_def['id'])}' is not an exact catalog SKU; evaluated using CNC milling family baseline."
                if self.machine_def.get('_family_fallback') else None
            ),
            "ood_warnings": ood_warnings,
            "assessment_method": self.machine_def['assessment_method'],
            "assessment_label": self.machine_def['assessment_label'],
            "parameters_evaluated": len(all_sensor_states),
            "health_score": health_score,
            "risk_score": round(risk_score),
            "risk_level": get_risk_level(risk_score),
            "condition_status": cond_rul["condition_status"],
            "condition_summary": cond_rul["condition_summary"],
            "rul": cond_rul["rul"],
            "top_factors": all_sensor_states[:5],
            "sensor_analysis": all_sensor_states,
            "parameter_risk_guidance": guidance_list,
            "predicted_component": {
                "id": comp_id,
                "name": comp_name,
                "confidence": "high" if risk_score >= 60 else "medium"
            },
            "predicted_failure_mode": failure_mode,
            "causes": causes,
            "consequences": consequences,
            "recommendations": recommendations
        }
