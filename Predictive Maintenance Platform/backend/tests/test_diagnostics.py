import json
import os
from server import app

app.config['TESTING'] = True

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
cat_path = os.path.join(BASE_DIR, 'equipment_data', 'catalog', 'machines.json')

with open(cat_path, 'r', encoding='utf-8') as f:
    catalog = json.load(f)


def run_test(machine_id, values, expected_risk, expected_comp):
    with app.test_client() as client:
        rv = client.post('/api/predict', json={
            "machine_id": machine_id,
            "values": values
        })
        assert rv.status_code == 200
        data = json.loads(rv.data)
        if expected_risk:
            assert data['risk_level'] == expected_risk, f"Expected {expected_risk}, got {data['risk_level']}"
        if expected_comp:
            comp_id = data.get('predicted_component', {}).get('id')
            assert comp_id == expected_comp, f"Expected comp {expected_comp}, got {comp_id}"
            m_rec = next(m for m in catalog['machines'] if m['id'] == machine_id)
            comp_ids = {c['id'] for c in m_rec['components']}
            assert comp_id in comp_ids, f"Component {comp_id} missing from catalog components for {machine_id}"


def test_prediction_mapping():
    pump = next(m for m in catalog['machines'] if m['family'] == 'centrifugal_pump')['id']
    motor = next(m for m in catalog['machines'] if m['family'] == 'induction_motor')['id']

    run_test(pump, {
        "suction_pressure": 1.0, "discharge_pressure": 6.0, "vibration": 2.0, "bearing_temp": 50
    }, "low", None)

    run_test(pump, {
        "suction_pressure": 0.2, "discharge_pressure": 6.0, "vibration": 8.0, "bearing_temp": 50
    }, None, "impeller")

    run_test(motor, {
        "vibration": 1.0, "stator_temp": 80, "current": 50
    }, "low", None)

    run_test(motor, {
        "vibration": 6.0, "stator_temp": 80, "current": 50
    }, None, "bearing_de")


if __name__ == '__main__':
    test_prediction_mapping()
    print("Prediction tests passed!")
