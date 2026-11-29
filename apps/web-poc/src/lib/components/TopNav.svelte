<script>
  let {
    activeTab = $bindable('demo'),
    selectedPatientId = $bindable('PT-001'),
    patients = [],
    onPatientChange,
  } = $props();
</script>

<header class="topnav">
  <div class="nav-inner">
    <div class="brand-area">
      <img src="/lockup.png" alt="HemaFend" class="brand-lockup" />
    </div>

    <nav class="segmented" aria-label="Views">
      <button class:active={activeTab === 'demo'} onclick={() => (activeTab = 'demo')}>
        Interactive 3D Cuff
      </button>
      <button class:active={activeTab === 'patient'} onclick={() => (activeTab = 'patient')}>
        Patient Alerts &amp; App
      </button>
    </nav>

    <div class="controls">
      <label class="ctrl-group">
        <span>Demo Patient</span>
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
    z-index: 20;
  }
  .nav-inner {
    max-width: 1200px;
    margin: 0 auto;
    padding: 0 24px;
    min-height: 62px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
  }
  .brand-lockup {
    height: 30px;
    width: auto;
    display: block;
  }
  .segmented {
    display: inline-flex;
    background: var(--bg-muted);
    padding: 3px;
    border-radius: var(--radius-md);
    border: 1px solid var(--border-hairline);
    gap: 2px;
  }
  .segmented button {
    background: transparent;
    border: none;
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary);
    border-radius: var(--radius-sm);
    cursor: pointer;
    transition: background 0.12s, color 0.12s;
  }
  .segmented button:hover {
    color: var(--text-primary);
  }
  .segmented button.active {
    background: var(--bg-surface);
    color: var(--brand-navy);
    font-weight: 600;
    box-shadow: var(--shadow-xs);
  }
  .ctrl-group {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 12px;
    color: var(--text-muted);
  }
  select {
    background: var(--bg-surface);
    border: 1px solid var(--border-strong);
    color: var(--text-primary);
    padding: 6px 10px;
    border-radius: var(--radius-sm);
    font-size: 13px;
    font-weight: 500;
  }
</style>
