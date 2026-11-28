from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Patient(Base):
    __tablename__ = "patients"

    id = Column(String, primary_key=True, index=True)  # e.g. "PT-001"
    name = Column(String, nullable=False)
    age = Column(Integer, nullable=False)
    phone = Column(String, nullable=False)
    preferred_language = Column(String, default="en")  # en | ha | pcm
    consent_given = Column(Boolean, default=True)
    device_id = Column(String, unique=True, nullable=False)  # e.g. "HF-0001"
    device_secret = Column(String, nullable=False)  # per-device HMAC key
    last_counter = Column(Integer, default=0)  # monotonic replay counter
    specialist_name = Column(String, nullable=False)
    specialist_phone = Column(String, nullable=False)
    backup_contact_name = Column(String, default="Minna On-Call Nurse")
    backup_contact_phone = Column(String, default="+234-800-555-0188")
    hospital_name = Column(String, nullable=False)
    hospital_phone = Column(String, nullable=False)
    region = Column(String, default="Minna — Chanchaga")

    # Per-patient overridable thresholds (RPT Section 4.1)
    low_sys_threshold = Column(Integer, default=90)
    advisory_sys_threshold = Column(Integer, default=135)
    advisory_dia_threshold = Column(Integer, default=85)
    urgent_sys_threshold = Column(Integer, default=160)
    urgent_dia_threshold = Column(Integer, default=100)
    emergency_sys_threshold = Column(Integer, default=180)
    emergency_dia_threshold = Column(Integer, default=120)
    threshold_version = Column(Integer, default=1)
    created_at = Column(DateTime, default=utcnow)

    readings = relationship("Reading", back_populates="patient", cascade="all, delete-orphan")
    alerts = relationship("EscalationAlert", back_populates="patient", cascade="all, delete-orphan")


class Reading(Base):
    __tablename__ = "readings"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String, unique=True, index=True, nullable=False)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    device_id = Column(String, default="HF-0001")
    systolic = Column(Integer, nullable=False)
    diastolic = Column(Integer, nullable=False)
    heart_rate = Column(Integer, nullable=False)
    symptoms = Column(String, default="")  # comma-separated: chest_pain,confusion,headache
    quality_flag = Column(String, default="VALID")  # VALID | MOTION_ARTIFACT | CUFF_FIT_ERROR
    tier = Column(String, nullable=False)  # NORMAL | LOW_BP | ADVISORY | URGENT | EMERGENCY
    beep_code = Column(String, nullable=False)  # NORMAL | ADVISORY | URGENT | EMERGENCY | BAD_FIT
    rule_version = Column(String, default="RPT-RULES-v1.0")
    rule_reason = Column(String, default="")
    ml_trend_label = Column(String, default="STABLE")
    ml_confidence = Column(Float, default=0.0)
    ml_upgraded = Column(Boolean, default=False)
    source = Column(String, default="BLE_PHONE")  # BLE_PHONE | WIFI_DIRECT | GSM_SMS | MANUAL
    battery_pct = Column(Integer, default=88)
    is_delayed = Column(Boolean, default=False)
    advice = Column(Text, default="")
    recorded_at = Column(DateTime, default=utcnow)
    synced_at = Column(DateTime, default=utcnow)

    patient = relationship("Patient", back_populates="readings")


class EscalationAlert(Base):
    __tablename__ = "escalation_alerts"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    reading_id = Column(Integer, ForeignKey("readings.id"), nullable=True)
    severity = Column(String, nullable=False)  # URGENT | EMERGENCY | LOW_BP_REPEATED
    state = Column(String, default="OPEN")  # OPEN | ACKNOWLEDGED | ESCALATED_BACKUP | RESOLVED
    channel = Column(String, nullable=False)  # BLE_PHONE | WIFI_DIRECT | GSM_SMS
    target_role = Column(String, nullable=False)  # SPECIALIST | BACKUP_FACILITY
    target_contact = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    patient_response = Column(String, default="PENDING")  # PENDING | IM_OK | NEED_HELP | NO_RESPONSE
    acknowledged_by = Column(String, nullable=True)
    outcome_code = Column(String, nullable=True)  # false_alarm | advised | referred | emergency
    resolution_note = Column(Text, nullable=True)
    device_ack_sent = Column(Boolean, default=False)
    escalation_deadline = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    acknowledged_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)

    patient = relationship("Patient", back_populates="alerts")


class Facility(Base):
    __tablename__ = "facilities"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    facility_type = Column(String, nullable=False)  # PHC | GENERAL_HOSPITAL
    services = Column(String, nullable=False)
    address = Column(String, nullable=False)
    phone = Column(String, nullable=False)
    hours = Column(String, default="24/7 Emergency")
    emergency_capable = Column(Boolean, default=True)
    verified_at = Column(String, default="2026-11-01")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String, nullable=False)
    role = Column(String, nullable=False)
    action = Column(String, nullable=False)
    patient_id = Column(String, nullable=True)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class TelecomLog(Base):
    __tablename__ = "telecom_logs"

    id = Column(Integer, primary_key=True, index=True)
    direction = Column(String, nullable=False)  # INBOUND_SMS | OUTBOUND_SMS | OUTBOUND_VOICE_CALL | DEVICE_ACK_SMS
    provider = Column(String, default="mock")
    from_number = Column(String, nullable=False)
    to_number = Column(String, nullable=False)
    payload = Column(Text, nullable=False)
    status = Column(String, default="DELIVERED")
    created_at = Column(DateTime, default=utcnow)
