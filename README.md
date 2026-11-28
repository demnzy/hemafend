<p align="center">
  <img src="assets/brand/hemafend-lockup-tagline-light.png" alt="HemaFend — defending your flow, one beat at a time" width="460" />
</p>

# HemaFend

Offline-first blood pressure monitoring and emergency escalation platform for patients with confirmed hypertension in low-connectivity regions.

HemaFend pairs a threshold-aware wearable cuff with a lightweight patient companion app and a cellular SMS listening line. Routine readings buffer locally on the device and sync via Bluetooth or charger power, while hypertensive crisis readings bypass the phone entirely to alert an assigned specialist and regional hospital via SMS and automated voice calls.

---

## System Overview

1. **Wearable Cuff (`simulator/wearable`)**
   - Evaluates systolic/diastolic readings against AHA/ACC clinical thresholds.
   - Outputs audible beep codes (1 to 4) for immediate, screen-free patient feedback.
   - Buffers routine readings in local flash storage until BLE proximity or power-connected sync.
   - Dispatches a compact 160-character SMS payload directly to the listening line when crisis thresholds are crossed.

2. **Patient Companion App (`apps/patient-app`)**
   - Built with Svelte 5 and Vite for minimal bundle footprint (~20 kB gzipped).
   - Displays blood pressure history, AHA staging, PyTorch trend classification, and actionable care guidance.
   - Supports manual BLE/power sync testing.

3. **Clinical Backend & Triage Dashboard (`services/backend`, `apps/doctor-dashboard`)**
   - **FastAPI + SQLite:** Stores patient records, readings, escalation alerts, and telecom logs.
   - **PyTorch Trend Model (`HemaTrendNet`):** A compact 1D-CNN sequence classifier that categorizes short reading windows (`STABLE`, `RISING_DRIFT`, `ERRATIC_VARIABILITY`, `ELEVATED_SUSTAINED`, `ACUTE_CRISIS`) alongside deterministic safety thresholds.
   - **SMS Listening Line & Escalation:** Parses inbound cuff SMS packets, notifies the patient's pre-configured specialist via SMS, triggers an automated hospital voice call, and streams live updates to the Svelte triage dashboard over WebSockets.
   - **Pluggable Adapters:** Defaults to a local simulated telecom gateway and rule-based care tips; configurable via `.env` for Twilio, Africa's Talking, and local Ollama models.

---

## Repository Structure

```text
hemafend/
├── apps/
│   ├── patient-app/          # Svelte 5 + Vite patient companion
│   └── doctor-dashboard/     # Svelte 5 + Vite clinical triage console
├── services/
│   └── backend/              # FastAPI API, SQLite models, PyTorch trend net, telecom gateway
├── simulator/
│   └── wearable/             # Python cuff simulator with audio beep codes and flash buffer
├── assets/
│   └── brand/                # HemaFend PNG brand assets and lockups
├── .env.example
└── README.md
```

---

## Getting Started

### 1. Backend (`services/backend`)

```bash
cd services/backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.ml.train_trend_model
uvicorn app.main:app --reload --port 8000
```

Run backend tests:
```bash
pytest -v
```

### 2. Wearable Cuff Simulator (`simulator/wearable`)

```bash
cd simulator/wearable
pip install -r requirements.txt
python cuff_sim.py --patient-id PT-001
```

Pass `--silent` to disable audio beep playback.

### 3. Patient App (`apps/patient-app`)

```bash
cd apps/patient-app
npm install
npm run dev -- --port 5173
```

### 4. Doctor & Hospital Dashboard (`apps/doctor-dashboard`)

```bash
cd apps/doctor-dashboard
npm install
npm run dev -- --port 5174
```

---

## Protocols

### Beep Codes

| Code | Pattern | Clinical Meaning | Behavior |
| :--- | :--- | :--- | :--- |
| `1` | 1x 800 Hz (140 ms) | Normal (`<120/80`) | Saved to local flash buffer |
| `2` | 2x 1000 Hz (220 ms) | Elevated / Stage 1 (`120-139 / 80-89`) | Saved to flash buffer, flagged for next app sync |
| `3` | 3x 1400 Hz (250 ms) | Stage 2 (`140-179 / 90-119`) | Saved to flash buffer, priority sync when paired |
| `4` | 5x 2000 Hz (180 ms) | Hypertensive Crisis (`>=180` or `>=120`) | Immediate SMS to listening line -> specialist SMS + hospital call |

### Compact SMS Payload

Designed to fit comfortably inside a single 160-character GSM SMS frame:

```text
HF|<PATIENT_ID>|<SYSTOLIC>|<DIASTOLIC>|<HEART_RATE>|<BEEP_CODE>|<CELL_TOWER>
```

Example:
```text
HF|PT-001|192|124|108|4|CELL-402A
```

---

## Configuration

Copy `.env.example` to `.env` to configure optional external providers:

- `TELECOM_PROVIDER`: `mock` (default), `twilio`, or `africastalking`
- `SLM_PROVIDER`: `rule` (default) or `ollama`
