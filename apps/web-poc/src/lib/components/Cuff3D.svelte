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
    onMeasure = () => {},
    onSos = () => {},
  } = $props();

  let container;
  let renderer, scene, camera, cuffGroup, cuffBandGroup, podGroup, ledMat, screenTexture, screenCtx, screenCanvas;
  let measureBtnMesh, sosBtnMesh;
  let animId;
  let isDragging = false;
  let dragDistance = 0;
  let prevX = 0;
  let prevY = 0;
  let targetRotY = -0.32;
  let currentRotY = -0.32;
  let targetRotX = 0.18;
  let currentRotX = 0.18;
  let hoveringButton = $state(false);

  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();

  function createFabricTexture(baseHex, lineAlpha) {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext('2d');
    ctx.fillStyle = baseHex;
    ctx.fillRect(0, 0, 128, 128);
    ctx.fillStyle = `rgba(255,255,255,${lineAlpha})`;
    for (let i = 0; i < 128; i += 4) {
      ctx.fillRect(i, 0, 1.5, 128);
      ctx.fillRect(0, i, 128, 1.5);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(8, 5);
    return tex;
  }

  function createRoundedRectShape(w, h, r) {
    const s = new THREE.Shape();
    const x = -w / 2;
    const y = -h / 2;
    s.moveTo(x + r, y);
    s.lineTo(x + w - r, y);
    s.quadraticCurveTo(x + w, y, x + w, y + r);
    s.lineTo(x + w, y + h - r);
    s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    s.lineTo(x + r, y + h);
    s.quadraticCurveTo(x, y + h, x, y + h - r);
    s.lineTo(x, y + r);
    s.quadraticCurveTo(x, y, x + r, y);
    return s;
  }

  function createButtonTexture(label, bgHex) {
    const c = document.createElement('canvas');
    c.width = 192;
    c.height = 72;
    const ctx = c.getContext('2d');
    ctx.fillStyle = bgHex;
    ctx.fillRect(0, 0, 192, 72);
    ctx.fillStyle = '#ffffff';
    ctx.font = '700 26px Inter, -apple-system, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, 96, 37);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  function drawScreen() {
    if (!screenCtx || !screenTexture) return;
    const ctx = screenCtx;
    const W = 512;
    const H = 320;

    // Deep OLED black
    ctx.fillStyle = '#060c16';
    ctx.fillRect(0, 0, W, H);

    // Top status strip
    ctx.fillStyle = '#0d1726';
    ctx.fillRect(0, 0, W, 52);
    ctx.fillStyle = ledColor;
    ctx.fillRect(0, 48, W, 4);

    ctx.fillStyle = '#94a3b8';
    ctx.font = '600 22px Inter, -apple-system, sans-serif';
    ctx.fillText('HemaFend', 24, 33);

    ctx.fillStyle = '#38bdf8';
    ctx.font = '500 18px monospace';
    ctx.fillText('GSM · AA 84%', 332, 33);

    if (measuring) {
      ctx.fillStyle = '#94a3b8';
      ctx.font = '600 24px Inter, -apple-system, sans-serif';
      ctx.fillText('INFLATING CUFF...', 28, 114);

      ctx.fillStyle = '#00e5ff';
      ctx.font = '700 104px monospace';
      ctx.fillText(`${livePressure}`, 28, 224);

      ctx.fillStyle = '#64748b';
      ctx.font = '500 28px Inter, -apple-system, sans-serif';
      ctx.fillText('mmHg', 260, 224);

      // Live pressure bar
      ctx.fillStyle = '#1e293b';
      ctx.fillRect(28, 260, W - 56, 16);
      const pct = Math.min(1, Math.max(0.05, livePressure / 210));
      ctx.fillStyle = '#00e5ff';
      ctx.fillRect(28, 260, (W - 56) * pct, 16);
    } else {
      ctx.fillStyle = ledColor;
      ctx.font = '700 22px Inter, -apple-system, sans-serif';
      ctx.fillText(tier, 28, 102);

      ctx.fillStyle = '#ffffff';
      ctx.font = '700 88px monospace';
      ctx.fillText(`${systolic}/${diastolic}`, 28, 196);

      ctx.fillStyle = '#38bdf8';
      ctx.font = '500 28px monospace';
      ctx.fillText(`PUL ${heartRate} bpm`, 28, 262);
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
    const h = container.clientHeight || 340;

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(32, w / h, 0.1, 100);
    camera.position.set(0, 0.85, 5.1);
    camera.lookAt(0, -0.05, 0);

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;
    container.appendChild(renderer.domElement);

    // Studio Lighting
    scene.add(new THREE.HemisphereLight(0xffffff, 0xcbd5e1, 0.85));

    const keyLight = new THREE.DirectionalLight(0xfffaf0, 1.45);
    keyLight.position.set(3.5, 5.5, 4.5);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.width = 1024;
    keyLight.shadow.mapSize.height = 1024;
    keyLight.shadow.radius = 5;
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xe0f2fe, 0.65);
    fillLight.position.set(-4, 2, 3);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x00d8f6, 0.55);
    rimLight.position.set(-2, 3, -4);
    scene.add(rimLight);

    // Soft studio shadow floor
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(14, 14),
      new THREE.ShadowMaterial({ opacity: 0.13 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -1.25;
    floor.receiveShadow = true;
    scene.add(floor);

    cuffGroup = new THREE.Group();
    scene.add(cuffGroup);

    // ========================================================
    // 1. COMPACT HOLLOW WOVEN WEARABLE CUFF BAND
    // ========================================================
    cuffBandGroup = new THREE.Group();
    cuffGroup.add(cuffBandGroup);

    // Outer woven navy nylon shell (open-ended hollow sleeve)
    const outerTex = createFabricTexture('#0b2545', 0.045);
    const outerBand = new THREE.Mesh(
      new THREE.CylinderGeometry(1.06, 1.01, 1.82, 64, 1, true),
      new THREE.MeshStandardMaterial({ map: outerTex, roughness: 0.72, metalness: 0.05, side: THREE.FrontSide })
    );
    outerBand.castShadow = true;
    outerBand.receiveShadow = true;
    cuffBandGroup.add(outerBand);

    // Inner breathable slate-charcoal lining
    const innerTex = createFabricTexture('#1e293b', 0.03);
    const innerBand = new THREE.Mesh(
      new THREE.CylinderGeometry(1.03, 0.98, 1.81, 64, 1, true),
      new THREE.MeshStandardMaterial({ map: innerTex, roughness: 0.85, side: THREE.BackSide })
    );
    cuffBandGroup.add(innerBand);

    // Cyan stitched edge trim rings (top & bottom)
    const trimMat = new THREE.MeshStandardMaterial({ color: 0x00b8e6, roughness: 0.35, metalness: 0.25 });
    const topTrim = new THREE.Mesh(new THREE.TorusGeometry(1.055, 0.022, 16, 64), trimMat);
    topTrim.rotation.x = Math.PI / 2;
    topTrim.position.y = 0.90;
    cuffBandGroup.add(topTrim);

    const botTrim = new THREE.Mesh(new THREE.TorusGeometry(1.005, 0.022, 16, 64), trimMat);
    botTrim.rotation.x = Math.PI / 2;
    botTrim.position.y = -0.90;
    cuffBandGroup.add(botTrim);

    // Velcro overlap flap + brushed stainless-steel D-ring
    const velcroFlap = new THREE.Mesh(
      new THREE.BoxGeometry(0.14, 1.72, 0.56),
      new THREE.MeshStandardMaterial({ color: 0x071a30, roughness: 0.85 })
    );
    velcroFlap.position.set(-1.02, 0, 0.14);
    velcroFlap.rotation.y = 0.14;
    velcroFlap.castShadow = true;
    cuffBandGroup.add(velcroFlap);

    const steelMat = new THREE.MeshStandardMaterial({ color: 0xd1d5db, metalness: 0.9, roughness: 0.2 });
    const dRing = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.026, 16, 32), steelMat);
    dRing.position.set(-1.06, 0.55, 0.16);
    dRing.rotation.y = Math.PI / 2;
    cuffBandGroup.add(dRing);

    const dRingBot = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.026, 16, 32), steelMat);
    dRingBot.position.set(-1.03, -0.55, 0.16);
    dRingBot.rotation.y = Math.PI / 2;
    cuffBandGroup.add(dRingBot);

    // ========================================================
    // 2. BEVELED ANODIZED CONTROL CORE (Withings BPM Connect Vibe)
    // ========================================================
    podGroup = new THREE.Group();
    podGroup.position.set(0, 0, 1.07);
    cuffGroup.add(podGroup);

    // Rounded beveled housing via ExtrudeGeometry
    const podShape = createRoundedRectShape(1.12, 1.48, 0.16);
    const podGeo = new THREE.ExtrudeGeometry(podShape, {
      depth: 0.2,
      bevelEnabled: true,
      bevelThickness: 0.035,
      bevelSize: 0.035,
      bevelSegments: 4,
    });
    podGeo.center();

    const podMat = new THREE.MeshPhysicalMaterial({
      color: 0x161f2e,
      roughness: 0.36,
      metalness: 0.3,
      clearcoat: 0.2,
    });
    const podBody = new THREE.Mesh(podGeo, podMat);
    podBody.castShadow = true;
    podGroup.add(podBody);

    // Metallic chamfered rim around faceplate
    const bezelShape = createRoundedRectShape(1.04, 1.40, 0.13);
    const bezelGeo = new THREE.ExtrudeGeometry(bezelShape, { depth: 0.02, bevelEnabled: false });
    bezelGeo.center();
    const bezelMesh = new THREE.Mesh(
      bezelGeo,
      new THREE.MeshStandardMaterial({ color: 0x2a364a, metalness: 0.6, roughness: 0.35 })
    );
    bezelMesh.position.z = 0.125;
    podGroup.add(bezelMesh);

    // Side SIM Card Tray (with pinhole) & USB-C Port
    const simTray = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.32, 0.09), steelMat);
    simTray.position.set(0.59, 0.22, 0);
    podGroup.add(simTray);

    const usbRim = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.16, 0.06), steelMat);
    usbRim.position.set(0.59, -0.32, 0);
    podGroup.add(usbRim);

    // High-DPI OLED CanvasTexture Screen
    screenCanvas = document.createElement('canvas');
    screenCanvas.width = 512;
    screenCanvas.height = 320;
    screenCtx = screenCanvas.getContext('2d');
    screenTexture = new THREE.CanvasTexture(screenCanvas);
    screenTexture.colorSpace = THREE.SRGBColorSpace;
    drawScreen();

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(0.92, 0.58),
      new THREE.MeshBasicMaterial({ map: screenTexture })
    );
    screenMesh.position.set(0, 0.28, 0.138);
    podGroup.add(screenMesh);

    // Glossy Gorilla Glass cover
    const glassCover = new THREE.Mesh(
      new THREE.PlaneGeometry(0.96, 0.62),
      new THREE.MeshPhysicalMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.08,
        roughness: 0.04,
        clearcoat: 1.0,
      })
    );
    glassCover.position.set(0, 0.28, 0.141);
    podGroup.add(glassCover);

    // Recessed RGB LED Indicator Bar
    ledMat = new THREE.MeshStandardMaterial({
      color: ledColor,
      emissive: ledColor,
      emissiveIntensity: 1.4,
      roughness: 0.2,
    });
    const ledBar = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.04, 0.02), ledMat);
    ledBar.position.set(0, -0.1, 0.135);
    podGroup.add(ledBar);

    // Tactile Interactive Buttons: MEASURE (Cyan) & SOS (Crimson)
    const measureGeo = new THREE.BoxGeometry(0.41, 0.17, 0.045);
    measureBtnMesh = new THREE.Mesh(
      measureGeo,
      new THREE.MeshStandardMaterial({ map: createButtonTexture('MEASURE', '#00a8cc'), roughness: 0.3, metalness: 0.15 })
    );
    measureBtnMesh.position.set(-0.23, -0.34, 0.145);
    podGroup.add(measureBtnMesh);

    const sosGeo = new THREE.BoxGeometry(0.41, 0.17, 0.045);
    sosBtnMesh = new THREE.Mesh(
      sosGeo,
      new THREE.MeshStandardMaterial({ map: createButtonTexture('SOS', '#dc2626'), roughness: 0.3, metalness: 0.15 })
    );
    sosBtnMesh.position.set(0.23, -0.34, 0.145);
    podGroup.add(sosBtnMesh);

    const onResize = () => {
      if (!container || !renderer) return;
      const nw = container.clientWidth || 480;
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
      currentRotX += (targetRotX - currentRotX) * 0.1;
      cuffGroup.rotation.y = currentRotY;
      cuffGroup.rotation.x = currentRotX;

      if (measuring) {
        const pulse = 1.045 + Math.sin(t * 4.5) * 0.025;
        cuffBandGroup.scale.set(pulse, 1, pulse);
      } else {
        cuffBandGroup.scale.x += (1 - cuffBandGroup.scale.x) * 0.12;
        cuffBandGroup.scale.z += (1 - cuffBandGroup.scale.z) * 0.12;
      }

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

  function updatePointer(e) {
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
  }

  function handlePointerDown(e) {
    isDragging = true;
    dragDistance = 0;
    prevX = e.clientX;
    prevY = e.clientY;
  }

  function handlePointerMove(e) {
    if (renderer && measureBtnMesh && sosBtnMesh) {
      updatePointer(e);
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects([measureBtnMesh, sosBtnMesh]);
      hoveringButton = hits.length > 0;
    }

    if (!isDragging) return;
    const dx = e.clientX - prevX;
    const dy = e.clientY - prevY;
    dragDistance += Math.abs(dx) + Math.abs(dy);
    targetRotY += dx * 0.012;
    targetRotX = Math.max(-0.35, Math.min(0.45, targetRotX + dy * 0.008));
    prevX = e.clientX;
    prevY = e.clientY;
  }

  function handlePointerUp(e) {
    if (isDragging && dragDistance < 6 && renderer && measureBtnMesh && sosBtnMesh) {
      updatePointer(e);
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects([measureBtnMesh, sosBtnMesh]);
      if (hits.length > 0) {
        if (hits[0].object === measureBtnMesh) onMeasure();
        if (hits[0].object === sosBtnMesh) onSos();
      }
    }
    isDragging = false;
  }
</script>

<div class="cuff-stage">
  <div
    class="canvas-wrap"
    class:pointer-btn={hoveringButton}
    bind:this={container}
    onpointerdown={handlePointerDown}
    onpointermove={handlePointerMove}
    onpointerup={handlePointerUp}
    onpointerleave={() => (isDragging = false)}
    role="img"
    aria-label="Interactive 3D HemaFend Wearable Cuff"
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
        <span>Drag to rotate · Click <strong>Measure</strong> or <strong>SOS</strong> on the 3D cuff</span>
      {/if}
    </div>
  </div>
</div>

<style>
  .cuff-stage {
    background: radial-gradient(circle at 50% 42%, #ffffff 0%, #e9eef4 100%);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .canvas-wrap {
    width: 100%;
    height: 336px;
    cursor: grab;
    position: relative;
    touch-action: none;
  }
  .canvas-wrap:active { cursor: grabbing; }
  .canvas-wrap.pointer-btn { cursor: pointer; }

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
