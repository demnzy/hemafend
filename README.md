# HemaFend

**Offline-First Hypertension Monitoring & Emergency Escalation Platform for Low-Connectivity Regions**

HemaFend serves patients with **confirmed hypertension**—acting as a continuous/periodic monitoring cuff that doubles as an autonomous communication and emergency alert channel when internet or smartphone connectivity is unavailable.

---

## Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                       1. HEMAFEND WEARABLE CUFF                        │
│  • Deterministic AHA/ACC Crisis Rules + PyTorch Trend Classifier       │
│  • Audio Beep-Code Alerts (No screen required)                         │
│  • Offline Flash Buffer -> BLE/Power Sync to App                       │
│  • Direct Compact SMS Fallback -> Listening Line                       │
└───────────────────┬───────────────────────────────┬────────────────────┘
                    │ BLE / Power Sync              │ Emergency SMS Payload
                    ▼                               ▼
┌──────────────────────────────────────┐  ┌──────────────────────────────────────┐
│         2. PATIENT APP               │  │      3. BACKEND & CLINICAL           │
│         (Svelte + Vite)              │  │         ESCALATION DASHBOARD         │
│  • Longitudinal BP & HR Trends       │  │  • FastAPI + SQLite                  │
│  • Pluggable SLM Health Tips         │  │  • SMS Listening Line Parser         │
│    (Ollama local SLM / rule fallback)│  │  • Mock / Twilio / Africa's Talking  │
│  • Offline Sync Queue                │  │  • Live Doctor Triage (WebSocket)    │
└──────────────────────────────────────┘  └──────────────────────────────────────┘
```

---

## Repository Structure

```text
hemafend/
├── apps/
│   ├── patient-app/          # Svelte 5 + Vite mobile-first patient PWA
│   └── doctor-dashboard/     # Svelte 5 + Vite clinical triage & escalation console
├── services/
│   └── backend/              # FastAPI API, SQLite DB, PyTorch trend model, SMS/Voice gateway
├── simulator/
│   └── wearable/             # Python wearable cuff simulator (beep codes, flash buffer, SMS/BLE)
├── assets/
│   └── brand/                # HemaFend SVG logo system & brand showcase
├── .env.example
└── README.md
```

---

## Quick Start (Local POC)

### 1. Backend (`services/backend`)
```bash
cd services/backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.ml.train_trend_model   # Trains & saves lightweight PyTorch trend model
uvicorn app.main:app --reload --port 8000
```

### 2. Wearable Cuff Simulator (`simulator/wearable`)
```bash
cd simulator/wearable
python cuff_sim.py --patient-id PT-001
```
Supports:
- Normal, Elevated, Stage 1, Stage 2, and Hypertensive Crisis (`>180/120`) simulations
- Audible **beep codes** on Windows/cross-platform
- Offline flash buffering + manual **BLE / Power Sync**
- Direct **Emergency SMS** dispatch to `/api/v1/sms/inbound`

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

## Beep Code Protocol

| Code | Pattern | Clinical Meaning | Action |
| :--- | :--- | :--- | :--- |
| **1** | `1x Short (800 Hz)` | Normal / Controlled (`<120/80`) | Log to flash buffer |
| **2** | `2x Medium (1000 Hz)` | Elevated / Stage 1 (`120–139 / 80–89`) | Log + flag rising trend for next app sync |
| **3** | `3x Urgent (1400 Hz)` | Stage 2 (`140–179 / 90–119`) | Log + immediate BLE push if paired |
| **4** | `5x Rapid SOS (2000 Hz)` | **Hypertensive Crisis** (`≥180` or `≥120`) | **Direct SMS to Listening Line -> Specialist + Hospital Call** |
