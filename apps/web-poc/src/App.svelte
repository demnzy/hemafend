<script>
  import { onMount } from 'svelte';
  import TopNav from './lib/components/TopNav.svelte';
  import VisualJourney from './lib/components/VisualJourney.svelte';

  const API_URL = import.meta.env.VITE_API_URL || '';

  let selectedPatientId = $state('PT-001');
  let muted = $state(false);

  let patients = $state([
    {
      id: 'PT-001',
      name: 'Amara Okafor',
      region: 'Minna, Chanchaga',
      device_id: 'HF-0001',
      phone: '+234-803-555-0142',
      preferred_language: 'en',
      specialist_name: 'Dr. Kofi Mensah',
      hospital_name: 'General Hospital Minna',
      thresholds: { low_sys: 90, advisory_sys: 135, advisory_dia: 85, urgent_sys: 160, urgent_dia: 100, emergency_sys: 180, emergency_dia: 120 },
    },
    {
      id: 'PT-002',
      name: 'Ibrahim Danjuma',
      region: 'Minna, Bosso',
      device_id: 'HF-0002',
      phone: '+234-805-555-0188',
      preferred_language: 'ha',
      specialist_name: 'Dr. Sadiq Abdullahi',
      hospital_name: 'General Hospital Minna',
      thresholds: { low_sys: 90, advisory_sys: 135, advisory_dia: 85, urgent_sys: 160, urgent_dia: 100, emergency_sys: 180, emergency_dia: 120 },
    },
  ]);

  let readingsByPatient = $state({
    'PT-001': [
      {
        systolic: 136,
        diastolic: 86,
        heart_rate: 76,
        tier: 'ADVISORY',
        is_delayed: false,
        advice: 'Your blood pressure is slightly high. Rest quietly for 10 minutes, then check again.',
        recorded_at: new Date(Date.now() - 3600000).toISOString(),
      },
      {
        systolic: 132,
        diastolic: 84,
        heart_rate: 74,
        tier: 'NORMAL',
        is_delayed: false,
        advice: 'Your blood pressure is in your normal range.',
        recorded_at: new Date(Date.now() - 7200000).toISOString(),
      },
      {
        systolic: 141,
        diastolic: 88,
        heart_rate: 79,
        tier: 'ADVISORY',
        is_delayed: false,
        advice: 'Slightly elevated.',
        recorded_at: new Date(Date.now() - 10800000).toISOString(),
      },
      {
        systolic: 126,
        diastolic: 80,
        heart_rate: 71,
        tier: 'NORMAL',
        is_delayed: false,
        advice: 'Your blood pressure is in your normal range.',
        recorded_at: new Date(Date.now() - 14400000).toISOString(),
      },
      {
        systolic: 130,
        diastolic: 82,
        heart_rate: 73,
        tier: 'NORMAL',
        is_delayed: false,
        advice: 'Your blood pressure is in your normal range.',
        recorded_at: new Date(Date.now() - 18000000).toISOString(),
      },
    ],
    'PT-002': [
      {
        systolic: 124,
        diastolic: 79,
        heart_rate: 70,
        tier: 'NORMAL',
        is_delayed: false,
        advice: 'Matsin jinin ku yana cikin kyakkyawan yanayi.',
        recorded_at: new Date(Date.now() - 3600000).toISOString(),
      },
      {
        systolic: 129,
        diastolic: 82,
        heart_rate: 72,
        tier: 'NORMAL',
        is_delayed: false,
        advice: 'Matsin jinin ku yana cikin kyakkyawan yanayi.',
        recorded_at: new Date(Date.now() - 7200000).toISOString(),
      },
      {
        systolic: 118,
        diastolic: 76,
        heart_rate: 68,
        tier: 'NORMAL',
        is_delayed: false,
        advice: 'Matsin jinin ku yana cikin kyakkyawan yanayi.',
        recorded_at: new Date(Date.now() - 10800000).toISOString(),
      },
    ],
  });

  let alerts = $state([]);
  let telecomLogs = $state([]);

  let selectedPatient = $derived(patients.find((p) => p.id === selectedPatientId) || patients[0]);
  let patientDetail = $derived({
    patient: selectedPatient,
    readings: readingsByPatient[selectedPatientId] || [],
  });
  let latestReading = $derived(patientDetail.readings[0] || null);
  let latestAlertForPatient = $derived(
    alerts.find((a) => a.patient_id === selectedPatientId && a.state !== 'RESOLVED') || null
  );

  async function refreshAll() {
    if (!API_URL) return;
    try {
      const [pRes, dRes, aRes, tRes] = await Promise.all([
        fetch(`${API_URL}/api/v1/patients`),
        fetch(`${API_URL}/api/v1/patients/${selectedPatientId}`),
        fetch(`${API_URL}/api/v1/alerts`),
        fetch(`${API_URL}/api/v1/telecom/logs`),
      ]);
      if (!pRes.ok) return;
      patients = await pRes.json();
      const detail = await dRes.json();
      readingsByPatient = { ...readingsByPatient, [selectedPatientId]: detail.readings };
      alerts = await aRes.json();
      telecomLogs = await tRes.json();
    } catch {
      // Standalone mode
    }
  }

  async function runScenario(sc) {
    let route = 'LOCAL_ALARM';
    if (sc.ble) route = 'BLE_PHONE';
    else if (sc.wifi) route = 'WIFI_DIRECT';
    else if (sc.gsm) route = 'GSM_SMS';

    if (API_URL) {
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
        // Standalone fallback
      }
    }

    const tier =
      sc.sys >= 180 || sc.dia >= 120 || (sc.symptoms.length > 0 && sc.sys >= 135)
        ? 'EMERGENCY'
        : sc.sys >= 160 || sc.dia >= 100 || sc.id === 'rising'
        ? 'URGENT'
        : sc.sys < 90
        ? 'LOW_BP'
        : 'NORMAL';

    const outcome = buildOutcome(tier, route, null);
    readingsByPatient = {
      ...readingsByPatient,
      [selectedPatientId]: [
        {
          systolic: sc.sys,
          diastolic: sc.dia,
          heart_rate: sc.hr,
          tier,
          is_delayed: route === 'LOCAL_ALARM',
          advice: outcome.patientMsg,
          recorded_at: new Date().toISOString(),
        },
        ...(readingsByPatient[selectedPatientId] || []),
      ],
    };

    if (tier === 'URGENT' || tier === 'EMERGENCY') {
      const aid = Date.now();
      alerts = [{ id: aid, patient_id: selectedPatientId, severity: tier, state: 'OPEN', patient_response: 'PENDING' }, ...alerts];
      if (route !== 'LOCAL_ALARM') {
        telecomLogs = [
          {
            direction: 'OUTBOUND_SMS',
            from_number: '+234-800-HEMA-SMS',
            to_number: selectedPatient.phone,
            payload: `HemaFend: ${outcome.patientMsg}`,
            created_at: new Date().toISOString(),
          },
          ...telecomLogs,
        ];
      }
    }
    return outcome;
  }

  function buildOutcome(tier, route, advice) {
    if (route === 'LOCAL_ALARM') {
      return {
        tier,
        route,
        patientMsg: 'The cuff sounded 5 urgent beeps because nothing could be sent. Go to the nearest clinic. Reading saved in cuff.',
        doctorMsg: 'Will get the delayed reading once the cuff finds signal again.',
        hospitalMsg: 'Nothing sent yet.',
      };
    }
    if (tier === 'EMERGENCY') {
      return {
        tier,
        route,
        patientMsg: advice || 'Your BP is dangerously high. Sit or lie down right away. Your doctor and nearby hospital have been alerted.',
        doctorMsg: 'Gets an urgent text message with your BP, symptoms, and phone number.',
        hospitalMsg: 'Gets an automated phone call so the triage desk can prepare.',
      };
    }
    if (tier === 'URGENT') {
      return {
        tier,
        route,
        patientMsg: advice || 'Your reading is high or climbing. Rest quietly for 10 minutes and let us know if you feel OK.',
        doctorMsg: 'Sees the alert and your recent trend for follow-up.',
        hospitalMsg: 'Only called if your doctor does not reply within 1 minute.',
      };
    }
    return {
      tier,
      route,
      patientMsg: advice || 'Your blood pressure is in your target range. Keep following your daily plan.',
      doctorMsg: 'Chart updates quietly in the background.',
      hospitalMsg: 'Nothing sent.',
    };
  }

  async function sendPatientPrompt(alertId, response) {
    alerts = alerts.map((a) => (a.id === alertId ? { ...a, patient_response: response, state: response === 'IM_OK' ? 'ACKNOWLEDGED' : 'OPEN' } : a));
    if (!API_URL) return;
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
  bind:selectedPatientId
  {patients}
  bind:muted
  onPatientChange={refreshAll}
/>

<main class="workspace">
  <VisualJourney
    {selectedPatient}
    {patientDetail}
    {latestReading}
    latestAlert={latestAlertForPatient}
    {telecomLogs}
    onRunScenario={runScenario}
    onPatientPrompt={sendPatientPrompt}
    {muted}
  />
</main>

<style>
  .workspace {
    max-width: 1400px;
    margin: 0 auto;
    padding: 14px 20px 24px;
  }
  @media (max-width: 768px) {
    .workspace {
      padding: 12px 14px 24px;
    }
  }
</style>
