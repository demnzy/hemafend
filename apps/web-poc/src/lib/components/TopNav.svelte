<script>
  let {
    selectedPatientId = $bindable('PT-001'),
    patients = [],
    muted = $bindable(false),
    onPatientChange,
  } = $props();
</script>

<header class="topnav">
  <div class="nav-inner">
    <div class="brand-area">
      <img src="/lockup.png" alt="HemaFend" class="brand-lockup" />
      <span class="tagline">Hypertension cuff &amp; offline alert simulator</span>
    </div>

    <div class="controls">
      <button
        class="mute-btn"
        class:muted
        onclick={() => (muted = !muted)}
        aria-pressed={muted}
      >
        <span class="audio-dot" class:on={!muted}></span>
        <span>{muted ? 'Muted' : 'Sound On'}</span>
      </button>

      <label class="ctrl-group">
        <span class="ctrl-lbl">Patient</span>
        <select bind:value={selectedPatientId} onchange={onPatientChange}>
          {#each patients as p}
            <option value={p.id}>{p.name}</option>
          {/each}
        </select>
      </label>
    </div>
  </div>
</header>

<style>
  .topnav {
    background: var(--bg-surface);
    border-bottom: 1px solid var(--border-hairline);
    position: sticky;
    top: 0;
    z-index: 40;
  }
  .nav-inner {
    width: 100%;
    max-width: 1400px;
    margin: 0 auto;
    padding: 0 20px;
    min-height: 54px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .brand-area {
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
  }
  .brand-lockup {
    height: 26px;
    width: auto;
    display: block;
    flex-shrink: 0;
  }
  .tagline {
    font-size: 12px;
    color: var(--text-muted);
    border-left: 1px solid var(--border-hairline);
    padding-left: 12px;
    white-space: nowrap;
  }
  .controls {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }
  .mute-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-secondary);
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    padding: 6px 10px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    min-height: 34px;
  }
  .mute-btn:hover { background: var(--bg-muted); }
  .audio-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #94a3b8;
  }
  .audio-dot.on {
    background: var(--status-normal);
  }
  .ctrl-group {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-muted);
  }
  select {
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    color: var(--text-primary);
    padding: 5px 8px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
    min-height: 34px;
  }

  @media (max-width: 768px) {
    .nav-inner { padding: 0 14px; min-height: 50px; }
    .brand-lockup { height: 22px; }
    .tagline, .ctrl-lbl { display: none; }
    .mute-btn { padding: 5px 8px; font-size: 11px; }
    select { font-size: 12px; max-width: 130px; }
  }
</style>
