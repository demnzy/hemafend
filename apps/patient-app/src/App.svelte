<script>
  import { onMount } from 'svelte';

  const API_URL = 'http://localhost:8000';
  let patientId = $state('PT-001');
  let patient = $state(null);
  let readings = $state([]);
  let loading = $state(true);
  let error = $state('');
  let syncStatus = $state('BLE Idle (Low-Power Mode)');

  // Quick manual/BLE test inputs
  let simSys = $state(136);
  let simDia = $state(86);
  let simHr = $state(75);

  let latest = $derived(readings.length > 0 ? readings[0] : null);

  async function fetchPatientData() {
    loading = true;
    error = '';
    try {
      const res = await fetch(`${API_URL}/api/v1/patients/${patientId}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      patient = data.patient;
      readings = data.readings;
    } catch (e) {
      error = 'Backend offline. Start FastAPI on port 8000 to sync live readings.';
    } finally {
      loading = false;
    }
  }

  async function simulateBleSync() {
    syncStatus = 'Syncing via BLE...';
    try {
      const res = await fetch(`${API_URL}/api/v1/readings/sync`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          patient_id: patientId,
          readings: [{ systolic: Number(simSys), diastolic: Number(simDia), heart_rate: Number(simHr), source: 'BLE_SYNC' }]
        })
      });
      if (!res.ok) throw new Error('Sync failed');
      syncStatus = 'Synced! Returning to low-power standby.';
      await fetchPatientData();
    } catch {
      syncStatus = 'Offline — queued in cuff flash buffer.';
    }
  }

  function stageColor(stage) {
    if (stage === 'CRISIS') return '#ff4d6d';
    if (stage === 'STAGE_2') return '#ff9f1c';
    if (stage === 'STAGE_1' || stage === 'ELEVATED') return '#ffd166';
    return '#00f5ff';
  }

  onMount(fetchPatientData);
</script>

<main class="phone-shell">
  <header class="topbar">
    <div class="brand">
      <img src="/emblem.svg" alt="HemaFend" class="logo" />
      <div>
        <h1>Hema<span>Fend</span></h1>
        <p class="sub">Patient Companion • {patientId}</p>
      </div>
    </div>
    <button class="refresh-btn" onclick={fetchPatientData}>↻ Sync</button>
  </header>

  {#if error}
    <div class="banner warn">{error}</div>
  {/if}

  {#if patient}
    <section class="card profile-bar">
      <div>
        <div class="label">Confirmed Patient</div>
        <div class="val">{patient.name} ({patient.age}y)</div>
      </div>
      <div class="right">
        <div class="label">Assigned Specialist</div>
        <div class="val small">{patient.specialist_name}</div>
      </div>
    </section>
  {/if}

  {#if latest}
    <section class="card hero">
      <div class="hero-top">
        <span class="pill" style="border-color: {stageColor(latest.stage)}; color: {stageColor(latest.stage)}">
          {latest.stage} • Beep Code {latest.beep_code}
        </span>
        <span class="source-tag">{latest.source}</span>
      </div>

      <div class="bp-readout">
        <span class="num">{latest.systolic}</span>
        <span class="slash">/</span>
        <span class="num">{latest.diastolic}</span>
        <span class="unit">mmHg</span>
      </div>
      <div class="hr-row">Heart Rate: <strong>{latest.heart_rate} bpm</strong> • PyTorch Trend: <strong>{latest.trend_label}</strong></div>

      <div class="tip-box">
        <div class="tip-title">Edge-SLM Guidance</div>
        <p>{latest.tip}</p>
      </div>
    </section>
  {:else if !loading}
    <div class="card">No readings synced yet.</div>
  {/if}

  <section class="card ble-sim">
    <div class="section-title">Cuff BLE / Power Sync Simulator</div>
    <div class="status-line">{syncStatus}</div>
    <div class="inputs">
      <label>SYS <input type="number" bind:value={simSys} /></label>
      <label>DIA <input type="number" bind:value={simDia} /></label>
      <label>HR <input type="number" bind:value={simHr} /></label>
    </div>
    <button class="primary-btn" onclick={simulateBleSync}>Simulate BLE Sync Reading</button>
  </section>

  <section class="card history">
    <div class="section-title">Recent History ({readings.length})</div>
    {#each readings.slice(0, 8) as r}
      <div class="hist-row">
        <div>
          <strong style="color: {stageColor(r.stage)}">{r.systolic}/{r.diastolic}</strong>
          <span class="muted"> • {r.heart_rate} bpm</span>
        </div>
        <div class="hist-meta">
          <span>{r.trend_label}</span>
          <small>{new Date(r.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</small>
        </div>
      </div>
    {/each}
  </section>
</main>

<style>
  :global(body) {
    margin: 0;
    background: #040911;
    color: #f1f5f9;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  }
  .phone-shell {
    max-width: 460px;
    margin: 0 auto;
    padding: 18px 14px 40px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .logo { width: 42px; height: 42px; }
  h1 { margin: 0; font-size: 1.35rem; font-weight: 800; }
  h1 span { color: #00f5ff; }
  .sub { margin: 0; font-size: 0.78rem; color: #8ea3bf; }
  .refresh-btn {
    background: #0d1929;
    border: 1px solid #1a2e47;
    color: #00f5ff;
    padding: 8px 12px;
    border-radius: 8px;
    cursor: pointer;
    font-weight: 600;
  }
  .card {
    background: #0d1929;
    border: 1px solid #1a2e47;
    border-radius: 14px;
    padding: 16px;
  }
  .profile-bar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
  }
  .right { text-align: right; }
  .label { font-size: 0.7rem; text-transform: uppercase; color: #8ea3bf; letter-spacing: 0.6px; }
  .val { font-weight: 700; font-size: 0.95rem; }
  .val.small { font-size: 0.82rem; color: #00f5ff; }
  .hero-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
  }
  .pill {
    border: 1px solid;
    padding: 3px 10px;
    border-radius: 20px;
    font-size: 0.72rem;
    font-weight: 700;
  }
  .source-tag { font-size: 0.72rem; color: #8ea3bf; font-family: monospace; }
  .bp-readout { display: flex; align-items: baseline; gap: 4px; }
  .num { font-size: 2.6rem; font-weight: 800; line-height: 1.1; }
  .slash { font-size: 1.8rem; color: #64748b; }
  .unit { font-size: 0.9rem; color: #8ea3bf; margin-left: 4px; }
  .hr-row { margin-top: 6px; font-size: 0.85rem; color: #cbd5e1; }
  .tip-box {
    margin-top: 14px;
    background: #071220;
    border-left: 3px solid #00f5ff;
    padding: 10px 12px;
    border-radius: 6px;
  }
  .tip-title { font-size: 0.72rem; text-transform: uppercase; color: #00f5ff; font-weight: 700; margin-bottom: 4px; }
  .tip-box p { margin: 0; font-size: 0.88rem; line-height: 1.45; }
  .section-title { font-weight: 700; font-size: 0.95rem; margin-bottom: 8px; }
  .status-line { font-size: 0.78rem; color: #00f5ff; margin-bottom: 10px; font-family: monospace; }
  .inputs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 10px; }
  .inputs label { display: flex; flex-direction: column; font-size: 0.72rem; color: #8ea3bf; gap: 4px; }
  .inputs input {
    background: #060d17;
    border: 1px solid #1a2e47;
    color: #fff;
    padding: 8px;
    border-radius: 6px;
    font-size: 0.95rem;
  }
  .primary-btn {
    width: 100%;
    background: #00f5ff;
    color: #030b14;
    border: none;
    padding: 10px;
    border-radius: 8px;
    font-weight: 700;
    cursor: pointer;
  }
  .hist-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 0;
    border-bottom: 1px solid rgba(255, 255, 255, 0.06);
  }
  .hist-row:last-child { border-bottom: none; }
  .hist-meta { text-align: right; display: flex; flex-direction: column; font-size: 0.75rem; color: #8ea3bf; }
  .muted { color: #8ea3bf; font-size: 0.82rem; }
  .banner.warn { background: #3b1219; border: 1px solid #ff4d6d; padding: 10px 12px; border-radius: 10px; font-size: 0.85rem; }
</style>
