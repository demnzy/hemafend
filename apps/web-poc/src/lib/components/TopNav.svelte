<script>
  let {
    activeTab = $bindable('cuff'),
    activeRole = $bindable('CLINICIAN'),
    selectedPatientId = $bindable('PT-001'),
    patients = [],
    openAlertCount = 0,
    wsConnected = false,
    onPatientChange,
  } = $props();
</script>

<header class="topnav">
  <div class="nav-inner">
    <div class="brand-area">
      <img src="/lockup.png" alt="HemaFend" class="brand-lockup" />
      <span class="divider"></span>
      <span class="env-tag">RPT Pilot Console</span>
    </div>

    <nav class="segmented" aria-label="Workspace views">
      <button class:active={activeTab === 'demo'} onclick={() => (activeTab = 'demo')}>
        Interactive 3D Demo
      </button>
      <button class:active={activeTab === 'patient'} onclick={() => (activeTab = 'patient')}>
        Patient View
      </button>
      <button class:active={activeTab === 'clinician'} onclick={() => (activeTab = 'clinician')}>
        Clinician Triage
        {#if openAlertCount > 0}
          <span class="count-pill tabular">{openAlertCount}</span>
        {/if}
      </button>
    </nav>

    <div class="controls">
      <div class="live-status" title="WebSocket Telemetry">
        <span class="status-dot" class:connected={wsConnected}></span>
        <span>{wsConnected ? 'Live' : 'Polling'}</span>
      </div>

      <label class="ctrl-group">
        <span>Patient</span>
        <select bind:value={selectedPatientId} onchange={onPatientChange}>
          {#each patients as p}
            <option value={p.id}>{p.id} · {p.name}</option>
          {/each}
        </select>
      </label>

      <label class="ctrl-group">
        <span>Role</span>
        <select bind:value={activeRole}>
          <option value="CLINICIAN">Clinician</option>
          <option value="SUPERVISOR">Supervisor</option>
          <option value="ADMIN">Admin</option>
        </select>
      </label>
    </div>
  </div>
</header>

<style>
  .topnav {
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border-hairline);
    position: sticky;
    top: 0;
    z-index: 20;
  }
  .nav-inner {
    max-width: 1360px;
    margin: 0 auto;
    padding: 0 24px;
    min-height: 60px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }
  .brand-area {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .brand-lockup {
    height: 30px;
    width: auto;
    display: block;
  }
  .divider {
    width: 1px;
    height: 20px;
    background: var(--border-hairline);
  }
  .env-tag {
    font-size: 12px;
    font-weight: 500;
    color: var(--text-muted);
    letter-spacing: 0.01em;
  }
  .segmented {
    display: inline-flex;
    background: var(--bg-muted);
    padding: 3px;
    border-radius: var(--radius-md);
    border: 1px solid var(--border-hairline);
    gap: 2px;
  }
  .segmented button {
    background: transparent;
    border: none;
    padding: 6px 14px;
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
    border-radius: var(--radius-sm);
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: background 0.12s, color 0.12s;
  }
  .segmented button:hover {
    color: var(--text-primary);
  }
  .segmented button.active {
    background: var(--bg-surface);
    color: var(--brand-navy);
    font-weight: 600;
    box-shadow: var(--shadow-xs);
  }
  .count-pill {
    background: var(--status-emergency);
    color: #fff;
    font-size: 11px;
    font-weight: 600;
    padding: 1px 6px;
    border-radius: var(--radius-sm);
    line-height: 1.3;
  }
  .controls {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .live-status {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-muted);
    padding-right: 4px;
  }
  .status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #94a3b8;
  }
  .status-dot.connected {
    background: var(--status-normal);
  }
  .ctrl-group {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-muted);
  }
  select {
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    color: var(--text-primary);
    padding: 5px 8px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
  }
</style>
