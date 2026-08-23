// Canvas2D renderer with a few audio-reactive visual modes.

export class VisualRenderer {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.mode = 'bars';
    this.hue = 200;
    this.particles = [];
    this._initParticles(140);
    this._resize();
    window.addEventListener('resize', () => this._resize());
  }

  _resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.width = this.canvas.clientWidth * dpr;
    this.canvas.height = this.canvas.clientHeight * dpr;
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.w = this.canvas.clientWidth;
    this.h = this.canvas.clientHeight;
  }

  _initParticles(n) {
    this.particles = Array.from({ length: n }, () => ({
      x: Math.random(),
      y: Math.random(),
      r: 1 + Math.random() * 2,
      vx: (Math.random() - 0.5) * 0.0006,
      vy: (Math.random() - 0.5) * 0.0006,
    }));
  }

  setMode(mode) {
    this.mode = mode;
  }

  /** frame: { level, bass, mid, treble, beat, bpm, freq, wave } */
  render(frame) {
    const { ctx, w, h } = this;
    if (!w || !h) return;

    // Slowly drifting hue, kicked forward on beats for punch.
    this.hue = (this.hue + 0.15 + frame.bass * 0.6 + (frame.beat ? 12 : 0)) % 360;

    // Trail/fade background instead of hard clear -> motion blur feel.
    ctx.fillStyle = `rgba(6, 6, 12, ${frame.beat ? 0.55 : 0.22})`;
    ctx.fillRect(0, 0, w, h);

    switch (this.mode) {
      case 'bars':
        this._drawBars(frame);
        break;
      case 'radial':
        this._drawRadial(frame);
        break;
      case 'particles':
        this._drawParticles(frame);
        break;
      default:
        this._drawBars(frame);
    }

    if (frame.beat) {
      ctx.fillStyle = 'rgba(255,255,255,0.06)';
      ctx.fillRect(0, 0, w, h);
    }
  }

  _drawBars(frame) {
    const { ctx, w, h } = this;
    if (!frame.freq) return;
    const bars = 64;
    const step = Math.floor(frame.freq.length / bars);
    const bw = w / bars;
    for (let i = 0; i < bars; i++) {
      const v = frame.freq[i * step] / 255;
      const bh = v * h * 0.85 * (1 + frame.bass * 0.3);
      const hue = (this.hue + i * (360 / bars) * 0.4) % 360;
      ctx.fillStyle = `hsl(${hue}, 90%, ${50 + v * 20}%)`;
      ctx.fillRect(i * bw + 1, h - bh, bw - 2, bh);
    }
  }

  _drawRadial(frame) {
    const { ctx, w, h } = this;
    const cx = w / 2;
    const cy = h / 2;
    const baseR = Math.min(w, h) * (0.12 + frame.bass * 0.12);

    const rings = 3;
    for (let r = 0; r < rings; r++) {
      const energy = [frame.bass, frame.mid, frame.treble][r];
      const radius = baseR + r * baseR * 0.9 + energy * Math.min(w, h) * 0.28;
      const hue = (this.hue + r * 60) % 360;
      ctx.beginPath();
      ctx.arc(cx, cy, radius, 0, Math.PI * 2);
      ctx.strokeStyle = `hsla(${hue}, 95%, 60%, ${0.35 + energy * 0.5})`;
      ctx.lineWidth = 2 + energy * 10;
      ctx.stroke();
    }

    if (frame.beat) {
      ctx.beginPath();
      ctx.arc(cx, cy, baseR * 1.6, 0, Math.PI * 2);
      ctx.strokeStyle = 'rgba(255,255,255,0.8)';
      ctx.lineWidth = 4;
      ctx.stroke();
    }
  }

  _drawParticles(frame) {
    const { ctx, w, h } = this;
    const speedMul = 1 + frame.level * 6 + (frame.beat ? 4 : 0);
    for (const p of this.particles) {
      p.x += p.vx * speedMul;
      p.y += p.vy * speedMul;
      if (p.x < 0 || p.x > 1) p.vx *= -1;
      if (p.y < 0 || p.y > 1) p.vy *= -1;

      const px = p.x * w;
      const py = p.y * h;
      const r = p.r * (1 + frame.bass * 5 + (frame.beat ? 3 : 0));
      const hue = (this.hue + px * 0.1) % 360;

      ctx.beginPath();
      ctx.arc(px, py, r, 0, Math.PI * 2);
      ctx.fillStyle = `hsla(${hue}, 90%, 65%, 0.85)`;
      ctx.fill();
    }
  }
}
