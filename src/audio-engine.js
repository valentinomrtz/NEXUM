// Captures real-time audio (microphone or system/tab audio) and exposes
// per-frame level, band energies (bass/mid/treble), beat detection and BPM.

export class AudioEngine {
  constructor() {
    this.ctx = null;
    this.stream = null;
    this.source = null;
    this.analyser = null;
    this.fluxAnalyser = null;
    this.freqData = null;
    this.fluxData = null;
    this.waveData = null;

    this.sourceType = null; // 'mic' | 'system'

    // Smoothed output values (0..1)
    this.level = 0;
    this.bass = 0;
    this.mid = 0;
    this.treble = 0;

    // Beat / BPM detection state
    this._bassHistory = [];
    this._historyLen = 43; // ~ 0.7s of rAF frames
    this._lastBeatAt = 0;
    this._refractoryMs = 220; // caps detection at ~270 BPM
    this._beatTimestamps = [];
    this.bpm = 0;
    this.justBeat = false;
  }

  /** Lists available microphone input devices (labels only populated after permission granted). */
  static async listMicDevices() {
    if (!navigator.mediaDevices?.enumerateDevices) return [];
    const devices = await navigator.mediaDevices.enumerateDevices();
    return devices.filter((d) => d.kind === 'audioinput');
  }

  /**
   * Connects to an audio source.
   * @param {'mic'|'system'} type
   * @param {string|undefined} deviceId - only used for 'mic'
   */
  async connect(type, deviceId) {
    await this.disconnect();

    const constraints = {
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: false,
    };

    if (type === 'mic') {
      if (deviceId) constraints.deviceId = { exact: deviceId };
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: constraints,
        video: false,
      });
    } else if (type === 'system') {
      if (!navigator.mediaDevices?.getDisplayMedia) {
        throw new Error('This browser does not support system/tab audio capture.');
      }
      // Chrome requires video:true to be allowed to request audio here; we
      // immediately drop the video track and keep only the audio track.
      // The user must tick "Share tab/system audio" in the picker dialog.
      const display = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: constraints,
      });
      display.getVideoTracks().forEach((t) => t.stop());
      const audioTracks = display.getAudioTracks();
      if (audioTracks.length === 0) {
        display.getTracks().forEach((t) => t.stop());
        throw new Error(
          'No audio was shared. Re-share and make sure to enable "Share audio" / "System audio".'
        );
      }
      this.stream = new MediaStream(audioTracks);
      // If the user stops sharing via the browser's UI, tear everything down.
      audioTracks[0].addEventListener('ended', () => this.disconnect());
    } else {
      throw new Error(`Unknown source type: ${type}`);
    }

    this.sourceType = type;
    this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    if (this.ctx.state === 'suspended') await this.ctx.resume();

    this.source = this.ctx.createMediaStreamSource(this.stream);

    // General spectrum/waveform analyser (smoothed).
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 2048;
    this.analyser.smoothingTimeConstant = 0.8;
    this.analyser.minDecibels = -90;
    this.analyser.maxDecibels = -10;

    // Unsmoothed analyser, used for onset/beat detection so transients aren't blurred out.
    this.fluxAnalyser = this.ctx.createAnalyser();
    this.fluxAnalyser.fftSize = 1024;
    this.fluxAnalyser.smoothingTimeConstant = 0;
    this.fluxAnalyser.minDecibels = -90;
    this.fluxAnalyser.maxDecibels = -10;

    // Deliberately NOT connected to ctx.destination: we only analyse, we
    // never re-route the captured audio back out (avoids echo/feedback).
    this.source.connect(this.analyser);
    this.source.connect(this.fluxAnalyser);

    this.freqData = new Uint8Array(this.analyser.frequencyBinCount);
    this.waveData = new Uint8Array(this.analyser.fftSize);
    this.fluxData = new Uint8Array(this.fluxAnalyser.frequencyBinCount);

    this._bassHistory = [];
    this._beatTimestamps = [];
    this.bpm = 0;
  }

  async disconnect() {
    if (this.source) {
      try {
        this.source.disconnect();
      } catch {}
      this.source = null;
    }
    if (this.stream) {
      this.stream.getTracks().forEach((t) => t.stop());
      this.stream = null;
    }
    if (this.ctx) {
      try {
        await this.ctx.close();
      } catch {}
      this.ctx = null;
    }
    this.analyser = null;
    this.fluxAnalyser = null;
    this.sourceType = null;
    this.level = this.bass = this.mid = this.treble = 0;
    this.justBeat = false;
  }

  get isConnected() {
    return !!this.ctx && this.ctx.state === 'running';
  }

  /** Maps a frequency in Hz to a bin index for the given analyser. */
  _binFor(analyser, hz) {
    const nyquist = this.ctx.sampleRate / 2;
    const bin = Math.round((hz / nyquist) * analyser.frequencyBinCount);
    return Math.max(0, Math.min(analyser.frequencyBinCount - 1, bin));
  }

  _bandAverage(data, analyser, loHz, hiHz) {
    const lo = this._binFor(analyser, loHz);
    const hi = Math.max(lo + 1, this._binFor(analyser, hiHz));
    let sum = 0;
    for (let i = lo; i < hi; i++) sum += data[i];
    return sum / (hi - lo) / 255;
  }

  _smooth(prev, next, factor = 0.65) {
    return prev + (next - prev) * factor;
  }

  /** Call once per animation frame. Returns the latest analysis snapshot. */
  update() {
    if (!this.analyser) {
      return { level: 0, bass: 0, mid: 0, treble: 0, beat: false, bpm: 0, freq: null, wave: null };
    }

    this.analyser.getByteFrequencyData(this.freqData);
    this.analyser.getByteTimeDomainData(this.waveData);
    this.fluxAnalyser.getByteFrequencyData(this.fluxData);

    const level = this._bandAverage(this.freqData, this.analyser, 20, 16000);
    const bass = this._bandAverage(this.freqData, this.analyser, 20, 150);
    const mid = this._bandAverage(this.freqData, this.analyser, 150, 2000);
    const treble = this._bandAverage(this.freqData, this.analyser, 2000, 16000);

    this.level = this._smooth(this.level, level, 0.5);
    this.bass = this._smooth(this.bass, bass, 0.6);
    this.mid = this._smooth(this.mid, mid, 0.5);
    this.treble = this._smooth(this.treble, treble, 0.5);

    this.justBeat = this._detectBeat();

    return {
      level: this.level,
      bass: this.bass,
      mid: this.mid,
      treble: this.treble,
      beat: this.justBeat,
      bpm: this.bpm,
      freq: this.freqData,
      wave: this.waveData,
    };
  }

  /**
   * Simple adaptive-threshold energy onset detector, tuned for kick/bass
   * transients. Keeps a rolling window of instantaneous bass energy; a beat
   * fires when the current energy spikes above the local average by a
   * variance-scaled margin, subject to a refractory period.
   */
  _detectBeat() {
    const instant = this._bandAverage(this.fluxData, this.fluxAnalyser, 20, 150);

    const hist = this._bassHistory;
    hist.push(instant);
    if (hist.length > this._historyLen) hist.shift();
    if (hist.length < 8) return false;

    const avg = hist.reduce((a, b) => a + b, 0) / hist.length;
    const variance = hist.reduce((a, b) => a + (b - avg) ** 2, 0) / hist.length;
    const threshold = Math.min(3, Math.max(1.08, 1.3 + variance * 6));

    const now = performance.now();
    const readyAfterRefractory = now - this._lastBeatAt > this._refractoryMs;
    const isPeak = instant > avg * threshold && instant > 0.12;

    if (isPeak && readyAfterRefractory) {
      this._lastBeatAt = now;
      this._registerBeatTimestamp(now);
      return true;
    }
    return false;
  }

  _registerBeatTimestamp(now) {
    this._beatTimestamps.push(now);
    if (this._beatTimestamps.length > 10) this._beatTimestamps.shift();
    if (this._beatTimestamps.length < 3) return;

    const intervals = [];
    for (let i = 1; i < this._beatTimestamps.length; i++) {
      const dt = this._beatTimestamps[i] - this._beatTimestamps[i - 1];
      if (dt > 200 && dt < 1500) intervals.push(dt); // 40-300 BPM range
    }
    if (intervals.length === 0) return;

    intervals.sort((a, b) => a - b);
    const median = intervals[Math.floor(intervals.length / 2)];
    const instantBpm = 60000 / median;
    this.bpm = this.bpm === 0 ? instantBpm : this._smooth(this.bpm, instantBpm, 0.25);
  }
}
