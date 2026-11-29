<script>
  import { onMount, onDestroy } from 'svelte';
  import TopNav from './lib/components/TopNav.svelte';
  import VisualJourney from './lib/components/VisualJourney.svelte';
  import PatientMobile from './lib/components/PatientMobile.svelte';
  import ClinicianConsole from './lib/components/ClinicianConsole.svelte';

  const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
  const WS_URL =
    import.meta.env.VITE_WS_URL ||
    API_URL.replace(/^http/, 'ws') + '/ws/dashboard';

  let activeTab = $state('demo'); // demo | patient | clinician
  let activeRole = $state('CLINICIAN');
  let selectedPatientId = $state('PT-001');

  let patients = $state([
    {
      id: 'PT-001',
      name: 'Amara Okafor',
      region: 'Minna — Chanchaga',
      device_id: 'HF-0001',
      phone: '+234-803-555-0142',
      specialist_name: 'Dr. Kofi Mensah',
      hospital_name: 'General Hospital Minna',
      thresholds: { low_sys: 90, advisory_sys: 135, advisory_dia: 85, urgent_sys: 160, urgent_dia: 100, emergency_sys: 180, emergency_dia: 120 },
    },
  ]);
  let patientDetail = $state(null);
  let alerts = $state([]);
  let facilities = $state([]);
  let telecomLogs = $state([]);
  let auditLogs = $state([]);
  let sysStatus = $state({ api: 'LOCAL_DEMO', sms_gateway: 'HEALTHY', pytorch_model: 'ACTIVE_HYBRID', rule_version: 'RPT-RULES-v1.0' });
  let wsConnected = $state(false);
  let muted = $state(false);
  let ws;

  let editUrgentSys = $state(160);
  let editUrgentDia = $state(100);
  let editReason = $state('Routine clinical review');
  let resolveOutcome = $state('advised');

  let selectedPatient = $derived(patients.find((p) => p.id === selectedPatientId) || patients[0]);
  let openAlerts = $derived(alerts.filter((a) => a.state !== 'RESOLVED'));
  let latestReading = $derived(patientDetail?.readings?.[0] || null);
  let latestAlertForPatient = $derived(
    alerts.find((a) => a.patient_id === selectedPatientId && a.state !== 'RESOLVED') || null
  );

  async function refreshAll() {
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
      if (!pRes.ok) return;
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
      // Graceful standalone mode on Vercel if backend is not yet connected
    }
  }

  async function runScenario(sc) {
    const readingObj = {
      event_id: crypto.randomUUID(),
      systolic: sc.sys,
      diastolic: sc.dia,
      heart_rate: sc.hr,
      symptoms: sc.symptoms,
      quality_flag: 'VALID',
      battery_pct: 84,
      recorded_at: new Date().toISOString(),
    };

    // Determine expected route & messages
    let route = 'LOCAL_ALARM';
    if (sc.ble) route = 'BLE_PHONE';
    else if (sc.wifi) route = 'WIFI_DIRECT';
    else if (sc.gsm) route = 'GSM_SMS';

    // Try live backend first
    try {
      if (route === 'BLE_PHONE' || route === 'WIFI_DIRECT') {
        const res = await fetch(`${API_URL}/api/v1/readings/sync`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ patient_id: selectedPatientId, readings: [{ ...readingObj, source: route }] }),
        });
        if (res.ok) {
          const data = await res.json();
          const r = data.results[0].reading;
          await refreshAll();
          return buildOutcome(r.tier, route, r.advice);
        }
      } else if (route === 'GSM_SMS') {
        const encRes = await fetch(`${API_URL}/api/v1/sms/encode-sim`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            device_id: selectedPatient.device_id,
            systolic: sc.sys,
            diastolic: sc.dia,
            heart_rate: sc.hr,
            symptoms_flag: sc.symptoms.length > 0,
            battery_pct: 84,
          }),
        });
        if (encRes.ok) {
          const enc = await encRes.json();
          const smsRes = await fetch(`${API_URL}/api/v1/sms/inbound`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ from_number: selectedPatient.phone, body: enc.payload_b64 }),
          });
          if (smsRes.ok) {
            const smsData = await smsRes.json();
            const r = smsData.result.reading;
            await refreshAll();
            return buildOutcome(r.tier, 'GSM_SMS', r.advice);
          }
        }
      }
    } catch {
      // Fallback to in-browser simulation response when running standalone
    }

    const fallbackTier =
      sc.sys >= 180 || sc.dia >= 120 || (sc.symptoms.length > 0 && sc.sys >= 135)
        ? 'EMERGENCY'
        : sc.sys >= 160 || sc.dia >= 100 || sc.id === 'rising'
        ? 'URGENT'
        : sc.sys < 90
        ? 'LOW_BP'
        : 'NORMAL';

    return buildOutcome(fallbackTier, route, null);
  }

  function buildOutcome(tier, route, advice) {
    if (route === 'LOCAL_ALARM') {
      return {
        tier,
        route,
        patientMsg: 'Cuff sounds 5 urgent beeps: alert could not be sent. Go to nearest clinic and reading is saved in cuff memory.',
        doctorMsg: 'Will receive delayed reading automatically once cuff reaches signal.',
        hospitalMsg: 'Standby.',
      };
    }
    if (tier === 'EMERGENCY') {
      return {
        tier,
        route,
        patientMsg: advice || 'Emergency level detected. Rest immediately—your doctor and nearby hospital have been alerted.',
        doctorMsg: 'Receives urgent SMS + live dashboard alert with BP, symptoms, and patient phone.',
        hospitalMsg: 'Receives automated voice call alerting triage desk to prepare for incoming patient.',
      };
    }
    if (tier === 'URGENT') {
      return {
        tier,
        route,
        patientMsg: advice || 'Reading is high or trending upward. Rest quietly and confirm in the app if you feel OK.',
        doctorMsg: 'Alert added to clinician triage queue with trend history for follow-up.',
        hospitalMsg: 'Notified only if doctor does not respond within 1 minute.',
      };
    }
    return {
      tier,
      route,
      patientMsg: advice || 'Your blood pressure is in target range. Reading saved to your history.',
      doctorMsg: 'Updated quietly in patient chart; no interruption.',
      hospitalMsg: 'Standby.',
    };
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
    await fetch(`${API_URL}/api/v1/patients/${selectedPatientId}/thresholds`, {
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
  {#if activeTab === 'demo'}
    <VisualJourney
      {selectedPatient}
      onRunScenario={runScenario}
      bind:muted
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
    max-width: 1280px;
    margin: 0 auto;
    padding: 24px;
  }
</style>
