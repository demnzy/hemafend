<script>
  let {
    patientDetail = null,
    latestReading = null,
    latestAlert = null,
    telecomLogs = [],
    onPatientPrompt,
  } = $props();

  let phoneMode = $state('android'); // android | basic

  let patientSms = $derived(
    telecomLogs
      .filter((l) => l.direction === 'OUTBOUND_SMS' && l.to_number === patientDetail?.patient?.phone)
      .slice(0, 3)
  );

  let sparkPoints = $derived.by(() => {
    const list = [...(patientDetail?.readings || [])].slice(0, 8).reverse();
    if (list.length < 2) return '';
    return list
      .map((r, i) => {
        const x = 6 + (i / (list.length - 1)) * 208;
        const y = 44 - ((Math.max(70, Math.min(210, r.systolic)) - 70) / 140) * 38;
        return `${x},${y}`;
      })
      .join(' ');
  });

  function tierClass(tier) {
    if (tier === 'EMERGENCY') return 'emergency';
    if (tier === 'URGENT') return 'urgent';
    if (tier === 'ADVISORY' || tier === 'LOW_BP') return 'advisory';
    return 'normal';
  }

  function notifTitle(reading) {
    if (!reading) return 'HemaFend is watching';
    if (reading.tier === 'EMERGENCY') return 'Emergency BP. Doctor & hospital alerted.';
    if (reading.tier === 'URGENT') return 'High BP reading. Please check in.';
    if (reading.tier === 'LOW_BP') return 'Low blood pressure';
    if (reading.tier === 'ADVISORY') return 'Slightly high reading';
    return 'Check complete. Normal.';
  }
</script>

<div class="device-col">
  <div class="col-header">
    <span class="col-title">Patient Phone</span>
    <div class="mode-switch">
      <button class:active={phoneMode === 'android'} onclick={() => (phoneMode = 'android')}>
        Android
      </button>
      <button class:active={phoneMode === 'basic'} onclick={() => (phoneMode = 'basic')}>
        Basic SMS
      </button>
    </div>
  </div>

  {#if phoneMode === 'android'}
    <div class="android-chassis">
      <span class="side-btn vol"></span>
      <span class="side-btn pwr"></span>

      <div class="android-screen">
        <div class="status-bar">
          <span class="tabular">14:22</span>
          <span class="cam"></span>
          <span class="mono">LTE 84%</span>
        </div>

        <!-- Push Notification Banner -->
        <div class="push-notif {tierClass(latestReading?.tier || 'NORMAL')}">
          <div class="n-head">
            <img src="/emblem.png" alt="" class="n-icon" />
            <span>HemaFend</span>
            <span class="n-time">now</span>
          </div>
          <div class="n-title">{notifTitle(latestReading)}</div>
          {#if latestAlert}
            <div class="n-actions">
              <button onclick={() => onPatientPrompt(latestAlert.id, 'IM_OK')}>I'm OK</button>
              <button class="help" onclick={() => onPatientPrompt(latestAlert.id, 'NEED_HELP')}>I need help</button>
            </div>
          {/if}
        </div>

        <div class="app-content">
          <div class="app-user">
            <img src="/emblem.png" alt="HemaFend" class="app-logo" />
            <div>
              <div class="u-name">{patientDetail?.patient?.name || 'Amara Okafor'}</div>
              <div class="u-loc">{patientDetail?.patient?.region || 'Minna, Chanchaga'}</div>
            </div>
          </div>

          {#if latestReading}
            <div class="bp-card">
              <div class="bp-top">
                <span class="badge {tierClass(latestReading.tier)}">{latestReading.tier}</span>
                {#if latestReading.is_delayed}
                  <span class="delay-badge">DELAYED</span>
                {/if}
              </div>
              <div class="bp-num tabular">
                {latestReading.systolic}<span>/</span>{latestReading.diastolic}
                <small>mmHg · {latestReading.heart_rate} bpm</small>
              </div>
              <p class="advice">{latestReading.advice}</p>
            </div>
          {/if}

          {#if sparkPoints}
            <div class="spark-card">
              <div class="spark-lbl">Recent BP trend</div>
              <svg viewBox="0 0 220 50" class="spark-svg">
                <polyline fill="none" stroke="#0a2a4d" stroke-width="2" points={sparkPoints} />
              </svg>
            </div>
          {/if}
        </div>

        <div class="gesture"><span></span></div>
      </div>
    </div>
  {:else}
    <div class="feature-phone">
      <div class="fp-speaker"></div>
      <div class="fp-screen">
        <div class="fp-bar">
          <span>GSM · {patientDetail?.patient?.phone || '+234-803...'}</span>
          <span>SMS</span>
        </div>
        {#if patientSms.length === 0}
          <div class="sms-msg">
            <div class="sms-from">HemaFend · Sample</div>
            <div>HemaFend: High BP 164/102. Sit and rest quietly. Dr. Kofi Mensah notified. Reply 1 if OK, 2 if you need help.</div>
          </div>
        {:else}
          {#each patientSms as sms}
            <div class="sms-msg">
              <div class="sms-from">HemaFend · {new Date(sms.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</div>
              <div>{sms.payload}</div>
            </div>
          {/each}
        {/if}
      </div>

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
  {/if}
</div>

<style>
  .device-col {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
  }
  .col-header {
    width: 100%;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .col-title {
    font-size: 12px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
  }
  .mode-switch {
    display: inline-flex;
    background: var(--bg-muted);
    padding: 2px;
    border-radius: var(--radius-sm);
    border: 1px solid var(--border-hairline);
  }
  .mode-switch button {
    background: transparent;
    border: none;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 500;
    color: var(--text-secondary);
    border-radius: 3px;
    cursor: pointer;
  }
  .mode-switch button.active {
    background: var(--bg-surface);
    color: var(--brand-navy);
    font-weight: 600;
    box-shadow: var(--shadow-xs);
  }

  /* Compact Android Frame (fits cleanly in 100vh) */
  .android-chassis {
    width: 284px;
    background: #141923;
    border-radius: 30px;
    padding: 9px;
    box-shadow: 0 14px 28px rgba(15, 23, 42, 0.16), inset 0 0 0 1.5px #2c3545;
    position: relative;
  }
  .side-btn { position: absolute; right: -2.5px; width: 2.5px; background: #2c3545; border-radius: 0 2px 2px 0; }
  .side-btn.vol { top: 82px; height: 36px; }
  .side-btn.pwr { top: 130px; height: 28px; }

  .android-screen {
    background: #f8fafc;
    border-radius: 22px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    min-height: 446px;
  }
  .status-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 7px 14px 4px;
    font-size: 10px;
    font-weight: 600;
    background: #fff;
  }
  .cam { width: 8px; height: 8px; border-radius: 50%; background: #0f172a; }

  .push-notif {
    margin: 6px 8px;
    background: #fff;
    border: 1px solid var(--border-strong);
    border-left: 3px solid var(--status-normal);
    border-radius: 8px;
    padding: 8px 10px;
    box-shadow: var(--shadow-xs);
  }
  .push-notif.advisory { border-left-color: var(--status-advisory); }
  .push-notif.urgent { border-left-color: var(--status-urgent); }
  .push-notif.emergency { border-left-color: var(--status-emergency); background: #fffafa; }
  .n-head { display: flex; align-items: center; gap: 5px; font-size: 10px; color: var(--text-muted); }
  .n-icon { width: 12px; height: 12px; object-fit: contain; }
  .n-time { margin-left: auto; }
  .n-title { font-size: 11px; font-weight: 700; color: var(--text-primary); margin-top: 2px; }
  .n-actions { display: flex; gap: 6px; margin-top: 6px; }
  .n-actions button {
    background: var(--bg-muted);
    border: 1px solid var(--border-strong);
    color: var(--brand-navy);
    padding: 3px 8px;
    border-radius: 4px;
    font-size: 10px;
    font-weight: 600;
    cursor: pointer;
  }
  .n-actions button.help { background: var(--status-emergency); border-color: var(--status-emergency); color: #fff; }

  .app-content { padding: 6px 10px 8px; display: flex; flex-direction: column; gap: 8px; flex: 1; }
  .app-user { display: flex; align-items: center; gap: 8px; }
  .app-logo { width: 22px; height: 22px; object-fit: contain; }
  .u-name { font-size: 12px; font-weight: 600; color: var(--brand-navy); }
  .u-loc { font-size: 10px; color: var(--text-muted); }

  .bp-card, .spark-card {
    background: #fff;
    border: 1px solid var(--border-hairline);
    border-radius: 6px;
    padding: 9px 10px;
  }
  .bp-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
  .badge { font-size: 9px; font-weight: 700; padding: 1px 6px; border-radius: 3px; }
  .badge.normal { background: var(--status-normal-bg); color: var(--status-normal); }
  .badge.advisory { background: var(--status-advisory-bg); color: var(--status-advisory); }
  .badge.urgent { background: var(--status-urgent-bg); color: var(--status-urgent); }
  .badge.emergency { background: var(--status-emergency-bg); color: var(--status-emergency); }
  .delay-badge { font-size: 9px; font-weight: 700; background: #fef3c7; color: #92400e; padding: 1px 5px; border-radius: 3px; }
  .bp-num { font-size: 24px; font-weight: 700; color: var(--brand-navy); line-height: 1.1; }
  .bp-num span { color: var(--text-muted); font-weight: 400; }
  .bp-num small { font-size: 10px; color: var(--text-muted); font-weight: 500; margin-left: 3px; }
  .advice { margin: 6px 0 0; font-size: 11px; color: var(--text-secondary); line-height: 1.35; }

  .spark-lbl { font-size: 10px; font-weight: 600; color: var(--text-muted); margin-bottom: 4px; }
  .spark-svg { width: 100%; height: 42px; display: block; }

  .gesture { padding: 7px 0 6px; display: flex; justify-content: center; background: #f8fafc; }
  .gesture span { width: 76px; height: 3px; border-radius: 2px; background: #cbd5e1; }

  /* Compact Feature Phone Frame */
  .feature-phone {
    width: 246px;
    background: #1e293b;
    border-radius: 22px;
    padding: 14px 12px 16px;
    box-shadow: 0 14px 28px rgba(15, 23, 42, 0.16), inset 0 0 0 1.5px #334155;
  }
  .fp-speaker { width: 36px; height: 3px; background: #0f172a; border-radius: 2px; margin: 0 auto 10px; }
  .fp-screen {
    background: #0f172a;
    border: 2px solid #334155;
    border-radius: 6px;
    padding: 8px;
    min-height: 175px;
    color: #e2e8f0;
  }
  .fp-bar { display: flex; justify-content: space-between; font-family: var(--font-mono); font-size: 9px; color: #94a3b8; border-bottom: 1px solid #1e293b; padding-bottom: 5px; margin-bottom: 7px; }
  .sms-msg { background: #1e293b; border-left: 2px solid var(--brand-cyan-bright); padding: 6px 7px; border-radius: 3px; margin-bottom: 6px; font-size: 10px; line-height: 1.35; }
  .sms-from { font-family: var(--font-mono); font-size: 9px; color: #94a3b8; margin-bottom: 2px; }

  .fp-keypad { margin-top: 12px; display: flex; flex-direction: column; gap: 8px; align-items: center; }
  .fp-dpad { width: 38px; height: 22px; border: 1.5px solid #475569; border-radius: 6px; background: #0f172a; }
  .fp-keys { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; width: 100%; }
  .fp-keys span {
    text-align: center;
    background: #0f172a;
    border: 1px solid #334155;
    color: #94a3b8;
    font-family: var(--font-mono);
    font-size: 10px;
    padding: 4px 0;
    border-radius: 4px;
  }
</style>
