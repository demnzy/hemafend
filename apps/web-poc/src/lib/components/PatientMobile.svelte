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
    if (!reading) return 'HemaFend is watching';
    if (reading.tier === 'EMERGENCY') return 'Emergency BP alert. Doctor and hospital notified.';
    if (reading.tier === 'URGENT') return 'High BP reading. Please check in.';
    if (reading.tier === 'LOW_BP') return 'Low blood pressure';
    if (reading.tier === 'ADVISORY') return 'Slightly high reading';
    return 'Check complete. Everything looks normal.';
  }
</script>

<div class="patient-grid">
  <!-- LEFT: REALISTIC ANDROID SMARTPHONE FRAME -->
  <div class="phone-device-wrap">
    <div class="device-label">Android App</div>

    <div class="android-chassis">
      <!-- Side hardware buttons -->
      <span class="side-btn vol-up"></span>
      <span class="side-btn vol-dn"></span>
      <span class="side-btn power"></span>

      <div class="android-screen">
        <!-- Phone Status Bar + Camera Punch-Hole -->
        <div class="status-bar">
          <span class="tabular">14:22</span>
          <span class="camera-hole"></span>
          <span class="sys-icons mono">LTE · 84%</span>
        </div>

        <!-- Android Heads-Up Push Notification -->
        <div class="push-notif {tierClass(latestReading?.tier || 'NORMAL')}">
          <div class="notif-head">
            <img src="/emblem.png" alt="" class="notif-icon" />
            <span class="notif-app">HemaFend</span>
            <span class="notif-time">now</span>
          </div>
          <div class="notif-title">{notifTitle(latestReading)}</div>
          <div class="notif-body">
            {#if latestReading}
              {latestReading.systolic}/{latestReading.diastolic} mmHg. {latestReading.advice}
            {:else}
              Monitoring is active. Next scheduled check is at 18:00.
            {/if}
          </div>
          {#if latestAlert}
            <div class="notif-actions">
              <button onclick={() => onPatientPrompt(latestAlert.id, 'IM_OK')}>I'm OK</button>
              <button class="help" onclick={() => onPatientPrompt(latestAlert.id, 'NEED_HELP')}>I need help</button>
            </div>
          {/if}
        </div>

        <!-- App Body -->
        <div class="app-body">
          <div class="app-header">
            <img src="/emblem.png" alt="HemaFend" class="emblem" />
            <div>
              <div class="p-name">{patientDetail?.patient?.name || 'Amara Okafor'}</div>
              <div class="p-meta">
                {patientDetail?.patient?.region || 'Minna, Chanchaga'} · {(patientDetail?.patient?.preferred_language || 'en').toUpperCase()}
              </div>
            </div>
          </div>

          {#if latestReading}
            <div class="status-card">
              <div class="card-top">
                <span class="tier-badge {tierClass(latestReading.tier)}">{latestReading.tier}</span>
                {#if latestReading.is_delayed}
                  <span class="delayed-tag">DELAYED</span>
                {/if}
              </div>

              <div class="bp-display tabular">
                {latestReading.systolic}<span class="sep">/</span>{latestReading.diastolic}
                <span class="unit">mmHg</span>
              </div>
              <div class="pulse-line tabular">
                Pulse {latestReading.heart_rate} bpm · {new Date(latestReading.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </div>

              <div class="advice-block">
                <div class="advice-lbl">What to do</div>
                <p>{latestReading.advice}</p>
              </div>
            </div>
          {/if}

          <div class="chart-card">
            <div class="section-lbl">Recent readings</div>
            <BpTrendChart
              readings={patientDetail?.readings || []}
              thresholds={patientDetail?.patient?.thresholds}
            />
          </div>

          {#if facilities.length > 0}
            <div class="facility-card">
              <div class="section-lbl">Nearest clinic or hospital</div>
              <strong>{facilities[0].name}</strong>
              <div class="f-meta">{facilities[0].address} · {facilities[0].hours}</div>
              <div class="f-meta mono">{facilities[0].phone}</div>
            </div>
          {/if}
        </div>

        <!-- Android Gesture Bar -->
        <div class="gesture-bar"><span></span></div>
      </div>
    </div>
  </div>

  <!-- RIGHT: FEATURE PHONE SMS FALLBACK -->
  <aside class="sms-column">
    <div class="sms-intro">
      <h2>What if the patient has no smartphone?</h2>
      <p>
        The Android app is optional. If a patient uses a basic button phone, HemaFend sends the alert and plain instructions by text message.
      </p>
    </div>

    <div class="feature-phone">
      <div class="fp-speaker"></div>
      <div class="fp-screen">
        <div class="fp-bar">
          <span>GSM · {patientDetail?.patient?.phone || '+234-803-555-0142'}</span>
          <span>INBOX</span>
        </div>
        {#if patientSms.length === 0}
          <div class="sms-bubble">
            <div class="sms-meta">HemaFend · Sample SMS</div>
            <div>HemaFend: High BP 164/102 at 14:15. Sit and rest quietly. Dr. Kofi Mensah has been notified. Reply 1 if OK, 2 if you need help.</div>
          </div>
        {:else}
          {#each patientSms as sms}
            <div class="sms-bubble">
              <div class="sms-meta">HemaFend · {new Date(sms.created_at).toLocaleTimeString()}</div>
              <div>{sms.payload}</div>
            </div>
          {/each}
        {/if}
      </div>

      <!-- Physical Keypad Silhouette -->
      <div class="fp-keypad" aria-hidden="true">
        <div class="fp-dpad"></div>
        <div class="fp-keys">
          <span>1</span><span>2</span><span>3</span>
          <span>4</span><span>5</span><span>6</span>
          <span>7</span><span>8</span><span>9</span>
          <span>*</span><span>0</span><span>#</span>
        </div>
      </div>
    </div>

    <div class="note-box">
      <strong>Keep in mind:</strong> HemaFend is for people who already have a hypertension diagnosis. It tracks readings and alerts their doctor, but it does not replace emergency services.
    </div>
  </aside>
</div>

<style>
  .patient-grid {
    display: grid;
    grid-template-columns: 380px 1fr;
    gap: 32px;
    align-items: start;
  }
  @media (max-width: 900px) { .patient-grid { grid-template-columns: 1fr; } }

  .phone-device-wrap { display: flex; flex-direction: column; align-items: center; gap: 10px; }
  .device-label { font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-muted); }

  /* Realistic Android Smartphone Frame */
  .android-chassis {
    width: 356px;
    background: #141923;
    border-radius: 38px;
    padding: 12px;
    box-shadow: 0 20px 40px rgba(15, 23, 42, 0.18), inset 0 0 0 2px #2c3545;
    position: relative;
  }
  .side-btn {
    position: absolute;
    right: -3px;
    width: 3px;
    background: #2c3545;
    border-radius: 0 2px 2px 0;
  }
  .side-btn.vol-up { top: 100px; height: 34px; }
  .side-btn.vol-dn { top: 142px; height: 34px; }
  .side-btn.power { top: 196px; height: 48px; }

  .android-screen {
    background: #f8fafc;
    border-radius: 28px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    min-height: 620px;
  }
  .status-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 18px 6px;
    font-size: 11px;
    font-weight: 600;
    color: var(--text-primary);
    background: #ffffff;
  }
  .camera-hole {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: #0f172a;
  }
  .sys-icons { font-size: 10px; color: var(--text-secondary); }

  /* Android Push Notification */
  .push-notif {
    margin: 8px 10px;
    background: #ffffff;
    border: 1px solid var(--border-strong);
    border-left: 4px solid var(--status-normal);
    border-radius: 10px;
    padding: 10px 12px;
    box-shadow: var(--shadow-sm);
  }
  .push-notif.advisory { border-left-color: var(--status-advisory); }
  .push-notif.urgent { border-left-color: var(--status-urgent); }
  .push-notif.emergency { border-left-color: var(--status-emergency); background: #fffafa; }
  .notif-head { display: flex; align-items: center; gap: 6px; font-size: 10px; color: var(--text-muted); margin-bottom: 3px; }
  .notif-icon { width: 13px; height: 13px; object-fit: contain; }
  .notif-app { font-weight: 600; color: var(--brand-navy); }
  .notif-time { margin-left: auto; }
  .notif-title { font-size: 12px; font-weight: 700; color: var(--text-primary); }
  .notif-body { font-size: 11px; color: var(--text-secondary); margin-top: 2px; line-height: 1.35; }
  .notif-actions { display: flex; gap: 6px; margin-top: 8px; }
  .notif-actions button {
    background: var(--bg-muted);
    border: 1px solid var(--border-strong);
    color: var(--brand-navy);
    padding: 4px 10px;
    border-radius: 4px;
    font-size: 11px;
    font-weight: 600;
    cursor: pointer;
  }
  .notif-actions button.help { background: var(--status-emergency); border-color: var(--status-emergency); color: #fff; }

  .app-body { padding: 8px 12px 12px; display: flex; flex-direction: column; gap: 10px; flex: 1; }
  .app-header {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 6px 4px;
  }
  .emblem { width: 28px; height: 28px; object-fit: contain; }
  .p-name { font-weight: 600; font-size: 14px; color: var(--brand-navy); }
  .p-meta { font-size: 11px; color: var(--text-muted); }

  .status-card, .chart-card, .facility-card {
    background: #ffffff;
    border: 1px solid var(--border-hairline);
    border-radius: 8px;
    padding: 12px;
  }
  .card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
  .tier-badge { font-size: 10px; font-weight: 700; padding: 2px 7px; border-radius: 4px; }
  .tier-badge.normal { background: var(--status-normal-bg); color: var(--status-normal); }
  .tier-badge.advisory { background: var(--status-advisory-bg); color: var(--status-advisory); }
  .tier-badge.urgent { background: var(--status-urgent-bg); color: var(--status-urgent); }
  .tier-badge.emergency { background: var(--status-emergency-bg); color: var(--status-emergency); }
  .delayed-tag { font-size: 10px; font-weight: 700; background: #fef3c7; color: #92400e; padding: 2px 6px; border-radius: 4px; }
  .bp-display { font-size: 30px; font-weight: 700; color: var(--brand-navy); line-height: 1.1; }
  .bp-display .sep { color: var(--text-muted); margin: 0 2px; font-weight: 400; }
  .bp-display .unit { font-size: 12px; color: var(--text-muted); font-weight: 500; margin-left: 3px; }
  .pulse-line { font-size: 11px; color: var(--text-secondary); margin-top: 3px; }
  .advice-block { margin-top: 10px; padding: 8px 10px; background: var(--bg-subtle); border-left: 3px solid var(--brand-cyan); border-radius: 4px; }
  .advice-lbl { font-size: 10px; font-weight: 700; text-transform: uppercase; color: var(--brand-cyan); }
  .advice-block p { margin: 2px 0 0; font-size: 12px; color: var(--text-primary); line-height: 1.4; }

  .section-lbl { font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-muted); margin-bottom: 6px; }
  .facility-card strong { font-size: 12px; color: var(--brand-navy); }
  .f-meta { font-size: 11px; color: var(--text-secondary); margin-top: 2px; }

  .gesture-bar { padding: 10px 0 8px; display: flex; justify-content: center; background: #f8fafc; }
  .gesture-bar span { width: 96px; height: 4px; border-radius: 2px; background: #cbd5e1; }

  /* Feature Phone Hardware */
  .sms-column { display: flex; flex-direction: column; gap: 16px; }
  .sms-intro h2 { margin: 0; font-size: 18px; color: var(--brand-navy); }
  .sms-intro p { margin: 6px 0 0; font-size: 14px; color: var(--text-secondary); line-height: 1.5; }

  .feature-phone {
    width: 280px;
    background: #1e293b;
    border-radius: 24px;
    padding: 16px 14px 18px;
    box-shadow: 0 14px 28px rgba(15, 23, 42, 0.16), inset 0 0 0 2px #334155;
  }
  .fp-speaker { width: 42px; height: 4px; background: #0f172a; border-radius: 2px; margin: 0 auto 12px; }
  .fp-screen {
    background: #0f172a;
    border: 2px solid #334155;
    border-radius: 8px;
    padding: 10px;
    min-height: 170px;
    color: #e2e8f0;
  }
  .fp-bar { display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 9px; color: #94a3b8; border-bottom: 1px solid #1e293b; padding-bottom: 6px; margin-bottom: 8px; }
  .sms-bubble { background: #1e293b; border-left: 2px solid var(--brand-cyan-bright); padding: 7px 8px; border-radius: 4px; margin-bottom: 8px; font-size: 11px; line-height: 1.4; }
  .sms-meta { font-family: var(--font-mono); font-size: 9px; color: #94a3b8; margin-bottom: 2px; }

  .fp-keypad { margin-top: 14px; display: flex; flex-direction: column; gap: 10px; align-items: center; }
  .fp-dpad { width: 42px; height: 26px; border: 2px solid #475569; border-radius: 8px; background: #0f172a; }
  .fp-keys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; width: 100%; }
  .fp-keys span {
    text-align: center;
    background: #0f172a;
    border: 1px solid #334155;
    color: #94a3b8;
    font-family: var(--font-mono);
    font-size: 11px;
    padding: 5px 0;
    border-radius: 6px;
  }

  .note-box { background: var(--bg-surface); border: 1px solid var(--border-hairline); padding: 12px 14px; border-radius: var(--radius-md); font-size: 13px; color: var(--text-secondary); }
</style>
