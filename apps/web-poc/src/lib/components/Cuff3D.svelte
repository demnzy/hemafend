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
  let targetRotY = -0.35;
  let currentRotY = -0.35;

  function createFabricTexture() {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#0c284a';
    ctx.fillRect(0, 0, 128, 128);
    // Subtle woven nylon crosshatch
    ctx.fillStyle = 'rgba(255,255,255,0.04)';
    for (let i = 0; i < 128; i += 4) {
      ctx.fillRect(i, 0, 2, 128);
      ctx.fillRect(0, i, 128, 2);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(6, 4);
    return tex;
  }

  function createButtonLabelTexture(text, bg, fg = '#ffffff') {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 48;
    const ctx = c.getContext('2d');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, 128, 48);
    ctx.fillStyle = fg;
    ctx.font = '700 20px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, 64, 25);
    return new THREE.CanvasTexture(c);
  }

  function drawScreen() {
    if (!screenCtx || !screenTexture) return;
    const ctx = screenCtx;
    ctx.fillStyle = '#060d18';
    ctx.fillRect(0, 0, 280, 170);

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
      ctx.fillText('INFLATING CUFF...', 16, 62);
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
    const h = container.clientHeight || 330;

    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(34, w / h, 0.1, 100);
    camera.position.set(0, 0.75, 5.4);

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.08;
    container.appendChild(renderer.domElement);

    // Warm/Cool Studio 3-Point Lighting
    const hemi = new THREE.HemisphereLight(0xf8fafc, 0xcbd5e1, 0.75);
    scene.add(hemi);

    const keyLight = new THREE.DirectionalLight(0xfff7ed, 1.35);
    keyLight.position.set(3.2, 5.2, 4.2);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.width = 1024;
    keyLight.shadow.mapSize.height = 1024;
    keyLight.shadow.radius = 4;
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xe0f2fe, 0.55);
    fillLight.position.set(-4, 2, 3);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.45);
    rimLight.position.set(-2.5, 3, -4);
    scene.add(rimLight);

    // Ground plane receiving soft contact shadows
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(16, 16),
      new THREE.ShadowMaterial({ opacity: 0.14 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -1.95;
    floor.receiveShadow = true;
    scene.add(floor);

    cuffGroup = new THREE.Group();
    cuffGroup.rotation.x = 0.16;
    scene.add(cuffGroup);

    // 1. Anatomical Human Upper Arm + Forearm Contour (LatheGeometry with natural warm skin tone)
    const armProfile = [
      new THREE.Vector2(0.0, -1.9),
      new THREE.Vector2(0.52, -1.85), // forearm wrist side
      new THREE.Vector2(0.60, -1.3),  // forearm mid
      new THREE.Vector2(0.64, -0.85), // elbow taper
      new THREE.Vector2(0.75, -0.3),  // lower bicep
      new THREE.Vector2(0.81, 0.25),  // bicep peak
      new THREE.Vector2(0.79, 0.95),  // upper bicep
      new THREE.Vector2(0.84, 1.55),  // deltoid/shoulder
      new THREE.Vector2(0.78, 1.85),
      new THREE.Vector2(0.0, 1.9),
    ];
    const armGeo = new THREE.LatheGeometry(armProfile, 48);
    const skinMat = new THREE.MeshPhysicalMaterial({
      color: 0x8d5837, // Natural warm skin tone
      roughness: 0.56,
      metalness: 0.02,
      clearcoat: 0.08,
      clearcoatRoughness: 0.65,
    });
    const armMesh = new THREE.Mesh(armGeo, skinMat);
    armMesh.castShadow = true;
    armMesh.receiveShadow = true;
    cuffGroup.add(armMesh);

    // 2. Woven Nylon Oscillometric Cuff Bladder
    const fabricTex = createFabricTexture();
    const cuffGeo = new THREE.CylinderGeometry(0.92, 0.86, 1.72, 56);
    const cuffMat = new THREE.MeshStandardMaterial({
      map: fabricTex,
      roughness: 0.72,
      metalness: 0.05,
    });
    cuffMesh = new THREE.Mesh(cuffGeo, cuffMat);
    cuffMesh.position.y = 0.08;
    cuffMesh.castShadow = true;
    cuffMesh.receiveShadow = true;
    cuffGroup.add(cuffMesh);

    // Velcro wrap strap & brushed steel D-ring
    const strapMat = new THREE.MeshStandardMaterial({ color: 0x071a30, roughness: 0.85 });
    const strapMesh = new THREE.Mesh(new THREE.BoxGeometry(0.16, 1.62, 0.44), strapMat);
    strapMesh.position.set(-0.88, 0, 0.14);
    strapMesh.castShadow = true;
    cuffMesh.add(strapMesh);

    const steelMat = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.88, roughness: 0.22 });
    const dRing = new THREE.Mesh(new THREE.TorusGeometry(0.14, 0.026, 14, 28), steelMat);
    dRing.position.set(-0.91, 0.52, 0.16);
    dRing.rotation.y = Math.PI / 2;
    cuffMesh.add(dRing);

    // Stitched cyan trim borders
    const trimMat = new THREE.MeshStandardMaterial({ color: 0x00a8cc, roughness: 0.4, metalness: 0.2 });
    const topTrim = new THREE.Mesh(new THREE.TorusGeometry(0.92, 0.018, 16, 56), trimMat);
    topTrim.rotation.x = Math.PI / 2;
    topTrim.position.y = 0.85;
    cuffMesh.add(topTrim);

    const botTrim = new THREE.Mesh(new THREE.TorusGeometry(0.86, 0.018, 16, 56), trimMat);
    botTrim.rotation.x = Math.PI / 2;
    botTrim.position.y = -0.85;
    cuffMesh.add(botTrim);

    // 3. Pneumatic Silicone Air Hose + Metal Ferrule
    const hoseCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.46, -0.5, 0.8),
      new THREE.Vector3(0.68, -0.74, 0.96),
      new THREE.Vector3(0.44, -0.62, 1.07),
      new THREE.Vector3(0.28, -0.4, 1.02),
    ]);
    const hoseMesh = new THREE.Mesh(
      new THREE.TubeGeometry(hoseCurve, 28, 0.036, 14, false),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.45, metalness: 0.1 })
    );
    hoseMesh.castShadow = true;
    cuffGroup.add(hoseMesh);

    // 4. Beveled Control Pod Enclosure (Glass OLED + LED + Labeled Buttons + SIM/USB-C)
    podGroup = new THREE.Group();
    podGroup.position.set(0, 0.08, 0.95);
    cuffGroup.add(podGroup);

    const podMat = new THREE.MeshPhysicalMaterial({
      color: 0x151e2e,
      roughness: 0.38,
      metalness: 0.25,
      clearcoat: 0.15,
    });
    const podBody = new THREE.Mesh(new THREE.BoxGeometry(1.24, 1.1, 0.24), podMat);
    podBody.castShadow = true;
    podGroup.add(podBody);

    // SIM slot & USB-C port on side
    const simCover = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.28, 0.12), steelMat);
    simCover.position.set(0.62, 0.16, 0);
    podGroup.add(simCover);

    const usbPort = new THREE.Mesh(new THREE.BoxGeometry(0.03, 0.14, 0.07), steelMat);
    usbPort.position.set(0.62, -0.22, 0);
    podGroup.add(usbPort);

    // Dynamic OLED Screen + Glossy Glass Cover
    screenCanvas = document.createElement('canvas');
    screenCanvas.width = 280;
    screenCanvas.height = 170;
    screenCtx = screenCanvas.getContext('2d');
    screenTexture = new THREE.CanvasTexture(screenCanvas);
    drawScreen();

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(1.04, 0.63),
      new THREE.MeshBasicMaterial({ map: screenTexture })
    );
    screenMesh.position.set(0, 0.15, 0.123);
    podGroup.add(screenMesh);

    const glassCover = new THREE.Mesh(
      new THREE.PlaneGeometry(1.08, 0.67),
      new THREE.MeshPhysicalMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.08,
        roughness: 0.05,
        clearcoat: 1.0,
      })
    );
    glassCover.position.set(0, 0.15, 0.126);
    podGroup.add(glassCover);

    // RGB LED Indicator Strip
    ledMat = new THREE.MeshStandardMaterial({
      color: ledColor,
      emissive: ledColor,
      emissiveIntensity: 1.3,
      roughness: 0.2,
    });
    const ledBar = new THREE.Mesh(new THREE.BoxGeometry(1.04, 0.042, 0.025), ledMat);
    ledBar.position.set(0, -0.22, 0.122);
    podGroup.add(ledBar);

    // Labeled Tactile Buttons: MEASURE & SOS
    const measureTex = createButtonLabelTexture('MEASURE', '#00a8cc', '#ffffff');
    const measureBtn = new THREE.Mesh(
      new THREE.BoxGeometry(0.47, 0.17, 0.05),
      new THREE.MeshStandardMaterial({ map: measureTex, roughness: 0.35 })
    );
    measureBtn.position.set(-0.27, -0.39, 0.12);
    podGroup.add(measureBtn);

    const sosTex = createButtonLabelTexture('SOS', '#dc2626', '#ffffff');
    const sosBtn = new THREE.Mesh(
      new THREE.BoxGeometry(0.47, 0.17, 0.05),
      new THREE.MeshStandardMaterial({ map: sosTex, roughness: 0.35 })
    );
    sosBtn.position.set(0.27, -0.39, 0.12);
    podGroup.add(sosBtn);

    const onResize = () => {
      if (!container || !renderer) return;
      const nw = container.clientWidth || 480;
      const nh = container.clientHeight || 330;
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
        targetRotY += 0.0022;
      }
      currentRotY += (targetRotY - currentRotY) * 0.1;
      cuffGroup.rotation.y = currentRotY;

      if (measuring) {
        const pulse = 1.045 + Math.sin(t * 4.5) * 0.025;
        cuffMesh.scale.set(pulse, 1, pulse);
      } else {
        cuffMesh.scale.x += (1 - cuffMesh.scale.x) * 0.12;
        cuffMesh.scale.z += (1 - cuffMesh.scale.z) * 0.12;
      }

      if (beeping && (tier === 'EMERGENCY' || tier === 'URGENT')) {
        podGroup.position.x = Math.sin(t * 28) * 0.014;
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
        <span>Drag to rotate · Physical buttons: <strong>Measure</strong> &amp; <strong>SOS</strong></span>
      {/if}
    </div>
  </div>
</div>

<style>
  .cuff-stage {
    background: linear-gradient(180deg, #f8fafc 0%, #e2e8f0 100%);
    border: 1px solid var(--border-hairline);
    border-radius: var(--radius-lg);
    overflow: hidden;
    display: flex;
    flex-direction: column;
  }
  .canvas-wrap {
    width: 100%;
    height: 330px;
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
