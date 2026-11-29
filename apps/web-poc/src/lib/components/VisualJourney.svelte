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
  let mobilePane = $state('cuff'); // cuff | flow | phone (used on <= 900px)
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
      summary: '<135/85 mmHg · Bluetooth sync',
      explainer: 'Normal (<135/85 mmHg): 1 short green beep. Saved quietly over Bluetooth.',
      color: '#059669',
      tint: '#ecfdf5',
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
      summary: 'Trending up · Alerts doctor',
      explainer: 'Urgent (Rising trend / >=160/100 mmHg): 3 amber beeps. Alerts the doctor early.',
      color: '#d97706',
      tint: '#fffbeb',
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
      title: 'Rural Crisis',
      badge: 'Emergency',
      summary: 'No internet · SMS rescue',
      explainer: 'Emergency (>=180/120 or chest pain): No internet, so the cuff sends an SMS to doctor and hospital.',
      color: '#dc2626',
      tint: '#fef2f2',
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
      summary: 'Offline · 5-beep local alarm',
      explainer: 'No Signal (No phone, Wi-Fi, or cell): Cuff sounds 5 urgent beeps to visit a clinic and saves the reading.',
      color: '#b91c1c',
      tint: '#fef2f2',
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

  const ROUTES = [
    { id: 'BLE_PHONE', code: '01', label: 'Bluetooth (Phone)', desc: 'Syncs via paired phone' },
    { id: 'WIFI_DIRECT', code: '02', label: 'Open Wi-Fi', desc: 'Direct upload, no data plan' },
    { id: 'GSM_SMS', code: '03', label: 'GSM SMS Rescue', desc: '28B packet over 2G/GSM' },
    { id: 'LOCAL_ALARM', code: '04', label: 'Offline Alarm', desc: 'Saved in flash, 5-beep alert' },
  ];

  let activeScenario = $derived(SCENARIOS.find((s) => s.id === activeScenarioId) || SCENARIOS[0]);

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
  <!-- Selectable Scenario Container Cards -->
  <section class="scenario-section" aria-label="Choose a scenario">
    <div class="sc-header">
      <span class="sc-lead">Select a scenario to test</span>
      <button class="btn-custom" onclick={() => (showCustom = !showCustom)}>
        {showCustom ? 'Close Custom BP' : 'Custom BP'}
      </button>
    </div>

    {#if showCustom}
      <div class="custom-drawer">
        <label>Systolic <input type="number" bind:value={customSys} /></label>
        <label>Diastolic <input type="number" bind:value={customDia} /></label>
        <label>Heart Rate <input type="number" bind:value={customHr} /></label>
        <button
          class="btn-go"
          onclick={() => {
            showCustom = false;
            playScenario({
              id: 'custom',
              title: 'Custom',
              color: customSys >= 180 || customDia >= 120 ? '#dc2626' : customSys >= 160 ? '#ea580c' : '#059669',
              tint: '#f8fafc',
              explainer: `Custom reading (${customSys}/${customDia} mmHg, HR ${customHr} bpm)`,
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
          Measure Now
        </button>
      </div>
    {/if}

    <div class="scenario-grid">
      {#each SCENARIOS as sc, idx}
        <button
          class="sc-card"
          class:selected={activeScenarioId === sc.id}
          style="--accent: {sc.color}; --tint: {sc.tint}"
          onclick={() => playScenario(sc)}
          disabled={measuring}
          aria-pressed={activeScenarioId === sc.id}
        >
          <div class="sc-top">
            <span class="radio-ring" class:checked={activeScenarioId === sc.id}>
              <span class="radio-dot"></span>
            </span>
            <span class="mono num">0{idx + 1}</span>
            <span class="tag" style="color: {sc.color}; background: {sc.tint}">{sc.badge}</span>
          </div>
          <div class="sc-name">{sc.title}</div>
          <div class="sc-summary">{sc.summary}</div>
        </button>
      {/each}
    </div>

    <div class="sc-explainer" style="border-left-color: {activeScenario.color}">
      {activeScenario.explainer}
    </div>
  </section>

  <!-- Mobile View Switcher (visible on <= 900px) -->
  <div class="mobile-tabs" role="tablist" aria-label="Simulator panels">
    <button class:active={mobilePane === 'cuff'} onclick={() => (mobilePane = 'cuff')}>
      3D Cuff
    </button>
    <button class:active={mobilePane === 'flow'} onclick={() => (mobilePane = 'flow')}>
      Signal &amp; Care
    </button>
    <button class:active={mobilePane === 'phone'} onclick={() => (mobilePane = 'phone')}>
      Patient Phone
    </button>
  </div>

  <!-- 3-Column End-to-End Synchronized Stage -->
  <div class="three-col">
    <!-- COLUMN 1: 3D CUFF + PHYSICAL BUTTONS -->
    <div class="col-cuff" class:mob-hide={mobilePane !== 'cuff'}>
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
    <div class="col-flow" class:mob-hide={mobilePane !== 'flow'}>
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
              <div class="r-top">
                <span class="mono r-code">{r.code}</span>
                <strong>{r.label}</strong>
              </div>
              <small>{r.desc}</small>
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

    <!-- COLUMN 3: LIVE PATIENT PHONE -->
    <div class="col-phone" class:mob-hide={mobilePane !== 'phone'}>
      <PatientMobile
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

  /* Selectable Scenario Container Grid */
  .scenario-section {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .sc-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .sc-lead {
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
  }
  .btn-custom {
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    color: var(--text-secondary);
    padding: 4px 10px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
    cursor: pointer;
  }

  .custom-drawer {
    display: grid;
    grid-template-columns: repeat(3, 1fr) auto;
    gap: 8px;
    align-items: end;
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-md);
    padding: 10px 12px;
  }
  .custom-drawer label { display: flex; flex-direction: column; font-size: 11px; color: var(--text-secondary); gap: 3px; }
  .custom-drawer input { width: 100%; padding: 6px 8px; border: 1px solid var(--border-strong); border-radius: var(--radius-sm); font-size: 13px; }
  .btn-go { background: var(--brand-navy); color: #fff; border: none; padding: 7px 14px; border-radius: var(--radius-sm); font-size: 12px; font-weight: 600; cursor: pointer; min-height: 34px; }

  .scenario-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
  }
  @media (max-width: 900px) { .scenario-grid { grid-template-columns: repeat(2, 1fr); gap: 8px; } }

  .sc-card {
    text-align: left;
    background: var(--bg-surface);
    border: 1.5px solid var(--border-hairline);
    border-radius: var(--radius-md);
    padding: 10px 12px;
    cursor: pointer;
    transition: border-color 0.15s, background 0.15s, box-shadow 0.15s;
    box-shadow: var(--shadow-xs);
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-height: 44px;
  }
  .sc-card:hover {
    border-color: var(--border-strong);
    background: var(--bg-subtle);
  }
  .sc-card.selected {
    border-color: var(--accent);
    background: var(--tint);
    box-shadow: 0 0 0 1px var(--accent);
  }

  .sc-top {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .radio-ring {
    width: 14px;
    height: 14px;
    border-radius: 50%;
    border: 1.5px solid var(--border-strong);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: #fff;
    flex-shrink: 0;
  }
  .radio-ring.checked {
    border-color: var(--accent);
  }
  .radio-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: transparent;
  }
  .radio-ring.checked .radio-dot {
    background: var(--accent);
  }
  .num { font-size: 10px; color: var(--text-muted); }
  .tag {
    margin-left: auto;
    font-size: 10px;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 4px;
  }
  .sc-name { font-size: 13px; font-weight: 600; color: var(--brand-navy); }
  .sc-summary { font-size: 11px; color: var(--text-secondary); line-height: 1.3; }

  .sc-explainer {
    padding: 8px 12px;
    font-size: 12px;
    color: var(--text-primary);
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-left: 3px solid var(--status-normal);
    border-radius: var(--radius-sm);
  }

  /* Mobile Panel Switcher */
  .mobile-tabs {
    display: none;
    grid-template-columns: repeat(3, 1fr);
    background: var(--bg-muted);
    padding: 3px;
    border-radius: var(--radius-md);
    border: 1px solid var(--border-hairline);
    gap: 3px;
  }
  .mobile-tabs button {
    background: transparent;
    border: none;
    padding: 8px 6px;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    border-radius: var(--radius-sm);
    cursor: pointer;
    min-height: 38px;
  }
  .mobile-tabs button.active {
    background: var(--bg-surface);
    color: var(--brand-navy);
    font-weight: 600;
    box-shadow: var(--shadow-xs);
  }

  /* 3-Column End-to-End Stage */
  .three-col {
    display: grid;
    grid-template-columns: 1.05fr 0.9fr 290px;
    gap: 16px;
    align-items: start;
  }
  @media (max-width: 1060px) {
    .three-col { grid-template-columns: 1fr 1fr; }
    .col-phone { grid-column: span 2; }
  }
  @media (max-width: 900px) {
    .mobile-tabs { display: grid; }
    .three-col { grid-template-columns: 1fr; }
    .col-phone { grid-column: span 1; }
    .mob-hide { display: none !important; }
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
    padding: 9px 11px;
    cursor: pointer;
    min-height: 44px;
    box-shadow: var(--shadow-xs);
  }
  .hw-btn:hover { background: var(--bg-subtle); border-color: var(--border-strong); }
  .hw-btn strong { display: block; font-size: 12px; color: var(--brand-navy); }
  .hw-btn small { display: block; font-size: 11px; color: var(--text-muted); }
  .dot-c { width: 10px; height: 10px; border-radius: 2px; background: #00b8e6; flex-shrink: 0; }
  .dot-r { width: 10px; height: 10px; border-radius: 2px; background: #dc2626; flex-shrink: 0; }

  .col-flow {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    box-shadow: var(--shadow-xs);
  }
  .flow-block { padding-bottom: 14px; border-bottom: 1px solid var(--border-hairline); }
  .flow-block.grow { border-bottom: none; padding-bottom: 0; }
  .blk-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 10px; }
  .blk-head span { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-muted); }
  .blk-head small { font-size: 11px; color: var(--text-secondary); }

  .route-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .r-pill {
    padding: 8px 9px;
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-sm);
    background: var(--bg-subtle);
    opacity: 0.65;
    transition: all 0.2s;
  }
  .r-top { display: flex; align-items: center; gap: 6px; font-size: 11px; color: var(--text-primary); }
  .r-code { font-size: 10px; color: var(--text-muted); }
  .r-pill small { display: block; font-size: 10px; color: var(--text-muted); margin-top: 2px; }
  .r-pill.active {
    opacity: 1;
    background: var(--brand-cyan-tint);
    border-color: var(--brand-cyan);
    box-shadow: 0 0 0 1px var(--brand-cyan);
  }
  .r-pill.danger {
    opacity: 1;
    background: var(--status-emergency-bg);
    border-color: var(--status-emergency);
    box-shadow: 0 0 0 1px var(--status-emergency);
  }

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
