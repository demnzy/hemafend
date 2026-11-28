<script>
  import BpTrendChart from './BpTrendChart.svelte';

  let {
    activeRole = 'CLINICIAN',
    selectedPatientId = 'PT-001',
    patientDetail = null,
    alerts = [],
    facilities = [],
    telecomLogs = [],
    auditLogs = [],
    sysStatus = {},
    editUrgentSys = $bindable(160),
    editUrgentDia = $bindable(100),
    editReason = $bindable('Routine clinical review'),
    resolveOutcome = $bindable('advised'),
    onAck,
    onTimeout,
    onResolve,
    onSaveThresholds,
    onToggleOutage,
  } = $props();

  let ledgerTab = $state('telecom'); // telecom | facilities | audit

  let openAlerts = $derived(alerts.filter((a) => a.state !== 'RESOLVED'));
  let latest = $derived(patientDetail?.readings?.[0] || null);

  function tierColor(tier) {
    if (tier === 'EMERGENCY') return '#dc2626';
    if (tier === 'URGENT') return '#c2410c';
    if (tier === 'ADVISORY' || tier === 'LOW_BP') return '#b45309';
    return '#059669';
  }
</script>

<div class="console">
  <!-- KPI / Operational Health Strip -->
  <div class="kpi-strip">
    <div class="kpi-card">
      <div class="kpi-lbl">Open Clinical Alerts</div>
      <div class="kpi-val tabular" class:danger={openAlerts.length > 0}>{openAlerts.length}</div>
      <div class="kpi-sub">Requires clinician ack / closure</div>
    </div>

    <div class="kpi-card">
      <div class="kpi-lbl">Latest Reading ({selectedPatientId})</div>
      <div class="kpi-val tabular">
        {latest ? `${latest.systolic}/${latest.diastolic}` : '--/--'}
      </div>
      <div class="kpi-sub">
        {latest ? `${latest.tier} · ${latest.source}${latest.is_delayed ? ' (DELAYED)' : ''}` : 'No readings'}
      </div>
    </div>

    <div class="kpi-card">
      <div class="kpi-lbl">SMS Gateway (Operational)</div>
      <div class="kpi-val" class:danger={sysStatus.sms_gateway === 'OUTAGE'}>
        {sysStatus.sms_gateway || 'HEALTHY'}
      </div>
      <button class="link-btn" onclick={onToggleOutage}>
        {sysStatus.sms_gateway === 'OUTAGE' ? 'Restore SMS Gateway' : 'Simulate Provider Outage'}
      </button>
    </div>

    <div class="kpi-card">
      <div class="kpi-lbl">Decision Engine</div>
      <div class="kpi-val mono" style="font-size: 16px;">{sysStatus.rule_version || 'RPT-RULES-v1.0'}</div>
      <div class="kpi-sub">ML: {sysStatus.pytorch_model || 'ACTIVE_HYBRID'}</div>
    </div>
  </div>

  <!-- Master-Detail Triage Grid -->
  <div class="triage-grid">
    <!-- Left: Alert Queue -->
    <section class="panel">
      <div class="panel-head">
        <h2>Alert Triage Queue</h2>
        <select bind:value={resolveOutcome} class="outcome-select">
          <option value="advised">Close as: Advised</option>
          <option value="referred">Close as: Referred</option>
          <option value="emergency">Close as: Emergency</option>
          <option value="false_alarm">Close as: False Alarm</option>
        </select>
      </div>

      {#if alerts.length === 0}
        <div class="empty-state">No escalation alerts recorded.</div>
      {:else}
        <div class="alert-list">
          {#each alerts as a}
            <div
              class="alert-row"
              class:resolved={a.state === 'RESOLVED'}
              style="border-left-color: {a.state === 'RESOLVED' ? '#cbd5e1' : tierColor(a.severity)}"
            >
              <div class="a-head">
                <span class="sev" style="color: {tierColor(a.severity)}">{a.severity}</span>
                <span class="state-tag mono">{a.state}</span>
                <span class="a-meta">{a.channel} · Prompt: {a.patient_response}</span>
              </div>
              <p class="a-msg">{a.message}</p>
              <div class="a-foot">
                {#if a.state === 'OPEN'}
                  <button class="btn-primary-sm" onclick={() => onAck(a.id)}>Acknowledge</button>
                  <button class="btn-outline-sm warn" onclick={() => onTimeout(a.id)}>Trigger 1m Timeout</button>
                {/if}
                {#if a.state !== 'RESOLVED'}
                  <button class="btn-outline-sm" onclick={() => onResolve(a.id)}>Resolve ({resolveOutcome})</button>
                {:else}
                  <span class="closed-txt">Closed: {a.outcome_code} · {a.acknowledged_by}</span>
                {/if}
              </div>
            </div>
          {/each}
        </div>
      {/if}
    </section>

    <!-- Right: Patient Chart, Provenance & Thresholds -->
    <section class="panel">
      <div class="panel-head">
        <h2>Patient Record &amp; Provenance ({selectedPatientId})</h2>
        <span class="ver-tag mono">Plan v{patientDetail?.patient?.threshold_version || 1}</span>
      </div>

      <BpTrendChart
        readings={patientDetail?.readings || []}
        thresholds={patientDetail?.patient?.thresholds}
      />

      <!-- Per-Patient Threshold Override -->
      <div class="thresh-editor">
        <div class="editor-lbl">Per-Patient Urgent Thresholds (Role: {activeRole})</div>
        <div class="editor-row">
          <label>Urgent SYS <input type="number" bind:value={editUrgentSys} /></label>
          <label>Urgent DIA <input type="number" bind:value={editUrgentDia} /></label>
          <label>Reason <input type="text" bind:value={editReason} /></label>
          <button class="btn-primary-sm" onclick={onSaveThresholds}>Update</button>
        </div>
      </div>

      <!-- Event vs Receive Time Table -->
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>BP / HR</th>
              <th>Tier &amp; Channel</th>
              <th>ML Trend</th>
              <th>Recorded vs Synced</th>
            </tr>
          </thead>
          <tbody>
            {#each (patientDetail?.readings || []).slice(0, 6) as r}
              <tr>
                <td class="tabular">
                  <strong style="color: {tierColor(r.tier)}">{r.systolic}/{r.diastolic}</strong>
                  <span class="muted">({r.heart_rate})</span>
                </td>
                <td>
                  <div>{r.tier}</div>
                  <div class="sub-cell mono">{r.source}{r.is_delayed ? ' · DELAYED' : ''}</div>
                </td>
                <td>
                  <div>{r.ml_trend_label}</div>
                  {#if r.ml_upgraded}
                    <span class="ml-tag">ML Upgraded</span>
                  {/if}
                </td>
                <td class="tabular">
                  <div>Rec: {new Date(r.recorded_at).toLocaleTimeString()}</div>
                  <div class="sub-cell">Sync: {new Date(r.synced_at).toLocaleTimeString()}</div>
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </section>
  </div>

  <!-- Bottom Tabbed Operational Ledger -->
  <section class="panel ledger-panel">
    <div class="ledger-tabs">
      <button class:active={ledgerTab === 'telecom'} onclick={() => (ledgerTab = 'telecom')}>
        SMS &amp; Voice Telecom Log ({telecomLogs.length})
      </button>
      <button class:active={ledgerTab === 'facilities'} onclick={() => (ledgerTab = 'facilities')}>
        Verified Minna Facilities ({facilities.length})
      </button>
      <button class:active={ledgerTab === 'audit'} onclick={() => (ledgerTab = 'audit')}>
        Append-Only Audit Log ({auditLogs.length})
      </button>
    </div>

    <div class="table-wrap">
      {#if ledgerTab === 'telecom'}
        <table>
          <thead><tr><th>Time</th><th>Direction</th><th>To / From</th><th>Payload</th><th>Status</th></tr></thead>
          <tbody>
            {#each telecomLogs.slice(0, 12) as t}
              <tr>
                <td class="tabular">{new Date(t.created_at).toLocaleTimeString()}</td>
                <td class="mono">{t.direction}</td>
                <td class="mono">{t.to_number}</td>
                <td class="mono">{t.payload}</td>
                <td><span class="status-pill">{t.status}</span></td>
              </tr>
            {/each}
          </tbody>
        </table>
      {:else if ledgerTab === 'facilities'}
        <table>
          <thead><tr><th>Facility</th><th>Type</th><th>Services</th><th>Hours &amp; Phone</th><th>Verified</th></tr></thead>
          <tbody>
            {#each facilities as f}
              <tr>
                <td><strong>{f.name}</strong><div class="sub-cell">{f.address}</div></td>
                <td class="mono">{f.facility_type}</td>
                <td>{f.services}</td>
                <td><div>{f.hours}</div><div class="mono sub-cell">{f.phone}</div></td>
                <td class="mono">{f.verified_at}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {:else}
        <table>
          <thead><tr><th>Time</th><th>Actor (Role)</th><th>Action</th><th>Patient</th><th>Details</th></tr></thead>
          <tbody>
            {#each auditLogs.slice(0, 15) as au}
              <tr>
                <td class="tabular">{new Date(au.created_at).toLocaleTimeString()}</td>
                <td>{au.actor} <span class="muted">({au.role})</span></td>
                <td class="mono">{au.action}</td>
                <td class="mono">{au.patient_id || '—'}</td>
                <td>{au.details}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {/if}
    </div>
  </section>
</div>

<style>
  .console { display: flex; flex-direction: column; gap: 20px; }

  .kpi-strip {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 14px;
  }
  @media (max-width: 900px) {
    .kpi-strip { grid-template-columns: repeat(2, 1fr); }
  }
  .kpi-card {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    padding: 14px 16px;
    box-shadow: var(--shadow-xs);
  }
  .kpi-lbl { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-muted); }
  .kpi-val { font-size: 24px; font-weight: 700; color: var(--brand-navy); margin: 4px 0 2px; }
  .kpi-val.danger { color: var(--status-emergency); }
  .kpi-sub { font-size: 12px; color: var(--text-secondary); }
  .link-btn {
    background: none;
    border: none;
    padding: 0;
    color: var(--brand-cyan);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    margin-top: 2px;
  }

  .triage-grid {
    display: grid;
    grid-template-columns: 0.95fr 1.05fr;
    gap: 20px;
    align-items: start;
  }
  @media (max-width: 980px) {
    .triage-grid { grid-template-columns: 1fr; }
  }

  .panel {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    padding: 18px;
    box-shadow: var(--shadow-xs);
  }
  .panel-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 14px;
  }
  h2 { margin: 0; font-size: 15px; font-weight: 600; color: var(--brand-navy); }
  .outcome-select {
    background: var(--bg-subtle);
    border: 1px solid var(--border-strong);
    padding: 4px 8px;
    border-radius: var(--radius-sm);
    font-size: 12px;
  }
  .ver-tag {
    font-size: 11px;
    padding: 2px 8px;
    background: var(--bg-muted);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-sm);
    color: var(--text-secondary);
  }

  .alert-list { display: flex; flex-direction: column; gap: 10px; }
  .alert-row {
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    border-left-width: 4px;
    border-radius: var(--radius-md);
    padding: 12px;
  }
  .alert-row.resolved { opacity: 0.65; }
  .a-head { display: flex; align-items: center; gap: 8px; font-size: 12px; flex-wrap: wrap; }
  .sev { font-weight: 700; }
  .state-tag { font-size: 11px; background: var(--bg-surface); border: 1px solid var(--border-hairline); padding: 1px 6px; border-radius: var(--radius-sm); }
  .a-meta { margin-left: auto; color: var(--text-muted); font-size: 11px; }
  .a-msg { margin: 6px 0 10px; font-size: 13px; color: var(--text-primary); }
  .a-foot { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .closed-txt { font-size: 12px; color: var(--text-muted); }

  .btn-primary-sm {
    background: var(--brand-navy);
    color: #fff;
    border: none;
    padding: 5px 10px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .btn-outline-sm {
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    color: var(--text-primary);
    padding: 5px 10px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
    cursor: pointer;
  }
  .btn-outline-sm.warn { color: var(--status-urgent); border-color: #fdba74; }

  .thresh-editor {
    margin: 14px 0;
    padding: 12px;
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
  }
  .editor-lbl { font-size: 11px; font-weight: 600; text-transform: uppercase; color: var(--text-muted); margin-bottom: 8px; }
  .editor-row { display: grid; grid-template-columns: 90px 90px 1fr auto; gap: 8px; align-items: end; }
  .editor-row label { display: flex; flex-direction: column; font-size: 11px; color: var(--text-secondary); gap: 3px; }
  .editor-row input {
    width: 100%;
    padding: 5px 7px;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-sm);
    font-size: 12px;
  }

  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border-hairline); vertical-align: top; }
  th { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.03em; color: var(--text-muted); background: var(--bg-subtle); }
  .sub-cell { font-size: 11px; color: var(--text-muted); }
  .muted { color: var(--text-muted); }
  .ml-tag { display: inline-block; font-size: 10px; font-weight: 600; background: var(--brand-cyan-tint); color: var(--brand-cyan); padding: 1px 5px; border-radius: var(--radius-sm); margin-top: 2px; }

  .ledger-tabs {
    display: flex;
    gap: 4px;
    border-bottom: 1px solid var(--border-hairline);
    margin-bottom: 12px;
  }
  .ledger-tabs button {
    background: none;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 8px 14px;
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
    cursor: pointer;
  }
  .ledger-tabs button.active {
    color: var(--brand-navy);
    font-weight: 600;
    border-bottom-color: var(--brand-cyan);
  }
  .status-pill {
    font-family: var(--font-mono);
    font-size: 11px;
    background: var(--bg-muted);
    padding: 2px 6px;
    border-radius: var(--radius-sm);
  }
  .empty-state { padding: 24px; text-align: center; color: var(--text-muted); font-size: 13px; }
</style>
