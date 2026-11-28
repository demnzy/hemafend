<script>
  import { onMount, onDestroy } from 'svelte';
  import { playBeepPattern } from './lib/beepAudio.js';

  const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
  const WS_URL =
    import.meta.env.VITE_WS_URL ||
    API_URL.replace(/^http/, 'ws') + '/ws/dashboard';

  // Global navigation & RBAC demo state
  let activeTab = $state('cuff'); // cuff | patient | clinician
  let activeRole = $state('CLINICIAN'); // CLINICIAN | SUPERVISOR | ADMIN
  let selectedPatientId = $state('PT-001');

  // Backend data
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

  // Interactive Cuff Simulator state
  let cuffSys = $state(136);
  let cuffDia = $state(86);
  let cuffHr = $state(76);
  let cuffSymptoms = $state([]);
  let cuffQuality = $state('VALID');
  let cuffBattery = $state(84);
  let simulateDelayed = $state(false);
  let muted = $state(false);

  // Connectivity Ladder toggles
  let bleAvailable = $state(true);
  let wifiAvailable = $state(true);
  let gsmAvailable = $state(true);

  // Cuff Hardware Feedback state
  let ledColor = $state('#00f5ff'); // green | amber | red | cyan
  let ledLabel = $state('STANDBY');
  let lastBeep = $state('NONE');
  let ladderTrace = $state([]);
  let flashQueue = $state([]);

  // Threshold editor state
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

  const SYMPTOM_OPTIONS = [
    { id: 'chest_pain', label: 'Chest Pain' },
    { id: 'severe_headache', label: 'Severe Headache' },
    { id: 'confusion', label: 'Confusion' },
    { id: 'weakness', label: 'Weakness' },
    { id: 'vision_change', label: 'Vision Change' },
  ];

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

  function applyPreset(sys, dia, hr, symptoms = [], quality = 'VALID') {
    cuffSys = sys;
    cuffDia = dia;
    cuffHr = hr;
    cuffSymptoms = [...symptoms];
    cuffQuality = quality;
  }

  function toggleSymptom(id) {
    if (cuffSymptoms.includes(id)) {
      cuffSymptoms = cuffSymptoms.filter((s) => s !== id);
    } else {
      cuffSymptoms = [...cuffSymptoms, id];
    }
  }

  function updateHardwareIndicators(tier, beep) {
    lastBeep = beep;
    if (beep === 'BAD_FIT' || tier === 'ADVISORY' || tier === 'LOW_BP') {
      ledColor = '#ffd166';
      ledLabel = `${tier} (${beep})`;
    } else if (tier === 'URGENT') {
      ledColor = '#ff9f1c';
      ledLabel = 'URGENT — 3 MEDIUM BEEPS';
    } else if (tier === 'EMERGENCY') {
      ledColor = '#ff4d6d';
      ledLabel = 'EMERGENCY — SOS PATTERN';
    } else {
      ledColor = '#38f9d7';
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
    trace.push(`1. Cuff measured ${readingObj.systolic}/${readingObj.diastolic} mmHg (HR ${readingObj.heart_rate})`);

    // Walk Connectivity Ladder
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
        trace.push(`3. Server accepted (${r.tier}). Rule: ${r.rule_reason}`);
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
      trace.push('4. GSM Module (SMS-only SIM): Encoding 28-byte Base64 + HMAC packet...');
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
        trace.push(`   Encoded (${enc.bytes}B, ctr=${enc.counter}): ${enc.payload_b64}`);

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
        trace.push(`5. Listening Line verified HMAC & sent ${smsData.device_ack} back to cuff.`);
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

    // Step 4 of Ladder: Local Alarm + Flash Queue
    flashQueue = [...flashQueue, readingObj];
    ledColor = '#ff4d6d';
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

  function tierColor(tier) {
    if (tier === 'EMERGENCY') return '#ff4d6d';
    if (tier === 'URGENT') return '#ff9f1c';
    if (tier === 'ADVISORY' || tier === 'LOW_BP') return '#ffd166';
    return '#38f9d7';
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

<div class="shell">
  <header class="topbar">
    <div class="brand">
      <img src="/emblem.png" alt="HemaFend" class="logo" />
      <div>
        <h1>Hema<span>Fend</span></h1>
        <p>Low-Connectivity Hypertension Monitoring &amp; Escalation POC</p>
      </div>
    </div>

    <div class="nav-tabs">
      <button class:active={activeTab === 'cuff'} onclick={() => (activeTab = 'cuff')}>
        1. Cuff &amp; Ladder Simulator
      </button>
      <button class:active={activeTab === 'patient'} onclick={() => (activeTab = 'patient')}>
        2. Patient App (Android)
      </button>
      <button class:active={activeTab === 'clinician'} onclick={() => (activeTab = 'clinician')}>
        3. Clinician Console {#if openAlerts.length > 0}<span class="badge-err">{openAlerts.length}</span>{/if}
      </button>
    </div>

    <div class="top-controls">
      <label class="ctrl">
        Patient
        <select bind:value={selectedPatientId} onchange={refreshAll}>
          {#each patients as p}
            <option value={p.id}>{p.id} — {p.name}</option>
          {/each}
        </select>
      </label>
      <label class="ctrl">
        Role
        <select bind:value={activeRole}>
          <option value="CLINICIAN">Clinician</option>
          <option value="SUPERVISOR">Supervisor</option>
          <option value="ADMIN">Facility Admin</option>
        </select>
      </label>
    </div>
  </header>

  {#if backendError}
    <div class="alert-banner">{backendError}</div>
  {/if}

  <!-- TAB 1: INTERACTIVE CUFF & CONNECTIVITY LADDER -->
  {#if activeTab === 'cuff'}
    <div class="grid-2">
      <section class="panel">
        <div class="panel-head">
          <h2>Upper-Arm Cuff Hardware Simulator</h2>
          <label class="mute-toggle">
            <input type="checkbox" bind:checked={muted} /> Mute Audio
          </label>
        </div>

        <!-- Hardware LED & Status Strip -->
        <div class="hw-strip">
          <div class="led-dot" style="background: {ledColor}; box-shadow: 0 0 14px {ledColor}"></div>
          <div class="hw-info">
            <div class="hw-state">{ledLabel}</div>
            <small>Device: {selectedPatient?.device_id || 'HF-0001'} • AA Cells: {cuffBattery}% • Last Beep: {lastBeep}</small>
          </div>
        </div>

        <div class="presets">
          <button onclick={() => applyPreset(116, 74, 70)}>Normal (116/74)</button>
          <button onclick={() => applyPreset(84, 56, 66)}>Low BP (84/56)</button>
          <button onclick={() => applyPreset(142, 88, 78)}>Advisory (142/88)</button>
          <button onclick={() => applyPreset(164, 102, 88)}>Urgent (164/102)</button>
          <button class="danger" onclick={() => applyPreset(188, 122, 106)}>Emergency (188/122)</button>
          <button class="danger" onclick={() => applyPreset(148, 92, 94, ['chest_pain'])}>BP + Chest Pain</button>
          <button onclick={() => applyPreset(120, 80, 75, [], 'MOTION_ARTIFACT')}>Bad Fit / Motion</button>
        </div>

        <div class="sliders">
          <label>Systolic: <strong>{cuffSys} mmHg</strong>
            <input type="range" min="65" max="230" bind:value={cuffSys} />
          </label>
          <label>Diastolic: <strong>{cuffDia} mmHg</strong>
            <input type="range" min="40" max="150" bind:value={cuffDia} />
          </label>
          <label>Heart Rate: <strong>{cuffHr} bpm</strong>
            <input type="range" min="35" max="160" bind:value={cuffHr} />
          </label>
        </div>

        <div class="symptoms">
          <span class="lbl">Patient Symptoms:</span>
          {#each SYMPTOM_OPTIONS as sym}
            <label class="chk">
              <input type="checkbox" checked={cuffSymptoms.includes(sym.id)} onchange={() => toggleSymptom(sym.id)} />
              {sym.label}
            </label>
          {/each}
        </div>

        <div class="symptoms">
          <label class="chk">
            <input type="checkbox" bind:checked={simulateDelayed} /> Backdate 2h (Test Delayed / Offline Queue Provenance)
          </label>
        </div>

        <button class="primary-btn" onclick={runCuffMeasurement}>Take Measurement &amp; Walk Connectivity Ladder</button>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>Connectivity Ladder &amp; Flash Buffer</h2>
          <span class="tag">{flashQueue.length} in Flash</span>
        </div>

        <div class="ladder-toggles">
          <label class="toggle-card" class:on={bleAvailable}>
            <input type="checkbox" bind:checked={bleAvailable} />
            <div><strong>1. Bluetooth LE (Phone)</strong><small>Low-power sync via patient app</small></div>
          </label>
          <label class="toggle-card" class:on={wifiAvailable}>
            <input type="checkbox" bind:checked={wifiAvailable} />
            <div><strong>2. Direct Open Wi-Fi</strong><small>No data plan; device uploads directly</small></div>
          </label>
          <label class="toggle-card" class:on={gsmAvailable}>
            <input type="checkbox" bind:checked={gsmAvailable} />
            <div><strong>3. GSM SMS (Own SIM)</strong><small>28-byte Base64 + HMAC to Listening Line</small></div>
          </label>
        </div>

        <div class="trace-box">
          <div class="lbl">Execution Trace</div>
          {#if ladderTrace.length === 0}
            <p class="muted">Trigger a measurement to watch the cuff walk down the connectivity ladder.</p>
          {:else}
            {#each ladderTrace as line}
              <div class="trace-line">{line}</div>
            {/each}
          {/if}
        </div>

        {#if flashQueue.length > 0}
          <div class="flash-box">
            <strong>Offline Flash Queue ({flashQueue.length} unsynced)</strong>
            <button class="btn-sm" onclick={flushFlashQueue}>Flush Flash Queue Now</button>
          </div>
        {/if}
      </section>
    </div>
  {/if}

  <!-- TAB 2: PATIENT ANDROID COMPANION -->
  {#if activeTab === 'patient'}
    <div class="phone-frame">
      <div class="phone-head">
        <img src="/emblem.png" alt="HemaFend" class="logo-sm" />
        <div>
          <strong>{patientDetail?.patient?.name || 'Patient'}</strong>
          <small>{patientDetail?.patient?.region} • Lang: {patientDetail?.patient?.preferred_language?.toUpperCase()}</small>
        </div>
      </div>

      {#if latestReading}
        <div class="p-card">
          <div class="p-row">
            <span class="pill" style="border-color: {tierColor(latestReading.tier)}; color: {tierColor(latestReading.tier)}">
              {latestReading.tier}
            </span>
            {#if latestReading.is_delayed}
              <span class="delayed-pill">DELAYED / LAST UPDATED</span>
            {/if}
          </div>
          <div class="bp-big">{latestReading.systolic}/{latestReading.diastolic} <span>mmHg</span></div>
          <div class="muted">Pulse: {latestReading.heart_rate} bpm • Recorded: {new Date(latestReading.recorded_at).toLocaleTimeString()}</div>

          <div class="advice-box">
            <small>CLINICIAN-APPROVED ADVICE ({patientDetail?.patient?.preferred_language?.toUpperCase()})</small>
            <p>{latestReading.advice}</p>
          </div>
        </div>
      {/if}

      {#if latestAlertForPatient}
        <div class="p-card prompt-card">
          <strong>Check-in Prompt ({latestAlertForPatient.severity})</strong>
          <p class="muted">Status: {latestAlertForPatient.patient_response} • Alert: {latestAlertForPatient.state}</p>
          <div class="prompt-btns">
            <button class="ok-btn" onclick={() => sendPatientPrompt(latestAlertForPatient.id, 'IM_OK')}>I'm OK</button>
            <button class="help-btn" onclick={() => sendPatientPrompt(latestAlertForPatient.id, 'NEED_HELP')}>I Need Help</button>
          </div>
        </div>
      {/if}

      {#if facilities.length > 0}
        <div class="p-card">
          <small class="lbl">NEAREST VERIFIED FACILITY</small>
          <div><strong>{facilities[0].name}</strong></div>
          <div class="muted">{facilities[0].address} • {facilities[0].hours}</div>
          <div class="muted">Phone: {facilities[0].phone} (Verified {facilities[0].verified_at})</div>
        </div>
      {/if}
    </div>
  {/if}

  <!-- TAB 3: CLINICIAN & OPERATIONS CONSOLE -->
  {#if activeTab === 'clinician'}
    <div class="ops-bar">
      <div>
        <strong>Operational Health:</strong>
        <span>API: {sysStatus.api}</span> •
        <span class:err-txt={sysStatus.sms_gateway === 'OUTAGE'}>SMS Gateway: {sysStatus.sms_gateway}</span> •
        <span>ML: {sysStatus.pytorch_model}</span> •
        <span>Live WS: {wsConnected ? 'Connected' : 'Disconnected'}</span>
      </div>
      <button class="btn-sm" onclick={toggleOutage}>
        {sysStatus.sms_gateway === 'OUTAGE' ? 'Restore SMS Gateway' : 'Simulate SMS Provider Outage'}
      </button>
    </div>

    <div class="grid-2">
      <!-- Clinical Alert Queue -->
      <section class="panel">
        <div class="panel-head">
          <h2>Clinical Alert Queue</h2>
          <select bind:value={resolveOutcome} class="sm-select">
            <option value="advised">Outcome: Advised</option>
            <option value="referred">Outcome: Referred</option>
            <option value="emergency">Outcome: Emergency</option>
            <option value="false_alarm">Outcome: False Alarm</option>
          </select>
        </div>

        {#each alerts as a}
          <div class="alert-item" class:resolved={a.state === 'RESOLVED'}>
            <div class="a-top">
              <strong style="color: {tierColor(a.severity)}">{a.severity} • {a.state}</strong>
              <small>{a.channel} • Patient: {a.patient_response}</small>
            </div>
            <p>{a.message}</p>
            <div class="a-actions">
              {#if a.state === 'OPEN'}
                <button class="btn-sm primary" onclick={() => ackAlert(a.id)}>Acknowledge</button>
                <button class="btn-sm warn" onclick={() => timeoutAlert(a.id)}>Trigger 1m Timeout</button>
              {/if}
              {#if a.state !== 'RESOLVED'}
                <button class="btn-sm" onclick={() => resolveAlert(a.id)}>Resolve ({resolveOutcome})</button>
              {:else}
                <small class="muted">Closed: {a.outcome_code} by {a.acknowledged_by}</small>
              {/if}
            </div>
          </div>
        {/each}
      </section>

      <!-- Patient Provenance & Threshold Controls -->
      <section class="panel">
        <div class="panel-head">
          <h2>Patient Provenance &amp; Thresholds ({selectedPatientId})</h2>
          <span class="tag">v{patientDetail?.patient?.threshold_version || 1}</span>
        </div>

        <div class="thresh-box">
          <div class="lbl">Per-Patient Urgent Threshold Override ({activeRole})</div>
          <div class="thresh-row">
            <label>Urgent SYS <input type="number" bind:value={editUrgentSys} /></label>
            <label>Urgent DIA <input type="number" bind:value={editUrgentDia} /></label>
            <label>Reason <input type="text" bind:value={editReason} /></label>
            <button class="btn-sm primary" onclick={saveThresholds}>Save</button>
          </div>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>BP / HR</th><th>Tier &amp; Source</th><th>ML Trend</th><th>Event vs Sync Time</th></tr>
            </thead>
            <tbody>
              {#each (patientDetail?.readings || []).slice(0, 7) as r}
                <tr>
                  <td>
                    <strong style="color: {tierColor(r.tier)}">{r.systolic}/{r.diastolic}</strong>
                    <small> ({r.heart_rate})</small>
                  </td>
                  <td>
                    <div>{r.tier}</div>
                    <small class="muted">{r.source} {r.is_delayed ? '• DELAYED' : ''}</small>
                  </td>
                  <td>
                    <div>{r.ml_trend_label}</div>
                    {#if r.ml_upgraded}<span class="ml-badge">ML Upgraded</span>{/if}
                  </td>
                  <td>
                    <small>Rec: {new Date(r.recorded_at).toLocaleTimeString()}</small><br />
                    <small class="muted">Sync: {new Date(r.synced_at).toLocaleTimeString()}</small>
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </section>
    </div>

    <!-- Telecom, Facilities, Audit Log -->
    <div class="grid-2" style="margin-top: 18px;">
      <section class="panel">
        <div class="panel-head"><h2>SMS Listening Line &amp; Voice Log</h2></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Direction</th><th>To / From</th><th>Payload</th><th>Status</th></tr></thead>
            <tbody>
              {#each telecomLogs.slice(0, 8) as t}
                <tr>
                  <td><small class="mono">{t.direction}</small></td>
                  <td><small>{t.to_number}</small></td>
                  <td><small class="mono">{t.payload.slice(0, 48)}</small></td>
                  <td><small>{t.status}</small></td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head"><h2>Append-Only Audit Log &amp; Minna Facilities</h2></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Actor (Role)</th><th>Action</th><th>Details</th></tr></thead>
            <tbody>
              {#each auditLogs.slice(0, 8) as au}
                <tr>
                  <td><small>{au.actor} ({au.role})</small></td>
                  <td><small class="mono">{au.action}</small></td>
                  <td><small>{au.details.slice(0, 64)}</small></td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  {/if}
</div>

<style>
  :global(body) { margin: 0; background: #060d17; color: #f1f5f9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
  .shell { max-width: 1320px; margin: 0 auto; padding: 20px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 14px; border-bottom: 1px solid #1a2e47; padding-bottom: 14px; margin-bottom: 18px; }
  .brand { display: flex; align-items: center; gap: 10px; }
  .logo { width: 42px; height: 42px; object-fit: contain; }
  .logo-sm { width: 32px; height: 32px; object-fit: contain; }
  h1 { margin: 0; font-size: 1.4rem; font-weight: 800; }
  h1 span { color: #00f5ff; }
  .brand p { margin: 0; font-size: 0.78rem; color: #8ea3bf; }
  .nav-tabs { display: flex; gap: 8px; flex-wrap: wrap; }
  .nav-tabs button { background: #0d1929; border: 1px solid #1a2e47; color: #8ea3bf; padding: 8px 14px; border-radius: 8px; font-weight: 600; cursor: pointer; }
  .nav-tabs button.active { background: rgba(0, 245, 255, 0.14); border-color: #00f5ff; color: #00f5ff; }
  .badge-err { background: #ff4d6d; color: #fff; padding: 1px 6px; border-radius: 10px; font-size: 0.72rem; margin-left: 4px; }
  .top-controls { display: flex; gap: 10px; }
  .ctrl { display: flex; flex-direction: column; font-size: 0.7rem; color: #8ea3bf; gap: 2px; }
  select, input[type="number"], input[type="text"] { background: #0d1929; border: 1px solid #1a2e47; color: #fff; padding: 6px 8px; border-radius: 6px; }
  .alert-banner { background: #3b1219; border: 1px solid #ff4d6d; padding: 10px 14px; border-radius: 8px; margin-bottom: 14px; font-size: 0.85rem; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
  @media (max-width: 920px) { .grid-2 { grid-template-columns: 1fr; } }
  .panel { background: #0d1929; border: 1px solid #1a2e47; border-radius: 14px; padding: 18px; }
  .panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  h2 { margin: 0; font-size: 1.05rem; }
  .hw-strip { display: flex; align-items: center; gap: 14px; background: #060d17; border: 1px solid #1a2e47; padding: 12px; border-radius: 10px; margin-bottom: 14px; }
  .led-dot { width: 18px; height: 18px; border-radius: 50%; flex-shrink: 0; }
  .hw-state { font-weight: 700; font-size: 0.92rem; }
  .presets { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 14px; }
  .presets button { background: #071220; border: 1px solid #1a2e47; color: #cbd5e1; padding: 6px 10px; border-radius: 6px; font-size: 0.78rem; cursor: pointer; }
  .presets button.danger { border-color: rgba(255, 77, 109, 0.5); color: #ff8fa3; }
  .sliders { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 12px; font-size: 0.8rem; }
  .sliders input { width: 100%; }
  .symptoms { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; font-size: 0.8rem; align-items: center; }
  .lbl { font-size: 0.72rem; text-transform: uppercase; color: #8ea3bf; font-weight: 700; }
  .chk { display: flex; align-items: center; gap: 4px; cursor: pointer; }
  .primary-btn { width: 100%; background: #00f5ff; color: #030b14; border: none; padding: 11px; border-radius: 8px; font-weight: 700; cursor: pointer; font-size: 0.92rem; }
  .ladder-toggles { display: flex; flex-direction: column; gap: 8px; margin-bottom: 14px; }
  .toggle-card { display: flex; align-items: center; gap: 10px; background: #071220; border: 1px solid #1a2e47; padding: 10px; border-radius: 8px; cursor: pointer; }
  .toggle-card.on { border-color: rgba(0, 245, 255, 0.5); }
  .toggle-card small { display: block; color: #8ea3bf; font-size: 0.75rem; }
  .trace-box { background: #040911; border: 1px solid #1a2e47; border-radius: 8px; padding: 12px; min-height: 130px; }
  .trace-line { font-family: monospace; font-size: 0.78rem; margin-top: 6px; color: #38f9d7; }
  .flash-box { margin-top: 12px; background: #2d1810; border: 1px solid #ff9f1c; padding: 10px; border-radius: 8px; display: flex; justify-content: space-between; align-items: center; }
  .phone-frame { max-width: 420px; margin: 0 auto; background: #0d1929; border: 2px solid #1a2e47; border-radius: 24px; padding: 18px; display: flex; flex-direction: column; gap: 12px; }
  .phone-head { display: flex; align-items: center; gap: 10px; border-bottom: 1px solid #1a2e47; padding-bottom: 10px; }
  .phone-head small { display: block; color: #8ea3bf; }
  .p-card { background: #071220; border: 1px solid #1a2e47; border-radius: 12px; padding: 14px; }
  .p-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .pill { border: 1px solid; padding: 2px 10px; border-radius: 14px; font-size: 0.72rem; font-weight: 700; }
  .delayed-pill { background: #4a2c0a; color: #ffd166; font-size: 0.68rem; padding: 2px 8px; border-radius: 10px; font-weight: 700; }
  .bp-big { font-size: 2.4rem; font-weight: 800; }
  .bp-big span { font-size: 0.9rem; color: #8ea3bf; }
  .advice-box { margin-top: 10px; border-left: 3px solid #00f5ff; padding-left: 10px; }
  .advice-box p { margin: 4px 0 0; font-size: 0.88rem; }
  .prompt-btns { display: flex; gap: 10px; margin-top: 10px; }
  .ok-btn { flex: 1; background: #38f9d7; color: #030b14; border: none; padding: 10px; border-radius: 8px; font-weight: 700; cursor: pointer; }
  .help-btn { flex: 1; background: #ff4d6d; color: #fff; border: none; padding: 10px; border-radius: 8px; font-weight: 700; cursor: pointer; }
  .ops-bar { background: #0d1929; border: 1px solid #1a2e47; border-radius: 10px; padding: 10px 14px; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: center; font-size: 0.82rem; flex-wrap: wrap; gap: 10px; }
  .err-txt { color: #ff4d6d; font-weight: 700; }
  .alert-item { background: #071220; border: 1px solid #ff4d6d; border-radius: 10px; padding: 12px; margin-bottom: 10px; }
  .alert-item.resolved { border-color: #1a2e47; opacity: 0.7; }
  .a-top { display: flex; justify-content: space-between; font-size: 0.78rem; }
  .alert-item p { margin: 6px 0; font-size: 0.84rem; }
  .a-actions { display: flex; gap: 6px; flex-wrap: wrap; }
  .btn-sm { background: #0d1929; border: 1px solid #1a2e47; color: #fff; padding: 5px 10px; border-radius: 6px; font-size: 0.76rem; cursor: pointer; font-weight: 600; }
  .btn-sm.primary { background: #00f5ff; color: #030b14; border: none; }
  .btn-sm.warn { border-color: #ff9f1c; color: #ff9f1c; }
  .thresh-box { background: #071220; border: 1px solid #1a2e47; padding: 10px; border-radius: 8px; margin-bottom: 12px; }
  .thresh-row { display: grid; grid-template-columns: 1fr 1fr 2fr auto; gap: 8px; margin-top: 6px; align-items: end; }
  .thresh-row label { display: flex; flex-direction: column; font-size: 0.7rem; color: #8ea3bf; gap: 2px; }
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
  th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid #1a2e47; }
  th { color: #8ea3bf; }
  .ml-badge { background: rgba(0, 245, 255, 0.15); color: #00f5ff; font-size: 0.68rem; padding: 2px 6px; border-radius: 4px; }
  .tag { background: #071220; border: 1px solid #1a2e47; color: #00f5ff; padding: 2px 8px; border-radius: 10px; font-size: 0.74rem; }
  .mono { font-family: monospace; }
  .muted { color: #8ea3bf; font-size: 0.78rem; }
</style>
