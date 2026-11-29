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
      <span class="tagline">End-to-end hypertension monitor &amp; offline alert simulator</span>
    </div>

    <div class="controls">
      <label class="mute-btn">
        <input type="checkbox" bind:checked={muted} />
        <span>{muted ? 'Sound Off' : 'Sound On'}</span>
      </label>

      <label class="ctrl-group">
        <span>Patient</span>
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
    height: 52px;
    display: flex;
    align-items: center;
  }
  .nav-inner {
    width: 100%;
    max-width: 1400px;
    margin: 0 auto;
    padding: 0 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }
  .brand-area {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .brand-lockup {
    height: 26px;
    width: auto;
    display: block;
  }
  .tagline {
    font-size: 12px;
    color: var(--text-muted);
    border-left: 1px solid var(--border-hairline);
    padding-left: 12px;
  }
  @media (max-width: 720px) {
    .tagline { display: none; }
  }
  .controls {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .mute-btn {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 12px;
    color: var(--text-secondary);
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    padding: 4px 10px;
    border-radius: var(--radius-sm);
    cursor: pointer;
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
    padding: 4px 8px;
    border-radius: var(--radius-sm);
    font-size: 12px;
    font-weight: 500;
  }
</style>
