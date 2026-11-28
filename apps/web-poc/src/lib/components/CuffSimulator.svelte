<script>
  let {
    selectedPatient = null,
    cuffSys = $bindable(136),
    cuffDia = $bindable(86),
    cuffHr = $bindable(76),
    cuffSymptoms = $bindable([]),
    cuffQuality = $bindable('VALID'),
    cuffBattery = $bindable(84),
    simulateDelayed = $bindable(false),
    muted = $bindable(false),
    bleAvailable = $bindable(true),
    wifiAvailable = $bindable(true),
    gsmAvailable = $bindable(true),
    ledColor = '#059669',
    ledLabel = 'STANDBY',
    lastBeep = 'NONE',
    ladderTrace = [],
    flashQueue = [],
    onMeasure,
    onFlush,
  } = $props();

  const SYMPTOM_OPTIONS = [
    { id: 'chest_pain', label: 'Chest Pain' },
    { id: 'severe_headache', label: 'Severe Headache' },
    { id: 'confusion', label: 'Confusion' },
    { id: 'weakness', label: 'Weakness' },
    { id: 'vision_change', label: 'Vision Change' },
  ];

  function applyPreset(sys, dia, hr, symptoms = [], quality = 'VALID') {
    cuffSys = sys;
    cuffDia = dia;
    cuffHr = hr;
    cuffSymptoms = [...symptoms];
    cuffQuality = quality;
  }

  function toggleSymptom(id) {
    if (cuffSymptoms.includes(id)) {
      cuffSymptoms = cuffSymptoms.filter((s) => s !== id);
    } else {
      cuffSymptoms = [...cuffSymptoms, id];
    }
  }
</script>

<div class="sim-layout">
  <!-- LEFT: HARDWARE UNIT + CONTROLS -->
  <section class="card">
    <div class="card-header">
      <div>
        <h2>Oscillometric Cuff Unit</h2>
        <p class="sub">Upper-arm prototype · {selectedPatient?.device_id || 'HF-0001'}</p>
      </div>
      <label class="mute-chk">
        <input type="checkbox" bind:checked={muted} />
        <span>Mute Buzzer</span>
      </label>
    </div>

    <!-- Physical Device Faceplate -->
    <div class="device-body">
      <div class="device-top">
        <div class="led-wrap">
          <span class="led" style="background: {ledColor}; box-shadow: 0 0 10px {ledColor}"></span>
          <span class="led-txt mono">{ledLabel}</span>
        </div>
        <div class="batt mono">AA CELLS {cuffBattery}%</div>
      </div>

      <div class="oled-screen">
        <div class="metric">
          <span class="m-lbl">SYS</span>
          <span class="m-val tabular">{cuffSys}</span>
          <span class="m-unit">mmHg</span>
        </div>
        <div class="metric">
          <span class="m-lbl">DIA</span>
          <span class="m-val tabular">{cuffDia}</span>
          <span class="m-unit">mmHg</span>
        </div>
        <div class="metric">
          <span class="m-lbl">PUL</span>
          <span class="m-val tabular">{cuffHr}</span>
          <span class="m-unit">bpm</span>
        </div>
      </div>

      <div class="device-footer">
        <span class="mono beep-readout">BUZZER: {lastBeep}</span>
        <div class="hw-buttons">
          <button class="btn-measure" onclick={onMeasure}>MEASURE</button>
          <button
            class="btn-sos"
            onclick={() => {
              applyPreset(190, 124, 108, ['chest_pain']);
              onMeasure();
            }}
          >
            SOS
          </button>
        </div>
      </div>
    </div>

    <!-- Scenario Presets -->
    <div class="section-block">
      <div class="block-label">Clinical Test Presets</div>
      <div class="preset-bar">
        <button onclick={() => applyPreset(116, 74, 70)}>Normal 116/74</button>
        <button onclick={() => applyPreset(84, 56, 66)}>Low BP 84/56</button>
        <button onclick={() => applyPreset(142, 88, 78)}>Advisory 142/88</button>
        <button onclick={() => applyPreset(164, 102, 88)}>Urgent 164/102</button>
        <button class="crit" onclick={() => applyPreset(188, 122, 106)}>Emergency 188/122</button>
        <button class="crit" onclick={() => applyPreset(148, 92, 94, ['chest_pain'])}>148/92 + Chest Pain</button>
        <button onclick={() => applyPreset(120, 80, 75, [], 'MOTION_ARTIFACT')}>Motion Artifact</button>
      </div>
    </div>

    <!-- Manual Adjustments -->
    <div class="section-block sliders-grid">
      <label>
        <span>Systolic <strong class="tabular">{cuffSys}</strong></span>
        <input type="range" min="65" max="230" bind:value={cuffSys} />
      </label>
      <label>
        <span>Diastolic <strong class="tabular">{cuffDia}</strong></span>
        <input type="range" min="40" max="150" bind:value={cuffDia} />
      </label>
      <label>
        <span>Pulse <strong class="tabular">{cuffHr}</strong></span>
        <input type="range" min="35" max="160" bind:value={cuffHr} />
      </label>
    </div>

    <div class="section-block">
      <div class="block-label">Reported Symptoms &amp; Sync Conditions</div>
      <div class="chk-row">
        {#each SYMPTOM_OPTIONS as sym}
          <label class="chk">
            <input type="checkbox" checked={cuffSymptoms.includes(sym.id)} onchange={() => toggleSymptom(sym.id)} />
            <span>{sym.label}</span>
          </label>
        {/each}
      </div>
      <label class="chk delayed-chk">
        <input type="checkbox" bind:checked={simulateDelayed} />
        <span>Backdate timestamp by 2 hours (simulate offline delayed reading)</span>
      </label>
    </div>
  </section>

  <!-- RIGHT: CONNECTIVITY LADDER & FLASH QUEUE -->
  <section class="card">
    <div class="card-header">
      <div>
        <h2>Connectivity Ladder</h2>
        <p class="sub">Device walks down paths in order until delivery or local alarm</p>
      </div>
      <span class="queue-badge tabular">{flashQueue.length} queued in flash</span>
    </div>

    <div class="ladder-list">
      <label class="ladder-step" class:enabled={bleAvailable}>
        <input type="checkbox" bind:checked={bleAvailable} />
        <span class="step-num mono">01</span>
        <div class="step-text">
          <strong>Bluetooth LE -> Patient Phone</strong>
          <span>Low-energy relay when smartphone is paired and online</span>
        </div>
        <span class="step-state mono">{bleAvailable ? 'ONLINE' : 'OFF'}</span>
      </label>

      <label class="ladder-step" class:enabled={wifiAvailable}>
        <input type="checkbox" bind:checked={wifiAvailable} />
        <span class="step-num mono">02</span>
        <div class="step-text">
          <strong>Direct Open Wi-Fi Upload</strong>
          <span>Device uploads directly without mobile data plan</span>
        </div>
        <span class="step-state mono">{wifiAvailable ? 'ONLINE' : 'OFF'}</span>
      </label>

      <label class="ladder-step" class:enabled={gsmAvailable}>
        <input type="checkbox" bind:checked={gsmAvailable} />
        <span class="step-num mono">03</span>
        <div class="step-text">
          <strong>GSM Module -> Automated SMS Line</strong>
          <span>28-byte Base64 binary payload + 8-byte HMAC-SHA256</span>
        </div>
        <span class="step-state mono">{gsmAvailable ? 'ONLINE' : 'OFF'}</span>
      </label>

      <div class="ladder-step alarm-step">
        <span class="step-num mono">04</span>
        <div class="step-text">
          <strong>Local Alarm &amp; Flash Store-and-Forward</strong>
          <span>5 short beeps every 30s if all routes fail; never drops readings</span>
        </div>
        <span class="step-state mono">FAILSAFE</span>
      </div>
    </div>

    <div class="trace-panel">
      <div class="block-label">Protocol Execution Trace</div>
      {#if ladderTrace.length === 0}
        <div class="trace-empty">Press <strong>MEASURE</strong> on the cuff unit to execute a reading and trace transmission.</div>
      {:else}
        <div class="trace-lines mono">
          {#each ladderTrace as line}
            <div>{line}</div>
          {/each}
        </div>
      {/if}
    </div>

    {#if flashQueue.length > 0}
      <div class="flash-bar">
        <div>
          <strong>Offline Flash Buffer</strong>
          <span>{flashQueue.length} reading(s) waiting for connectivity restoration.</span>
        </div>
        <button class="btn-flush" onclick={onFlush}>Flush Queue</button>
      </div>
    {/if}
  </section>
</div>

<style>
  .sim-layout {
    display: grid;
    grid-template-columns: 1.05fr 0.95fr;
    gap: 20px;
    align-items: start;
  }
  @media (max-width: 960px) {
    .sim-layout { grid-template-columns: 1fr; }
  }
  .card {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    padding: 20px;
    box-shadow: var(--shadow-xs);
  }
  .card-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 16px;
  }
  h2 { margin: 0; font-size: 16px; font-weight: 600; color: var(--brand-navy); }
  .sub { margin: 2px 0 0; font-size: 12px; color: var(--text-muted); }
  .mute-chk {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
  }

  /* Hardware Faceplate */
  .device-body {
    background: #131c2b;
    border: 1px solid #263449;
    border-radius: var(--radius-md);
    padding: 16px;
    color: #f8fafc;
    margin-bottom: 18px;
  }
  .device-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
  }
  .led-wrap { display: flex; align-items: center; gap: 8px; }
  .led { width: 10px; height: 10px; border-radius: 50%; }
  .led-txt { font-size: 11px; color: #cbd5e1; letter-spacing: 0.04em; }
  .batt { font-size: 11px; color: #94a3b8; }
  .oled-screen {
    background: #090e17;
    border: 1px solid #1e293b;
    border-radius: var(--radius-sm);
    padding: 14px 16px;
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-bottom: 14px;
  }
  .metric { display: flex; flex-direction: column; }
  .m-lbl { font-size: 10px; font-weight: 600; color: #64748b; letter-spacing: 0.08em; }
  .m-val { font-size: 32px; font-weight: 600; line-height: 1.1; color: #ffffff; margin: 2px 0; }
  .m-unit { font-size: 11px; color: #64748b; }
  .device-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
  }
  .beep-readout { font-size: 11px; color: #94a3b8; }
  .hw-buttons { display: flex; gap: 8px; }
  .btn-measure {
    background: var(--brand-cyan-bright);
    color: #061224;
    border: none;
    padding: 8px 18px;
    border-radius: var(--radius-sm);
    font-weight: 700;
    font-size: 12px;
    letter-spacing: 0.04em;
    cursor: pointer;
  }
  .btn-sos {
    background: #dc2626;
    color: #ffffff;
    border: none;
    padding: 8px 14px;
    border-radius: var(--radius-sm);
    font-weight: 700;
    font-size: 12px;
    letter-spacing: 0.04em;
    cursor: pointer;
  }

  .section-block {
    padding-top: 14px;
    margin-top: 14px;
    border-top: 1px solid var(--border-hairline);
  }
  .block-label {
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
    margin-bottom: 8px;
  }
  .preset-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .preset-bar button {
    background: var(--bg-subtle);
    border: 1px solid var(--border-strong);
    color: var(--text-primary);
    padding: 5px 10px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
    cursor: pointer;
  }
  .preset-bar button:hover { background: var(--bg-muted); }
  .preset-bar button.crit {
    border-color: #fca5a5;
    color: #b91c1c;
    background: #fef2f2;
  }
  .sliders-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }
  .sliders-grid label {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 12px;
    color: var(--text-secondary);
  }
  .sliders-grid input { width: 100%; accent-color: var(--brand-navy); }
  .chk-row {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 10px;
  }
  .chk {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-secondary);
    cursor: pointer;
  }
  .delayed-chk { color: var(--text-muted); }

  /* Connectivity Ladder */
  .queue-badge {
    font-size: 12px;
    font-weight: 500;
    padding: 3px 8px;
    background: var(--bg-muted);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-sm);
    color: var(--text-secondary);
  }
  .ladder-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 16px;
  }
  .ladder-step {
    display: grid;
    grid-template-columns: auto auto 1fr auto;
    align-items: center;
    gap: 12px;
    padding: 10px 12px;
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
    background: var(--bg-subtle);
    cursor: pointer;
  }
  .ladder-step.enabled {
    background: var(--bg-surface);
    border-color: var(--border-strong);
  }
  .alarm-step {
    grid-template-columns: auto 1fr auto;
    cursor: default;
    background: var(--bg-muted);
  }
  .step-num {
    font-size: 11px;
    font-weight: 600;
    color: var(--text-muted);
  }
  .step-text strong { display: block; font-size: 13px; color: var(--text-primary); }
  .step-text span { display: block; font-size: 12px; color: var(--text-muted); }
  .step-state { font-size: 11px; font-weight: 600; color: var(--text-muted); }
  .ladder-step.enabled .step-state { color: var(--status-normal); }

  .trace-panel {
    background: #0f172a;
    border-radius: var(--radius-md);
    padding: 14px;
    color: #e2e8f0;
    min-height: 150px;
  }
  .trace-panel .block-label { color: #94a3b8; }
  .trace-empty { font-size: 12px; color: #94a3b8; }
  .trace-lines { font-size: 12px; line-height: 1.65; color: #38bdf8; }

  .flash-bar {
    margin-top: 12px;
    padding: 12px;
    background: var(--status-advisory-bg);
    border: 1px solid #fcd34d;
    border-radius: var(--radius-md);
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
  }
  .flash-bar strong { display: block; font-size: 13px; color: #92400e; }
  .flash-bar span { font-size: 12px; color: #b45309; }
  .btn-flush {
    background: var(--brand-navy);
    color: #fff;
    border: none;
    padding: 7px 12px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
</style>
