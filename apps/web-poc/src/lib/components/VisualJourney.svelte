<script>
  import Cuff3D from './Cuff3D.svelte';
  import PatientMobile from './PatientMobile.svelte';
  import { playBeepPattern } from '../beepAudio.js';

  let {
    selectedPatient = null,
    patientDetail = null,
    latestReading = null,
    latestAlert = null,
    telecomLogs = [],
    onRunScenario,
    onPatientPrompt,
    muted = false,
  } = $props();

  let activeScenarioId = $state('routine');
  let measuring = $state(false);
  let livePressure = $state(0);
  let beeping = $state(false);

  let displaySys = $state(118);
  let displayDia = $state(76);
  let displayHr = $state(72);
  let displayTier = $state('NORMAL');
  let ledColor = $state('#059669');
  let statusText = $state('Ready to measure');
  let beepCaption = $state('');

  let activeRoute = $state('BLE_PHONE');
  let phoneMode = $state('android'); // auto-switches to 'basic' on offline/SMS scenarios
  let stepReached = $state(0);
  let patientOutcome = $state('Everything looks fine. Saved to your history.');
  let doctorOutcome = $state('No urgent action needed.');
  let hospitalOutcome = $state('Nothing sent.');
  let showCustom = $state(false);

  let customSys = $state(150);
  let customDia = $state(95);
  let customHr = $state(82);

  const SCENARIOS = [
    {
      id: 'routine',
      title: 'Routine Check',
      badge: 'Normal',
      explainer: 'Normal (<135/85 mmHg): 1 short green beep. Saved quietly over Bluetooth.',
      color: '#059669',
      sys: 118,
      dia: 76,
      hr: 72,
      symptoms: [],
      ble: true,
      wifi: true,
      gsm: true,
      beep: 'NORMAL',
      caption: '1 short beep, green light',
    },
    {
      id: 'rising',
      title: 'Gradual Rise',
      badge: 'Urgent',
      explainer: 'Urgent (Rising trend / >=160/100 mmHg): 3 amber beeps. Alerts the doctor early.',
      color: '#d97706',
      sys: 146,
      dia: 90,
      hr: 82,
      symptoms: [],
      ble: true,
      wifi: true,
      gsm: true,
      beep: 'URGENT',
      caption: '3 medium beeps, amber light',
    },
    {
      id: 'crisis_sms',
      title: 'Rural Crisis (No Internet)',
      badge: 'Emergency',
      explainer: 'Emergency (>=180/120 or chest pain): No internet, so the cuff sends an SMS to doctor and hospital.',
      color: '#dc2626',
      sys: 190,
      dia: 122,
      hr: 108,
      symptoms: ['chest_pain'],
      ble: false,
      wifi: false,
      gsm: true,
      beep: 'EMERGENCY',
      caption: 'SOS beep + vibration, sent by SMS',
    },
    {
      id: 'blackout',
      title: 'Total Blackout',
      badge: 'No Signal',
      explainer: 'No Signal (No phone, Wi-Fi, or cell): Cuff sounds 5 urgent beeps to visit a clinic and saves the reading.',
      color: '#dc2626',
      sys: 175,
      dia: 108,
      hr: 96,
      symptoms: [],
      ble: false,
      wifi: false,
      gsm: false,
      beep: 'NOT_SENT',
      caption: '5 urgent beeps, visit clinic',
    },
  ];

  let activeScenario = $derived(SCENARIOS.find((s) => s.id === activeScenarioId) || SCENARIOS[0]);

  const ROUTES = [
    { id: 'BLE_PHONE', code: '01', label: 'Bluetooth (Phone)' },
    { id: 'WIFI_DIRECT', code: '02', label: 'Open Wi-Fi' },
    { id: 'GSM_SMS', code: '03', label: 'GSM SMS Rescue' },
    { id: 'LOCAL_ALARM', code: '04', label: 'Offline Alarm' },
  ];

  async function playScenario(sc) {
    if (measuring) return;
    activeScenarioId = sc.id;
    measuring = true;
    beeping = false;
    stepReached = 1;
    statusText = 'Inflating cuff...';
    beepCaption = '';
    ledColor = '#0099cc';

    const peak = sc.sys + 15;
    for (let p = 20; p <= peak; p += 20) {
      livePressure = p;
      await new Promise((r) => setTimeout(r, 60));
    }
    for (let p = peak; p >= sc.dia; p -= 24) {
      livePressure = p;
      await new Promise((r) => setTimeout(r, 55));
    }

    measuring = false;
    displaySys = sc.sys;
    displayDia = sc.dia;
    displayHr = sc.hr;

    const outcome = await onRunScenario(sc);
    displayTier = outcome.tier;
    ledColor = sc.color;
    statusText = `${outcome.tier} · ${sc.sys}/${sc.dia}`;
    beepCaption = sc.caption;

    beeping = true;
    playBeepPattern(sc.beep, muted);
    setTimeout(() => { beeping = false; }, 1500);

    activeRoute = outcome.route;
    stepReached = 2;
    await new Promise((r) => setTimeout(r, 320));
    stepReached = 3;

    patientOutcome = outcome.patientMsg;
    doctorOutcome = outcome.doctorMsg;
    hospitalOutcome = outcome.hospitalMsg;
  }
</script>

<div class="sim-shell">
  <!-- Compact Scenario Toolbar + Active Explainer -->
  <div class="scenario-wrap">
    <div class="scenario-bar">
      <div class="sc-group">
        <span class="sc-lead">Try a situation:</span>
        {#each SCENARIOS as sc, idx}
          <button
            class="sc-pill"
            class:selected={activeScenarioId === sc.id}
            style="--accent: {sc.color}"
            onclick={() => playScenario(sc)}
            disabled={measuring}
          >
            <span class="mono num">0{idx + 1}</span>
            <span class="name">{sc.title}</span>
            <span class="tag" style="color: {sc.color}">{sc.badge}</span>
          </button>
        {/each}
      </div>

      <div class="custom-trigger">
        <button class="btn-custom" onclick={() => (showCustom = !showCustom)}>
          {showCustom ? 'Close Custom' : 'Custom BP'}
        </button>
        {#if showCustom}
          <div class="custom-popover">
            <label>SYS <input type="number" bind:value={customSys} /></label>
            <label>DIA <input type="number" bind:value={customDia} /></label>
            <label>HR <input type="number" bind:value={customHr} /></label>
            <button
              class="btn-go"
              onclick={() => {
                showCustom = false;
                playScenario({
                  id: 'custom',
                  title: 'Custom',
                  color: customSys >= 180 || customDia >= 120 ? '#dc2626' : customSys >= 160 ? '#ea580c' : '#059669',
                  sys: Number(customSys),
                  dia: Number(customDia),
                  hr: Number(customHr),
                  symptoms: [],
                  ble: true,
                  wifi: true,
                  gsm: true,
                  beep: customSys >= 180 ? 'EMERGENCY' : customSys >= 160 ? 'URGENT' : 'NORMAL',
                  caption: 'Custom reading',
                });
              }}
            >
              Run
            </button>
          </div>
        {/if}
      </div>
    </div>

    <div class="sc-explainer" style="border-left-color: {activeScenario.color}">
      {activeScenario.explainer}
    </div>
  </div>

  <!-- 3-Column End-to-End Synchronized Stage -->
  <div class="three-col">
    <!-- COLUMN 1: 3D CUFF + PHYSICAL BUTTONS -->
    <div class="col-cuff">
      <Cuff3D
        {measuring}
        {livePressure}
        systolic={displaySys}
        diastolic={displayDia}
        heartRate={displayHr}
        tier={displayTier}
        {ledColor}
        {statusText}
        {beepCaption}
        {beeping}
        onMeasure={() => playScenario(SCENARIOS[0])}
        onSos={() => playScenario(SCENARIOS[2])}
      />

      <div class="hw-actions">
        <button class="hw-btn" onclick={() => playScenario(SCENARIOS[0])} disabled={measuring}>
          <span class="dot-c"></span>
          <div>
            <strong>Measure</strong>
            <small>Start check now</small>
          </div>
        </button>
        <button class="hw-btn" onclick={() => playScenario(SCENARIOS[2])} disabled={measuring}>
          <span class="dot-r"></span>
          <div>
            <strong>SOS / Need Help</strong>
            <small>Instant distress alert</small>
          </div>
        </button>
      </div>
    </div>

    <!-- COLUMN 2: SIGNAL PATH & CARE RESPONSE -->
    <div class="col-flow">
      <div class="flow-block">
        <div class="blk-head">
          <span>1. How it leaves the cuff</span>
          <small>{selectedPatient?.region || 'Minna'}</small>
        </div>
        <div class="route-grid">
          {#each ROUTES as r}
            <div
              class="r-pill"
              class:active={stepReached >= 2 && activeRoute === r.id}
              class:danger={stepReached >= 2 && activeRoute === 'LOCAL_ALARM' && r.id === 'LOCAL_ALARM'}
            >
              <span class="mono r-code">{r.code}</span>
              <span>{r.label}</span>
            </div>
          {/each}
        </div>
      </div>

      <div class="flow-block grow">
        <div class="blk-head">
          <span>2. Who gets notified</span>
        </div>
        <div class="timeline" class:lit={stepReached >= 3}>
          <div class="tl-item">
            <span class="tl-dot"></span>
            <div>
              <div class="tl-who">Patient</div>
              <p>{patientOutcome}</p>
            </div>
          </div>
          <div class="tl-item">
            <span class="tl-dot"></span>
            <div>
              <div class="tl-who">Doctor ({selectedPatient?.specialist_name || 'Dr. Kofi Mensah'})</div>
              <p>{doctorOutcome}</p>
            </div>
          </div>
          <div class="tl-item last">
            <span class="tl-dot"></span>
            <div>
              <div class="tl-who">Hospital ({selectedPatient?.hospital_name || 'General Hospital Minna'})</div>
              <p>{hospitalOutcome}</p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- COLUMN 3: LIVE PATIENT PHONE (SIDE BY SIDE) -->
    <div class="col-phone">
      <PatientMobile
        bind:phoneMode
        {activeRoute}
        {patientDetail}
        {latestReading}
        {latestAlert}
        {telecomLogs}
        {onPatientPrompt}
      />
    </div>
  </div>
</div>

<style>
  .sim-shell {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  /* Compact Scenario Toolbar + Explainer */
  .scenario-wrap {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    overflow: visible;
  }
  .scenario-bar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 6px 10px;
    position: relative;
    flex-wrap: wrap;
  }
  .sc-group {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .sc-lead {
    font-size: 11px;
    font-weight: 600;
    color: var(--text-muted);
    margin-right: 4px;
  }
  .sc-explainer {
    padding: 6px 12px;
    font-size: 12px;
    color: var(--text-secondary);
    background: var(--bg-subtle);
    border-top: 1px solid var(--border-hairline);
    border-left: 3px solid var(--status-normal);
    border-radius: 0 0 var(--radius-md) var(--radius-md);
  }
  .sc-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-sm);
    padding: 6px 11px;
    font-size: 12px;
    cursor: pointer;
    transition: border-color 0.12s, background 0.12s;
  }
  .sc-pill:hover { background: var(--bg-muted); }
  .sc-pill.selected {
    background: #ffffff;
    border-color: var(--accent);
    box-shadow: inset 0 -2px 0 var(--accent);
  }
  .sc-pill .num { font-size: 10px; color: var(--text-muted); }
  .sc-pill .name { font-weight: 600; color: var(--brand-navy); }
  .sc-pill .tag { font-size: 11px; font-weight: 600; }

  .custom-trigger { position: relative; }
  .btn-custom {
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    color: var(--text-secondary);
    padding: 6px 10px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
    cursor: pointer;
  }
  .custom-popover {
    position: absolute;
    right: 0;
    top: calc(100% + 6px);
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-md);
    padding: 10px;
    box-shadow: var(--shadow-sm);
    display: flex;
    gap: 8px;
    align-items: end;
    z-index: 30;
  }
  .custom-popover label { display: flex; flex-direction: column; font-size: 10px; color: var(--text-muted); gap: 2px; }
  .custom-popover input { width: 58px; padding: 4px 6px; border: 1px solid var(--border-strong); border-radius: 4px; font-size: 12px; }
  .btn-go { background: var(--brand-navy); color: #fff; border: none; padding: 5px 12px; border-radius: 4px; font-size: 12px; font-weight: 600; cursor: pointer; }

  /* 3-Column End-to-End Stage */
  .three-col {
    display: grid;
    grid-template-columns: 1.05fr 0.9fr 300px;
    gap: 16px;
    align-items: start;
  }
  @media (max-width: 1060px) {
    .three-col { grid-template-columns: 1fr 1fr; }
    .col-phone { grid-column: span 2; }
  }
  @media (max-width: 720px) {
    .three-col { grid-template-columns: 1fr; }
    .col-phone { grid-column: span 1; }
  }

  .col-cuff { display: flex; flex-direction: column; gap: 10px; }
  .hw-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .hw-btn {
    display: flex;
    align-items: center;
    gap: 9px;
    text-align: left;
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    padding: 8px 10px;
    cursor: pointer;
  }
  .hw-btn:hover { background: var(--bg-subtle); border-color: var(--border-strong); }
  .hw-btn strong { display: block; font-size: 12px; color: var(--brand-navy); }
  .hw-btn small { display: block; font-size: 11px; color: var(--text-muted); }
  .dot-c { width: 10px; height: 10px; border-radius: 2px; background: #00b8e6; flex-shrink: 0; }
  .dot-r { width: 10px; height: 10px; border-radius: 2px; background: #dc2626; flex-shrink: 0; }

  /* Middle Flow Column */
  .col-flow {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .flow-block { padding-bottom: 14px; border-bottom: 1px solid var(--border-hairline); }
  .flow-block.grow { border-bottom: none; padding-bottom: 0; }
  .blk-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }
  .blk-head span { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-muted); }
  .blk-head small { font-size: 11px; color: var(--text-secondary); }

  .route-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .r-pill {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 7px 8px;
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-sm);
    font-size: 11px;
    font-weight: 500;
    color: var(--text-muted);
    background: var(--bg-subtle);
  }
  .r-code { font-size: 10px; opacity: 0.7; }
  .r-pill.active { color: var(--brand-navy); font-weight: 600; background: var(--brand-cyan-tint); border-color: var(--brand-cyan); }
  .r-pill.danger { color: var(--status-emergency); background: var(--status-emergency-bg); border-color: var(--status-emergency); }

  .timeline { display: flex; flex-direction: column; opacity: 0.7; transition: opacity 0.2s; }
  .timeline.lit { opacity: 1; }
  .tl-item { display: flex; gap: 10px; position: relative; padding-bottom: 12px; }
  .tl-item:not(.last)::before {
    content: '';
    position: absolute;
    left: 4px;
    top: 11px;
    bottom: 0;
    width: 1px;
    background: var(--border-strong);
  }
  .tl-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--brand-navy); margin-top: 3px; flex-shrink: 0; }
  .tl-who { font-size: 11px; font-weight: 600; color: var(--brand-navy); }
  .tl-item p { margin: 2px 0 0; font-size: 12px; color: var(--text-secondary); line-height: 1.4; }
</style>
