<script>
  import { fade, scale } from 'svelte/transition';

  let {
    phoneMode = $bindable('android'),
    activeRoute = 'BLE_PHONE',
    patientDetail = null,
    latestReading = null,
    latestAlert = null,
    telecomLogs = [],
    onPatientPrompt,
  } = $props();

  let patientSms = $derived(
    telecomLogs
      .filter((l) => l.direction === 'OUTBOUND_SMS' && l.to_number === patientDetail?.patient?.phone)
      .slice(0, 2)
  );

  let sparkPoints = $derived.by(() => {
    const list = [...(patientDetail?.readings || [])].slice(0, 8).reverse();
    if (list.length < 2) return '';
    return list
      .map((r, i) => {
        const x = 6 + (i / (list.length - 1)) * 208;
        const y = 38 - ((Math.max(70, Math.min(210, r.systolic)) - 70) / 140) * 32;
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
        Samsung Galaxy
      </button>
      <button class:active={phoneMode === 'basic'} onclick={() => (phoneMode = 'basic')}>
        Basic Phone (Optional)
      </button>
    </div>
  </div>
  <div class="phone-subtitle">
    {#if phoneMode === 'android'}
      Receives app alerts when online, or plain SMS when data is off.
    {:else}
      No smartphone needed: alerts work on any basic button phone via SMS.
    {/if}
  </div>

  <!-- Fixed-height Stage prevents layout jumping when switching devices -->
  <div class="phone-stage">
    {#if phoneMode === 'android'}
      <div class="stage-slot" in:scale={{ start: 0.96, duration: 220 }} out:fade={{ duration: 150 }}>
        <!-- SAMSUNG GALAXY S24 ULTRA INSPIRED CHASSIS -->
        <div class="samsung-chassis">
          <span class="hw-btn vol"></span>
          <span class="hw-btn pwr"></span>

          <div class="samsung-screen">
            <!-- One UI Status Bar + Centered Infinity-O Camera -->
            <div class="oneui-bar">
              <span class="tabular">14:22</span>
              <span class="infinity-o"></span>
              <span class="sys-icons">
                <svg width="11" height="9" viewBox="0 0 12 10" fill="currentColor"><rect x="0" y="7" width="2" height="3"/><rect x="3" y="5" width="2" height="5"/><rect x="6" y="3" width="2" height="7"/><rect x="9" y="0" width="2" height="10"/></svg>
                <span class="batt-pill">84%</span>
              </span>
            </div>

            <!-- One UI Heads-Up Notification (App Push or SMS Fallback) -->
            <div class="push-notif {tierClass(latestReading?.tier || 'NORMAL')}">
              <div class="n-head">
                <img src="/emblem.png" alt="" class="n-icon" />
                <span>{activeRoute === 'GSM_SMS' ? 'Messages (SMS) · HemaFend' : 'HemaFend'}</span>
                <span class="n-time">now</span>
              </div>
              <div class="n-title">
                {#if activeRoute === 'LOCAL_ALARM'}
                  Offline: Cuff sounding 5-beep local alarm
                {:else}
                  {notifTitle(latestReading)}
                {/if}
              </div>
              {#if latestAlert && activeRoute !== 'LOCAL_ALARM'}
                <div class="n-actions">
                  <button onclick={() => onPatientPrompt(latestAlert.id, 'IM_OK')}>I'm OK</button>
                  <button class="help" onclick={() => onPatientPrompt(latestAlert.id, 'NEED_HELP')}>I need help</button>
                </div>
              {/if}
            </div>

            <!-- App Body -->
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
                  <svg viewBox="0 0 220 44" class="spark-svg">
                    <polyline fill="none" stroke="#0a2a4d" stroke-width="2" points={sparkPoints} />
                  </svg>
                </div>
              {/if}
            </div>

            <!-- Classic Samsung One UI 3-Button Navigation Bar -->
            <div class="oneui-nav" aria-hidden="true">
              <span>|||</span>
              <span>□</span>
              <span>‹</span>
            </div>
          </div>
        </div>
      </div>
    {:else}
      <div class="stage-slot" in:scale={{ start: 0.96, duration: 220 }} out:fade={{ duration: 150 }}>
        <!-- CLASSIC NOKIA-STYLE FEATURE PHONE -->
        <div class="nokia-body">
          <div class="nokia-earpiece"></div>
          <div class="nokia-bezel">
            <div class="nokia-lcd">
              <div class="lcd-top">
                <span class="sig-bars" class:nosig={activeRoute === 'LOCAL_ALARM'}>
                  {#if activeRoute === 'LOCAL_ALARM'}
                    NO SIGNAL
                  {:else}
                    GSM ▂▄▆
                  {/if}
                </span>
                <span>14:22</span>
                <span>▮84%</span>
              </div>

              <div class="lcd-body">
                {#if activeRoute === 'LOCAL_ALARM'}
                  <div class="lcd-offline">
                    <strong>No network signal</strong>
                    <p>No SMS received. The cuff is sounding 5 urgent beeps so the patient knows to visit a clinic.</p>
                  </div>
                {:else if patientSms.length === 0}
                  <div class="lcd-sms">
                    <div class="lcd-from">From: HemaFend</div>
                    <div>High BP 164/102. Sit &amp; rest. Dr. Mensah alerted. Reply 1=OK, 2=Help.</div>
                  </div>
                {:else}
                  {#each patientSms as sms}
                    <div class="lcd-sms">
                      <div class="lcd-from">From: HemaFend · {new Date(sms.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</div>
                      <div>{sms.payload}</div>
                    </div>
                  {/each}
                {/if}
              </div>

              <div class="lcd-softkeys">
                <span>Reply</span>
                <span>Back</span>
              </div>
            </div>
          </div>

          <div class="nokia-controls" aria-hidden="true">
            <div class="nav-cluster">
              <span class="soft-l">─</span>
              <span class="call-btn"></span>
              <div class="dpad"><div class="dpad-ok"></div></div>
              <span class="end-btn"></span>
              <span class="soft-r">─</span>
            </div>
            <div class="keypad">
              <span>1</span><span>2 <small>abc</small></span><span>3 <small>def</small></span>
              <span>4 <small>ghi</small></span><span>5 <small>jkl</small></span><span>6 <small>mno</small></span>
              <span>7 <small>pqrs</small></span><span>8 <small>tuv</small></span><span>9 <small>wxyz</small></span>
              <span>*</span><span>0 <small>+</small></span><span>#</span>
            </div>
          </div>
        </div>
      </div>
    {/if}
  </div>
</div>

<style>
  .device-col {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 8px;
  }
  .col-header {
    width: 100%;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .col-title {
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
  }
  .phone-subtitle {
    width: 100%;
    font-size: 11px;
    color: var(--text-secondary);
    line-height: 1.3;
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
    transition: background 0.15s, color 0.15s;
  }
  .mode-switch button.active {
    background: var(--bg-surface);
    color: var(--brand-navy);
    font-weight: 600;
    box-shadow: var(--shadow-xs);
  }

  /* Overlapping Stage Container for smooth crossfade without layout jump */
  .phone-stage {
    position: relative;
    width: 100%;
    height: 462px;
    display: grid;
    place-items: center;
  }
  .stage-slot {
    grid-area: 1 / 1;
    display: flex;
    justify-content: center;
    align-items: center;
  }

  /* ========================================== */
  /* SAMSUNG GALAXY S24 ULTRA CHASSIS           */
  /* ========================================== */
  .samsung-chassis {
    width: 264px;
    background: linear-gradient(135deg, #3f4756 0%, #1c222d 50%, #2c3340 100%);
    border-radius: 14px; /* Characteristic boxy Galaxy S Ultra corners */
    padding: 5px;
    box-shadow: 0 16px 32px rgba(15, 23, 42, 0.22), inset 0 0 0 1px #64748b;
    position: relative;
  }
  .hw-btn { position: absolute; right: -2.5px; width: 2.5px; background: #64748b; border-radius: 0 2px 2px 0; }
  .hw-btn.vol { top: 72px; height: 38px; }
  .hw-btn.pwr { top: 122px; height: 24px; }

  .samsung-screen {
    background: #f8fafc;
    border-radius: 10px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    height: 446px;
  }
  .oneui-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 6px 12px 4px;
    font-size: 10px;
    font-weight: 600;
    background: #ffffff;
    color: var(--text-primary);
  }
  .infinity-o {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #0f172a;
    box-shadow: 0 0 0 1px #334155;
  }
  .sys-icons { display: inline-flex; align-items: center; gap: 4px; font-size: 9px; color: var(--text-secondary); }
  .batt-pill { font-family: var(--font-mono); }

  .push-notif {
    margin: 5px 8px;
    background: #fff;
    border: 1px solid var(--border-strong);
    border-left: 3px solid var(--status-normal);
    border-radius: 8px;
    padding: 7px 9px;
    box-shadow: var(--shadow-xs);
    transition: border-color 0.2s, background 0.2s;
  }
  .push-notif.advisory { border-left-color: var(--status-advisory); }
  .push-notif.urgent { border-left-color: var(--status-urgent); }
  .push-notif.emergency { border-left-color: var(--status-emergency); background: #fffafa; }
  .n-head { display: flex; align-items: center; gap: 5px; font-size: 9px; color: var(--text-muted); }
  .n-icon { width: 11px; height: 11px; object-fit: contain; }
  .n-time { margin-left: auto; }
  .n-title { font-size: 11px; font-weight: 700; color: var(--text-primary); margin-top: 2px; line-height: 1.25; }
  .n-actions { display: flex; gap: 6px; margin-top: 5px; }
  .n-actions button {
    background: var(--bg-muted);
    border: 1px solid var(--border-strong);
    color: var(--brand-navy);
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 10px;
    font-weight: 600;
    cursor: pointer;
  }
  .n-actions button.help { background: var(--status-emergency); border-color: var(--status-emergency); color: #fff; }

  .app-content { padding: 4px 9px 6px; display: flex; flex-direction: column; gap: 7px; flex: 1; overflow: hidden; }
  .app-user { display: flex; align-items: center; gap: 7px; }
  .app-logo { width: 20px; height: 20px; object-fit: contain; }
  .u-name { font-size: 12px; font-weight: 600; color: var(--brand-navy); line-height: 1.1; }
  .u-loc { font-size: 10px; color: var(--text-muted); }

  .bp-card, .spark-card {
    background: #fff;
    border: 1px solid var(--border-hairline);
    border-radius: 6px;
    padding: 8px 9px;
  }
  .bp-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 3px; }
  .badge { font-size: 9px; font-weight: 700; padding: 1px 5px; border-radius: 3px; }
  .badge.normal { background: var(--status-normal-bg); color: var(--status-normal); }
  .badge.advisory { background: var(--status-advisory-bg); color: var(--status-advisory); }
  .badge.urgent { background: var(--status-urgent-bg); color: var(--status-urgent); }
  .badge.emergency { background: var(--status-emergency-bg); color: var(--status-emergency); }
  .delay-badge { font-size: 9px; font-weight: 700; background: #fef3c7; color: #92400e; padding: 1px 5px; border-radius: 3px; }
  .bp-num { font-size: 22px; font-weight: 700; color: var(--brand-navy); line-height: 1.1; }
  .bp-num span { color: var(--text-muted); font-weight: 400; }
  .bp-num small { font-size: 10px; color: var(--text-muted); font-weight: 500; margin-left: 2px; }
  .advice { margin: 5px 0 0; font-size: 10.5px; color: var(--text-secondary); line-height: 1.3; }

  .spark-lbl { font-size: 9px; font-weight: 600; color: var(--text-muted); margin-bottom: 2px; }
  .spark-svg { width: 100%; height: 34px; display: block; }

  .oneui-nav {
    display: flex;
    justify-content: space-around;
    align-items: center;
    padding: 5px 18px;
    background: #ffffff;
    border-top: 1px solid var(--border-hairline);
    font-size: 11px;
    color: #64748b;
    font-weight: 600;
  }

  /* ========================================== */
  /* CLASSIC NOKIA-STYLE FEATURE PHONE          */
  /* ========================================== */
  .nokia-body {
    width: 222px;
    background: linear-gradient(180deg, #1d2d44 0%, #152236 100%);
    border-radius: 26px 26px 34px 34px;
    padding: 12px 12px 16px;
    box-shadow: 0 14px 28px rgba(15, 23, 42, 0.22), inset 0 0 0 1.5px #334a6b;
  }
  .nokia-earpiece { width: 34px; height: 4px; background: #0b1320; border-radius: 2px; margin: 0 auto 10px; }
  .nokia-bezel { background: #0b1320; border-radius: 10px; padding: 6px; border: 1px solid #334a6b; }
  .nokia-lcd {
    background: #dbeafe;
    color: #0f172a;
    border-radius: 4px;
    height: 186px;
    display: flex;
    flex-direction: column;
    padding: 5px 7px;
    font-family: var(--font-mono);
  }
  .lcd-top { display: flex; justify-content: space-between; font-size: 9px; font-weight: 700; border-bottom: 1px solid #93c5fd; padding-bottom: 3px; margin-bottom: 5px; }
  .sig-bars.nosig { color: #dc2626; }
  .lcd-body { flex: 1; overflow: hidden; display: flex; flex-direction: column; gap: 5px; }
  .lcd-sms { background: #eff6ff; border-left: 2px solid #0a2a4d; padding: 4px 5px; font-size: 9.5px; line-height: 1.3; }
  .lcd-from { font-weight: 700; font-size: 8.5px; color: #1e3a8a; margin-bottom: 1px; }
  .lcd-offline { background: #fee2e2; border: 1px solid #fca5a5; padding: 6px; border-radius: 3px; font-size: 9.5px; color: #991b1b; }
  .lcd-offline p { margin: 3px 0 0; line-height: 1.3; }
  .lcd-softkeys { display: flex; justify-content: space-between; font-size: 9px; font-weight: 700; border-top: 1px solid #93c5fd; padding-top: 3px; }

  .nokia-controls { margin-top: 12px; display: flex; flex-direction: column; gap: 10px; }
  .nav-cluster { display: grid; grid-template-columns: 28px 26px 48px 26px 28px; align-items: center; justify-content: center; gap: 6px; }
  .soft-l, .soft-r { text-align: center; color: #94a3b8; font-size: 12px; }
  .call-btn { height: 14px; border-radius: 4px; background: #16a34a; border: 1px solid #15803d; }
  .end-btn { height: 14px; border-radius: 4px; background: #dc2626; border: 1px solid #b91c1c; }
  .dpad { width: 46px; height: 38px; border-radius: 10px; border: 2px solid #94a3b8; background: #0f172a; display: flex; align-items: center; justify-content: center; }
  .dpad-ok { width: 20px; height: 16px; border-radius: 4px; background: #334155; }

  .keypad { display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; }
  .keypad span { background: #0f172a; border: 1px solid #334a6b; color: #e2e8f0; font-size: 10px; font-weight: 600; padding: 5px 4px; border-radius: 6px; text-align: center; }
  .keypad small { font-size: 7px; color: #64748b; font-weight: 400; }
</style>
