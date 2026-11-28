from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import Base, SessionLocal, engine, get_db
from app.db.models import EscalationAlert, Patient, Reading, TelecomLog
from app.ml.trend_model import classify_bp_aha, trend_engine
from app.services.slm_tips import generate_patient_tip
from app.services.telecom import parse_cuff_sms_payload, telecom_gateway


class DashboardConnectionManager:
    """Manages active WebSocket connections from Doctor/Hospital Dashboards."""

    def __init__(self):
        self.active: List[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        if ws in self.active:
            self.active.remove(ws)

    async def broadcast(self, event: dict):
        stale = []
        for ws in self.active:
            try:
                await ws.send_json(event)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(ws)


ws_manager = DashboardConnectionManager()


def seed_demo_data(db: Session):
    """Seed initial confirmed hypertension patients and baseline readings if DB is empty."""
    if db.query(Patient).count() > 0:
        return

    p1 = Patient(
        id="PT-001",
        name="Amara Okafor",
        age=58,
        phone="+234-803-555-0142",
        specialist_name="Dr. Kofi Mensah (Cardiology)",
        specialist_phone="+234-809-555-0199",
        hospital_name="St. Jude District General Hospital",
        hospital_phone="+234-800-555-0911",
        region="Ogun Rural Sector 4",
    )
    p2 = Patient(
        id="PT-002",
        name="Mateo Silva",
        age=64,
        phone="+57-310-555-0188",
        specialist_name="Dr. Elena Vargas (Internal Med)",
        specialist_phone="+57-311-555-0122",
        hospital_name="Valle Regional Emergency Center",
        hospital_phone="+57-300-555-0911",
        region="Cauca Highland Zone",
    )
    db.add_all([p1, p2])
    db.flush()

    now = datetime.now(timezone.utc)
    baseline = [
        (134, 84, 74, 48),
        (138, 86, 76, 36),
        (132, 82, 72, 24),
        (141, 88, 79, 12),
        (144, 90, 81, 4),
    ]
    for sys, dia, hr, hrs_ago in baseline:
        stage, beep = classify_bp_aha(sys, dia)
        db.add(
            Reading(
                patient_id="PT-001",
                systolic=sys,
                diastolic=dia,
                heart_rate=hr,
                beep_code=beep,
                stage=stage,
                trend_label="ELEVATED_SUSTAINED",
                trend_confidence=0.86,
                source="BLE_SYNC",
                tip="Sustained elevated blood pressure detected. Take your prescribed medication on time.",
                recorded_at=now - timedelta(hours=hrs_ago),
                synced_at=now - timedelta(hours=hrs_ago),
            )
        )
    db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(title="HemaFend Clinical & SMS Listening API", version="0.1.0", lifespan=lifespan)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Pydantic Schemas ---


class ReadingIn(BaseModel):
    systolic: int = Field(..., ge=60, le=280)
    diastolic: int = Field(..., ge=30, le=180)
    heart_rate: int = Field(..., ge=30, le=220)
    source: str = "BLE_SYNC"  # BLE_SYNC | POWER_SYNC
    recorded_at: Optional[datetime] = None


class SyncPayload(BaseModel):
    patient_id: str
    readings: List[ReadingIn]


class InboundSMSRequest(BaseModel):
    from_number: str = "+234-803-555-0142"
    body: str  # e.g. "HF|PT-001|192|124|108|4|CELL-402A"


class AckRequest(BaseModel):
    acknowledged_by: str = "Dr. Kofi Mensah"


# --- Core Helpers ---


async def process_and_store_reading(
    db: Session,
    patient: Patient,
    systolic: int,
    diastolic: int,
    heart_rate: int,
    source: str,
    recorded_at: Optional[datetime] = None,
    cell_tower: str = "",
) -> dict:
    stage, beep_code = classify_bp_aha(systolic, diastolic)

    history = (
        db.query(Reading)
        .filter(Reading.patient_id == patient.id)
        .order_by(Reading.recorded_at.asc())
        .limit(20)
        .all()
    )
    window = [(r.systolic, r.diastolic, r.heart_rate) for r in history]
    window.append((systolic, diastolic, heart_rate))

    trend_label, confidence = trend_engine.predict(window)
    tip = await generate_patient_tip(systolic, diastolic, heart_rate, stage, trend_label)

    reading = Reading(
        patient_id=patient.id,
        systolic=systolic,
        diastolic=diastolic,
        heart_rate=heart_rate,
        beep_code=beep_code,
        stage=stage,
        trend_label=trend_label,
        trend_confidence=confidence,
        source=source,
        tip=tip,
        recorded_at=recorded_at or datetime.now(timezone.utc),
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)

    alert_created = None
    if stage == "CRISIS" or beep_code >= 4:
        loc_note = f" | Cell: {cell_tower}" if cell_tower else ""
        alert_msg = (
            f"CRISIS ALERT: {patient.name} ({patient.id}) BP {systolic}/{diastolic} mmHg, "
            f"HR {heart_rate} bpm (Beep Code {beep_code}, Trend: {trend_label}){loc_note}."
        )
        alert = EscalationAlert(
            patient_id=patient.id,
            reading_id=reading.id,
            severity="CRISIS",
            channel="SMS_LISTENING_LINE" if source == "SMS_EMERGENCY" else "APP_BLE_SYNC",
            target_role="SPECIALIST",
            target_contact=patient.specialist_phone,
            message=alert_msg,
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        alert_created = alert

        # Dispatch SMS to pre-configured specialist & automated voice call to hospital
        await telecom_gateway.send_sms(db, patient.specialist_phone, alert_msg)
        await telecom_gateway.trigger_voice_call(
            db,
            patient.hospital_phone,
            f"HemaFend Emergency Alert for confirmed hypertension patient {patient.name}. "
            f"Blood pressure {systolic} over {diastolic}. Immediate triage requested.",
        )

    event_payload = {
        "type": "NEW_READING",
        "patient_id": patient.id,
        "patient_name": patient.name,
        "reading": {
            "id": reading.id,
            "systolic": reading.systolic,
            "diastolic": reading.diastolic,
            "heart_rate": reading.heart_rate,
            "beep_code": reading.beep_code,
            "stage": reading.stage,
            "trend_label": reading.trend_label,
            "trend_confidence": reading.trend_confidence,
            "source": reading.source,
            "tip": reading.tip,
            "recorded_at": reading.recorded_at.isoformat(),
        },
        "alert": (
            {
                "id": alert_created.id,
                "severity": alert_created.severity,
                "message": alert_created.message,
                "target_contact": alert_created.target_contact,
            }
            if alert_created
            else None
        ),
    }
    await ws_manager.broadcast(event_payload)
    return event_payload


# --- Routes ---


@app.get("/health")
def health():
    return {"status": "ok", "pytorch_weights_loaded": trend_engine.weights_loaded}


@app.get("/api/v1/patients")
def list_patients(db: Session = Depends(get_db)):
    patients = db.query(Patient).all()
    result = []
    for p in patients:
        latest = (
            db.query(Reading)
            .filter(Reading.patient_id == p.id)
            .order_by(Reading.recorded_at.desc())
            .first()
        )
        open_alerts = (
            db.query(EscalationAlert)
            .filter(EscalationAlert.patient_id == p.id, EscalationAlert.acknowledged.is_(False))
            .count()
        )
        result.append(
            {
                "id": p.id,
                "name": p.name,
                "age": p.age,
                "phone": p.phone,
                "specialist_name": p.specialist_name,
                "specialist_phone": p.specialist_phone,
                "hospital_name": p.hospital_name,
                "hospital_phone": p.hospital_phone,
                "region": p.region,
                "open_alerts": open_alerts,
                "latest_reading": (
                    {
                        "systolic": latest.systolic,
                        "diastolic": latest.diastolic,
                        "heart_rate": latest.heart_rate,
                        "stage": latest.stage,
                        "beep_code": latest.beep_code,
                        "trend_label": latest.trend_label,
                        "tip": latest.tip,
                        "source": latest.source,
                        "recorded_at": latest.recorded_at.isoformat(),
                    }
                    if latest
                    else None
                ),
            }
        )
    return result


@app.get("/api/v1/patients/{patient_id}")
def get_patient_detail(patient_id: str, db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    readings = (
        db.query(Reading)
        .filter(Reading.patient_id == patient_id)
        .order_by(Reading.recorded_at.desc())
        .limit(50)
        .all()
    )
    return {
        "patient": {
            "id": patient.id,
            "name": patient.name,
            "age": patient.age,
            "phone": patient.phone,
            "specialist_name": patient.specialist_name,
            "specialist_phone": patient.specialist_phone,
            "hospital_name": patient.hospital_name,
            "hospital_phone": patient.hospital_phone,
            "region": patient.region,
        },
        "readings": [
            {
                "id": r.id,
                "systolic": r.systolic,
                "diastolic": r.diastolic,
                "heart_rate": r.heart_rate,
                "beep_code": r.beep_code,
                "stage": r.stage,
                "trend_label": r.trend_label,
                "trend_confidence": r.trend_confidence,
                "source": r.source,
                "tip": r.tip,
                "recorded_at": r.recorded_at.isoformat(),
            }
            for r in readings
        ],
    }


@app.post("/api/v1/readings/sync")
async def sync_readings(payload: SyncPayload, db: Session = Depends(get_db)):
    """Called by Patient App when cuff connects via BLE or charger power."""
    patient = db.query(Patient).filter(Patient.id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    results = []
    for item in payload.readings:
        res = await process_and_store_reading(
            db=db,
            patient=patient,
            systolic=item.systolic,
            diastolic=item.diastolic,
            heart_rate=item.heart_rate,
            source=item.source,
            recorded_at=item.recorded_at,
        )
        results.append(res)
    return {"synced": len(results), "results": results}


@app.post("/api/v1/sms/inbound")
async def sms_listening_line(req: InboundSMSRequest, db: Session = Depends(get_db)):
    """
    HemaFend SMS Listening Line endpoint.
    Receives compact SMS packets directly from the wearable cuff in low-connectivity areas.
    """
    telecom_gateway.log_inbound_sms(db, req.from_number, req.body)
    try:
        parsed = parse_cuff_sms_payload(req.body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    patient = db.query(Patient).filter(Patient.id == parsed.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail=f"Unknown patient_id: {parsed.patient_id}")

    result = await process_and_store_reading(
        db=db,
        patient=patient,
        systolic=parsed.systolic,
        diastolic=parsed.diastolic,
        heart_rate=parsed.heart_rate,
        source="SMS_EMERGENCY",
        cell_tower=parsed.cell_tower,
    )
    return {"status": "PROCESSED_SMS", "result": result}


@app.get("/api/v1/alerts")
def list_alerts(db: Session = Depends(get_db)):
    alerts = db.query(EscalationAlert).order_by(EscalationAlert.created_at.desc()).limit(50).all()
    return [
        {
            "id": a.id,
            "patient_id": a.patient_id,
            "severity": a.severity,
            "channel": a.channel,
            "target_role": a.target_role,
            "target_contact": a.target_contact,
            "message": a.message,
            "acknowledged": a.acknowledged,
            "acknowledged_by": a.acknowledged_by,
            "created_at": a.created_at.isoformat(),
            "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
        }
        for a in alerts
    ]


@app.post("/api/v1/alerts/{alert_id}/ack")
async def acknowledge_alert(alert_id: int, req: AckRequest, db: Session = Depends(get_db)):
    alert = db.query(EscalationAlert).filter(EscalationAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    alert.acknowledged_by = req.acknowledged_by
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    await ws_manager.broadcast({"type": "ALERT_ACK", "alert_id": alert.id, "by": req.acknowledged_by})
    return {"status": "ACKNOWLEDGED", "alert_id": alert.id}


@app.get("/api/v1/telecom/logs")
def list_telecom_logs(db: Session = Depends(get_db)):
    logs = db.query(TelecomLog).order_by(TelecomLog.created_at.desc()).limit(40).all()
    return [
        {
            "id": l.id,
            "direction": l.direction,
            "provider": l.provider,
            "from_number": l.from_number,
            "to_number": l.to_number,
            "payload": l.payload,
            "status": l.status,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@app.websocket("/ws/dashboard")
async def dashboard_ws(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
