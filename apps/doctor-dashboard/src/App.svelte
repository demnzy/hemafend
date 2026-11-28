<script>
  import { onMount, onDestroy } from 'svelte';

  const API_URL = 'http://localhost:8000';
  const WS_URL = 'ws://localhost:8000/ws/dashboard';

  let patients = $state([]);
  let alerts = $state([]);
  let telecomLogs = $state([]);
  let wsConnected = $state(false);
  let error = $state('');
  let ws;

  let openAlertCount = $derived(alerts.filter((a) => !a.acknowledged).length);

  async function refreshAll() {
    error = '';
    try {
      const [pRes, aRes, tRes] = await Promise.all([
        fetch(`${API_URL}/api/v1/patients`),
        fetch(`${API_URL}/api/v1/alerts`),
        fetch(`${API_URL}/api/v1/telecom/logs`)
      ]);
      patients = await pRes.json();
      alerts = await aRes.json();
      telecomLogs = await tRes.json();
    } catch {
      error = 'Backend unreachable. Start FastAPI on port 8000.';
    }
  }

  async function ackAlert(id) {
    await fetch(`${API_URL}/api/v1/alerts/${id}/ack`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ acknowledged_by: 'Dr. Kofi Mensah' })
    });
    await refreshAll();
  }

  async function simulateEmergencySms() {
    await fetch(`${API_URL}/api/v1/sms/inbound`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        from_number: '+234-803-555-0142',
        body: 'HF|PT-001|194|126|110|4|CELL-402A'
      })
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

<div class="dashboard">
  <header class="topbar">
    <div class="brand">
      <img src="/emblem.svg" alt="HemaFend" class="logo" />
      <div>
        <h1>Hema<span>Fend</span></h1>
        <p>Clinical Triage &amp; SMS Listening Line Console</p>
      </div>
    </div>

    <div class="controls">
      <span class="ws-pill" class:online={wsConnected}>
        {wsConnected ? '● Live Telemetry' : '○ Offline'}
      </span>
      <button class="crisis-btn" onclick={simulateEmergencySms}>⚡ Test Cuff Emergency SMS</button>
      <button class="btn" onclick={refreshAll}>↻ Refresh</button>
    </div>
  </header>

  {#if error}
    <div class="err">{error}</div>
  {/if}

  <div class="grid">
    <!-- Escalation Queue -->
    <section class="panel">
      <div class="panel-head">
        <h2>Emergency Escalation Queue</h2>
        <span class="count" class:danger={openAlertCount > 0}>{openAlertCount} Open</span>
      </div>

      {#if alerts.length === 0}
        <p class="empty">No escalation alerts triggered yet.</p>
      {:else}
        {#each alerts as a}
          <div class="alert-card" class:acked={a.acknowledged}>
            <div class="alert-top">
              <span class="sev">{a.severity} • {a.channel}</span>
              <small>{new Date(a.created_at).toLocaleTimeString()}</small>
            </div>
            <p class="msg">{a.message}</p>
            <div class="alert-foot">
              <span>Target: {a.target_role} ({a.target_contact})</span>
              {#if !a.acknowledged}
                <button class="ack-btn" onclick={() => ackAlert(a.id)}>Acknowledge</button>
              {:else}
                <span class="acked-tag">✓ Ack by {a.acknowledged_by}</span>
              {/if}
            </div>
          </div>
        {/each}
      {/if}
    </section>

    <!-- Confirmed Patient Roster -->
    <section class="panel">
      <div class="panel-head">
        <h2>Confirmed Hypertension Roster</h2>
        <span class="count">{patients.length} Patients</span>
      </div>

      {#each patients as p}
        <div class="patient-card">
          <div class="p-top">
            <div>
              <strong>{p.name}</strong> <span class="pid">({p.id})</span>
              <div class="meta">{p.region} • Specialist: {p.specialist_name}</div>
              <div class="meta">Hospital: {p.hospital_name} ({p.hospital_phone})</div>
            </div>
            {#if p.latest_reading}
              <div class="bp-box">
                <div class="bp" class:crisis={p.latest_reading.stage === 'CRISIS'}>
                  {p.latest_reading.systolic}/{p.latest_reading.diastolic}
                </div>
                <small>{p.latest_reading.stage} • {p.latest_reading.trend_label}</small>
              </div>
            {/if}
          </div>
        </div>
      {/each}
    </section>
  </div>

  <!-- Telecom Listening Line & Automated Voice Call Log -->
  <section class="panel telecom">
    <div class="panel-head">
      <h2>SMS Listening Line &amp; Automated Voice Call Log</h2>
      <span class="count">{telecomLogs.length} Events</span>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Direction</th>
            <th>From</th>
            <th>To</th>
            <th>Payload / Script</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {#each telecomLogs as t}
            <tr>
              <td>{new Date(t.created_at).toLocaleTimeString()}</td>
              <td><span class="dir-tag">{t.direction}</span></td>
              <td>{t.from_number}</td>
              <td>{t.to_number}</td>
              <td class="payload">{t.payload}</td>
              <td><span class="status-ok">{t.status}</span></td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  </section>
</div>

<style>
  :global(body) {
    margin: 0;
    background: #060d17;
    color: #f1f5f9;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  }
  .dashboard { max-width: 1280px; margin: 0 auto; padding: 24px; }
  .topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
    border-bottom: 1px solid #1a2e47;
    padding-bottom: 18px;
    margin-bottom: 24px;
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .logo { width: 46px; height: 46px; }
  h1 { margin: 0; font-size: 1.6rem; font-weight: 800; }
  h1 span { color: #00f5ff; }
  .brand p { margin: 0; font-size: 0.85rem; color: #8ea3bf; }
  .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .ws-pill {
    padding: 6px 12px;
    border-radius: 20px;
    font-size: 0.8rem;
    background: #0d1929;
    border: 1px solid #1a2e47;
    color: #8ea3bf;
  }
  .ws-pill.online { color: #00f5ff; border-color: rgba(0, 245, 255, 0.4); }
  .btn, .crisis-btn {
    padding: 8px 14px;
    border-radius: 8px;
    font-weight: 700;
    cursor: pointer;
    border: 1px solid #1a2e47;
    background: #0d1929;
    color: #fff;
  }
  .crisis-btn { background: rgba(255, 77, 109, 0.15); border-color: #ff4d6d; color: #ff8fa3; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-bottom: 20px; }
  @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
  .panel { background: #0d1929; border: 1px solid #1a2e47; border-radius: 14px; padding: 18px; }
  .panel-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  h2 { margin: 0; font-size: 1.05rem; }
  .count { font-size: 0.78rem; padding: 3px 10px; border-radius: 12px; background: #071220; color: #00f5ff; }
  .count.danger { background: #4a1220; color: #ff8fa3; }
  .alert-card {
    background: #1b0f18;
    border: 1px solid #ff4d6d;
    border-radius: 10px;
    padding: 12px;
    margin-bottom: 10px;
  }
  .alert-card.acked { background: #081321; border-color: #1a2e47; opacity: 0.78; }
  .alert-top { display: flex; justify-content: space-between; font-size: 0.75rem; color: #ff8fa3; font-weight: 700; }
  .alert-card.acked .alert-top { color: #8ea3bf; }
  .msg { margin: 8px 0; font-size: 0.88rem; }
  .alert-foot { display: flex; justify-content: space-between; align-items: center; font-size: 0.78rem; color: #8ea3bf; }
  .ack-btn { background: #00f5ff; color: #030b14; border: none; padding: 6px 12px; border-radius: 6px; font-weight: 700; cursor: pointer; }
  .acked-tag { color: #00f5ff; font-weight: 600; }
  .patient-card { background: #071220; border: 1px solid #1a2e47; border-radius: 10px; padding: 12px; margin-bottom: 10px; }
  .p-top { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
  .pid { color: #00f5ff; font-size: 0.82rem; font-family: monospace; }
  .meta { font-size: 0.78rem; color: #8ea3bf; margin-top: 2px; }
  .bp-box { text-align: right; }
  .bp { font-size: 1.4rem; font-weight: 800; color: #00f5ff; }
  .bp.crisis { color: #ff4d6d; }
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 0.82rem; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid #1a2e47; }
  th { color: #8ea3bf; font-weight: 600; }
  .dir-tag { font-family: monospace; color: #00f5ff; font-size: 0.75rem; }
  .payload { font-family: monospace; max-width: 380px; }
  .status-ok { color: #38f9d7; font-size: 0.75rem; font-weight: 600; }
  .err { background: #3b1219; border: 1px solid #ff4d6d; padding: 10px 14px; border-radius: 10px; margin-bottom: 16px; }
  .empty { color: #8ea3bf; font-size: 0.88rem; }
</style>
