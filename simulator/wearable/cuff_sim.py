"""
HemaFend Wearable Cuff Simulator
Simulates:
- Oscillometric blood pressure readings
- Audible Beep Codes (1..4) for non-screen patient feedback
- Offline flash buffering when disconnected from smartphone/power
- BLE / Charger Power sync to backend
- Direct Emergency SMS fallback to HemaFend Listening Line on Crisis thresholds
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List

import httpx

BUFFER_FILE = Path(__file__).resolve().parent / "simulator_buffer.json"


def play_beep_code(code: int, silent: bool = False):
    """Play distinctive audio beep patterns for threshold feedback."""
    patterns = {
        1: ("NORMAL", 800, 140, 1),
        2: ("ELEVATED / STAGE 1", 1000, 220, 2),
        3: ("STAGE 2 WARNING", 1400, 250, 3),
        4: ("HYPERTENSIVE CRISIS SOS", 2000, 180, 5),
    }
    label, freq, dur_ms, count = patterns.get(code, patterns[1])
    print(f"\n[BEEP CODE {code}] -> {label} ({count}x @ {freq}Hz)")
    if silent:
        return

    try:
        import winsound

        for _ in range(count):
            winsound.Beep(freq, dur_ms)
            time.sleep(0.08)
    except Exception:
        for _ in range(count):
            sys.stdout.write("\a")
            sys.stdout.flush()
            time.sleep(0.15)


def classify_local(sys_bp: int, dia_bp: int) -> int:
    """On-device deterministic threshold check (mirrors MCU firmware)."""
    if sys_bp >= 180 or dia_bp >= 120:
        return 4
    if sys_bp >= 140 or dia_bp >= 90:
        return 3
    if sys_bp >= 120 or dia_bp >= 80:
        return 2
    return 1


def load_buffer() -> List[dict]:
    if BUFFER_FILE.exists():
        return json.loads(BUFFER_FILE.read_text(encoding="utf-8"))
    return []


def save_buffer(items: List[dict]):
    BUFFER_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")


def send_emergency_sms(api_url: str, patient_id: str, sys_bp: int, dia_bp: int, hr: int, beep_code: int):
    sms_payload = f"HF|{patient_id}|{sys_bp}|{dia_bp}|{hr}|{beep_code}|CELL-402A"
    print(f"[CELLULAR MODEM] Sending direct SMS to Listening Line: {sms_payload}")
    try:
        resp = httpx.post(
            f"{api_url}/api/v1/sms/inbound",
            json={"from_number": "+234-803-555-0142", "body": sms_payload},
            timeout=5.0,
        )
        if resp.status_code == 200:
            print("[LISTENING LINE] Crisis SMS acknowledged -> Specialist & Hospital escalation triggered!")
        else:
            print(f"[LISTENING LINE ERROR] {resp.status_code}: {resp.text}")
    except Exception as exc:
        print(f"[OFFLINE] Could not reach backend ({exc}). Retrying via cellular queue...")


def sync_via_ble_or_power(api_url: str, patient_id: str, mode: str = "BLE_SYNC"):
    buf = load_buffer()
    if not buf:
        print("[SYNC] Offline flash buffer is empty. Nothing to sync.")
        return
    print(f"[{mode}] Flushing {len(buf)} buffered readings to Patient App / Cloud...")
    try:
        resp = httpx.post(
            f"{api_url}/api/v1/readings/sync",
            json={"patient_id": patient_id, "readings": [{**r, "source": mode} for r in buf]},
            timeout=8.0,
        )
        if resp.status_code == 200:
            save_buffer([])
            print(f"[{mode}] Sync complete! Flash buffer cleared.")
        else:
            print(f"[{mode} ERROR] {resp.status_code}: {resp.text}")
    except Exception as exc:
        print(f"[{mode} FAILED] Backend unreachable ({exc}). Keeping data in flash buffer.")


def record_reading(api_url: str, patient_id: str, sys_bp: int, dia_bp: int, hr: int, silent: bool):
    beep_code = classify_local(sys_bp, dia_bp)
    print(f"\n[CUFF SENSOR] Measured: {sys_bp}/{dia_bp} mmHg | HR: {hr} bpm")
    play_beep_code(beep_code, silent=silent)

    entry = {
        "systolic": sys_bp,
        "diastolic": dia_bp,
        "heart_rate": hr,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    buf = load_buffer()
    buf.append(entry)
    save_buffer(buf)
    print(f"[FLASH STORAGE] Saved locally ({len(buf)} buffered readings pending BLE/Power sync).")

    if beep_code == 4:
        send_emergency_sms(api_url, patient_id, sys_bp, dia_bp, hr, beep_code)


def main():
    parser = argparse.ArgumentParser(description="HemaFend Wearable Cuff Simulator")
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--patient-id", default="PT-001")
    parser.add_argument("--silent", action="store_true", help="Disable audio beep playback")
    args = parser.parse_args()

    print("=" * 60)
    print(f"  HemaFend Wearable Cuff Simulator | Patient: {args.patient_id}")
    print(f"  Backend: {args.api_url}")
    print("=" * 60)

    while True:
        print("\nSelect action:")
        print("  1) Measure Normal BP (118/76, HR 70) -> Beep Code 1 (Flash Buffer)")
        print("  2) Measure Stage 2 BP (152/96, HR 84) -> Beep Code 3 (Flash Buffer)")
        print("  3) Trigger CRISIS BP (192/124, HR 108) -> Beep Code 4 + Direct SMS")
        print("  4) Enter custom reading")
        print("  5) Simulate BLE Proximity Sync (flush buffer)")
        print("  6) Simulate Charger Power-Connected Sync (flush buffer)")
        print("  7) Inspect offline flash buffer")
        print("  q) Quit")

        choice = input("> ").strip().lower()
        if choice == "1":
            record_reading(args.api_url, args.patient_id, 118, 76, 70, args.silent)
        elif choice == "2":
            record_reading(args.api_url, args.patient_id, 152, 96, 84, args.silent)
        elif choice == "3":
            record_reading(args.api_url, args.patient_id, 192, 124, 108, args.silent)
        elif choice == "4":
            try:
                sys_bp = int(input("Systolic (mmHg): "))
                dia_bp = int(input("Diastolic (mmHg): "))
                hr = int(input("Heart Rate (bpm): "))
                record_reading(args.api_url, args.patient_id, sys_bp, dia_bp, hr, args.silent)
            except ValueError:
                print("Invalid number.")
        elif choice == "5":
            sync_via_ble_or_power(args.api_url, args.patient_id, "BLE_SYNC")
        elif choice == "6":
            sync_via_ble_or_power(args.api_url, args.patient_id, "POWER_SYNC")
        elif choice == "7":
            buf = load_buffer()
            print(f"Buffered readings ({len(buf)}):", json.dumps(buf, indent=2))
        elif choice == "q":
            break


if __name__ == "__main__":
    main()
