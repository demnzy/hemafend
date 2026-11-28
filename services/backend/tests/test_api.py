from fastapi.testclient import TestClient

from app.main import app
from app.ml.trend_model import classify_bp_aha, trend_engine
from app.services.telecom import parse_cuff_sms_payload


def test_aha_thresholds():
    assert classify_bp_aha(115, 75) == ("NORMAL", 1)
    assert classify_bp_aha(125, 78) == ("ELEVATED", 2)
    assert classify_bp_aha(134, 84) == ("STAGE_1", 2)
    assert classify_bp_aha(152, 96) == ("STAGE_2", 3)
    assert classify_bp_aha(185, 110) == ("CRISIS", 4)
    assert classify_bp_aha(160, 122) == ("CRISIS", 4)


def test_sms_parser():
    parsed = parse_cuff_sms_payload("HF|PT-001|192|124|108|4|CELL-402A")
    assert parsed.patient_id == "PT-001"
    assert parsed.systolic == 192
    assert parsed.diastolic == 124
    assert parsed.heart_rate == 108
    assert parsed.beep_code == 4
    assert parsed.cell_tower == "CELL-402A"


def test_pytorch_trend_prediction():
    window = [(120, 78, 70), (126, 80, 72), (132, 84, 75), (140, 88, 78)]
    label, conf = trend_engine.predict(window)
    assert isinstance(label, str)
    assert 0.0 <= conf <= 1.0


def test_sms_listening_line_escalation():
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/sms/inbound",
            json={"from_number": "+234-803-555-0142", "body": "HF|PT-001|192|124|108|4|CELL-402A"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "PROCESSED_SMS"
        assert data["result"]["reading"]["stage"] == "CRISIS"
        assert data["result"]["alert"] is not None

        alerts = client.get("/api/v1/alerts").json()
        assert len(alerts) >= 1
        logs = client.get("/api/v1/telecom/logs").json()
        directions = {l["direction"] for l in logs}
        assert "INBOUND_SMS" in directions
        assert "OUTBOUND_SMS" in directions
        assert "OUTBOUND_VOICE_CALL" in directions
