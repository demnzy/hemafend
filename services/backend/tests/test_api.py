from fastapi.testclient import TestClient

from app.main import app
from app.ml.trend_model import PatientThresholds, evaluate_deterministic_rules, trend_engine
from app.services.telecom import decode_binary_cuff_sms, encode_binary_cuff_sms


def test_rpt_five_tier_rules():
    th = PatientThresholds()
    assert evaluate_deterministic_rules(118, 76, 72, [], "VALID", th)[0] == "NORMAL"
    assert evaluate_deterministic_rules(84, 55, 68, [], "VALID", th)[0] == "LOW_BP"
    assert evaluate_deterministic_rules(142, 88, 76, [], "VALID", th)[0] == "ADVISORY"
    assert evaluate_deterministic_rules(164, 102, 84, [], "VALID", th)[0] == "URGENT"
    assert evaluate_deterministic_rules(185, 110, 96, [], "VALID", th)[0] == "EMERGENCY"
    # Symptom override: elevated BP + chest pain -> EMERGENCY
    assert evaluate_deterministic_rules(145, 92, 88, ["chest_pain"], "VALID", th)[0] == "EMERGENCY"
    # Quality flag
    assert evaluate_deterministic_rules(180, 120, 80, [], "MOTION_ARTIFACT", th)[1] == "BAD_FIT"


def test_binary_hmac_sms_roundtrip():
    secret = "secret-hf-0001-minna"
    b64 = encode_binary_cuff_sms("HF-0001", secret, counter=11, timestamp=1790000000, systolic=190, diastolic=122, heart_rate=104, symptoms_flag=True)
    parsed = decode_binary_cuff_sms(b64, lambda dev: secret if dev == "HF-0001" else None)
    assert parsed.device_id == "HF-0001"
    assert parsed.counter == 11
    assert parsed.systolic == 190
    assert parsed.diastolic == 122
    assert parsed.symptoms_flag is True
    assert parsed.hmac_verified is True


def test_active_hybrid_pytorch_evaluation():
    window = [(120, 78, 70), (128, 82, 74), (136, 86, 78), (144, 88, 82)]
    ev = trend_engine.evaluate(window)
    assert ev.tier in ("ADVISORY", "URGENT", "EMERGENCY")
    assert ev.rule_version == "RPT-RULES-v1.0"


def test_sms_escalation_replay_and_lifecycle():
    with TestClient(app) as client:
        # Encode a valid HMAC SMS packet
        enc = client.post(
            "/api/v1/sms/encode-sim",
            json={"device_id": "HF-0001", "systolic": 192, "diastolic": 124, "heart_rate": 108, "symptoms_flag": True},
        )
        assert enc.status_code == 200
        b64 = enc.json()["payload_b64"]

        # Send to listening line
        resp = client.post("/api/v1/sms/inbound", json={"from_number": "+234-803-555-0142", "body": b64})
        assert resp.status_code == 200
        data = resp.json()
        assert data["hmac_verified"] is True
        assert data["result"]["reading"]["tier"] == "EMERGENCY"
        alert_id = data["result"]["alert"]["id"]

        # Replay of the exact same SMS counter must be rejected (409)
        replay = client.post("/api/v1/sms/inbound", json={"from_number": "+234-803-555-0142", "body": b64})
        assert replay.status_code == 409

        # Timeout escalation + Resolve with outcome code
        esc = client.post(f"/api/v1/alerts/{alert_id}/escalate-timeout")
        assert esc.status_code == 200
        res = client.post(
            f"/api/v1/alerts/{alert_id}/resolve",
            json={"resolved_by": "Dr. Kofi Mensah", "role": "CLINICIAN", "outcome_code": "referred", "note": "Referred to General Hospital Minna"},
        )
        assert res.status_code == 200
