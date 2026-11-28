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
    specialist_name = Column(String, nullable=False)
    specialist_phone = Column(String, nullable=False)
    hospital_name = Column(String, nullable=False)
    hospital_phone = Column(String, nullable=False)
    region = Column(String, default="Rural Clinic Zone A")
    created_at = Column(DateTime, default=utcnow)

    readings = relationship("Reading", back_populates="patient", cascade="all, delete-orphan")
    alerts = relationship("EscalationAlert", back_populates="patient", cascade="all, delete-orphan")


class Reading(Base):
    __tablename__ = "readings"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    systolic = Column(Integer, nullable=False)
    diastolic = Column(Integer, nullable=False)
    heart_rate = Column(Integer, nullable=False)
    beep_code = Column(Integer, nullable=False)  # 1..4
    stage = Column(String, nullable=False)  # NORMAL, ELEVATED, STAGE_1, STAGE_2, CRISIS
    trend_label = Column(String, default="STABLE")
    trend_confidence = Column(Float, default=0.0)
    source = Column(String, default="BLE_SYNC")  # BLE_SYNC | POWER_SYNC | SMS_EMERGENCY
    tip = Column(Text, default="")
    recorded_at = Column(DateTime, default=utcnow)
    synced_at = Column(DateTime, default=utcnow)

    patient = relationship("Patient", back_populates="readings")


class EscalationAlert(Base):
    __tablename__ = "escalation_alerts"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(String, ForeignKey("patients.id"), nullable=False, index=True)
    reading_id = Column(Integer, ForeignKey("readings.id"), nullable=True)
    severity = Column(String, nullable=False)  # URGENT | CRISIS
    channel = Column(String, nullable=False)  # SMS_LISTENING_LINE | APP_BLE_SYNC
    target_role = Column(String, nullable=False)  # SPECIALIST | GENERAL_HOSPITAL
    target_contact = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    acknowledged = Column(Boolean, default=False)
    acknowledged_by = Column(String, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    acknowledged_at = Column(DateTime, nullable=True)

    patient = relationship("Patient", back_populates="alerts")


class TelecomLog(Base):
    __tablename__ = "telecom_logs"

    id = Column(Integer, primary_key=True, index=True)
    direction = Column(String, nullable=False)  # INBOUND_SMS | OUTBOUND_SMS | OUTBOUND_VOICE_CALL
    provider = Column(String, default="mock")
    from_number = Column(String, nullable=False)
    to_number = Column(String, nullable=False)
    payload = Column(Text, nullable=False)
    status = Column(String, default="DELIVERED")
    created_at = Column(DateTime, default=utcnow)
