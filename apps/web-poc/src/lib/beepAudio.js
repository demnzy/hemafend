/**
 * Web Audio API synthesizer for RPT cuff beep codes.
 * Runs natively in any browser with zero external audio files.
 */

let audioCtx = null;

function getContext() {
  if (typeof window === 'undefined') return null;
  if (!audioCtx) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (Ctx) audioCtx = new Ctx();
  }
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume();
  }
  return audioCtx;
}

function tone(ctx, freq, startOffset, durationMs) {
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = 'sine';
  osc.frequency.value = freq;

  const t0 = ctx.currentTime + startOffset;
  const dur = durationMs / 1000;
  gain.gain.setValueAtTime(0.001, t0);
  gain.gain.exponentialRampToValueAtTime(0.18, t0 + 0.015);
  gain.gain.exponentialRampToValueAtTime(0.001, t0 + dur);

  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(t0);
  osc.stop(t0 + dur + 0.02);
}

export function playBeepPattern(pattern, muted = false) {
  if (muted) return;
  const ctx = getContext();
  if (!ctx) return;

  switch (pattern) {
    case 'NORMAL':
      tone(ctx, 820, 0, 140);
      break;
    case 'LOW_BP':
      tone(ctx, 640, 0, 180);
      tone(ctx, 640, 0.28, 180);
      break;
    case 'ADVISORY':
      tone(ctx, 1000, 0, 160);
      tone(ctx, 1000, 0.25, 160);
      break;
    case 'URGENT':
      tone(ctx, 1400, 0, 220);
      tone(ctx, 1400, 0.32, 220);
      tone(ctx, 1400, 0.64, 220);
      break;
    case 'EMERGENCY':
      // Long-short-long SOS pattern
      tone(ctx, 2000, 0, 380);
      tone(ctx, 2000, 0.48, 140);
      tone(ctx, 2000, 0.72, 380);
      break;
    case 'ACK':
      // 2 rising tones
      tone(ctx, 880, 0, 140);
      tone(ctx, 1320, 0.18, 200);
      break;
    case 'NOT_SENT':
      // 5 short beeps
      for (let i = 0; i < 5; i++) {
        tone(ctx, 1800, i * 0.18, 90);
      }
      break;
    case 'BAD_FIT':
      // 1 long low beep
      tone(ctx, 400, 0, 520);
      break;
    default:
      tone(ctx, 820, 0, 140);
  }
}
