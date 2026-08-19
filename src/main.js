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
});

els.connectBtn.addEventListener('click', async () => {
  const type = els.sourceSelect.value;
  try {
    setStatus('Requesting audio permission…');
    els.connectBtn.disabled = true;
    await engine.connect(type, type === 'mic' ? els.micSelect.value : undefined);
    if (type === 'mic') await refreshMicList();
    setStatus(
      type === 'mic'
        ? 'Listening to microphone.'
        : 'Listening to shared system/tab audio.'
    );
    els.disconnectBtn.disabled = false;
    els.panel.classList.add('collapsed');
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

function loop() {
  const frame = engine.update();
  renderer.render(frame);

  els.levelBar.style.width = `${frame.level * 100}%`;
  els.bassBar.style.width = `${frame.bass * 100}%`;
  els.midBar.style.width = `${frame.mid * 100}%`;
  els.trebleBar.style.width = `${frame.treble * 100}%`;
  els.bpm.textContent = frame.bpm > 0 ? Math.round(frame.bpm) : '--';

  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
