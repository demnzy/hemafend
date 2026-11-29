<script>
  import Cuff3D from './Cuff3D.svelte';
  import { playBeepPattern } from '../beepAudio.js';

  let {
    selectedPatient = null,
    onRunScenario,
    muted = $bindable(false),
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

  // Visual Signal Flow state
  let activeRoute = $state('BLE_PHONE'); // BLE_PHONE | WIFI_DIRECT | GSM_SMS | LOCAL_ALARM
  let stepReached = $state(0); // 0=idle, 1=cuff, 2=route, 3=recipients
  let patientOutcome = $state('All clear — reading saved to your history.');
  let doctorOutcome = $state('No urgent action needed.');
  let hospitalOutcome = $state('Standby.');
  let showCustom = $state(false);

  let customSys = $state(150);
  let customDia = $state(95);
  let customHr = $state(82);

  const SCENARIOS = [
    {
      id: 'routine',
      title: '1. Routine Check',
      subtitle: 'Normal blood pressure at home',
      badge: 'Normal',
      color: '#059669',
      sys: 118,
      dia: 76,
      hr: 72,
      symptoms: [],
      ble: true,
      wifi: true,
      gsm: true,
      beep: 'NORMAL',
      caption: '1 short beep · Green light · Safe',
    },
    {
      id: 'rising',
      title: '2. Gradual Rise',
      subtitle: 'Trending higher over recent days',
      badge: 'ML Trend Alert',
      color: '#d97706',
      sys: 146,
      dia: 90,
      hr: 82,
      symptoms: [],
      ble: true,
      wifi: true,
      gsm: true,
      beep: 'URGENT',
      caption: '3 medium beeps · Amber/Orange light · Doctor alerted',
    },
    {
      id: 'crisis_sms',
      title: '3. Rural Crisis (No Internet)',
      subtitle: 'Very high BP + chest pain, phone offline',
      badge: 'SMS Rescue',
      color: '#dc2626',
      sys: 190,
      dia: 122,
      hr: 108,
      symptoms: ['chest_pain'],
      ble: false,
      wifi: false,
      gsm: true,
      beep: 'EMERGENCY',
      caption: 'SOS beep pattern · Red light · Sent via SMS',
    },
    {
      id: 'blackout',
      title: '4. Total Signal Blackout',
      subtitle: 'No phone, no Wi-Fi, no cell signal',
      badge: 'Local Alarm',
      color: '#dc2626',
      sys: 175,
      dia: 108,
      hr: 96,
      symptoms: [],
      ble: false,
      wifi: false,
      gsm: false,
      beep: 'NOT_SENT',
      caption: '5 urgent beeps · Tells patient to visit clinic now',
    },
  ];

  async function playScenario(sc) {
    if (measuring) return;
    activeScenarioId = sc.id;
    measuring = true;
    beeping = false;
    stepReached = 1;
    statusText = 'Inflating upper-arm cuff...';
    beepCaption = '';
    ledColor = '#0099cc';

    // Animate cuff inflation pressure up to target systolic + 20, then deflate
    const peak = sc.sys + 15;
    for (let p = 20; p <= peak; p += 18) {
      livePressure = p;
      await new Promise((r) => setTimeout(r, 75));
    }
    for (let p = peak; p >= sc.dia; p -= 22) {
      livePressure = p;
      await new Promise((r) => setTimeout(r, 70));
    }

    measuring = false;
    displaySys = sc.sys;
    displayDia = sc.dia;
    displayHr = sc.hr;

    // Call backend (or graceful local simulation if offline)
    const outcome = await onRunScenario(sc);
    displayTier = outcome.tier;
    ledColor = sc.color;
    statusText = `${outcome.tier} · ${sc.sys}/${sc.dia} mmHg`;
    beepCaption = sc.caption;

    // Visual acoustic ripples + Web Audio beep
    beeping = true;
    playBeepPattern(sc.beep, muted);
    setTimeout(() => { beeping = false; }, 1600);

    // Animate signal path step 2 -> step 3
    activeRoute = outcome.route;
    stepReached = 2;
    await new Promise((r) => setTimeout(r, 450));
    stepReached = 3;

    patientOutcome = outcome.patientMsg;
    doctorOutcome = outcome.doctorMsg;
    hospitalOutcome = outcome.hospitalMsg;
  }
</script>

<div class="journey">
  <!-- Header & Mute Control -->
  <div class="hero-bar">
    <div>
      <h2>See How HemaFend Protects Patients</h2>
      <p>Choose a real-world scenario below to watch the 3D cuff measure, sound its alert, and route help—even without internet.</p>
    </div>
    <label class="mute-btn">
      <input type="checkbox" bind:checked={muted} />
      <span>{muted ? 'Sound Muted' : 'Sound On'}</span>
    </label>
  </div>

  <!-- 4 Intuitive Scenario Cards -->
  <div class="scenario-grid">
    {#each SCENARIOS as sc}
      <button
        class="sc-card"
        class:selected={activeScenarioId === sc.id}
        onclick={() => playScenario(sc)}
        disabled={measuring}
      >
        <div class="sc-top">
          <span class="sc-title">{sc.title}</span>
          <span class="sc-badge" style="background: {sc.color}18; color: {sc.color}">{sc.badge}</span>
        </div>
        <div class="sc-sub">{sc.subtitle}</div>
      </button>
    {/each}
  </div>

  <!-- Main Visual Stage: 3D Cuff + Visual Care Flow -->
  <div class="stage-grid">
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
    />

    <!-- Visual Signal & Escalation Map -->
    <div class="flow-panel">
      <div class="flow-head">
        <h3>What Happens Next</h3>
        <span class="patient-chip">{selectedPatient?.name || 'Amara Okafor'} · {selectedPatient?.region || 'Minna'}</span>
      </div>

      <!-- Step 1 -> Step 2: Connection Path -->
      <div class="flow-section">
        <div class="flow-lbl">1. How the Alert Leaves the Cuff</div>
        <div class="route-cards">
          <div class="r-node" class:lit={stepReached >= 2 && activeRoute === 'BLE_PHONE'}>
            <span class="r-icon">BT</span>
            <div>
              <strong>Bluetooth to Phone</strong>
              <small>Used when phone is nearby</small>
            </div>
          </div>
          <div class="r-node" class:lit={stepReached >= 2 && activeRoute === 'WIFI_DIRECT'}>
            <span class="r-icon">WF</span>
            <div>
              <strong>Open Wi-Fi</strong>
              <small>Direct upload, no data plan</small>
            </div>
          </div>
          <div class="r-node sms" class:lit={stepReached >= 2 && activeRoute === 'GSM_SMS'}>
            <span class="r-icon">SMS</span>
            <div>
              <strong>Cellular SMS Rescue</strong>
              <small>Works on basic 2G signal</small>
            </div>
          </div>
          <div class="r-node alarm" class:lit={stepReached >= 2 && activeRoute === 'LOCAL_ALARM'}>
            <span class="r-icon">!</span>
            <div>
              <strong>Offline Local Alarm</strong>
              <small>Saved in cuff memory</small>
            </div>
          </div>
        </div>
      </div>

      <!-- Step 3: Real-World Outcomes -->
      <div class="flow-section">
        <div class="flow-lbl">2. Who Sees It &amp; What They Do</div>
        <div class="outcome-list" class:active={stepReached >= 3}>
          <div class="o-card">
            <span class="o-who">Patient</span>
            <p>{patientOutcome}</p>
          </div>
          <div class="o-card">
            <span class="o-who">Specialist ({selectedPatient?.specialist_name || 'Dr. Kofi Mensah'})</span>
            <p>{doctorOutcome}</p>
          </div>
          <div class="o-card">
            <span class="o-who">Hospital ({selectedPatient?.hospital_name || 'General Hospital Minna'})</span>
            <p>{hospitalOutcome}</p>
          </div>
        </div>
      </div>

      <!-- Subtle Custom Reading Toggle -->
      <div class="custom-wrap">
        <button class="link-toggle" onclick={() => (showCustom = !showCustom)}>
          {showCustom ? 'Hide custom reading' : 'Test a custom BP reading'}
        </button>
        {#if showCustom}
          <div class="custom-bar">
            <label>SYS <input type="number" bind:value={customSys} /></label>
            <label>DIA <input type="number" bind:value={customDia} /></label>
            <label>HR <input type="number" bind:value={customHr} /></label>
            <button
              class="btn-run"
              onclick={() =>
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
                  caption: 'Custom reading measured',
                })}
            >
              Measure
            </button>
          </div>
        {/if}
      </div>
    </div>
  </div>
</div>

<style>
  .journey { display: flex; flex-direction: column; gap: 18px; }
  .hero-bar {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 16px;
    flex-wrap: wrap;
  }
  .hero-bar h2 { margin: 0; font-size: 20px; font-weight: 700; color: var(--brand-navy); }
  .hero-bar p { margin: 4px 0 0; font-size: 14px; color: var(--text-secondary); }
  .mute-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    padding: 6px 12px;
    border-radius: var(--radius-sm);
    cursor: pointer;
  }

  .scenario-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 12px;
  }
  @media (max-width: 960px) {
    .scenario-grid { grid-template-columns: repeat(2, 1fr); }
  }
  @media (max-width: 540px) {
    .scenario-grid { grid-template-columns: 1fr; }
  }
  .sc-card {
    text-align: left;
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    padding: 14px;
    cursor: pointer;
    transition: border-color 0.15s, box-shadow 0.15s;
    box-shadow: var(--shadow-xs);
  }
  .sc-card:hover { border-color: var(--brand-cyan); }
  .sc-card.selected {
    border-color: var(--brand-navy);
    box-shadow: 0 0 0 1px var(--brand-navy);
  }
  .sc-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 4px; }
  .sc-title { font-weight: 600; font-size: 13px; color: var(--brand-navy); }
  .sc-badge { font-size: 10px; font-weight: 700; padding: 2px 6px; border-radius: var(--radius-sm); white-space: nowrap; }
  .sc-sub { font-size: 12px; color: var(--text-muted); }

  .stage-grid {
    display: grid;
    grid-template-columns: 1fr 1.05fr;
    gap: 20px;
    align-items: stretch;
  }
  @media (max-width: 960px) {
    .stage-grid { grid-template-columns: 1fr; }
  }

  .flow-panel {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    padding: 18px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .flow-head { display: flex; justify-content: space-between; align-items: center; }
  .flow-head h3 { margin: 0; font-size: 15px; font-weight: 600; color: var(--brand-navy); }
  .patient-chip { font-size: 12px; color: var(--text-muted); }

  .flow-lbl {
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--text-muted);
    margin-bottom: 8px;
  }

  .route-cards {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
  }
  .r-node {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px;
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    background: var(--bg-subtle);
    opacity: 0.45;
    transition: opacity 0.25s, border-color 0.25s, background 0.25s;
  }
  .r-node.lit {
    opacity: 1;
    background: var(--brand-cyan-tint);
    border-color: var(--brand-cyan);
  }
  .r-node.sms.lit {
    background: var(--status-urgent-bg);
    border-color: var(--status-urgent);
  }
  .r-node.alarm.lit {
    background: var(--status-emergency-bg);
    border-color: var(--status-emergency);
  }
  .r-icon {
    width: 30px;
    height: 30px;
    border-radius: var(--radius-sm);
    background: var(--brand-navy);
    color: #fff;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 11px;
    font-weight: 700;
    flex-shrink: 0;
  }
  .r-node strong { display: block; font-size: 12px; color: var(--text-primary); }
  .r-node small { display: block; font-size: 11px; color: var(--text-muted); }

  .outcome-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    opacity: 0.65;
    transition: opacity 0.25s;
  }
  .outcome-list.active { opacity: 1; }
  .o-card {
    padding: 10px 12px;
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
  }
  .o-who { font-size: 11px; font-weight: 700; color: var(--brand-navy); text-transform: uppercase; letter-spacing: 0.03em; }
  .o-card p { margin: 2px 0 0; font-size: 13px; color: var(--text-primary); }

  .custom-wrap { margin-top: auto; padding-top: 8px; border-top: 1px solid var(--border-hairline); }
  .link-toggle {
    background: none;
    border: none;
    padding: 0;
    color: var(--brand-cyan);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .custom-bar {
    display: grid;
    grid-template-columns: repeat(3, 1fr) auto;
    gap: 8px;
    margin-top: 8px;
    align-items: end;
  }
  .custom-bar label { display: flex; flex-direction: column; font-size: 11px; color: var(--text-secondary); gap: 2px; }
  .custom-bar input { padding: 5px 7px; border: 1px solid var(--border-strong); border-radius: var(--radius-sm); width: 100%; }
  .btn-run {
    background: var(--brand-navy);
    color: #fff;
    border: none;
    padding: 7px 14px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
</style>
