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
  let renderer, scene, camera, armRoot, cuffMesh, podGroup, ledMat, screenTexture, screenCtx, screenCanvas;
  let animId;
  let isDragging = false;
  let prevX = 0;
  let targetRotY = -0.55;
  let currentRotY = -0.55;

  function createFabricTexture() {
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext('2d');
    ctx.fillStyle = '#0c284a';
    ctx.fillRect(0, 0, 128, 128);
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
    camera = new THREE.PerspectiveCamera(35, w / h, 0.1, 100);
    camera.position.set(0.2, 1.15, 6.4);
    camera.lookAt(0, -0.1, 0);

    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(w, h);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.08;
    container.appendChild(renderer.domElement);

    // 3-Point Studio Lighting
    scene.add(new THREE.HemisphereLight(0xf8fafc, 0xcbd5e1, 0.8));

    const keyLight = new THREE.DirectionalLight(0xfff7ed, 1.35);
    keyLight.position.set(3.5, 5.5, 4.5);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.width = 1024;
    keyLight.shadow.mapSize.height = 1024;
    keyLight.shadow.radius = 4;
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xe0f2fe, 0.55);
    fillLight.position.set(-4, 2, 3);
    scene.add(fillLight);

    const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.4);
    rimLight.position.set(-2.5, 3, -4);
    scene.add(rimLight);

    // Ground plane receiving contact shadows
    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(18, 18),
      new THREE.ShadowMaterial({ opacity: 0.14 })
    );
    floor.rotation.x = -Math.PI / 2;
    floor.position.y = -1.38;
    floor.receiveShadow = true;
    scene.add(floor);

    armRoot = new THREE.Group();
    scene.add(armRoot);

    const skinMat = new THREE.MeshPhysicalMaterial({
      color: 0x8d5837,
      roughness: 0.56,
      metalness: 0.02,
      clearcoat: 0.08,
      clearcoatRoughness: 0.65,
    });

    // ========================================================
    // 1. REALISTIC BENT HUMAN ARM (Shoulder -> Upper Arm -> Elbow -> Forearm -> Hand)
    // ========================================================
    const upperArmGroup = new THREE.Group();
    upperArmGroup.position.set(-0.6, 0.3, 0);
    upperArmGroup.rotation.z = 0.18; // Slight natural lean
    armRoot.add(upperArmGroup);

    // Rounded Shoulder / Deltoid Cap
    const shoulder = new THREE.Mesh(new THREE.SphereGeometry(0.62, 32, 24), skinMat);
    shoulder.position.y = 1.25;
    shoulder.scale.set(1.05, 1.1, 0.98);
    shoulder.castShadow = true;
    upperArmGroup.add(shoulder);

    // Upper Arm (bicep taper)
    const upperArm = new THREE.Mesh(new THREE.CylinderGeometry(0.58, 0.48, 2.2, 40), skinMat);
    upperArm.position.y = 0.15;
    upperArm.castShadow = true;
    upperArm.receiveShadow = true;
    upperArmGroup.add(upperArm);

    // Elbow Joint (smooth sphere at bottom of upper arm)
    const elbow = new THREE.Mesh(new THREE.SphereGeometry(0.49, 32, 24), skinMat);
    elbow.position.y = -0.95;
    elbow.castShadow = true;
    upperArmGroup.add(elbow);

    // Forearm extending forward-right (resting on table)
    const forearmGroup = new THREE.Group();
    forearmGroup.position.set(0, -0.95, 0);
    forearmGroup.rotation.z = -1.38; // Bent ~80 deg at elbow
    upperArmGroup.add(forearmGroup);

    const forearm = new THREE.Mesh(new THREE.CylinderGeometry(0.46, 0.31, 2.1, 36), skinMat);
    forearm.position.y = -1.05;
    forearm.castShadow = true;
    forearm.receiveShadow = true;
    forearmGroup.add(forearm);

    // Wrist & Hand (Palm + 4 Fingers + Thumb)
    const wrist = new THREE.Mesh(new THREE.SphereGeometry(0.31, 24, 20), skinMat);
    wrist.position.y = -2.1;
    wrist.castShadow = true;
    forearmGroup.add(wrist);

    const palm = new THREE.Mesh(new THREE.BoxGeometry(0.52, 0.62, 0.24), skinMat);
    palm.position.set(0, -2.42, 0);
    palm.castShadow = true;
    forearmGroup.add(palm);

    // Fingers
    [-0.18, -0.06, 0.06, 0.18].forEach((fx, i) => {
      const len = i === 1 || i === 2 ? 0.44 : 0.36;
      const finger = new THREE.Mesh(new THREE.CapsuleGeometry(0.052, len, 8, 12), skinMat);
      finger.position.set(fx, -2.85 - len * 0.25, 0.03);
      finger.rotation.x = 0.22; // Relaxed curl
      finger.castShadow = true;
      forearmGroup.add(finger);
    });

    // Thumb
    const thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.058, 0.3, 8, 12), skinMat);
    thumb.position.set(0.3, -2.46, 0.08);
    thumb.rotation.z = 0.55;
    thumb.rotation.x = 0.2;
    thumb.castShadow = true;
    forearmGroup.add(thumb);

    // ========================================================
    // 2. WOVEN NYLON CUFF WRAPPED ON UPPER ARM
    // ========================================================
    const fabricTex = createFabricTexture();
    const cuffGeo = new THREE.CylinderGeometry(0.66, 0.61, 1.28, 48);
    const cuffMat = new THREE.MeshStandardMaterial({
      map: fabricTex,
      roughness: 0.72,
      metalness: 0.05,
    });
    cuffMesh = new THREE.Mesh(cuffGeo, cuffMat);
    cuffMesh.position.y = 0.2;
    cuffMesh.castShadow = true;
    cuffMesh.receiveShadow = true;
    upperArmGroup.add(cuffMesh);

    // Velcro strap + brushed steel D-ring
    const strapMesh = new THREE.Mesh(
      new THREE.BoxGeometry(0.12, 1.2, 0.32),
      new THREE.MeshStandardMaterial({ color: 0x071a30, roughness: 0.85 })
    );
    strapMesh.position.set(-0.63, 0, 0.1);
    cuffMesh.add(strapMesh);

    const steelMat = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.88, roughness: 0.22 });
    const dRing = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.02, 12, 24), steelMat);
    dRing.position.set(-0.66, 0.36, 0.12);
    dRing.rotation.y = Math.PI / 2;
    cuffMesh.add(dRing);

    // Cyan stitched borders
    const trimMat = new THREE.MeshStandardMaterial({ color: 0x00a8cc, roughness: 0.4, metalness: 0.2 });
    const topTrim = new THREE.Mesh(new THREE.TorusGeometry(0.66, 0.015, 14, 48), trimMat);
    topTrim.rotation.x = Math.PI / 2;
    topTrim.position.y = 0.63;
    cuffMesh.add(topTrim);

    const botTrim = new THREE.Mesh(new THREE.TorusGeometry(0.61, 0.015, 14, 48), trimMat);
    botTrim.rotation.x = Math.PI / 2;
    botTrim.position.y = -0.63;
    cuffMesh.add(botTrim);

    // Pneumatic Silicone Air Hose
    const hoseCurve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.32, -0.35, 0.56),
      new THREE.Vector3(0.48, -0.52, 0.68),
      new THREE.Vector3(0.32, -0.44, 0.78),
      new THREE.Vector3(0.2, -0.26, 0.74),
    ]);
    const hoseMesh = new THREE.Mesh(
      new THREE.TubeGeometry(hoseCurve, 24, 0.028, 12, false),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.45 })
    );
    hoseMesh.castShadow = true;
    upperArmGroup.add(hoseMesh);

    // ========================================================
    // 3. CONTROL POD (Glass OLED + LED + Labeled Buttons)
    // ========================================================
    podGroup = new THREE.Group();
    podGroup.position.set(0, 0.2, 0.69);
    upperArmGroup.add(podGroup);

    const podBody = new THREE.Mesh(
      new THREE.BoxGeometry(0.92, 0.82, 0.18),
      new THREE.MeshPhysicalMaterial({ color: 0x151e2e, roughness: 0.38, metalness: 0.25, clearcoat: 0.15 })
    );
    podBody.castShadow = true;
    podGroup.add(podBody);

    const simCover = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.22, 0.09), steelMat);
    simCover.position.set(0.46, 0.12, 0);
    podGroup.add(simCover);

    const usbPort = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.11, 0.05), steelMat);
    usbPort.position.set(0.46, -0.16, 0);
    podGroup.add(usbPort);

    screenCanvas = document.createElement('canvas');
    screenCanvas.width = 280;
    screenCanvas.height = 170;
    screenCtx = screenCanvas.getContext('2d');
    screenTexture = new THREE.CanvasTexture(screenCanvas);
    drawScreen();

    const screenMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(0.78, 0.47),
      new THREE.MeshBasicMaterial({ map: screenTexture })
    );
    screenMesh.position.set(0, 0.11, 0.094);
    podGroup.add(screenMesh);

    const glassCover = new THREE.Mesh(
      new THREE.PlaneGeometry(0.81, 0.5),
      new THREE.MeshPhysicalMaterial({ color: 0xffffff, transparent: true, opacity: 0.08, roughness: 0.05, clearcoat: 1.0 })
    );
    glassCover.position.set(0, 0.11, 0.097);
    podGroup.add(glassCover);

    ledMat = new THREE.MeshStandardMaterial({ color: ledColor, emissive: ledColor, emissiveIntensity: 1.3, roughness: 0.2 });
    const ledBar = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.032, 0.02), ledMat);
    ledBar.position.set(0, -0.16, 0.092);
    podGroup.add(ledBar);

    const measureBtn = new THREE.Mesh(
      new THREE.BoxGeometry(0.35, 0.13, 0.04),
      new THREE.MeshStandardMaterial({ map: createButtonLabelTexture('MEASURE', '#00a8cc'), roughness: 0.35 })
    );
    measureBtn.position.set(-0.2, -0.29, 0.09);
    podGroup.add(measureBtn);

    const sosBtn = new THREE.Mesh(
      new THREE.BoxGeometry(0.35, 0.13, 0.04),
      new THREE.MeshStandardMaterial({ map: createButtonLabelTexture('SOS', '#dc2626'), roughness: 0.35 })
    );
    sosBtn.position.set(0.2, -0.29, 0.09);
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
        targetRotY += 0.0018;
      }
      currentRotY += (targetRotY - currentRotY) * 0.1;
      armRoot.rotation.y = currentRotY;

      if (measuring) {
        const pulse = 1.045 + Math.sin(t * 4.5) * 0.025;
        cuffMesh.scale.set(pulse, 1, pulse);
      } else {
        cuffMesh.scale.x += (1 - cuffMesh.scale.x) * 0.12;
        cuffMesh.scale.z += (1 - cuffMesh.scale.z) * 0.12;
      }

      if (beeping && (tier === 'EMERGENCY' || tier === 'URGENT')) {
        podGroup.position.x = Math.sin(t * 28) * 0.012;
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
        <span>Drag to rotate · Buttons: <strong>Measure</strong> &amp; <strong>SOS</strong></span>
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
