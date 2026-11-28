import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import Base, SessionLocal, engine, get_db
from app.db.models import AuditLog, EscalationAlert, Facility, Patient, Reading, TelecomLog
from app.ml.trend_model import PatientThresholds, trend_engine
from app.services.advice import get_approved_advice
from app.services.telecom import encode_binary_cuff_sms, parse_cuff_sms_payload, telecom_gateway


class DashboardConnectionManager:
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


def write_audit(db: Session, actor: str, role: str, action: str, details: str, patient_id: Optional[str] = None):
    db.add(AuditLog(actor=actor, role=role, action=action, patient_id=patient_id, details=details))
    db.commit()


def seed_initial_data(db: Session):
    if db.query(Facility).count() == 0:
        db.add_all(
            [
                Facility(
                    id="FAC-01",
                    name="General Hospital Minna",
                    facility_type="GENERAL_HOSPITAL",
                    services="24/7 Emergency, Cardiology Referral, Inpatient Care",
                    address="Hospital Road, Minna, Niger State",
                    phone="+234-800-555-0911",
                    hours="24/7 Emergency",
                    emergency_capable=True,
                    verified_at="2026-11-01",
                ),
                Facility(
                    id="FAC-02",
                    name="Chanchaga Primary Health Centre",
                    facility_type="PHC",
                    services="Hypertension Follow-up, BP Checks, Medication Refill",
                    address="Chanchaga Ward, Minna, Niger State",
                    phone="+234-800-555-0210",
                    hours="Mon-Sat 08:00-18:00",
                    emergency_capable=False,
                    verified_at="2026-11-01",
                ),
                Facility(
                    id="FAC-03",
                    name="Bosso Comprehensive Health Centre",
                    facility_type="PHC",
                    services="Outpatient Triage, Hypertension Clinic, Stabilization",
                    address="Bosso Town, Minna, Niger State",
                    phone="+234-800-555-0340",
                    hours="Daily 07:00-21:00",
                    emergency_capable=True,
                    verified_at="2026-11-01",
                ),
            ]
        )
        db.commit()

    if db.query(Patient).count() > 0:
        return

    p1 = Patient(
        id="PT-001",
        name="Amara Okafor",
        age=58,
        phone="+234-803-555-0142",
        preferred_language="en",
        device_id="HF-0001",
        device_secret="secret-hf-0001-minna",
        last_counter=10,
        specialist_name="Dr. Kofi Mensah",
        specialist_phone="+234-809-555-0199",
        backup_contact_name="Nurse Zainab Bello (Chanchaga PHC)",
        backup_contact_phone="+234-800-555-0210",
        hospital_name="General Hospital Minna",
        hospital_phone="+234-800-555-0911",
        region="Minna — Chanchaga",
    )
    p2 = Patient(
        id="PT-002",
        name="Ibrahim Danjuma",
        age=64,
        phone="+234-805-555-0188",
        preferred_language="ha",
        device_id="HF-0002",
        device_secret="secret-hf-0002-minna",
        last_counter=5,
        specialist_name="Dr. Sadiq Abdullahi",
        specialist_phone="+234-811-555-0122",
        backup_contact_name="Bosso Triage Desk",
        backup_contact_phone="+234-800-555-0340",
        hospital_name="General Hospital Minna",
        hospital_phone="+234-800-555-0911",
        region="Minna — Bosso",
    )
    db.add_all([p1, p2])
    db.flush()

    now = datetime.now(timezone.utc)
    baseline = [
        (132, 82, 74, 48, False),
        (136, 86, 76, 36, False),
        (130, 81, 72, 24, False),
        (140, 88, 79, 12, False),
        (144, 90, 81, 4, False),
    ]
    for idx, (sys, dia, hr, hrs_ago, delayed) in enumerate(baseline):
        ev = trend_engine.evaluate([(sys, dia, hr)])
        db.add(
            Reading(
                event_id=f"seed-pt001-{idx}",
                patient_id="PT-001",
                device_id="HF-0001",
                systolic=sys,
                diastolic=dia,
                heart_rate=hr,
                tier=ev.tier,
                beep_code=ev.beep_code,
                rule_version=ev.rule_version,
                rule_reason=ev.rule_reason,
                ml_trend_label="ELEVATED_SUSTAINED",
                ml_confidence=0.86,
                ml_upgraded=False,
                source="BLE_PHONE",
                is_delayed=delayed,
                advice=get_approved_advice(ev.tier, "en"),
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
        seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(title="HemaFend Clinical & SMS Listening API", version="0.2.0", lifespan=lifespan)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Schemas ---


class ReadingIn(BaseModel):
    event_id: Optional[str] = None
    systolic: int = Field(..., ge=50, le=280)
    diastolic: int = Field(..., ge=30, le=180)
    heart_rate: int = Field(..., ge=30, le=220)
    symptoms: List[str] = []
    quality_flag: str = "VALID"
    battery_pct: int = Field(85, ge=0, le=100)
    source: str = "BLE_PHONE"  # BLE_PHONE | WIFI_DIRECT | MANUAL
    recorded_at: Optional[datetime] = None


class SyncPayload(BaseModel):
    patient_id: str
    readings: List[ReadingIn]


class InboundSMSRequest(BaseModel):
    from_number: str = "+234-803-555-0142"
    body: str


class EncodeSMSRequest(BaseModel):
    device_id: str = "HF-0001"
    systolic: int
    diastolic: int
    heart_rate: int
    symptoms_flag: bool = False
    battery_pct: int = 85


class AckRequest(BaseModel):
    acknowledged_by: str = "Dr. Kofi Mensah"
    role: str = "CLINICIAN"


class ResolveRequest(BaseModel):
    resolved_by: str = "Dr. Kofi Mensah"
    role: str = "CLINICIAN"
    outcome_code: str = "advised"  # false_alarm | advised | referred | emergency
    note: str = ""


class PatientResponseRequest(BaseModel):
    response: str  # IM_OK | NEED_HELP


class ThresholdUpdateRequest(BaseModel):
    updated_by: str = "Dr. Kofi Mensah"
    role: str = "CLINICIAN"
    low_sys_threshold: int = Field(..., ge=70, le=110)
    advisory_sys_threshold: int = Field(..., ge=120, le=155)
    advisory_dia_threshold: int = Field(..., ge=75, le=95)
    urgent_sys_threshold: int = Field(..., ge=140, le=179)
    urgent_dia_threshold: int = Field(..., ge=90, le=119)
    emergency_sys_threshold: int = Field(180, ge=170, le=220)
    emergency_dia_threshold: int = Field(120, ge=110, le=140)
    reason: str = "Clinician care-plan adjustment"


class OutageToggleRequest(BaseModel):
    outage: bool


# --- Core Processing ---


async def process_and_store_reading(
    db: Session,
    patient: Patient,
    systolic: int,
    diastolic: int,
    heart_rate: int,
    source: str,
    event_id: Optional[str] = None,
    symptoms: List[str] = (),
    quality_flag: str = "VALID",
    battery_pct: int = 85,
    recorded_at: Optional[datetime] = None,
) -> dict:
    eid = event_id or str(uuid.uuid4())
    existing = db.query(Reading).filter(Reading.event_id == eid).first()
    if existing:
        return {"duplicate": True, "event_id": eid, "reading_id": existing.id}

    now = datetime.now(timezone.utc)
    rec_time = recorded_at or now
    if rec_time.tzinfo is None:
        rec_time = rec_time.replace(tzinfo=timezone.utc)
    is_delayed = (now - rec_time) > timedelta(minutes=15)

    history = (
        db.query(Reading)
        .filter(Reading.patient_id == patient.id, Reading.quality_flag == "VALID")
        .order_by(Reading.recorded_at.asc())
        .limit(20)
        .all()
    )
    window = [(r.systolic, r.diastolic, r.heart_rate) for r in history]
    window.append((systolic, diastolic, heart_rate))

    th = PatientThresholds(
        low_sys=patient.low_sys_threshold,
        advisory_sys=patient.advisory_sys_threshold,
        advisory_dia=patient.advisory_dia_threshold,
        urgent_sys=patient.urgent_sys_threshold,
        urgent_dia=patient.urgent_dia_threshold,
        emergency_sys=patient.emergency_sys_threshold,
        emergency_dia=patient.emergency_dia_threshold,
    )
    ev = trend_engine.evaluate(window, symptoms=symptoms, quality_flag=quality_flag, thresholds=th)
    advice = get_approved_advice(ev.tier, patient.preferred_language, ev.beep_code)

    reading = Reading(
        event_id=eid,
        patient_id=patient.id,
        device_id=patient.device_id,
        systolic=systolic,
        diastolic=diastolic,
        heart_rate=heart_rate,
        symptoms=",".join(symptoms),
        quality_flag=quality_flag,
        tier=ev.tier,
        beep_code=ev.beep_code,
        rule_version=ev.rule_version,
        rule_reason=ev.rule_reason,
        ml_trend_label=ev.ml_trend_label,
        ml_confidence=ev.ml_confidence,
        ml_upgraded=ev.ml_upgraded,
        source=source,
        battery_pct=battery_pct,
        is_delayed=is_delayed,
        advice=advice,
        recorded_at=rec_time,
        synced_at=now,
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)

    write_audit(
        db,
        actor=patient.device_id if source != "MANUAL" else patient.id,
        role="DEVICE",
        action="READING_EVALUATED",
        patient_id=patient.id,
        details=f"tier={ev.tier}, ml_upgraded={ev.ml_upgraded}, rule={ev.rule_version}, reason={ev.rule_reason}",
    )

    alert_created = None
    if ev.tier in ("URGENT", "EMERGENCY"):
        delay_note = " [DELAYED READING]" if is_delayed else ""
        alert_msg = (
            f"{ev.tier} ALERT{delay_note}: {patient.name} ({patient.id}) BP {systolic}/{diastolic} mmHg, "
            f"HR {heart_rate} bpm. {ev.rule_reason}"
        )
        alert = EscalationAlert(
            patient_id=patient.id,
            reading_id=reading.id,
            severity=ev.tier,
            state="OPEN",
            channel=source,
            target_role="SPECIALIST",
            target_contact=patient.specialist_phone,
            message=alert_msg,
            escalation_deadline=now + timedelta(minutes=1),
        )
        db.add(alert)
        db.commit()
        db.refresh(alert)
        alert_created = alert

        # Parallel notifications: specialist SMS + patient basic-phone SMS + hospital voice call on EMERGENCY
        await telecom_gateway.send_sms(db, patient.specialist_phone, alert_msg)
        await telecom_gateway.send_sms(db, patient.phone, f"HemaFend: {advice}")
        if ev.tier == "EMERGENCY":
            await telecom_gateway.trigger_voice_call(
                db,
                patient.hospital_phone,
                f"HemaFend Emergency Alert for {patient.name}. Blood pressure {systolic} over {diastolic}. "
                f"Assigned specialist {patient.specialist_name} notified.",
            )

        write_audit(
            db,
            actor="ALERT_ENGINE",
            role="SYSTEM",
            action="ALERT_TRIGGERED",
            patient_id=patient.id,
            details=f"alert_id={alert.id}, severity={ev.tier}, channel={source}",
        )

    event_payload = {
        "type": "NEW_READING",
        "patient_id": patient.id,
        "patient_name": patient.name,
        "reading": {
            "id": reading.id,
            "event_id": reading.event_id,
            "systolic": reading.systolic,
            "diastolic": reading.diastolic,
            "heart_rate": reading.heart_rate,
            "symptoms": symptoms,
            "quality_flag": reading.quality_flag,
            "tier": reading.tier,
            "beep_code": reading.beep_code,
            "rule_version": reading.rule_version,
            "rule_reason": reading.rule_reason,
            "ml_trend_label": reading.ml_trend_label,
            "ml_confidence": reading.ml_confidence,
            "ml_upgraded": reading.ml_upgraded,
            "source": reading.source,
            "is_delayed": reading.is_delayed,
            "advice": reading.advice,
            "recorded_at": reading.recorded_at.isoformat(),
            "synced_at": reading.synced_at.isoformat(),
        },
        "alert": (
            {
                "id": alert_created.id,
                "severity": alert_created.severity,
                "state": alert_created.state,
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
    return {
        "status": "ok",
        "pytorch_weights_loaded": trend_engine.weights_loaded,
        "telecom_outage": telecom_gateway.simulated_outage,
    }


@app.get("/api/v1/system/status")
def system_status():
    return {
        "api": "HEALTHY",
        "sms_gateway": "OUTAGE" if telecom_gateway.simulated_outage else "HEALTHY",
        "pytorch_model": "ACTIVE_HYBRID" if trend_engine.weights_loaded else "HEURISTIC_FALLBACK",
        "rule_version": "RPT-RULES-v1.0",
    }


@app.post("/api/v1/system/telecom-outage")
async def toggle_telecom_outage(req: OutageToggleRequest, db: Session = Depends(get_db)):
    telecom_gateway.simulated_outage = req.outage
    write_audit(db, "ADMIN", "ADMIN", "TELECOM_OUTAGE_TOGGLE", f"simulated_outage={req.outage}")
    await ws_manager.broadcast({"type": "SYSTEM_STATUS", "sms_outage": req.outage})
    return {"telecom_outage": telecom_gateway.simulated_outage}


@app.get("/api/v1/facilities")
def list_facilities(db: Session = Depends(get_db)):
    return [
        {
            "id": f.id,
            "name": f.name,
            "facility_type": f.facility_type,
            "services": f.services,
            "address": f.address,
            "phone": f.phone,
            "hours": f.hours,
            "emergency_capable": f.emergency_capable,
            "verified_at": f.verified_at,
        }
        for f in db.query(Facility).all()
    ]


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
            .filter(EscalationAlert.patient_id == p.id, EscalationAlert.state != "RESOLVED")
            .count()
        )
        result.append(
            {
                "id": p.id,
                "name": p.name,
                "age": p.age,
                "phone": p.phone,
                "preferred_language": p.preferred_language,
                "device_id": p.device_id,
                "specialist_name": p.specialist_name,
                "specialist_phone": p.specialist_phone,
                "backup_contact_name": p.backup_contact_name,
                "backup_contact_phone": p.backup_contact_phone,
                "hospital_name": p.hospital_name,
                "hospital_phone": p.hospital_phone,
                "region": p.region,
                "threshold_version": p.threshold_version,
                "thresholds": {
                    "low_sys": p.low_sys_threshold,
                    "advisory_sys": p.advisory_sys_threshold,
                    "advisory_dia": p.advisory_dia_threshold,
                    "urgent_sys": p.urgent_sys_threshold,
                    "urgent_dia": p.urgent_dia_threshold,
                    "emergency_sys": p.emergency_sys_threshold,
                    "emergency_dia": p.emergency_dia_threshold,
                },
                "open_alerts": open_alerts,
                "latest_reading": (
                    {
                        "systolic": latest.systolic,
                        "diastolic": latest.diastolic,
                        "heart_rate": latest.heart_rate,
                        "tier": latest.tier,
                        "beep_code": latest.beep_code,
                        "rule_reason": latest.rule_reason,
                        "ml_trend_label": latest.ml_trend_label,
                        "ml_upgraded": latest.ml_upgraded,
                        "advice": latest.advice,
                        "source": latest.source,
                        "is_delayed": latest.is_delayed,
                        "recorded_at": latest.recorded_at.isoformat(),
                        "synced_at": latest.synced_at.isoformat(),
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
            "preferred_language": patient.preferred_language,
            "device_id": patient.device_id,
            "specialist_name": patient.specialist_name,
            "specialist_phone": patient.specialist_phone,
            "hospital_name": patient.hospital_name,
            "hospital_phone": patient.hospital_phone,
            "region": patient.region,
            "threshold_version": patient.threshold_version,
            "thresholds": {
                "low_sys": patient.low_sys_threshold,
                "advisory_sys": patient.advisory_sys_threshold,
                "advisory_dia": patient.advisory_dia_threshold,
                "urgent_sys": patient.urgent_sys_threshold,
                "urgent_dia": patient.urgent_dia_threshold,
                "emergency_sys": patient.emergency_sys_threshold,
                "emergency_dia": patient.emergency_dia_threshold,
            },
        },
        "readings": [
            {
                "id": r.id,
                "event_id": r.event_id,
                "systolic": r.systolic,
                "diastolic": r.diastolic,
                "heart_rate": r.heart_rate,
                "symptoms": [s for s in r.symptoms.split(",") if s],
                "quality_flag": r.quality_flag,
                "tier": r.tier,
                "beep_code": r.beep_code,
                "rule_version": r.rule_version,
                "rule_reason": r.rule_reason,
                "ml_trend_label": r.ml_trend_label,
                "ml_confidence": r.ml_confidence,
                "ml_upgraded": r.ml_upgraded,
                "source": r.source,
                "battery_pct": r.battery_pct,
                "is_delayed": r.is_delayed,
                "advice": r.advice,
                "recorded_at": r.recorded_at.isoformat(),
                "synced_at": r.synced_at.isoformat(),
            }
            for r in readings
        ],
    }


@app.patch("/api/v1/patients/{patient_id}/thresholds")
async def update_patient_thresholds(
    patient_id: str, req: ThresholdUpdateRequest, db: Session = Depends(get_db)
):
    if req.role not in ("CLINICIAN", "SUPERVISOR"):
        raise HTTPException(status_code=403, detail="Only clinicians or supervisors can edit clinical thresholds")

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")

    patient.low_sys_threshold = req.low_sys_threshold
    patient.advisory_sys_threshold = req.advisory_sys_threshold
    patient.advisory_dia_threshold = req.advisory_dia_threshold
    patient.urgent_sys_threshold = req.urgent_sys_threshold
    patient.urgent_dia_threshold = req.urgent_dia_threshold
    patient.emergency_sys_threshold = req.emergency_sys_threshold
    patient.emergency_dia_threshold = req.emergency_dia_threshold
    patient.threshold_version += 1
    db.commit()

    write_audit(
        db,
        actor=req.updated_by,
        role=req.role,
        action="THRESHOLD_UPDATED",
        patient_id=patient.id,
        details=f"v{patient.threshold_version}: urgent={req.urgent_sys_threshold}/{req.urgent_dia_threshold}, reason={req.reason}",
    )
    await ws_manager.broadcast({"type": "THRESHOLD_UPDATED", "patient_id": patient.id})
    return {"status": "UPDATED", "threshold_version": patient.threshold_version}


@app.post("/api/v1/readings/sync")
async def sync_readings(payload: SyncPayload, db: Session = Depends(get_db)):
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
            event_id=item.event_id,
            symptoms=item.symptoms,
            quality_flag=item.quality_flag,
            battery_pct=item.battery_pct,
            recorded_at=item.recorded_at,
        )
        results.append(res)
    return {"synced": len(results), "results": results}


@app.post("/api/v1/sms/encode-sim")
def encode_sms_for_simulator(req: EncodeSMSRequest, db: Session = Depends(get_db)):
    """Helper for the interactive browser Cuff Simulator to build a real HMAC-signed Base64 SMS packet."""
    patient = db.query(Patient).filter(Patient.device_id == req.device_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Device not paired")
    next_counter = patient.last_counter + 1
    ts = int(datetime.now(timezone.utc).timestamp())
    b64 = encode_binary_cuff_sms(
        device_id=patient.device_id,
        device_secret=patient.device_secret,
        counter=next_counter,
        timestamp=ts,
        systolic=req.systolic,
        diastolic=req.diastolic,
        heart_rate=req.heart_rate,
        symptoms_flag=req.symptoms_flag,
        battery_pct=req.battery_pct,
    )
    return {"payload_b64": b64, "counter": next_counter, "bytes": 28}


@app.post("/api/v1/sms/inbound")
async def sms_listening_line(req: InboundSMSRequest, db: Session = Depends(get_db)):
    if telecom_gateway.simulated_outage:
        telecom_gateway.log_inbound_sms(db, req.from_number, req.body, status="DROPPED_PROVIDER_OUTAGE")
        raise HTTPException(status_code=503, detail="SMS gateway provider outage simulated")

    def secret_lookup(dev_id: str) -> Optional[str]:
        p = db.query(Patient).filter(Patient.device_id == dev_id).first()
        return p.device_secret if p else None

    try:
        parsed = parse_cuff_sms_payload(req.body, secret_lookup)
    except ValueError as exc:
        telecom_gateway.log_inbound_sms(db, req.from_number, req.body, status=f"REJECTED: {exc}")
        raise HTTPException(status_code=400, detail=str(exc))

    # Match by device_id or fallback patient_id
    patient = (
        db.query(Patient).filter(Patient.device_id == parsed.device_id).first()
        or db.query(Patient).filter(Patient.id == parsed.device_id).first()
    )
    if not patient:
        raise HTTPException(status_code=404, detail=f"Unknown device/patient: {parsed.device_id}")

    if parsed.raw_format == "BINARY_HMAC":
        if parsed.counter <= patient.last_counter:
            telecom_gateway.log_inbound_sms(db, req.from_number, req.body, status="REJECTED_REPLAY_COUNTER")
            raise HTTPException(status_code=409, detail="Replay detected: stale monotonic counter")
        patient.last_counter = parsed.counter
        db.commit()

    telecom_gateway.log_inbound_sms(
        db, req.from_number, req.body, status=f"VERIFIED_{parsed.raw_format}"
    )

    symptoms = ["chest_pain"] if parsed.symptoms_flag else []
    event_id = f"sms-{patient.device_id}-{parsed.counter}" if parsed.counter else None
    result = await process_and_store_reading(
        db=db,
        patient=patient,
        systolic=parsed.systolic,
        diastolic=parsed.diastolic,
        heart_rate=parsed.heart_rate,
        source="GSM_SMS",
        event_id=event_id,
        symptoms=symptoms,
        battery_pct=parsed.battery_pct,
    )

    # Server-to-device acknowledgment SMS
    ack_log = telecom_gateway.send_device_ack_sms(db, patient.phone, parsed.counter)
    return {
        "status": "PROCESSED_SMS",
        "hmac_verified": parsed.hmac_verified,
        "device_ack": ack_log.payload,
        "result": result,
    }


@app.get("/api/v1/alerts")
def list_alerts(db: Session = Depends(get_db)):
    alerts = db.query(EscalationAlert).order_by(EscalationAlert.created_at.desc()).limit(50).all()
    return [
        {
            "id": a.id,
            "patient_id": a.patient_id,
            "severity": a.severity,
            "state": a.state,
            "channel": a.channel,
            "target_role": a.target_role,
            "target_contact": a.target_contact,
            "message": a.message,
            "patient_response": a.patient_response,
            "acknowledged_by": a.acknowledged_by,
            "outcome_code": a.outcome_code,
            "resolution_note": a.resolution_note,
            "escalation_deadline": a.escalation_deadline.isoformat() if a.escalation_deadline else None,
            "created_at": a.created_at.isoformat(),
            "acknowledged_at": a.acknowledged_at.isoformat() if a.acknowledged_at else None,
            "resolved_at": a.resolved_at.isoformat() if a.resolved_at else None,
        }
        for a in alerts
    ]


@app.post("/api/v1/alerts/{alert_id}/ack")
async def acknowledge_alert(alert_id: int, req: AckRequest, db: Session = Depends(get_db)):
    alert = db.query(EscalationAlert).filter(EscalationAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.state = "ACKNOWLEDGED"
    alert.acknowledged_by = req.acknowledged_by
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    write_audit(db, req.acknowledged_by, req.role, "ALERT_ACKNOWLEDGED", f"alert_id={alert.id}", alert.patient_id)
    await ws_manager.broadcast({"type": "ALERT_ACK", "alert_id": alert.id})
    return {"status": "ACKNOWLEDGED", "alert_id": alert.id}


@app.post("/api/v1/alerts/{alert_id}/escalate-timeout")
async def escalate_timeout(alert_id: int, db: Session = Depends(get_db)):
    """Simulate no-acknowledgement timeout -> escalate to backup contact & facility."""
    alert = db.query(EscalationAlert).filter(EscalationAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    patient = db.query(Patient).filter(Patient.id == alert.patient_id).first()
    alert.state = "ESCALATED_BACKUP"
    alert.target_role = "BACKUP_FACILITY"
    alert.target_contact = patient.backup_contact_phone
    db.commit()

    await telecom_gateway.send_sms(
        db,
        patient.backup_contact_phone,
        f"TIMEOUT RE-ESCALATION: Unacknowledged {alert.severity} for {patient.name} ({patient.id}).",
    )
    write_audit(
        db,
        "ESCALATION_TIMER",
        "SYSTEM",
        "ALERT_TIMEOUT_ESCALATED",
        f"alert_id={alert.id} -> backup={patient.backup_contact_name}",
        patient.id,
    )
    await ws_manager.broadcast({"type": "ALERT_ESCALATED", "alert_id": alert.id})
    return {"status": "ESCALATED_BACKUP", "alert_id": alert.id}


@app.post("/api/v1/alerts/{alert_id}/resolve")
async def resolve_alert(alert_id: int, req: ResolveRequest, db: Session = Depends(get_db)):
    alert = db.query(EscalationAlert).filter(EscalationAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.state = "RESOLVED"
    alert.outcome_code = req.outcome_code
    alert.resolution_note = req.note
    alert.resolved_at = datetime.now(timezone.utc)
    if not alert.acknowledged_by:
        alert.acknowledged_by = req.resolved_by
        alert.acknowledged_at = alert.resolved_at
    db.commit()
    write_audit(
        db,
        req.resolved_by,
        req.role,
        "ALERT_RESOLVED",
        f"alert_id={alert.id}, outcome={req.outcome_code}, note={req.note}",
        alert.patient_id,
    )
    await ws_manager.broadcast({"type": "ALERT_RESOLVED", "alert_id": alert.id})
    return {"status": "RESOLVED", "alert_id": alert.id}


@app.post("/api/v1/alerts/{alert_id}/patient-response")
async def record_patient_response(alert_id: int, req: PatientResponseRequest, db: Session = Depends(get_db)):
    alert = db.query(EscalationAlert).filter(EscalationAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.patient_response = req.response
    db.commit()
    write_audit(db, alert.patient_id, "PATIENT", "PATIENT_PROMPT_RESPONSE", f"alert_id={alert.id}, response={req.response}", alert.patient_id)
    await ws_manager.broadcast({"type": "PATIENT_RESPONSE", "alert_id": alert.id, "response": req.response})
    return {"status": "RECORDED", "patient_response": req.response}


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


@app.get("/api/v1/audit-logs")
def list_audit_logs(db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(60).all()
    return [
        {
            "id": l.id,
            "actor": l.actor,
            "role": l.role,
            "action": l.action,
            "patient_id": l.patient_id,
            "details": l.details,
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
