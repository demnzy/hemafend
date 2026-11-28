from dataclasses import dataclass
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import TelecomLog


@dataclass
class ParsedCuffSMS:
    patient_id: str
    systolic: int
    diastolic: int
    heart_rate: int
    beep_code: int
    cell_tower: str = "CELL-402A"


def parse_cuff_sms_payload(body: str) -> ParsedCuffSMS:
    """
    Parse compact wearable SMS format designed for 160-char low-connectivity links:
    Format: HF|<PATIENT_ID>|<SYS>|<DIA>|<HR>|<BEEP_CODE>[|<CELL_TOWER>]
    Example: HF|PT-001|192|124|108|4|CELL-402A
    """
    parts = [p.strip() for p in body.strip().split("|")]
    if len(parts) < 6 or parts[0].upper() != "HF":
        raise ValueError("Invalid HemaFend SMS format. Expected: HF|PATIENT_ID|SYS|DIA|HR|BEEP_CODE")

    return ParsedCuffSMS(
        patient_id=parts[1],
        systolic=int(parts[2]),
        diastolic=int(parts[3]),
        heart_rate=int(parts[4]),
        beep_code=int(parts[5]),
        cell_tower=parts[6] if len(parts) > 6 else "CELL-UNKNOWN",
    )


class TelecomGateway:
    """
    Unified SMS + Automated Voice Call Escalation Gateway.
    Defaults to 'mock' for instant local POC demos; supports Twilio & Africa's Talking via .env.
    """

    def __init__(self):
        self.provider = settings.telecom_provider.lower()
        self.listening_line = "+1-800-HEMA-911"

    async def send_sms(self, db: Session, to_number: str, message: str) -> TelecomLog:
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

    async def trigger_voice_call(
        self, db: Session, to_number: str, spoken_script: str
    ) -> TelecomLog:
        status = "CALL_CONNECTED_SIMULATED"
        if self.provider == "twilio" and settings.twilio_account_sid and settings.twilio_auth_token:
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

    def log_inbound_sms(self, db: Session, from_number: str, payload: str) -> TelecomLog:
        log = TelecomLog(
            direction="INBOUND_SMS",
            provider=self.provider,
            from_number=from_number,
            to_number=self.listening_line,
            payload=payload,
            status="RECEIVED",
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
