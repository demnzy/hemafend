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
  let renderer, scene, camera, cuffGroup, cuffMesh, podGroup, ledMat, screenTexture, screenCtx, screenCanvas;
  let animId;
  let isDragging = false;
  let prevX = 0;
  let targetRotY = -0.32;
  let currentRotY = -0.32;

  function drawScreen() {
    if (!screenCtx || !screenTexture) return;
    const ctx = screenCtx;
    ctx.fillStyle = '#07101d';
    ctx.fillRect(0, 0, 280, 170);

    // Top status bar with signal + AA battery icons
    ctx.fillStyle = '#0f1b2e';
    ctx.fillRect(0, 0, 280, 28);
    ctx.fillStyle = ledColor;
    ctx.fillRect(0, 26, 280, 3);

    ctx.fillStyle = '#94a3b8';
    ctx.font = '600 12px Inter, sans-serif';
    ctx.fillText('HemaFend', 12, 18);
    ctx.fillStyle = '#38bdf8';
    ctx.font = '500 11px monospace';
    ctx.fillText('GSM · AA 84%', 178, 18);

    if (measuring) {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '600 14px Inter, sans-serif';
      ctx.fillText('INFLATING BLADDER...', 16, 62);
      ctx.fillStyle = '#00e5ff';
      ctx.font = '700 56px monospace';
      ctx.fillText(`${livePressure}`, 16, 126);
      ctx.fillStyle = '#64748b';
      ctx.font = '500 16px Inter, sans-serif';
      ctx.fillText('mmHg', 148, 126);
    } else {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '600 13px Inter, sans-serif';
      ctx.fillText(`TIER: ${tier}`, 16, 54);

      ctx.fillStyle = '#ffffff';
      ctx.font = '700 46px monospace';
      ctx.fillText(`${systolic}/${diastolic}`, 16, 108);

      ctx.fillStyle = '#38bdf8';
      ctx.font = '500 16px monospace';
      ctx.fillText(`PUL ${heartRate} bpm`, 16, 146);
    }
    screenTexture.needsUpdate = true;
  }

  $effect(() => {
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
    const w = container.clientWidth || 480;
    const h = container.clientHeight || 420;

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(34, w / h, 0.1, 100);
    camera.position.set(0, 0.55, 5.5);

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    container.appendChild(renderer.domElement);

    // Three-point studio lighting
    scene.add(new THREE.AmbientLight(0xffffff, 0.78));
    const keyLight = new THREE.DirectionalLight(0xffffff, 1.15);
    keyLight.position.set(3.5, 5.5, 4.5);
    scene.add(keyLight);
    const fillLight = new THREE.DirectionalLight(0xe0f2fe, 0.45);
    fillLight.position.set(-4, 1, 3);
    scene.add(fillLight);
    const rimLight = new THREE.DirectionalLight(0x00d8f6, 0.5);
    rimLight.position.set(-3, 3, -4);
    scene.add(rimLight);

    cuffGroup = new THREE.Group();
    cuffGroup.rotation.x = 0.14;
    scene.add(cuffGroup);

    // 1. Anatomical Upper-Arm Silhouette (tapered shoulder -> elbow)
    const armGeo = new THREE.CylinderGeometry(0.76, 0.62, 3.8, 48);
    const armMat = new THREE.MeshStandardMaterial({
      color: 0xe2e8f0,
      roughness: 0.7,
      metalness: 0.04,
    });
    const armMesh = new THREE.Mesh(armGeo, armMat);
    cuffGroup.add(armMesh);

    // 2. Oscillometric Upper-Arm Cuff Bladder (deep navy fabric)
    const cuffGeo = new THREE.CylinderGeometry(0.93, 0.87, 1.78, 56);
    const cuffMat = new THREE.MeshStandardMaterial({
      color: 0x0a2a4d,
      roughness: 0.6,
      metalness: 0.12,
    });
    cuffMesh = new THREE.Mesh(cuffGeo, cuffMat);
    cuffGroup.add(cuffMesh);

    // Velcro overlap flap & D-ring buckle on side
    const flapGeo = new THREE.BoxGeometry(0.14, 1.66, 0.42);
    const flapMat = new THREE.MeshStandardMaterial({ color: 0x071d36, roughness: 0.75 });
    const flapMesh = new THREE.Mesh(flapGeo, flapMat);
    flapMesh.position.set(-0.9, 0, 0.12);
    cuffMesh.add(flapMesh);

    const dRingMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.8, roughness: 0.25 });
    const dRing = new THREE.Mesh(new THREE.TorusGeometry(0.14, 0.025, 12, 24), dRingMat);
    dRing.position.set(-0.92, 0.55, 0.15);
    dRing.rotation.y = Math.PI / 2;
    cuffMesh.add(dRing);

    // Stitched cyan edge trims
    const trimMat = new THREE.MeshStandardMaterial({ color: 0x00b8e6, roughness: 0.35, metalness: 0.3 });
    const topTrim = new THREE.Mesh(new THREE.TorusGeometry(0.93, 0.02, 16, 56), trimMat);
    topTrim.rotation.x = Math.PI / 2;
    topTrim.position.y = 0.88;
    cuffMesh.add(topTrim);

    const botTrim = new THREE.Mesh(new THREE.TorusGeometry(0.87, 0.02, 16, 56), trimMat);
    botTrim.rotation.x = Math.PI / 2;
    botTrim.position.y = -0.88;
    cuffMesh.add(botTrim);

    // 3. Pneumatic Air Hose & Nozzle (connecting cuff bladder to control pod)
    const hoseCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.45, -0.58, 0.82),
      new THREE.Vector3(0.65, -0.78, 0.96),
      new THREE.Vector3(0.42, -0.62, 1.05),
      new THREE.Vector3(0.28, -0.42, 1.02),
    ]);
    const hoseGeo = new THREE.TubeGeometry(hoseCurve, 24, 0.036, 12, false);
    const hoseMat = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.5, metalness: 0.2 });
    cuffGroup.add(new THREE.Mesh(hoseGeo, hoseMat));

    // 4. Control Unit Enclosure (OLED + RGB LED + MEASURE & SOS buttons + SIM/AA bay)
    podGroup = new THREE.Group();
    podGroup.position.set(0, 0.02, 0.96);
    cuffGroup.add(podGroup);

    const podMat = new THREE.MeshStandardMaterial({ color: 0x131c2b, roughness: 0.35, metalness: 0.4 });
    const podBody = new THREE.Mesh(new THREE.BoxGeometry(1.22, 1.08, 0.24), podMat);
    podGroup.add(podBody);

    // Protected SIM slot & USB-C detail on right edge
    const slotMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.4, metalness: 0.6 });
    const simCover = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.28, 0.12), slotMat);
    simCover.position.set(0.61, 0.16, 0);
    podGroup.add(simCover);

    const usbPort = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.14, 0.07), slotMat);
    usbPort.position.set(0.61, -0.22, 0);
    podGroup.add(usbPort);

    // Dynamic OLED Screen
    screenCanvas = document.createElement('canvas');
    screenCanvas.width = 280;
    screenCanvas.height = 170;
    screenCtx = screenCanvas.getContext('2d');
    screenTexture = new THREE.CanvasTexture(screenCanvas);
    drawScreen();

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1.02, 0.62),
      new THREE.MeshBasicMaterial({ map: screenTexture })
    );
    screenMesh.position.set(0, 0.14, 0.125);
    podGroup.add(screenMesh);

    // RGB LED Indicator Strip
    ledMat = new THREE.MeshStandardMaterial({
      color: ledColor,
      emissive: ledColor,
      emissiveIntensity: 1.3,
      roughness: 0.2,
    });
    const ledBar = new THREE.Mesh(new THREE.BoxGeometry(1.02, 0.045, 0.03), ledMat);
    ledBar.position.set(0, -0.22, 0.12);
    podGroup.add(ledBar);

    // Two Tactile Physical Buttons: MEASURE (left, cyan) & SOS (right, crimson)
    const measureBtn = new THREE.Mesh(
      new THREE.BoxGeometry(0.46, 0.16, 0.05),
      new THREE.MeshStandardMaterial({ color: 0x00b8e6, roughness: 0.3, metalness: 0.2 })
    );
    measureBtn.position.set(-0.27, -0.38, 0.12);
    podGroup.add(measureBtn);

    const sosBtn = new THREE.Mesh(
      new THREE.BoxGeometry(0.46, 0.16, 0.05),
      new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.3, metalness: 0.2 })
    );
    sosBtn.position.set(0.27, -0.38, 0.12);
    podGroup.add(sosBtn);

    const onResize = () => {
      if (!container || !renderer) return;
      const nw = container.clientWidth || 480;
      const nh = container.clientHeight || 420;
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
        targetRotY += 0.002;
      }
      currentRotY += (targetRotY - currentRotY) * 0.1;
      cuffGroup.rotation.y = currentRotY;

      // Physical bladder inflation & arterial oscillation
      if (measuring) {
        const pulse = 1.045 + Math.sin(t * 4.5) * 0.025;
        cuffMesh.scale.set(pulse, 1, pulse);
      } else {
        cuffMesh.scale.x += (1 - cuffMesh.scale.x) * 0.12;
        cuffMesh.scale.z += (1 - cuffMesh.scale.z) * 0.12;
      }

      // Vibration motor micro-shake on Emergency / Beeping
      if (beeping && (tier === 'EMERGENCY' || tier === 'URGENT')) {
        podGroup.position.x = Math.sin(t * 28) * 0.015;
      } else {
        podGroup.position.x = 0;
      }

      ledMat.emissiveIntensity =
        tier === 'EMERGENCY' || tier === 'URGENT' || beeping
          ? 1.0 + Math.abs(Math.sin(t * 3.5)) * 1.4
          : 1.1;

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
    targetRotY += (e.clientX - prevX) * 0.012;
    prevX = e.clientX;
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
    <div class="hw-legend">
      {#if beepCaption}
        <span class="beep-note">{beepCaption}</span>
      {:else}
        <span>Buttons: <strong>Measure</strong> (cyan) · <strong>SOS</strong> (red) · Drag to rotate</span>
      {/if}
    </div>
  </div>
</div>

<style>
  .cuff-stage {
    background: radial-gradient(circle at 50% 42%, #ffffff 0%, #edf2f7 100%);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .canvas-wrap {
    width: 100%;
    height: 420px;
    cursor: grab;
    position: relative;
    touch-action: none;
  }
  .canvas-wrap:active { cursor: grabbing; }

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
    width: 120px;
    height: 120px;
    border-radius: 50%;
    border: 2px solid var(--ring-color);
    opacity: 0;
    animation: ripple 1.4s ease-out infinite;
  }
  .acoustic-rings span:nth-child(2) { animation-delay: 0.4s; }
  .acoustic-rings span:nth-child(3) { animation-delay: 0.8s; }

  @keyframes ripple {
    0% { transform: scale(0.7); opacity: 0.75; }
    100% { transform: scale(2.6); opacity: 0; }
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
  .dot { width: 8px; height: 8px; border-radius: 50%; }
  .hw-legend { font-size: 12px; color: var(--text-muted); }
  .beep-note { font-weight: 500; color: var(--text-primary); }
</style>
