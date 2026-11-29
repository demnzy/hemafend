<script>
  import { onMount, onDestroy } from 'svelte';
  import * as THREE from 'three';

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
  } = $props();

  let container;
  let renderer, scene, camera, cuffGroup, cuffMesh, ledMat, screenTexture, screenCtx, screenCanvas;
  let animId;
  let isDragging = false;
  let prevX = 0;
  let targetRotY = -0.35;
  let currentRotY = -0.35;

  function drawScreen() {
    if (!screenCtx || !screenTexture) return;
    const ctx = screenCtx;
    ctx.fillStyle = '#07101d';
    ctx.fillRect(0, 0, 256, 160);

    // Top accent bar
    ctx.fillStyle = ledColor;
    ctx.fillRect(0, 0, 256, 8);

    if (measuring) {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '600 18px Inter, sans-serif';
      ctx.fillText('INFLATING CUFF...', 20, 44);
      ctx.fillStyle = '#00e5ff';
      ctx.font = '700 54px monospace';
      ctx.fillText(`${livePressure}`, 20, 112);
      ctx.fillStyle = '#64748b';
      ctx.font = '500 18px Inter, sans-serif';
      ctx.fillText('mmHg', 148, 112);
    } else {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '600 16px Inter, sans-serif';
      ctx.fillText(`HemaFend · ${tier}`, 18, 36);

      ctx.fillStyle = '#ffffff';
      ctx.font = '700 46px monospace';
      ctx.fillText(`${systolic}/${diastolic}`, 18, 96);

      ctx.fillStyle = '#38bdf8';
      ctx.font = '500 18px monospace';
      ctx.fillText(`HR ${heartRate} bpm`, 18, 134);
    }
    screenTexture.needsUpdate = true;
  }

  $effect(() => {
    // Redraw 3D OLED screen & LED color reactively
    measuring;
    livePressure;
    systolic;
    diastolic;
    heartRate;
    tier;
    ledColor;
    drawScreen();
    if (ledMat) {
      ledMat.color.set(ledColor);
      ledMat.emissive.set(ledColor);
    }
  });

  onMount(() => {
    const w = container.clientWidth || 420;
    const h = container.clientHeight || 340;

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(36, w / h, 0.1, 100);
    camera.position.set(0, 0.6, 5.2);

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    // Studio lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.75));
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.1);
    keyLight.position.set(3, 5, 4);
    scene.add(keyLight);
    const rimLight = new THREE.DirectionalLight(0x00d8f6, 0.55);
    rimLight.position.set(-4, 2, -3);
    scene.add(rimLight);

    cuffGroup = new THREE.Group();
    cuffGroup.rotation.x = 0.12;
    scene.add(cuffGroup);

    // Stylized upper-arm model
    const armGeo = new THREE.CylinderGeometry(0.74, 0.64, 3.6, 40);
    const armMat = new THREE.MeshStandardMaterial({
      color: 0xdbe2ea,
      roughness: 0.65,
      metalness: 0.05,
    });
    const armMesh = new THREE.Mesh(armGeo, armMat);
    cuffGroup.add(armMesh);

    // Inflatable upper-arm cuff wrap
    const cuffGeo = new THREE.CylinderGeometry(0.92, 0.88, 1.75, 48);
    const cuffMat = new THREE.MeshStandardMaterial({
      color: 0x0a2a4d,
      roughness: 0.55,
      metalness: 0.15,
    });
    cuffMesh = new THREE.Mesh(cuffGeo, cuffMat);
    cuffGroup.add(cuffMesh);

    // Cyan trim bands
    const trimMat = new THREE.MeshStandardMaterial({
      color: 0x00b8e6,
      roughness: 0.3,
      metalness: 0.4,
    });
    const topTrim = new THREE.Mesh(new THREE.TorusGeometry(0.92, 0.022, 16, 48), trimMat);
    topTrim.rotation.x = Math.PI / 2;
    topTrim.position.y = 0.86;
    cuffMesh.add(topTrim);

    const botTrim = new THREE.Mesh(new THREE.TorusGeometry(0.88, 0.022, 16, 48), trimMat);
    botTrim.rotation.x = Math.PI / 2;
    botTrim.position.y = -0.86;
    cuffMesh.add(botTrim);

    // Hardware control pod mounted on cuff
    const podGroup = new THREE.Group();
    podGroup.position.set(0, 0, 0.94);
    cuffGroup.add(podGroup);

    const podGeo = new THREE.BoxGeometry(1.15, 0.88, 0.22);
    const podMat = new THREE.MeshStandardMaterial({
      color: 0x131c2b,
      roughness: 0.35,
      metalness: 0.45,
    });
    podGroup.add(new THREE.Mesh(podGeo, podMat));

    // Dynamic OLED screen texture
    screenCanvas = document.createElement('canvas');
    screenCanvas.width = 256;
    screenCanvas.height = 160;
    screenCtx = screenCanvas.getContext('2d');
    screenTexture = new THREE.CanvasTexture(screenCanvas);
    drawScreen();

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(0.96, 0.6),
      new THREE.MeshBasicMaterial({ map: screenTexture })
    );
    screenMesh.position.set(0, 0.04, 0.115);
    podGroup.add(screenMesh);

    // Glowing RGB LED Status Ring on pod
    ledMat = new THREE.MeshStandardMaterial({
      color: ledColor,
      emissive: ledColor,
      emissiveIntensity: 1.4,
      roughness: 0.2,
    });
    const ledRing = new THREE.Mesh(new THREE.BoxGeometry(0.96, 0.06, 0.04), ledMat);
    ledRing.position.set(0, -0.34, 0.11);
    podGroup.add(ledRing);

    const onResize = () => {
      if (!container || !renderer) return;
      const nw = container.clientWidth || 420;
      const nh = container.clientHeight || 340;
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    window.addEventListener('resize', onResize);

    let t = 0;
    const animate = () => {
      animId = requestAnimationFrame(animate);
      t += 0.04;

      if (!isDragging) {
        targetRotY += 0.0025;
      }
      currentRotY += (targetRotY - currentRotY) * 0.1;
      cuffGroup.rotation.y = currentRotY;

      // Physical inflation & pulse animation
      if (measuring) {
        const pulse = 1.04 + Math.sin(t * 4.5) * 0.025;
        cuffMesh.scale.set(pulse, 1, pulse);
      } else {
        cuffMesh.scale.x += (1 - cuffMesh.scale.x) * 0.12;
        cuffMesh.scale.z += (1 - cuffMesh.scale.z) * 0.12;
      }

      // LED pulse on alert
      if (tier === 'EMERGENCY' || tier === 'URGENT' || beeping) {
        ledMat.emissiveIntensity = 1.0 + Math.abs(Math.sin(t * 3.5)) * 1.4;
      } else {
        ledMat.emissiveIntensity = 1.1;
      }

      renderer.render(scene, camera);
    };
    animate();

    return () => {
      window.removeEventListener('resize', onResize);
    };
  });

  onDestroy(() => {
    if (animId) cancelAnimationFrame(animId);
    if (renderer) renderer.dispose();
  });

  function handlePointerDown(e) {
    isDragging = true;
    prevX = e.clientX;
  }
  function handlePointerMove(e) {
    if (!isDragging) return;
    const dx = e.clientX - prevX;
    prevX = e.clientX;
    targetRotY += dx * 0.012;
  }
  function handlePointerUp() {
    isDragging = false;
  }
</script>

<div class="cuff-stage">
  <div
    class="canvas-wrap"
    bind:this={container}
    onpointerdown={handlePointerDown}
    onpointermove={handlePointerMove}
    onpointerup={handlePointerUp}
    onpointerleave={handlePointerUp}
    role="img"
    aria-label="Interactive 3D HemaFend Upper-Arm Cuff"
  >
    {#if beeping}
      <div class="acoustic-rings" style="--ring-color: {ledColor}">
        <span></span><span></span><span></span>
      </div>
    {/if}
  </div>

  <div class="stage-caption">
    <div class="status-pill" style="border-color: {ledColor}; color: {ledColor}">
      <span class="dot" style="background: {ledColor}"></span>
      {statusText}
    </div>
    {#if beepCaption}
      <div class="beep-note">{beepCaption}</div>
    {:else}
      <div class="drag-hint">Drag to rotate 3D cuff</div>
    {/if}
  </div>
</div>

<style>
  .cuff-stage {
    position: relative;
    background: radial-gradient(circle at 50% 42%, #ffffff 0%, #eef2f6 100%);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    overflow: hidden;
  }
  .canvas-wrap {
    width: 100%;
    height: 340px;
    cursor: grab;
    position: relative;
    touch-action: none;
  }
  .canvas-wrap:active {
    cursor: grabbing;
  }
  .acoustic-rings {
    position: absolute;
    inset: 0;
    pointer-events: none;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .acoustic-rings span {
    position: absolute;
    width: 110px;
    height: 110px;
    border-radius: 50%;
    border: 2px solid var(--ring-color);
    opacity: 0;
    animation: ripple 1.4s ease-out infinite;
  }
  .acoustic-rings span:nth-child(2) { animation-delay: 0.4s; }
  .acoustic-rings span:nth-child(3) { animation-delay: 0.8s; }

  @keyframes ripple {
    0% { transform: scale(0.7); opacity: 0.75; }
    100% { transform: scale(2.5); opacity: 0; }
  }

  .stage-caption {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
    background: var(--bg-surface);
    border-top: 1px solid var(--border-hairline);
    gap: 12px;
    flex-wrap: wrap;
  }
  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    font-size: 12px;
    font-weight: 600;
    padding: 4px 10px;
    border-radius: var(--radius-sm);
    border: 1px solid;
    background: var(--bg-subtle);
  }
  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
  }
  .beep-note {
    font-size: 12px;
    font-weight: 500;
    color: var(--text-primary);
  }
  .drag-hint {
    font-size: 12px;
    color: var(--text-muted);
  }
</style>
