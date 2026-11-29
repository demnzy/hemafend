<script>
  import { onMount } from 'svelte';
  import TopNav from './lib/components/TopNav.svelte';
  import VisualJourney from './lib/components/VisualJourney.svelte';
  import PatientMobile from './lib/components/PatientMobile.svelte';

  const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

  let activeTab = $state('demo'); // demo | patient
  let selectedPatientId = $state('PT-001');
  let muted = $state(false);

  let patients = $state([
    {
      id: 'PT-001',
      name: 'Amara Okafor',
      region: 'Minna — Chanchaga',
      device_id: 'HF-0001',
      phone: '+234-803-555-0142',
      preferred_language: 'en',
      specialist_name: 'Dr. Kofi Mensah',
      hospital_name: 'General Hospital Minna',
      thresholds: { low_sys: 90, advisory_sys: 135, advisory_dia: 85, urgent_sys: 160, urgent_dia: 100, emergency_sys: 180, emergency_dia: 120 },
    },
  ]);

  let patientDetail = $state({
    patient: patients[0],
    readings: [
      {
        systolic: 136,
        diastolic: 86,
        heart_rate: 76,
        tier: 'ADVISORY',
        is_delayed: false,
        advice: 'Your blood pressure is mildly elevated. Sit quietly for 10 minutes with feet flat and take a repeat reading.',
        recorded_at: new Date(Date.now() - 3600000).toISOString(),
      },
    ],
  });

  let alerts = $state([]);
  let facilities = $state([
    {
      name: 'General Hospital Minna',
      address: 'Hospital Road, Minna, Niger State',
      hours: '24/7 Emergency',
      phone: '+234-800-555-0911',
    },
  ]);
  let telecomLogs = $state([]);

  let selectedPatient = $derived(patients.find((p) => p.id === selectedPatientId) || patients[0]);
  let latestReading = $derived(patientDetail?.readings?.[0] || null);
  let latestAlertForPatient = $derived(
    alerts.find((a) => a.patient_id === selectedPatientId && a.state !== 'RESOLVED') || null
  );

  async function refreshAll() {
    try {
      const [pRes, dRes, aRes, fRes, tRes] = await Promise.all([
        fetch(`${API_URL}/api/v1/patients`),
        fetch(`${API_URL}/api/v1/patients/${selectedPatientId}`),
        fetch(`${API_URL}/api/v1/alerts`),
        fetch(`${API_URL}/api/v1/facilities`),
        fetch(`${API_URL}/api/v1/telecom/logs`),
      ]);
      if (!pRes.ok) return;
      patients = await pRes.json();
      patientDetail = await dRes.json();
      alerts = await aRes.json();
      facilities = await fRes.json();
      telecomLogs = await tRes.json();
    } catch {
      // Standalone mode when backend is not running
    }
  }

  async function runScenario(sc) {
    let route = 'LOCAL_ALARM';
    if (sc.ble) route = 'BLE_PHONE';
    else if (sc.wifi) route = 'WIFI_DIRECT';
    else if (sc.gsm) route = 'GSM_SMS';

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
      // Standalone local state update so Patient View & notifications stay in sync
    }

    const fallbackTier =
      sc.sys >= 180 || sc.dia >= 120 || (sc.symptoms.length > 0 && sc.sys >= 135)
        ? 'EMERGENCY'
        : sc.sys >= 160 || sc.dia >= 100 || sc.id === 'rising'
        ? 'URGENT'
        : sc.sys < 90
        ? 'LOW_BP'
        : 'NORMAL';

    const outcome = buildOutcome(fallbackTier, route, null);
    patientDetail = {
      ...patientDetail,
      readings: [
        {
          systolic: sc.sys,
          diastolic: sc.dia,
          heart_rate: sc.hr,
          tier: fallbackTier,
          is_delayed: route === 'LOCAL_ALARM',
          advice: outcome.patientMsg,
          recorded_at: new Date().toISOString(),
        },
        ...(patientDetail?.readings || []),
      ],
    };
    return outcome;
  }

  function buildOutcome(tier, route, advice) {
    if (route === 'LOCAL_ALARM') {
      return {
        tier,
        route,
        patientMsg: 'Cuff sounds 5 urgent beeps: alert could not be sent. Go to nearest clinic; reading is saved in cuff memory.',
        doctorMsg: 'Will receive delayed reading automatically once cuff reaches signal.',
        hospitalMsg: 'Standby.',
      };
    }
    if (tier === 'EMERGENCY') {
      return {
        tier,
        route,
        patientMsg: advice || 'Emergency level detected. Rest immediately—your doctor and nearby hospital have been alerted.',
        doctorMsg: 'Receives urgent SMS + alert with BP, symptoms, and patient phone.',
        hospitalMsg: 'Receives automated voice call alerting triage desk to prepare for incoming patient.',
      };
    }
    if (tier === 'URGENT') {
      return {
        tier,
        route,
        patientMsg: advice || 'Reading is high or trending upward. Rest quietly and confirm in the app if you feel OK.',
        doctorMsg: 'Alert queued with trend history for clinician follow-up.',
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

  async function sendPatientPrompt(alertId, response) {
    try {
      await fetch(`${API_URL}/api/v1/alerts/${alertId}/patient-response`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ response }),
      });
      await refreshAll();
    } catch {
      // Ignore in standalone mode
    }
  }

  onMount(refreshAll);
</script>

<TopNav
  bind:activeTab
  bind:selectedPatientId
  {patients}
  onPatientChange={refreshAll}
/>

<main class="workspace">
  {#if activeTab === 'demo'}
    <VisualJourney
      {selectedPatient}
      onRunScenario={runScenario}
      bind:muted
    />
  {:else}
    <PatientMobile
      {patientDetail}
      {latestReading}
      latestAlert={latestAlertForPatient}
      {facilities}
      {telecomLogs}
      onPatientPrompt={sendPatientPrompt}
    />
  {/if}
</main>

<style>
  .workspace {
    max-width: 1200px;
    margin: 0 auto;
    padding: 24px;
  }
</style>
