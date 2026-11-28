<script>
  import { onMount, onDestroy } from 'svelte';
  import { playBeepPattern } from './lib/beepAudio.js';
  import TopNav from './lib/components/TopNav.svelte';
  import CuffSimulator from './lib/components/CuffSimulator.svelte';
  import PatientMobile from './lib/components/PatientMobile.svelte';
  import ClinicianConsole from './lib/components/ClinicianConsole.svelte';

  const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
  const WS_URL =
    import.meta.env.VITE_WS_URL ||
    API_URL.replace(/^http/, 'ws') + '/ws/dashboard';

  let activeTab = $state('cuff');
  let activeRole = $state('CLINICIAN');
  let selectedPatientId = $state('PT-001');

  let patients = $state([]);
  let patientDetail = $state(null);
  let alerts = $state([]);
  let facilities = $state([]);
  let telecomLogs = $state([]);
  let auditLogs = $state([]);
  let sysStatus = $state({ api: 'CHECKING', sms_gateway: 'HEALTHY', pytorch_model: 'ACTIVE_HYBRID', rule_version: 'RPT-RULES-v1.0' });
  let wsConnected = $state(false);
  let backendError = $state('');
  let ws;

  let cuffSys = $state(136);
  let cuffDia = $state(86);
  let cuffHr = $state(76);
  let cuffSymptoms = $state([]);
  let cuffQuality = $state('VALID');
  let cuffBattery = $state(84);
  let simulateDelayed = $state(false);
  let muted = $state(false);

  let bleAvailable = $state(true);
  let wifiAvailable = $state(true);
  let gsmAvailable = $state(true);

  let ledColor = $state('#059669');
  let ledLabel = $state('STANDBY');
  let lastBeep = $state('NONE');
  let ladderTrace = $state([]);
  let flashQueue = $state([]);

  let editUrgentSys = $state(160);
  let editUrgentDia = $state(100);
  let editReason = $state('Routine clinical review');
  let resolveOutcome = $state('advised');

  let selectedPatient = $derived(patients.find((p) => p.id === selectedPatientId) || null);
  let openAlerts = $derived(alerts.filter((a) => a.state !== 'RESOLVED'));
  let latestReading = $derived(patientDetail?.readings?.[0] || null);
  let latestAlertForPatient = $derived(
    alerts.find((a) => a.patient_id === selectedPatientId && a.state !== 'RESOLVED') || null
  );

  async function refreshAll() {
    backendError = '';
    try {
      const [pRes, dRes, aRes, fRes, tRes, auRes, sRes] = await Promise.all([
        fetch(`${API_URL}/api/v1/patients`),
        fetch(`${API_URL}/api/v1/patients/${selectedPatientId}`),
        fetch(`${API_URL}/api/v1/alerts`),
        fetch(`${API_URL}/api/v1/facilities`),
        fetch(`${API_URL}/api/v1/telecom/logs`),
        fetch(`${API_URL}/api/v1/audit-logs`),
        fetch(`${API_URL}/api/v1/system/status`),
      ]);
      patients = await pRes.json();
      patientDetail = await dRes.json();
      alerts = await aRes.json();
      facilities = await fRes.json();
      telecomLogs = await tRes.json();
      auditLogs = await auRes.json();
      sysStatus = await sRes.json();

      if (patientDetail?.patient?.thresholds) {
        editUrgentSys = patientDetail.patient.thresholds.urgent_sys;
        editUrgentDia = patientDetail.patient.thresholds.urgent_dia;
      }
    } catch {
      backendError = `Cannot reach backend at ${API_URL}. Start FastAPI or configure VITE_API_URL.`;
    }
  }

  function updateHardwareIndicators(tier, beep) {
    lastBeep = beep;
    if (beep === 'BAD_FIT' || tier === 'ADVISORY' || tier === 'LOW_BP') {
      ledColor = '#d97706';
      ledLabel = `${tier} (${beep})`;
    } else if (tier === 'URGENT') {
      ledColor = '#ea580c';
      ledLabel = 'URGENT — 3 MEDIUM BEEPS';
    } else if (tier === 'EMERGENCY') {
      ledColor = '#dc2626';
      ledLabel = 'EMERGENCY — SOS PATTERN';
    } else {
      ledColor = '#059669';
      ledLabel = 'NORMAL — GREEN LED';
    }
  }

  async function runCuffMeasurement() {
    const recordedAt = simulateDelayed
      ? new Date(Date.now() - 2 * 60 * 60 * 1000).toISOString()
      : new Date().toISOString();

    const readingObj = {
      event_id: crypto.randomUUID(),
      systolic: Number(cuffSys),
      diastolic: Number(cuffDia),
      heart_rate: Number(cuffHr),
      symptoms: [...cuffSymptoms],
      quality_flag: cuffQuality,
      battery_pct: Number(cuffBattery),
      recorded_at: recordedAt,
    };

    const trace = [];
    trace.push(`1. Measured ${readingObj.systolic}/${readingObj.diastolic} mmHg (HR ${readingObj.heart_rate})`);

    if (bleAvailable) {
      trace.push('2. BLE -> Patient Phone: CONNECTED. Relaying payload...');
      try {
        const res = await fetch(`${API_URL}/api/v1/readings/sync`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ patient_id: selectedPatientId, readings: [{ ...readingObj, source: 'BLE_PHONE' }] }),
        });
        if (!res.ok) throw new Error('BLE sync failed');
        const data = await res.json();
        const r = data.results[0].reading;
        updateHardwareIndicators(r.tier, r.beep_code);
        playBeepPattern(r.beep_code, muted);
        trace.push(`3. Server accepted (${r.tier}). ${r.rule_reason}`);
        setTimeout(() => playBeepPattern('ACK', muted), 950);
        ladderTrace = trace;
        await refreshAll();
        return;
      } catch {
        trace.push('   BLE relay failed. Walking down ladder...');
      }
    } else {
      trace.push('2. BLE -> Patient Phone: UNAVAILABLE.');
    }

    if (wifiAvailable) {
      trace.push('3. Direct Open Wi-Fi: CONNECTED. Uploading...');
      try {
        const res = await fetch(`${API_URL}/api/v1/readings/sync`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ patient_id: selectedPatientId, readings: [{ ...readingObj, source: 'WIFI_DIRECT' }] }),
        });
        if (!res.ok) throw new Error('Wi-Fi upload failed');
        const data = await res.json();
        const r = data.results[0].reading;
        updateHardwareIndicators(r.tier, r.beep_code);
        playBeepPattern(r.beep_code, muted);
        trace.push(`4. Wi-Fi upload accepted (${r.tier}).`);
        ladderTrace = trace;
        await refreshAll();
        return;
      } catch {
        trace.push('   Wi-Fi upload failed. Walking down ladder...');
      }
    } else {
      trace.push('3. Direct Open Wi-Fi: UNAVAILABLE.');
    }

    if (gsmAvailable && selectedPatient) {
      trace.push('4. GSM Module (SMS-only): Encoding 28B Base64 + HMAC packet...');
      try {
        const encRes = await fetch(`${API_URL}/api/v1/sms/encode-sim`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            device_id: selectedPatient.device_id,
            systolic: readingObj.systolic,
            diastolic: readingObj.diastolic,
            heart_rate: readingObj.heart_rate,
            symptoms_flag: readingObj.symptoms.length > 0,
            battery_pct: readingObj.battery_pct,
          }),
        });
        const enc = await encRes.json();
        trace.push(`   Encoded (ctr=${enc.counter}): ${enc.payload_b64}`);

        const smsRes = await fetch(`${API_URL}/api/v1/sms/inbound`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ from_number: selectedPatient.phone, body: enc.payload_b64 }),
        });
        if (!smsRes.ok) throw new Error(`SMS gateway HTTP ${smsRes.status}`);
        const smsData = await smsRes.json();
        const r = smsData.result.reading;
        updateHardwareIndicators(r.tier, r.beep_code);
        playBeepPattern(r.beep_code, muted);
        trace.push(`5. Listening Line verified HMAC & sent ${smsData.device_ack} to cuff.`);
        setTimeout(() => playBeepPattern('ACK', muted), 1000);
        ladderTrace = trace;
        await refreshAll();
        return;
      } catch (e) {
        trace.push(`   GSM SMS failed (${e.message}).`);
      }
    } else {
      trace.push('4. GSM SMS: UNAVAILABLE.');
    }

    flashQueue = [...flashQueue, readingObj];
    ledColor = '#dc2626';
    ledLabel = 'ALERT NOT SENT — SEEK CLINIC';
    lastBeep = 'NOT_SENT';
    playBeepPattern('NOT_SENT', muted);
    trace.push(`5. LOCAL ALARM: 5 short beeps! Stored in flash (${flashQueue.length} pending).`);
    ladderTrace = trace;
  }

  async function flushFlashQueue() {
    if (flashQueue.length === 0) return;
    try {
      const res = await fetch(`${API_URL}/api/v1/readings/sync`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          patient_id: selectedPatientId,
          readings: flashQueue.map((r) => ({ ...r, source: 'BLE_PHONE' })),
        }),
      });
      if (res.ok) {
        flashQueue = [];
        playBeepPattern('ACK', muted);
        await refreshAll();
      }
    } catch {
      backendError = 'Flush failed — backend unreachable.';
    }
  }

  async function ackAlert(id) {
    await fetch(`${API_URL}/api/v1/alerts/${id}/ack`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ acknowledged_by: 'Dr. Kofi Mensah', role: activeRole }),
    });
    await refreshAll();
  }

  async function timeoutAlert(id) {
    await fetch(`${API_URL}/api/v1/alerts/${id}/escalate-timeout`, { method: 'POST' });
    await refreshAll();
  }

  async function resolveAlert(id) {
    await fetch(`${API_URL}/api/v1/alerts/${id}/resolve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        resolved_by: 'Dr. Kofi Mensah',
        role: activeRole,
        outcome_code: resolveOutcome,
        note: 'Reviewed via Clinician Console',
      }),
    });
    await refreshAll();
  }

  async function sendPatientPrompt(alertId, response) {
    await fetch(`${API_URL}/api/v1/alerts/${alertId}/patient-response`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ response }),
    });
    await refreshAll();
  }

  async function saveThresholds() {
    if (!selectedPatient) return;
    const th = selectedPatient.thresholds;
    const res = await fetch(`${API_URL}/api/v1/patients/${selectedPatientId}/thresholds`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        updated_by: 'Dr. Kofi Mensah',
        role: activeRole,
        low_sys_threshold: th.low_sys,
        advisory_sys_threshold: th.advisory_sys,
        advisory_dia_threshold: th.advisory_dia,
        urgent_sys_threshold: Number(editUrgentSys),
        urgent_dia_threshold: Number(editUrgentDia),
        emergency_sys_threshold: th.emergency_sys,
        emergency_dia_threshold: th.emergency_dia,
        reason: editReason,
      }),
    });
    if (!res.ok) {
      const err = await res.json();
      backendError = err.detail || 'Threshold update denied';
    }
    await refreshAll();
  }

  async function toggleOutage() {
    const next = sysStatus.sms_gateway !== 'OUTAGE';
    await fetch(`${API_URL}/api/v1/system/telecom-outage`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ outage: next }),
    });
    await refreshAll();
  }

  function connectWs() {
    try {
      ws = new WebSocket(WS_URL);
      ws.onopen = () => { wsConnected = true; };
      ws.onclose = () => { wsConnected = false; };
      ws.onmessage = () => { refreshAll(); };
    } catch {
      wsConnected = false;
    }
  }

  onMount(() => {
    refreshAll();
    connectWs();
  });

  onDestroy(() => {
    if (ws) ws.close();
  });
</script>

<TopNav
  bind:activeTab
  bind:activeRole
  bind:selectedPatientId
  {patients}
  openAlertCount={openAlerts.length}
  {wsConnected}
  onPatientChange={refreshAll}
/>

<main class="workspace">
  {#if backendError}
    <div class="error-strip">{backendError}</div>
  {/if}

  {#if activeTab === 'cuff'}
    <CuffSimulator
      {selectedPatient}
      bind:cuffSys
      bind:cuffDia
      bind:cuffHr
      bind:cuffSymptoms
      bind:cuffQuality
      bind:cuffBattery
      bind:simulateDelayed
      bind:muted
      bind:bleAvailable
      bind:wifiAvailable
      bind:gsmAvailable
      {ledColor}
      {ledLabel}
      {lastBeep}
      {ladderTrace}
      {flashQueue}
      onMeasure={runCuffMeasurement}
      onFlush={flushFlashQueue}
    />
  {:else if activeTab === 'patient'}
    <PatientMobile
      {patientDetail}
      {latestReading}
      latestAlert={latestAlertForPatient}
      {facilities}
      {telecomLogs}
      onPatientPrompt={sendPatientPrompt}
    />
  {:else if activeTab === 'clinician'}
    <ClinicianConsole
      {activeRole}
      {selectedPatientId}
      {patientDetail}
      {alerts}
      {facilities}
      {telecomLogs}
      {auditLogs}
      {sysStatus}
      bind:editUrgentSys
      bind:editUrgentDia
      bind:editReason
      bind:resolveOutcome
      onAck={ackAlert}
      onTimeout={timeoutAlert}
      onResolve={resolveAlert}
      onSaveThresholds={saveThresholds}
      onToggleOutage={toggleOutage}
    />
  {/if}
</main>

<style>
  .workspace {
    max-width: 1360px;
    margin: 0 auto;
    padding: 24px;
  }
  .error-strip {
    background: var(--status-emergency-bg);
    border: 1px solid #fecaca;
    color: #991b1b;
    padding: 10px 14px;
    border-radius: var(--radius-md);
    font-size: 13px;
    margin-bottom: 16px;
  }
</style>
