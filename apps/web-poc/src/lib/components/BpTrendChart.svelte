<script>
  let { readings = [], thresholds = { emergency_sys: 180, urgent_sys: 160, low_sys: 90 } } = $props();

  const W = 560;
  const H = 190;
  const PAD = { top: 14, right: 16, bottom: 26, left: 36 };
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;

  let series = $derived([...readings].slice(0, 12).reverse());

  const MIN_Y = 40;
  const MAX_Y = 220;

  function yPos(val) {
    const clamped = Math.max(MIN_Y, Math.min(MAX_Y, val));
    return PAD.top + plotH - ((clamped - MIN_Y) / (MAX_Y - MIN_Y)) * plotH;
  }

  function xPos(idx, total) {
    if (total <= 1) return PAD.left + plotW / 2;
    return PAD.left + (idx / (total - 1)) * plotW;
  }

  function tierStroke(tier) {
    if (tier === 'EMERGENCY') return '#dc2626';
    if (tier === 'URGENT') return '#c2410c';
    if (tier === 'ADVISORY' || tier === 'LOW_BP') return '#d97706';
    return '#059669';
  }

  let sysPoints = $derived(
    series.map((r, i) => `${xPos(i, series.length)},${yPos(r.systolic)}`).join(' ')
  );
  let diaPoints = $derived(
    series.map((r, i) => `${xPos(i, series.length)},${yPos(r.diastolic)}`).join(' ')
  );
</script>

<div class="chart-wrap">
  <div class="chart-legend">
    <span><i class="dot sys"></i> Systolic</span>
    <span><i class="dot dia"></i> Diastolic</span>
    <span class="ref-lbl">Thresholds: {thresholds.emergency_sys} / {thresholds.urgent_sys} / {thresholds.low_sys} mmHg</span>
  </div>

  {#if series.length === 0}
    <div class="chart-empty">No readings recorded yet.</div>
  {:else}
    <svg viewBox="0 0 {W} {H}" class="bp-svg" role="img" aria-label="Blood pressure trend chart">
      <!-- Horizontal Grid & Threshold Lines -->
      {#each [200, thresholds.emergency_sys, thresholds.urgent_sys, 120, thresholds.low_sys, 60] as tick}
        <line
          x1={PAD.left}
          y1={yPos(tick)}
          x2={W - PAD.right}
          y2={yPos(tick)}
          stroke={tick === thresholds.emergency_sys ? '#fecaca' : tick === thresholds.urgent_sys ? '#fed7aa' : '#e2e8f0'}
          stroke-dasharray={tick === thresholds.emergency_sys || tick === thresholds.urgent_sys ? '4 3' : 'none'}
          stroke-width="1"
        />
        <text x={PAD.left - 6} y={yPos(tick) + 3} text-anchor="end" class="axis-txt">{tick}</text>
      {/each}

      <!-- Systolic & Diastolic Lines -->
      {#if series.length > 1}
        <polyline fill="none" stroke="#0a2a4d" stroke-width="2" points={sysPoints} />
        <polyline fill="none" stroke="#0099cc" stroke-width="1.75" points={diaPoints} />
      {/if}

      <!-- Data Points -->
      {#each series as r, i}
        <circle
          cx={xPos(i, series.length)}
          cy={yPos(r.systolic)}
          r="4"
          fill={tierStroke(r.tier)}
          stroke="#ffffff"
          stroke-width="1.5"
        >
          <title>{r.systolic}/{r.diastolic} mmHg ({r.tier}) — {new Date(r.recorded_at).toLocaleString()}</title>
        </circle>
        <circle
          cx={xPos(i, series.length)}
          cy={yPos(r.diastolic)}
          r="3"
          fill="#0099cc"
          stroke="#ffffff"
          stroke-width="1.2"
        >
          <title>Diastolic {r.diastolic} mmHg</title>
        </circle>
        {#if i === 0 || i === series.length - 1 || i % 3 === 0}
          <text x={xPos(i, series.length)} y={H - 6} text-anchor="middle" class="axis-txt">
            {new Date(r.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
          </text>
        {/if}
      {/each}
    </svg>
  {/if}
</div>

<style>
  .chart-wrap {
    width: 100%;
  }
  .chart-legend {
    display: flex;
    align-items: center;
    gap: 16px;
    font-size: 12px;
    color: var(--text-secondary);
    margin-bottom: 8px;
    flex-wrap: wrap;
  }
  .dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 2px;
    margin-right: 4px;
  }
  .dot.sys { background: #0a2a4d; }
  .dot.dia { background: #0099cc; }
  .ref-lbl {
    margin-left: auto;
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--text-muted);
  }
  .bp-svg {
    width: 100%;
    height: auto;
    display: block;
    background: var(--bg-subtle);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-md);
  }
  .axis-txt {
    font-family: var(--font-mono);
    font-size: 10px;
    fill: var(--text-muted);
  }
  .chart-empty {
    padding: 32px;
    text-align: center;
    color: var(--text-muted);
    border: 1px dashed var(--border-strong);
    border-radius: var(--radius-md);
    font-size: 13px;
  }
</style>
