<p align="center">
  <img src="assets/brand/hemafend-lockup-tagline-light.png" alt="HemaFend — defending your flow, one beat at a time" width="460" />
</p>

# HemaFend

Offline-first blood pressure monitoring and emergency escalation platform for adults with confirmed hypertension in low-connectivity areas.

HemaFend combines a scheduled upper-arm cuff, an interactive patient companion, and an automated SMS listening line. Routine readings buffer locally and sync over Bluetooth or open Wi-Fi, while urgent or emergency readings escalate through a multi-step connectivity ladder to an assigned specialist and verified regional facility.

---

## Architecture

1. **Interactive POC Portal (`apps/web-poc`)**
   - **Cuff & Connectivity Ladder Simulator:** Simulates upper-arm readings, symptoms, quality/motion checks, RGB LED states, Web Audio API beep codes, offline flash buffering, and the 4-step connectivity ladder (`BLE -> Open Wi-Fi -> GSM SMS -> Local Alarm`).
   - **Patient Companion:** Displays clinician-approved advice in English, Hausa, and Nigerian Pidgin, `"I'm OK" / "I need help"` check-in prompts, delayed-reading provenance, and the nearest verified facility.
   - **Clinician & Operations Console:** Role switcher (`Clinician`, `Supervisor`, `Admin`), separated clinical alert queue and operational service health, per-patient threshold overrides, 1-minute timeout re-escalation, structured alert closure, SMS/voice telecom log, and append-only audit log.

2. **Clinical Backend (`services/backend`)**
   - **FastAPI + SQLite:** Stores patients, readings with event-vs-receive timestamps, escalation alerts, verified facilities, telecom logs, and append-only audit events.
   - **Safety Logic + Active Hybrid PyTorch (`HemaTrendNet`):** Deterministic 5-tier rules (`NORMAL`, `LOW_BP`, `ADVISORY`, `URGENT`, `EMERGENCY`) with a hard-coded crisis safety floor (`>=180/120` or elevated BP + severe symptoms). `HemaTrendNet` can upgrade `NORMAL`/`ADVISORY` readings to `URGENT` when sustained/rising drift is detected, with every upgrade logged to the audit trail.
   - **Compact Binary SMS Protocol:** 28-byte Base64 payload with device ID, monotonic replay counter, timestamp, BP/HR, symptom flag, battery, and 8-byte truncated HMAC-SHA256.

3. **Hardware CLI Simulator (`simulator/wearable`)**
   - Standalone Python CLI simulator with local flash buffering and audio beep codes.

---

## Repository Structure

```text
hemafend/
├── apps/
│   ├── web-poc/              # Unified Svelte 5 interactive POC (Vercel-ready)
│   ├── patient-app/          # Standalone Svelte 5 patient app
│   └── doctor-dashboard/     # Standalone Svelte 5 clinician dashboard
├── services/
│   └── backend/              # FastAPI API, PyTorch HemaTrendNet, HMAC SMS gateway, Dockerfile
├── simulator/
│   └── wearable/             # Python CLI cuff simulator
├── assets/
│   └── brand/                # HemaFend PNG brand assets
└── README.md
```

---

## Local Development

### 1. Backend (`services/backend`)
```bash
cd services/backend
python -m venv .venv
# Windows: .venv\Scripts\activate | macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.ml.train_trend_model
uvicorn app.main:app --reload --port 8000
```

Run tests:
```bash
pytest -v
```

### 2. Unified Interactive POC (`apps/web-poc`)
```bash
cd apps/web-poc
npm install
npm run dev -- --port 5173
```

---

## Deployment (Split Hosting)

- **Frontend (`apps/web-poc` on Vercel):**
  - Import repository in Vercel with Root Directory set to `apps/web-poc`.
  - Set environment variable `VITE_API_URL` to your hosted FastAPI URL (e.g., `https://hemafend-api.onrender.com`).
- **Backend (`services/backend` on Render / Railway / Fly.io):**
  - Deploy using `services/backend/Dockerfile`.
  - Set `CORS_ORIGINS` to your Vercel URL (e.g., `https://hemafend.vercel.app`).
