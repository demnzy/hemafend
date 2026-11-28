import base64
import hashlib
import hmac
import struct
from dataclasses import dataclass
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import TelecomLog

# Binary layout (20 bytes body + 8 bytes truncated HMAC = 28 bytes -> 40 chars Base64):
# > B (version) I (device_num) I (counter) I (timestamp) H (sys) H (dia) B (hr) B (flags) B (battery)
BINARY_STRUCT = struct.Struct(">BIIIHHBBB")


@dataclass
class ParsedCuffSMS:
    device_id: str
    counter: int
    timestamp: int
    systolic: int
    diastolic: int
    heart_rate: int
    symptoms_flag: bool
    battery_pct: int
    hmac_verified: bool
    raw_format: str  # BINARY_HMAC | TEXT_FALLBACK


def encode_binary_cuff_sms(
    device_id: str,
    device_secret: str,
    counter: int,
    timestamp: int,
    systolic: int,
    diastolic: int,
    heart_rate: int,
    symptoms_flag: bool = False,
    battery_pct: int = 85,
) -> str:
    """Encode compact RPT binary SMS packet with 8-byte truncated HMAC-SHA256."""
    dev_num = int(device_id.split("-")[-1]) if "-" in device_id else int(device_id)
    flags = 1 if symptoms_flag else 0
    body = BINARY_STRUCT.pack(
        1, dev_num, counter, timestamp, systolic, diastolic, min(heart_rate, 255), flags, min(battery_pct, 100)
    )
    tag = hmac.new(device_secret.encode("utf-8"), body, hashlib.sha256).digest()[:8]
    return base64.b64encode(body + tag).decode("ascii")


def decode_binary_cuff_sms(b64_payload: str, device_secret_lookup) -> ParsedCuffSMS:
    """Decode and verify HMAC on a compact Base64 binary SMS payload."""
    raw = base64.b64decode(b64_payload.strip())
    if len(raw) != BINARY_STRUCT.size + 8:
        raise ValueError("Invalid binary SMS length")

    body, tag = raw[: BINARY_STRUCT.size], raw[BINARY_STRUCT.size :]
    version, dev_num, counter, ts, sys_bp, dia_bp, hr, flags, battery = BINARY_STRUCT.unpack(body)
    if version != 1:
        raise ValueError(f"Unsupported SMS protocol version: {version}")

    device_id = f"HF-{dev_num:04d}"
    secret = device_secret_lookup(device_id)
    if not secret:
        raise ValueError(f"Unknown device_id: {device_id}")

    expected_tag = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).digest()[:8]
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("HMAC authentication failed (possible spoofed SMS)")

    return ParsedCuffSMS(
        device_id=device_id,
        counter=counter,
        timestamp=ts,
        systolic=sys_bp,
        diastolic=dia_bp,
        heart_rate=hr,
        symptoms_flag=bool(flags & 1),
        battery_pct=battery,
        hmac_verified=True,
        raw_format="BINARY_HMAC",
    )


def parse_cuff_sms_payload(body: str, device_secret_lookup) -> ParsedCuffSMS:
    """Parse either Base64 binary+HMAC SMS or legacy HF|... test format."""
    stripped = body.strip()
    if stripped.upper().startswith("HF|"):
        parts = [p.strip() for p in stripped.split("|")]
        if len(parts) < 6:
            raise ValueError("Invalid HF text SMS format")
        return ParsedCuffSMS(
            device_id=parts[1],
            counter=int(parts[6]) if len(parts) > 6 and parts[6].isdigit() else 0,
            timestamp=0,
            systolic=int(parts[2]),
            diastolic=int(parts[3]),
            heart_rate=int(parts[4]),
            symptoms_flag=False,
            battery_pct=85,
            hmac_verified=False,
            raw_format="TEXT_FALLBACK",
        )
    return decode_binary_cuff_sms(stripped, device_secret_lookup)


class TelecomGateway:
    """Unified SMS + Automated Voice Call Escalation Gateway with simulated outage toggle."""

    def __init__(self):
        self.provider = settings.telecom_provider.lower()
        self.listening_line = "+234-800-HEMA-SMS"
        self.simulated_outage = False

    async def send_sms(self, db: Session, to_number: str, message: str) -> TelecomLog:
        if self.simulated_outage:
            log = TelecomLog(
                direction="OUTBOUND_SMS",
                provider=self.provider,
                from_number=self.listening_line,
                to_number=to_number,
                payload=message,
                status="FAILED_PROVIDER_OUTAGE",
            )
            db.add(log)
            db.commit()
            db.refresh(log)
            return log

        status = "DELIVERED_SIMULATED"
        if self.provider == "twilio" and settings.twilio_account_sid and settings.twilio_auth_token:
            status = await self._send_twilio_sms(to_number, message)
        elif self.provider == "africastalking" and settings.africastalking_api_key:
            status = await self._send_africastalking_sms(to_number, message)

        log = TelecomLog(
            direction="OUTBOUND_SMS",
            provider=self.provider,
            from_number=self.listening_line,
            to_number=to_number,
            payload=message,
            status=status,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    def send_device_ack_sms(self, db: Session, device_phone: str, counter: int) -> TelecomLog:
        status = "FAILED_PROVIDER_OUTAGE" if self.simulated_outage else "ACK_SENT_TO_DEVICE"
        log = TelecomLog(
            direction="DEVICE_ACK_SMS",
            provider=self.provider,
            from_number=self.listening_line,
            to_number=device_phone,
            payload=f"HF_ACK|CTR={counter}",
            status=status,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    async def trigger_voice_call(self, db: Session, to_number: str, spoken_script: str) -> TelecomLog:
        status = "FAILED_PROVIDER_OUTAGE" if self.simulated_outage else "CALL_CONNECTED_SIMULATED"
        if not self.simulated_outage and self.provider == "twilio" and settings.twilio_account_sid:
            status = await self._trigger_twilio_call(to_number, spoken_script)

        log = TelecomLog(
            direction="OUTBOUND_VOICE_CALL",
            provider=self.provider,
            from_number=self.listening_line,
            to_number=to_number,
            payload=spoken_script,
            status=status,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    def log_inbound_sms(self, db: Session, from_number: str, payload: str, status: str = "RECEIVED") -> TelecomLog:
        log = TelecomLog(
            direction="INBOUND_SMS",
            provider=self.provider,
            from_number=from_number,
            to_number=self.listening_line,
            payload=payload,
            status=status,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log

    async def _send_twilio_sms(self, to_number: str, body: str) -> str:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Messages.json"
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                url,
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                data={"From": settings.twilio_from_number, "To": to_number, "Body": body},
            )
            return "SENT_TWILIO" if resp.status_code < 300 else f"FAILED_TWILIO_{resp.status_code}"

    async def _trigger_twilio_call(self, to_number: str, spoken_script: str) -> str:
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json"
        twiml = f"<Response><Say>{spoken_script}</Say></Response>"
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                url,
                auth=(settings.twilio_account_sid, settings.twilio_auth_token),
                data={"From": settings.twilio_from_number, "To": to_number, "Twiml": twiml},
            )
            return "CALL_INITIATED_TWILIO" if resp.status_code < 300 else f"FAILED_TWILIO_{resp.status_code}"

    async def _send_africastalking_sms(self, to_number: str, body: str) -> str:
        url = "https://api.africastalking.com/version1/messaging"
        headers = {"apiKey": settings.africastalking_api_key, "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                url,
                headers=headers,
                data={"username": settings.africastalking_username, "to": to_number, "message": body},
            )
            return "SENT_AT" if resp.status_code < 300 else f"FAILED_AT_{resp.status_code}"


telecom_gateway = TelecomGateway()
