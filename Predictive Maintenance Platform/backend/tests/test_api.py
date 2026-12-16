import pytest
from server import app
import json

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_health(client):
    rv = client.get('/api/health')
    assert rv.status_code == 200
    assert json.loads(rv.data)['status'] == 'ok'

def test_get_machines(client):
    rv = client.get('/api/machines')
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert 'machines' in data
    assert len(data['machines']) >= 30

def test_search_machines(client):
    rv = client.get('/api/machines/search?q=pump')
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert 'machines' in data
    assert any('pump' in m['type'].lower() or 'pump' in m['name'].lower() for m in data['machines'])

def test_get_machine(client):
    rv = client.get('/api/machines/motor-001')
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert data['id'] == 'motor-001'

def test_predict_pump_normal(client):
    rv = client.post('/api/predict', json={
        "machine_id": "pump-001",
        "values": {
            "suction_pressure": 1.0,
            "discharge_pressure": 5.0,
            "flow_rate": 380,
            "vibration_de": 2.0,
            "vibration_nde": 2.0,
            "bearing_temp_de": 50,
            "bearing_temp_nde": 50,
            "motor_current": 150,
            "speed": 1450
        }
    })
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert data['risk_level'] == 'low'

def test_predict_pump_cavitation(client):
    rv = client.post('/api/predict', json={
        "machine_id": "pump-001",
        "values": {
            "suction_pressure": 0.2, # below warning
            "discharge_pressure": 5.0,
            "flow_rate": 380,
            "vibration_de": 8.0, # above warning
            "vibration_nde": 2.0,
            "bearing_temp_de": 50,
            "bearing_temp_nde": 50,
            "motor_current": 150,
            "speed": 1450
        }
    })
    assert rv.status_code == 200
    data = json.loads(rv.data)
    # the exact output depends on what rules were set in machines.json. 
    # But it should be at least medium/high risk
    assert data['risk_level'] in ['medium', 'high', 'critical']
    
def test_predict_cnc(client):
    rv = client.post('/api/predict', json={
        "machine_id": "cnc-001",
        "values": {
            "air_temperature": 300,
            "process_temperature": 310,
            "rotational_speed": 1500,
            "torque": 40,
            "tool_wear": 100
        }
    })
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert data['assessment_method'] == 'ml_prediction'

def test_predict_cnc_critical_and_guidance(client):
    rv = client.post('/api/predict', json={
        "machine_id": "cnc-milling-001",
        "values": {
            "air_temperature": 310,
            "process_temperature": 322,
            "rotational_speed": 1800,
            "torque": 78,
            "tool_wear": 245,
            "spindle_vibration": 5.6,
            "spindle_bearing_temp": 78,
            "coolant_pressure": 0.9,
            "axis_servo_load_pct": 95,
            "operating_hours": 15000
        }
    })
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert data['risk_level'] == 'critical'
    assert data['risk_score'] >= 75
    assert len(data.get('parameter_risk_guidance', [])) >= 3
    first = data['parameter_risk_guidance'][0]
    assert first['why_risky']
    assert first['machine_causes']
    assert len(first['how_to_overcome']) >= 1

def test_prediction_chatbot(client):
    pred_resp = client.post('/api/predict', json={
        "machine_id": "centrifugal-pump-001",
        "values": {
            "suction_pressure": 0.05,
            "discharge_pressure": 6.0,
            "flow_rate": 250,
            "vibration": 9.5,
            "vibration_nde": 2.0,
            "bearing_temp": 55,
            "bearing_temp_nde": 52,
            "seal_temp": 45,
            "motor_current": 110,
            "speed": 1450,
            "operating_hours": 8000
        }
    }).get_json()
    assert pred_resp['risk_level'] in ('high', 'critical')
    assert pred_resp.get('predicted_component')

    for q in [
        "Which parameters are risky and why?",
        "How do I overcome these risks?",
        "What damage will this cause to the machine?",
        "How long can it run?",
        "Why is suction pressure risky?",
        "What safety precautions should I follow?",
        "Show machine specifications and operating principle.",
        "Why are TreeSHAP values negative?",
        "Is it safe to keep running this machine?",
        "Compare all parameters and safety margins",
        "What happens if suction pressure rises to 1.2?"
    ]:
        chat_rv = client.post('/api/chat', json={
            "machine_id": "centrifugal-pump-001",
            "question": q,
            "prediction": pred_resp
        })
        assert chat_rv.status_code == 200
        chat_data = json.loads(chat_rv.data)
        assert len(chat_data['answer']) > 30

    # Verify strict anti-hallucination refusal on unrecorded commercial/off-topic query
    refuse_rv = client.post('/api/chat', json={
        "machine_id": "centrifugal-pump-001",
        "question": "What is the price in dollars to buy spare seal?",
        "prediction": pred_resp
    })
    assert refuse_rv.status_code == 200
    assert "do not guess" in json.loads(refuse_rv.data)['answer'].lower()

def test_unknown_machine_prediction_and_ood(client):
    rv_prof = client.get('/api/machines/hydraulic-crusher-999')
    assert rv_prof.status_code == 200
    prof = json.loads(rv_prof.data)
    assert prof['is_unknown_machine'] is True
    assert 'hydraulic-crusher-999' in prof['unknown_notice']

    rv_pred = client.post('/api/predict', json={
        "machine_id": "hydraulic-crusher-999",
        "values": {"vibration": 25.0, "temperature": 60.0, "pressure": 5.0, "current": 45.0, "speed": 1200.0, "operating_hours": 1500.0}
    })
    assert rv_pred.status_code == 200
    data = json.loads(rv_pred.data)
    assert data['is_unknown_machine'] is True
    assert data['assessment_method'] == 'unknown_machine_screening'
    assert data['risk_level'] == 'critical'
    assert len(data.get('ood_warnings', [])) >= 1

def test_bulk_unknown_machine_and_ood_csv(client):
    import io
    csv_text = (
        "UDI,Machine_Family,Age_Days,Operating_Hours,Power_kW,Load_Percent,"
        "Sensor_Vibration_mm_s,Sensor_Temperature_C,Ambient_Temp_C,"
        "Sensor_Pressure_bar,Sensor_Current_A,Sensor_Speed_RPM,Oil_Condition_Index,Acoustic_dB,Custom_Mystery_Sensor\n"
        "1,Unknown Crusher Unit,400,4800,75,85,45.0,95,30,6.0,110,1480,72,78,99.9\n"
    ).encode('utf-8')
    rv = client.post('/api/analyze', data={'file': (io.BytesIO(csv_text), 'unknown_test.csv')}, content_type='multipart/form-data')
    assert rv.status_code == 200
    data = json.loads(rv.data)
    assert data['summary']['unknownMachineCount'] == 1
    assert data['summary']['oodRecordCount'] == 1
    assert 'Unknown Crusher Unit' in data['unknownMachineTypes']
    assert 'Custom_Mystery_Sensor' in data['unrecognizedColumns']
    assert data['records'][0]['isUnknownMachine'] is True
    assert data['records'][0]['isOOD'] is True

def test_bulk_metropt3_and_unknown_schema_csv(client):
    import io
    # 1. MetroPT-3 raw CSV schema auto-mapping
    metro_csv = (
        "timestamp,TP2,TP3,H1,DV_pressure,Reservoirs,Oil_temperature,Motor_current\n"
        "2020-02-01 00:00:00,8.2,8.1,0.0,0.0,8.1,68.5,5.4\n"
        "2020-02-01 00:01:00,9.4,9.1,0.0,2.4,6.2,94.0,8.9\n"
    ).encode('utf-8')
    rv_m = client.post('/api/analyze', data={'file': (io.BytesIO(metro_csv), 'metropt3_sample.csv')}, content_type='multipart/form-data')
    assert rv_m.status_code == 200
    dm = json.loads(rv_m.data)
    assert 'MetroPT-3' in dm['detectedSchema']
    assert dm['summary']['analysed'] == 2

    # 2. Unknown / Uncataloged machine schema CSV fallback
    unk_csv = (
        "Equipment_ID,Equipment_Type,Jaw_Vibration_mm_s,Bearing_Temp_C,Line_Pressure_bar\n"
        "ROCK-01,Jaw Crusher Unit,9.8,115.0,16.5\n"
    ).encode('utf-8')
    rv_u = client.post('/api/analyze', data={'file': (io.BytesIO(unk_csv), 'crusher_telemetry.csv')}, content_type='multipart/form-data')
    assert rv_u.status_code == 200
    du = json.loads(rv_u.data)
    assert du['summary']['unknownMachineCount'] == 1
    assert du['summary']['unknownSchemaDetected'] is True
    assert du['records'][0]['isUnknownMachine'] is True
    assert du['records'][0]['rulHours'] is None
    assert 'Jaw Crusher Unit' in du['unknownMachineTypes']

def test_chatbot_project_and_unknown_machine_qa(client):
    # 1. Project architecture, datasets (MetroPT-3/AI4I/Kaggle), benchmarks, and catalog queries with NO active prediction
    for q, expected_sub in [
        ("What is SENTINEL PdM and its 4 module architecture?", "equipment_data/"),
        ("Which datasets like MetroPT-3 and AI4I 2020 are used?", "metropt-3"),
        ("Compare XGBoost, Random Forest, and HistGradientBoosting PR-AUC benchmarks", "pr-auc"),
        ("Show all 8 supported machine families in the catalog", "40"),
        ("How are unknown machines and OOD data handled?", "unknownmachineengine"),
        ("Tell me about Kirloskar pump", "kirloskar"),
    ]:
        rv = client.post('/api/chat', json={"machine_id": "", "question": q, "prediction": {}})
        assert rv.status_code == 200
        ans = json.loads(rv.data)['answer'].lower()
        assert expected_sub in ans, f"Missing '{expected_sub}' in reply for '{q}': {ans}"

    # 2. Unknown machine RUL + what-if simulation + MetroPT-3 reservoir synonym (no None:, formatting crash)
    pred_unk = json.loads(client.post('/api/predict', json={
        "machine_id": "hydraulic-crusher-999",
        "values": {"vibration": 9.2, "temperature": 85.0, "pressure": 6.0}
    }).data)
    rv_rul = client.post('/api/chat', json={"machine_id": "hydraulic-crusher-999", "question": "How long can this machine run (RUL)?", "prediction": pred_unk})
    assert rv_rul.status_code == 200
    assert "unavailable" in json.loads(rv_rul.data)['answer'].lower()

    rv_sim = client.post('/api/chat', json={"machine_id": "hydraulic-crusher-999", "question": "What if vibration drops to 1.5?", "prediction": pred_unk})
    assert rv_sim.status_code == 200
    assert "simulated risk score" in json.loads(rv_sim.data)['answer'].lower()

    # 3. Fleet bulk analysis context summary in chat
    rv_fleet = client.post('/api/chat', json={
        "machine_id": "",
        "question": "Summarize my fleet analysis results",
        "prediction": {},
        "fleet_summary": {
            "datasetName": "metropt3_sample.csv",
            "detectedSchema": "UCI MetroPT-3 Air Production Unit",
            "summary": {"analysed": 12, "critical": 2, "high": 1, "medium": 2, "low": 7, "shortRulCount": 2, "unknownMachineCount": 1, "oodRecordCount": 1, "medianRulHours": 4200},
            "records": [{"id": "APU-1", "type": "Screw Compressor", "riskScore": 88, "riskLevel": "critical", "rulHours": 42, "topFactor": "Pressure"}]
        }
    })
    assert rv_fleet.status_code == 200
    assert "metropt3_sample.csv" in json.loads(rv_fleet.data)['answer'].lower()



