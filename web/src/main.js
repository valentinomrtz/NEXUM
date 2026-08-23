import { AudioEngine } from './audio-engine.js';
import { VisualRenderer } from './visuals.js';

const canvas = document.getElementById('canvas');
const renderer = new VisualRenderer(canvas);
const engine = new AudioEngine();

const els = {
  sourceSelect: document.getElementById('sourceSelect'),
  micSelect: document.getElementById('micSelect'),
  connectBtn: document.getElementById('connectBtn'),
  disconnectBtn: document.getElementById('disconnectBtn'),
  fullscreenBtn: document.getElementById('fullscreenBtn'),
  modeButtons: Array.from(document.querySelectorAll('[data-mode]')),
  status: document.getElementById('status'),
  bpm: document.getElementById('bpmValue'),
  levelBar: document.getElementById('levelBar'),
  bassBar: document.getElementById('bassBar'),
  midBar: document.getElementById('midBar'),
  trebleBar: document.getElementById('trebleBar'),
  panel: document.getElementById('panel'),
};

function setStatus(text, isError = false) {
  els.status.textContent = text;
  els.status.classList.toggle('error', isError);
}

const STORAGE_KEY = 'vj-visuals-prefs';
function loadPrefs() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {};
  } catch {
    return {};
  }
}
function savePrefs(patch) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...loadPrefs(), ...patch }));
  } catch {}
}

const prefs = loadPrefs();
if (prefs.source) {
  els.sourceSelect.value = prefs.source;
  els.micSelect.hidden = prefs.source !== 'mic';
}
if (prefs.mode) {
  els.modeButtons.forEach((b) => b.classList.toggle('active', b.dataset.mode === prefs.mode));
  renderer.setMode(prefs.mode);
}

async function refreshMicList() {
  const devices = await AudioEngine.listMicDevices();
  els.micSelect.innerHTML = '';
  devices.forEach((d, i) => {
    const opt = document.createElement('option');
    opt.value = d.deviceId;
    opt.textContent = d.label || `Microphone ${i + 1}`;
    els.micSelect.appendChild(opt);
  });
  els.micSelect.disabled = devices.length === 0;
}

els.sourceSelect.addEventListener('change', () => {
  els.micSelect.hidden = els.sourceSelect.value !== 'mic';
  savePrefs({ source: els.sourceSelect.value });
});

function onLiveDisconnect() {
  els.disconnectBtn.disabled = true;
  setStatus('Disconnected (audio sharing stopped).');
}

els.connectBtn.addEventListener('click', async () => {
  const type = els.sourceSelect.value;
  try {
    setStatus('Requesting audio permission…');
    els.connectBtn.disabled = true;
    await engine.connect(type, type === 'mic' ? els.micSelect.value : undefined);
    if (type === 'mic') await refreshMicList();
    savePrefs({ source: type });
    setStatus(
      type === 'mic'
        ? 'Listening to microphone.'
        : 'Listening to shared system/tab audio.'
    );
    els.disconnectBtn.disabled = false;
    els.panel.classList.add('collapsed');
    // If the user stops sharing from the browser's own UI, reflect it here.
    engine.stream?.getAudioTracks()[0]?.addEventListener('ended', onLiveDisconnect, { once: true });
  } catch (err) {
    console.error(err);
    setStatus(err.message || 'Could not connect to audio source.', true);
  } finally {
    els.connectBtn.disabled = false;
  }
});

els.disconnectBtn.addEventListener('click', async () => {
  await engine.disconnect();
  els.disconnectBtn.disabled = true;
  setStatus('Disconnected.');
});

els.fullscreenBtn.addEventListener('click', () => {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen();
  else document.exitFullscreen();
});

els.modeButtons.forEach((btn) => {
  btn.addEventListener('click', () => {
    els.modeButtons.forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
    renderer.setMode(btn.dataset.mode);
    savePrefs({ mode: btn.dataset.mode });
  });
});

window.addEventListener('keydown', (e) => {
  if (e.key === 'f') els.fullscreenBtn.click();
  if (e.key === 'h') els.panel.classList.toggle('collapsed');
  if (e.key === '1') els.modeButtons[0]?.click();
  if (e.key === '2') els.modeButtons[1]?.click();
  if (e.key === '3') els.modeButtons[2]?.click();
});

navigator.mediaDevices?.addEventListener?.('devicechange', refreshMicList);
refreshMicList();

/** Gentle synthetic "breathing" so the canvas isn't dead black before connecting. */
const idleFreq = new Uint8Array(128);
function idleFrame(t) {
  const breathe = (Math.sin(t / 1400) + 1) / 2; // 0..1
  const v = 0.06 + breathe * 0.05;
  for (let i = 0; i < idleFreq.length; i++) {
    idleFreq[i] = Math.max(0, 18 + Math.sin(t / 900 + i * 0.4) * 14);
  }
  return { level: v, bass: v * 0.8, mid: v * 0.6, treble: v * 0.4, beat: false, bpm: 0, freq: idleFreq, wave: null };
}

function loop(t) {
  const frame = engine.isConnected ? engine.update() : idleFrame(t);
  renderer.render(frame);

  els.levelBar.style.width = `${frame.level * 100}%`;
  els.bassBar.style.width = `${frame.bass * 100}%`;
  els.midBar.style.width = `${frame.mid * 100}%`;
  els.trebleBar.style.width = `${frame.treble * 100}%`;
  els.bpm.textContent = frame.bpm > 0 ? Math.round(frame.bpm) : '--';

  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
