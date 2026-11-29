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

  let activeRoute = $state('BLE_PHONE');
  let stepReached = $state(0);
  let patientOutcome = $state('Everything looks fine. The reading is saved in your history.');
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
      subtitle: 'Normal BP at home',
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
      caption: '1 short beep · Green LED · Safe',
    },
    {
      id: 'rising',
      title: 'Gradual Rise',
      subtitle: 'Trending higher over days',
      badge: 'Trend Alert',
      color: '#d97706',
      sys: 146,
      dia: 90,
      hr: 82,
      symptoms: [],
      ble: true,
      wifi: true,
      gsm: true,
      beep: 'URGENT',
      caption: '3 medium beeps · Amber LED · Doctor alerted',
    },
    {
      id: 'crisis_sms',
      title: 'Rural Crisis (No Internet)',
      subtitle: 'High BP + chest pain, phone offline',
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
      caption: 'SOS beep and vibration, red light, sent by SMS',
    },
    {
      id: 'blackout',
      title: 'Total Blackout',
      subtitle: 'No phone, Wi-Fi, or cell signal',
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
      caption: '5 urgent beeps · Visit clinic · Saved in cuff',
    },
  ];

  const ROUTES = [
    { id: 'BLE_PHONE', code: '01', label: 'Bluetooth (Phone)' },
    { id: 'WIFI_DIRECT', code: '02', label: 'Open Wi-Fi' },
    { id: 'GSM_SMS', code: '03', label: 'GSM SMS Rescue' },
    { id: 'LOCAL_ALARM', code: '04', label: 'Offline Local Alarm' },
  ];

  async function playScenario(sc) {
    if (measuring) return;
    activeScenarioId = sc.id;
    measuring = true;
    beeping = false;
    stepReached = 1;
    statusText = 'Inflating cuff bladder...';
    beepCaption = '';
    ledColor = '#0099cc';

    const peak = sc.sys + 15;
    for (let p = 20; p <= peak; p += 18) {
      livePressure = p;
      await new Promise((r) => setTimeout(r, 70));
    }
    for (let p = peak; p >= sc.dia; p -= 22) {
      livePressure = p;
      await new Promise((r) => setTimeout(r, 65));
    }

    measuring = false;
    displaySys = sc.sys;
    displayDia = sc.dia;
    displayHr = sc.hr;

    const outcome = await onRunScenario(sc);
    displayTier = outcome.tier;
    ledColor = sc.color;
    statusText = `${outcome.tier} · ${sc.sys}/${sc.dia} mmHg`;
    beepCaption = sc.caption;

    beeping = true;
    playBeepPattern(sc.beep, muted);
    setTimeout(() => { beeping = false; }, 1600);

    activeRoute = outcome.route;
    stepReached = 2;
    await new Promise((r) => setTimeout(r, 400));
    stepReached = 3;

    patientOutcome = outcome.patientMsg;
    doctorOutcome = outcome.doctorMsg;
    hospitalOutcome = outcome.hospitalMsg;
  }
</script>

<div class="journey">
  <div class="hero-bar">
    <div>
      <h2>How HemaFend works</h2>
      <p>Pick a situation below to see the cuff take a reading, warn the patient, and get help without needing constant internet.</p>
    </div>
    <label class="mute-btn">
      <input type="checkbox" bind:checked={muted} />
      <span>{muted ? 'Audio Muted' : 'Audio On'}</span>
    </label>
  </div>

  <!-- 4-Scenario Selector -->
  <div class="scenario-strip" role="group" aria-label="Clinical scenarios">
    {#each SCENARIOS as sc, idx}
      <button
        class="sc-tab"
        class:selected={activeScenarioId === sc.id}
        style="--accent: {sc.color}"
        onclick={() => playScenario(sc)}
        disabled={measuring}
      >
        <div class="sc-top">
          <span class="sc-num mono">0{idx + 1}</span>
          <span class="sc-badge" style="color: {sc.color}">{sc.badge}</span>
        </div>
        <div class="sc-title">{sc.title}</div>
        <div class="sc-sub">{sc.subtitle}</div>
      </button>
    {/each}
  </div>

  <!-- 60 / 40 Visual Stage -->
  <div class="stage-grid">
    <div class="left-col">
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

      <!-- Clear 2-Button Hardware Guide -->
      <div class="hw-guide">
        <button class="hw-btn measure" onclick={() => playScenario(SCENARIOS[0])} disabled={measuring}>
          <span class="dot-c"></span>
          <div>
            <strong>Cyan Button: Measure</strong>
            <small>Starts an on-demand blood pressure check</small>
          </div>
        </button>
        <button class="hw-btn sos" onclick={() => playScenario(SCENARIOS[2])} disabled={measuring}>
          <span class="dot-r"></span>
          <div>
            <strong>Red Button: SOS / I Need Help</strong>
            <small>Sends an immediate distress alert without waiting</small>
          </div>
        </button>
      </div>
    </div>

    <!-- Care Flow Timeline -->
    <div class="flow-panel">
      <div class="flow-section">
        <div class="sec-head">
          <h3>1. How the Alert Leaves the Cuff</h3>
          <span class="patient-chip">{selectedPatient?.name || 'Amara Okafor'} · {selectedPatient?.region || 'Minna'}</span>
        </div>

        <div class="route-pills">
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

      <div class="flow-section">
        <h3>2. Who Gets Notified</h3>
        <div class="timeline" class:lit={stepReached >= 3}>
          <div class="tl-item">
            <span class="tl-dot"></span>
            <div class="tl-content">
              <div class="tl-who">Patient</div>
              <p>{patientOutcome}</p>
            </div>
          </div>
          <div class="tl-item">
            <span class="tl-dot"></span>
            <div class="tl-content">
              <div class="tl-who">Specialist · {selectedPatient?.specialist_name || 'Dr. Kofi Mensah'}</div>
              <p>{doctorOutcome}</p>
            </div>
          </div>
          <div class="tl-item last">
            <span class="tl-dot"></span>
            <div class="tl-content">
              <div class="tl-who">Hospital · {selectedPatient?.hospital_name || 'General Hospital Minna'}</div>
              <p>{hospitalOutcome}</p>
            </div>
          </div>
        </div>
      </div>

      <div class="flow-footer">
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
  .journey { display: flex; flex-direction: column; gap: 20px; }

  .hero-bar {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 16px;
    flex-wrap: wrap;
  }
  .hero-bar h2 { margin: 0; font-size: 22px; font-weight: 700; color: var(--brand-navy); letter-spacing: -0.015em; }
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

  .scenario-strip {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    overflow: hidden;
  }
  @media (max-width: 900px) { .scenario-strip { grid-template-columns: repeat(2, 1fr); } }
  @media (max-width: 520px) { .scenario-strip { grid-template-columns: 1fr; } }
  .sc-tab {
    text-align: left;
    background: transparent;
    border: none;
    border-right: 1px solid var(--border-hairline);
    border-top: 3px solid transparent;
    padding: 14px 16px;
    cursor: pointer;
    transition: background 0.12s, border-color 0.15s;
  }
  .sc-tab:last-child { border-right: none; }
  .sc-tab:hover { background: var(--bg-subtle); }
  .sc-tab.selected { background: var(--bg-subtle); border-top-color: var(--accent); }
  .sc-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
  .sc-num { font-size: 11px; color: var(--text-muted); }
  .sc-badge { font-size: 11px; font-weight: 600; }
  .sc-title { font-size: 14px; font-weight: 600; color: var(--brand-navy); }
  .sc-sub { font-size: 12px; color: var(--text-muted); margin-top: 2px; }

  .stage-grid {
    display: grid;
    grid-template-columns: 1.15fr 0.85fr;
    gap: 20px;
    align-items: start;
  }
  @media (max-width: 960px) { .stage-grid { grid-template-columns: 1fr; } }

  .left-col { display: flex; flex-direction: column; gap: 12px; }

  .hw-guide {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }
  @media (max-width: 540px) { .hw-guide { grid-template-columns: 1fr; } }
  .hw-btn {
    display: flex;
    align-items: center;
    gap: 10px;
    text-align: left;
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    padding: 10px 12px;
    cursor: pointer;
    transition: border-color 0.12s, background 0.12s;
  }
  .hw-btn:hover { background: var(--bg-subtle); border-color: var(--border-strong); }
  .hw-btn strong { display: block; font-size: 12px; color: var(--brand-navy); }
  .hw-btn small { display: block; font-size: 11px; color: var(--text-muted); }
  .dot-c { width: 12px; height: 12px; border-radius: 3px; background: #00b8e6; flex-shrink: 0; }
  .dot-r { width: 12px; height: 12px; border-radius: 3px; background: #dc2626; flex-shrink: 0; }

  .flow-panel {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    padding: 20px 22px;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }
  .flow-section { padding-bottom: 18px; border-bottom: 1px solid var(--border-hairline); }
  .flow-section:nth-child(2) { border-bottom: none; padding-bottom: 0; }
  .sec-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 12px; gap: 8px; }
  .flow-section h3 { margin: 0 0 12px; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-muted); }
  .sec-head h3 { margin: 0; }
  .patient-chip { font-size: 12px; color: var(--text-secondary); }

  .route-pills { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
  .r-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 10px;
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
    color: var(--text-muted);
    background: var(--bg-subtle);
    transition: all 0.2s;
  }
  .r-code { font-size: 10px; opacity: 0.7; }
  .r-pill.active { color: var(--brand-navy); font-weight: 600; background: var(--brand-cyan-tint); border-color: var(--brand-cyan); }
  .r-pill.danger { color: var(--status-emergency); background: var(--status-emergency-bg); border-color: var(--status-emergency); }

  .timeline { display: flex; flex-direction: column; opacity: 0.65; transition: opacity 0.25s; }
  .timeline.lit { opacity: 1; }
  .tl-item { display: flex; gap: 12px; position: relative; padding-bottom: 16px; }
  .tl-item:not(.last)::before {
    content: '';
    position: absolute;
    left: 4px;
    top: 12px;
    bottom: 0;
    width: 1px;
    background: var(--border-strong);
  }
  .tl-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--brand-navy); margin-top: 4px; flex-shrink: 0; }
  .tl-who { font-size: 12px; font-weight: 600; color: var(--brand-navy); }
  .tl-content p { margin: 2px 0 0; font-size: 13px; color: var(--text-secondary); line-height: 1.45; }

  .flow-footer { margin-top: auto; padding-top: 12px; border-top: 1px solid var(--border-hairline); }
  .link-toggle { background: none; border: none; padding: 0; color: var(--brand-cyan); font-size: 12px; font-weight: 600; cursor: pointer; }
  .custom-bar { display: grid; grid-template-columns: repeat(3, 1fr) auto; gap: 8px; margin-top: 10px; align-items: end; }
  .custom-bar label { display: flex; flex-direction: column; font-size: 11px; color: var(--text-secondary); gap: 2px; }
  .custom-bar input { padding: 5px 7px; border: 1px solid var(--border-strong); border-radius: var(--radius-sm); width: 100%; }
  .btn-run { background: var(--brand-navy); color: #fff; border: none; padding: 7px 14px; border-radius: var(--radius-sm); font-size: 12px; font-weight: 600; cursor: pointer; }
</style>
