<script>
  import BpTrendChart from './BpTrendChart.svelte';

  let {
    patientDetail = null,
    latestReading = null,
    latestAlert = null,
    facilities = [],
    telecomLogs = [],
    onPatientPrompt,
  } = $props();

  let patientSms = $derived(
    telecomLogs
      .filter((l) => l.direction === 'OUTBOUND_SMS' && l.to_number === patientDetail?.patient?.phone)
      .slice(0, 4)
  );

  function tierClass(tier) {
    if (tier === 'EMERGENCY') return 'emergency';
    if (tier === 'URGENT') return 'urgent';
    if (tier === 'ADVISORY' || tier === 'LOW_BP') return 'advisory';
    return 'normal';
  }

  function notifTitle(reading) {
    if (!reading) return 'HemaFend Monitoring Active';
    if (reading.tier === 'EMERGENCY') return 'EMERGENCY BP ALERT — Doctor & Hospital Notified';
    if (reading.tier === 'URGENT') return 'Urgent BP Reading — Please Check In';
    if (reading.tier === 'LOW_BP') return 'Low Blood Pressure Advisory';
    if (reading.tier === 'ADVISORY') return 'Mildly Elevated Reading';
    return 'Routine Check Complete — Normal';
  }
</script>

<div class="patient-grid">
  <!-- LEFT: ANDROID SMARTPHONE COMPANION + PUSH NOTIFICATION MOCKUP -->
  <div class="android-frame">
    <!-- Realistic Android Push Notification Banner -->
    <div class="push-notif {tierClass(latestReading?.tier || 'NORMAL')}">
      <div class="notif-head">
        <img src="/emblem.png" alt="" class="notif-icon" />
        <span class="notif-app">HemaFend</span>
        <span class="notif-time">now</span>
      </div>
      <div class="notif-title">{notifTitle(latestReading)}</div>
      <div class="notif-body">
        {#if latestReading}
          {latestReading.systolic}/{latestReading.diastolic} mmHg · {latestReading.advice}
        {:else}
          Scheduled monitoring active. Next reading reminder at 18:00.
        {/if}
      </div>
      {#if latestAlert}
        <div class="notif-actions">
          <button onclick={() => onPatientPrompt(latestAlert.id, 'IM_OK')}>I'm OK</button>
          <button class="help" onclick={() => onPatientPrompt(latestAlert.id, 'NEED_HELP')}>I Need Help</button>
        </div>
      {/if}
    </div>

    <div class="android-topbar">
      <img src="/emblem.png" alt="HemaFend" class="emblem" />
      <div>
        <div class="p-name">{patientDetail?.patient?.name || 'Amara Okafor'}</div>
        <div class="p-meta">
          {patientDetail?.patient?.region || 'Minna — Chanchaga'} · {(patientDetail?.patient?.preferred_language || 'en').toUpperCase()}
        </div>
      </div>
    </div>

    {#if latestReading}
      <div class="status-card">
        <div class="card-top">
          <span class="tier-badge {tierClass(latestReading.tier)}">{latestReading.tier}</span>
          {#if latestReading.is_delayed}
            <span class="delayed-tag">DELAYED / LAST UPDATED</span>
          {/if}
        </div>

        <div class="bp-display tabular">
          {latestReading.systolic}<span class="sep">/</span>{latestReading.diastolic}
          <span class="unit">mmHg</span>
        </div>
        <div class="pulse-line tabular">
          Pulse {latestReading.heart_rate} bpm · {new Date(latestReading.recorded_at).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
        </div>

        <div class="advice-block">
          <div class="advice-lbl">Clinician-Approved Advice</div>
          <p>{latestReading.advice}</p>
        </div>
      </div>
    {/if}

    <div class="chart-card">
      <div class="section-lbl">Your Blood Pressure Trend</div>
      <BpTrendChart
        readings={patientDetail?.readings || []}
        thresholds={patientDetail?.patient?.thresholds}
      />
    </div>

    {#if facilities.length > 0}
      <div class="facility-card">
        <div class="section-lbl">Nearest Verified Clinic / Hospital</div>
        <strong>{facilities[0].name}</strong>
        <div class="f-meta">{facilities[0].address} · {facilities[0].hours}</div>
        <div class="f-meta mono">{facilities[0].phone}</div>
      </div>
    {/if}
  </div>

  <!-- RIGHT: BASIC PHONE SMS FALLBACK PREVIEW -->
  <aside class="sms-panel">
    <div class="sms-head">
      <h2>No Smartphone? Basic-Phone SMS Alerts</h2>
      <p>The Android app is completely optional. Patients with basic feature phones receive clear alerts, advice, and confirmation status directly by SMS.</p>
    </div>

    <div class="feature-phone">
      <div class="fp-screen">
        <div class="fp-bar">
          <span>GSM · {patientDetail?.patient?.phone || '+234-803-555-0142'}</span>
          <span>SMS INBOX</span>
        </div>
        {#if patientSms.length === 0}
          <div class="sms-bubble">
            <div class="sms-meta">From: HemaFend · Sample Alert</div>
            <div>HemaFend: Urgent BP 164/102 detected at 14:15. Sit and rest quietly. Dr. Kofi Mensah has been notified. Reply 1 if OK, 2 if you need help.</div>
          </div>
        {:else}
          {#each patientSms as sms}
            <div class="sms-bubble">
              <div class="sms-meta">From: {sms.from_number} · {new Date(sms.created_at).toLocaleTimeString()}</div>
              <div>{sms.payload}</div>
            </div>
          {/each}
        {/if}
      </div>
    </div>

    <div class="note-box">
      <strong>Important:</strong> HemaFend is a follow-up monitor and alert bridge for people already diagnosed with hypertension. It does not diagnose disease or replace emergency services.
    </div>
  </aside>
</div>

<style>
  .patient-grid {
    display: grid;
    grid-template-columns: 420px 1fr;
    gap: 24px;
    align-items: start;
  }
  @media (max-width: 900px) { .patient-grid { grid-template-columns: 1fr; } }

  .android-frame {
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-lg);
    padding: 16px;
    box-shadow: var(--shadow-sm);
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  /* Android Push Notification Mockup */
  .push-notif {
    background: #ffffff;
    border: 1px solid var(--border-strong);
    border-left: 4px solid var(--status-normal);
    border-radius: var(--radius-md);
    padding: 10px 12px;
    box-shadow: var(--shadow-sm);
  }
  .push-notif.advisory { border-left-color: var(--status-advisory); }
  .push-notif.urgent { border-left-color: var(--status-urgent); }
  .push-notif.emergency { border-left-color: var(--status-emergency); background: #fffafa; }
  .notif-head { display: flex; align-items: center; gap: 6px; font-size: 11px; color: var(--text-muted); margin-bottom: 4px; }
  .notif-icon { width: 14px; height: 14px; object-fit: contain; }
  .notif-app { font-weight: 600; color: var(--brand-navy); }
  .notif-time { margin-left: auto; }
  .notif-title { font-size: 13px; font-weight: 700; color: var(--text-primary); }
  .notif-body { font-size: 12px; color: var(--text-secondary); margin-top: 2px; line-height: 1.4; }
  .notif-actions { display: flex; gap: 8px; margin-top: 8px; }
  .notif-actions button {
    background: var(--bg-muted);
    border: 1px solid var(--border-strong);
    color: var(--brand-navy);
    padding: 4px 10px;
    border-radius: var(--radius-sm);
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
  }
  .notif-actions button.help { background: var(--status-emergency); border-color: var(--status-emergency); color: #fff; }

  .android-topbar {
    display: flex;
    align-items: center;
    gap: 10px;
    padding-bottom: 10px;
    border-bottom: 1px solid var(--border-hairline);
  }
  .emblem { width: 30px; height: 30px; object-fit: contain; }
  .p-name { font-weight: 600; font-size: 14px; color: var(--brand-navy); }
  .p-meta { font-size: 12px; color: var(--text-muted); }

  .status-card, .chart-card, .facility-card {
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    padding: 14px;
  }
  .card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
  .tier-badge { font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: var(--radius-sm); }
  .tier-badge.normal { background: var(--status-normal-bg); color: var(--status-normal); }
  .tier-badge.advisory { background: var(--status-advisory-bg); color: var(--status-advisory); }
  .tier-badge.urgent { background: var(--status-urgent-bg); color: var(--status-urgent); }
  .tier-badge.emergency { background: var(--status-emergency-bg); color: var(--status-emergency); }
  .delayed-tag { font-size: 10px; font-weight: 700; background: #fef3c7; color: #92400e; padding: 2px 6px; border-radius: var(--radius-sm); }
  .bp-display { font-size: 34px; font-weight: 700; color: var(--brand-navy); line-height: 1.1; }
  .bp-display .sep { color: var(--text-muted); margin: 0 2px; font-weight: 400; }
  .bp-display .unit { font-size: 13px; color: var(--text-muted); font-weight: 500; margin-left: 4px; }
  .pulse-line { font-size: 12px; color: var(--text-secondary); margin-top: 4px; }
  .advice-block { margin-top: 12px; padding: 10px 12px; background: var(--bg-surface); border-left: 3px solid var(--brand-cyan); border-radius: var(--radius-sm); }
  .advice-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase; color: var(--brand-cyan); letter-spacing: 0.05em; }
  .advice-block p { margin: 4px 0 0; font-size: 13px; color: var(--text-primary); }

  .section-lbl { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-muted); margin-bottom: 8px; }
  .facility-card strong { font-size: 13px; color: var(--brand-navy); }
  .f-meta { font-size: 12px; color: var(--text-secondary); margin-top: 2px; }

  .sms-panel { background: var(--bg-surface); border: 1px solid var(--border-hairline); border-radius: var(--radius-lg); padding: 20px; }
  .sms-head h2 { margin: 0; font-size: 16px; color: var(--brand-navy); }
  .sms-head p { margin: 4px 0 16px; font-size: 13px; color: var(--text-secondary); }
  .feature-phone { background: #1e293b; padding: 14px; border-radius: var(--radius-md); margin-bottom: 14px; }
  .fp-screen { background: #0f172a; border: 1px solid #334155; border-radius: var(--radius-sm); padding: 12px; min-height: 220px; color: #e2e8f0; }
  .fp-bar { display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 10px; color: #94a3b8; border-bottom: 1px solid #1e293b; padding-bottom: 8px; margin-bottom: 10px; }
  .sms-bubble { background: #1e293b; border-left: 2px solid var(--brand-cyan-bright); padding: 8px 10px; border-radius: var(--radius-sm); margin-bottom: 8px; font-size: 12px; line-height: 1.45; }
  .sms-meta { font-family: var(--font-mono); font-size: 10px; color: #94a3b8; margin-bottom: 3px; }
  .note-box { background: var(--bg-subtle); border: 1px solid var(--border-hairline); padding: 10px 12px; border-radius: var(--radius-md); font-size: 12px; color: var(--text-secondary); }
</style>
