<script>
  let {
    measuring = false,
    livePressure = 0,
    systolic = 120,
    diastolic = 78,
    heartRate = 72,
    tier = 'NORMAL',
    ledColor = '#059669',
    statusText = 'Ready to measure',
    beepCaption = '',
    beeping = false,
    onMeasure = () => {},
    onSos = () => {},
  } = $props();
</script>

<div class="cuff-stage">
  <div class="photo-wrap" class:inflating={measuring} class:vibrating={beeping && (tier === 'EMERGENCY' || tier === 'URGENT')}>
    <img src="/cuff-studio.jpg" alt="HemaFend upper-arm blood pressure cuff worn on a real arm" class="studio-img" />

    <!-- Live OLED Screen Overlay aligned to the control pod glass -->
    <div class="oled-overlay" style="--led: {ledColor}">
      {#if measuring}
        <div class="oled-mode">INFLATING</div>
        <div class="oled-val tabular">{livePressure}</div>
        <div class="oled-unit">mmHg</div>
      {:else}
        <div class="oled-mode" style="color: {ledColor}">{tier}</div>
        <div class="oled-bp tabular">{systolic}/{diastolic}</div>
        <div class="oled-unit tabular">{heartRate} bpm</div>
      {/if}
    </div>

    <!-- Live Glowing RGB LED Bar -->
    <div
      class="led-overlay"
      class:pulsing={tier === 'EMERGENCY' || tier === 'URGENT' || beeping}
      style="background: {ledColor}; box-shadow: 0 0 10px 2px {ledColor}"
    ></div>

    <!-- Acoustic Soundwave Ripples on Beep -->
    {#if beeping}
      <div class="acoustic-rings" style="--ring-color: {ledColor}">
        <span></span><span></span><span></span>
      </div>
    {/if}

    <!-- Interactive Hotspots on the Physical Cyan (Measure) & Red (SOS) Buttons -->
    <button
      class="pod-hotspot measure-spot"
      onclick={onMeasure}
      title="Press Measure button"
      aria-label="Press Measure button on cuff"
    ></button>
    <button
      class="pod-hotspot sos-spot"
      onclick={onSos}
      title="Press SOS button"
      aria-label="Press SOS button on cuff"
    ></button>
  </div>

  <div class="stage-caption">
    <div class="status-pill" style="border-color: {ledColor}; color: {ledColor}">
      <span class="dot" style="background: {ledColor}"></span>
      {statusText}
    </div>
    <div class="hw-legend">
      {#if beepCaption}
        <span class="beep-note">{beepCaption}</span>
      {:else}
        <span>Click <strong>cyan</strong> (Measure) or <strong>red</strong> (SOS) on the cuff</span>
      {/if}
    </div>
  </div>
</div>

<style>
  .cuff-stage {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }

  .photo-wrap {
    position: relative;
    width: 100%;
    aspect-ratio: 1200 / 896;
    overflow: hidden;
    background: #ece8e1;
  }

  .studio-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    transition: transform 0.35s ease;
  }

  .photo-wrap.inflating .studio-img {
    animation: cuffSqueeze 0.9s ease-in-out infinite;
  }

  .photo-wrap.vibrating {
    animation: podVibrate 0.14s linear infinite;
  }

  @keyframes cuffSqueeze {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.015); }
  }

  @keyframes podVibrate {
    0%, 100% { transform: translate(0, 0); }
    25% { transform: translate(-1.5px, 0.5px); }
    75% { transform: translate(1.5px, -0.5px); }
  }

  /* Live OLED Readout aligned to pod screen */
  .oled-overlay {
    position: absolute;
    left: 60.5%;
    top: 31.8%;
    width: 8.2%;
    height: 13.2%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    pointer-events: none;
    color: #ffffff;
    text-shadow: 0 0 6px rgba(0, 229, 255, 0.35);
    padding: 2px;
  }
  .oled-mode {
    font-size: clamp(6px, 0.65vw, 9px);
    font-weight: 700;
    letter-spacing: 0.04em;
    color: #38bdf8;
    line-height: 1.1;
  }
  .oled-val {
    font-family: var(--font-mono);
    font-size: clamp(11px, 1.35vw, 18px);
    font-weight: 700;
    color: #00e5ff;
    line-height: 1.15;
  }
  .oled-bp {
    font-family: var(--font-mono);
    font-size: clamp(9px, 1.05vw, 14px);
    font-weight: 700;
    color: #ffffff;
    line-height: 1.2;
  }
  .oled-unit {
    font-family: var(--font-mono);
    font-size: clamp(6px, 0.6vw, 8.5px);
    color: #94a3b8;
    line-height: 1.1;
  }

  /* LED Indicator Bar */
  .led-overlay {
    position: absolute;
    left: 62.6%;
    top: 45.7%;
    width: 3.4%;
    height: 0.7%;
    border-radius: 2px;
    pointer-events: none;
    transition: background 0.2s, box-shadow 0.2s;
  }
  .led-overlay.pulsing {
    animation: ledPulse 0.65s ease-in-out infinite;
  }
  @keyframes ledPulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.35; }
  }

  /* Acoustic Ripples centered on pod */
  .acoustic-rings {
    position: absolute;
    left: 64.5%;
    top: 42%;
    width: 0;
    height: 0;
    pointer-events: none;
  }
  .acoustic-rings span {
    position: absolute;
    left: -50px;
    top: -50px;
    width: 100px;
    height: 100px;
    border-radius: 50%;
    border: 2px solid var(--ring-color);
    opacity: 0;
    animation: ripple 1.4s ease-out infinite;
  }
  .acoustic-rings span:nth-child(2) { animation-delay: 0.4s; }
  .acoustic-rings span:nth-child(3) { animation-delay: 0.8s; }

  @keyframes ripple {
    0% { transform: scale(0.35); opacity: 0.85; }
    100% { transform: scale(1.9); opacity: 0; }
  }

  /* Interactive Clickable Hotspots on the Cuff Pod Buttons */
  .pod-hotspot {
    position: absolute;
    width: 2.6%;
    height: 3.4%;
    border-radius: 50%;
    background: transparent;
    border: 1.5px solid transparent;
    cursor: pointer;
    transform: translate(-50%, -50%);
    transition: border-color 0.15s, box-shadow 0.15s;
  }
  .pod-hotspot:hover {
    border-color: #ffffff;
    box-shadow: 0 0 8px rgba(255, 255, 255, 0.8);
  }
  .measure-spot { left: 61.3%; top: 50.2%; }
  .sos-spot { left: 66.8%; top: 49.9%; }

  .stage-caption {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 14px;
    background: var(--bg-surface);
    border-top: 1px solid var(--border-hairline);
    gap: 10px;
    flex-wrap: wrap;
  }
  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: var(--radius-sm);
    border: 1px solid;
    background: var(--bg-subtle);
  }
  .dot { width: 7px; height: 7px; border-radius: 50%; }
  .hw-legend { font-size: 11px; color: var(--text-muted); }
  .beep-note { font-weight: 500; color: var(--text-primary); }
</style>
