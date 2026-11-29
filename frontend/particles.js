/**
 * StoryVerse AI — Optimized Multi-Layer Galaxy & Cosmic Particle Engine
 * Renders slowly drifting starfields, soft glowing cosmic dust, and genre particles.
 */
export class StoryVerseParticles {
  constructor(canvas) {
    this.canvas = canvas;
    this.ctx = canvas ? canvas.getContext("2d", { alpha: true }) : null;
    this.stars = [];
    this.motes = [];
    this.mode = "stars";
    this.color = "#dbe4ff";
    this.rafId = null;
    this.lastFrame = 0;
    this.width = 0;
    this.height = 0;
    this.reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (this.canvas && this.ctx) {
      this.resize();
      window.addEventListener("resize", () => this.resize(), { passive: true });
      document.addEventListener("visibilitychange", () => {
        if (!document.hidden && !this.reducedMotion && !this.rafId) {
          this.lastFrame = performance.now();
          this.rafId = requestAnimationFrame((t) => this.loop(t));
        }
      });
      this.seed();
      this.drawFrame(0);
      if (!this.reducedMotion) {
        this.lastFrame = performance.now();
        this.rafId = requestAnimationFrame((t) => this.loop(t));
      }
    }
  }

  resize() {
    if (!this.canvas || !this.ctx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    this.width = window.innerWidth;
    this.height = window.innerHeight;
    this.canvas.width = Math.floor(this.width * dpr);
    this.canvas.height = Math.floor(this.height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  setTheme({ particleMode = "stars", particleColor = "#dbe4ff" } = {}) {
    this.mode = particleMode;
    this.color = particleColor;
    this.seed();
    if (this.reducedMotion) {
      this.drawFrame(0);
    }
  }

  _seededRand(seed) {
    const x = Math.sin(seed * 12.9898 + 78.233) * 43758.5453;
    return x - Math.floor(x);
  }

  seed() {
    const w = this.width || window.innerWidth || 1200;
    const h = this.height || window.innerHeight || 800;
    const elapsedSec = (Date.now() % 600000) / 1000;

    // Multi-depth background starfield (slow continuous cosmic drift)
    const starCount = Math.min(110, Math.max(48, Math.floor((w * h) / 16000)));
    this.stars = Array.from({ length: starCount }, (_, i) => {
      const depth = 0.25 + this._seededRand(i + 1) * 0.9;
      const baseX = this._seededRand(i * 3 + 7) * w;
      const baseY = this._seededRand(i * 5 + 11) * h;
      const vx = -4.5 * depth;
      const vy = -1.6 * depth;
      return {
        x: ((baseX + vx * elapsedSec) % w + w) % w,
        y: ((baseY + vy * elapsedSec) % h + h) % h,
        r: 0.55 + depth * 1.15,
        vx: vx / 60,
        vy: vy / 60,
        alpha: 0.25 + this._seededRand(i * 7 + 3) * 0.55,
        twinklePhase: this._seededRand(i * 11) * Math.PI * 2 + elapsedSec * 0.6,
        twinkleSpeed: 0.012 + this._seededRand(i * 13) * 0.015,
        tint: i % 5 === 0 ? "#a5b4fc" : i % 7 === 0 ? "#bae6fd" : "#f8fafc",
      };
    });

    // Subtle soft glowing cosmic motes / genre atmosphere particles
    const moteCount = Math.min(20, Math.max(10, Math.floor(w / 85)));
    this.motes = Array.from({ length: moteCount }, (_, i) => {
      const baseX = this._seededRand(i * 17 + 19) * w;
      const baseY = this._seededRand(i * 23 + 29) * h;
      const vx = (this._seededRand(i * 29) - 0.5) * 8;
      const vy = this.mode === "petals" ? 10 + this._seededRand(i * 31) * 8 : -5 - this._seededRand(i * 31) * 6;
      return {
        x: ((baseX + vx * elapsedSec) % w + w) % w,
        y: ((baseY + vy * elapsedSec) % h + h) % h,
        r: 2.2 + this._seededRand(i * 37) * 3.4,
        vx: vx / 60,
        vy: vy / 60,
        alpha: 0.14 + this._seededRand(i * 41) * 0.22,
        phase: this._seededRand(i * 43) * Math.PI * 2,
      };
    });
  }

  drawFrame(dtScale) {
    if (!this.ctx || !this.canvas) return;
    const w = this.width;
    const h = this.height;
    this.ctx.clearRect(0, 0, w, h);

    // 1. Continuous drifting stars
    for (const s of this.stars) {
      s.twinklePhase += s.twinkleSpeed * dtScale;
      s.x += s.vx * dtScale;
      s.y += s.vy * dtScale;
      if (s.x < -4) s.x = w + 4;
      if (s.y < -4) s.y = h + 4;

      const opacity = s.alpha * (0.65 + 0.35 * Math.sin(s.twinklePhase));
      this.ctx.globalAlpha = opacity;
      this.ctx.fillStyle = s.tint;
      this.ctx.beginPath();
      this.ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      this.ctx.fill();
    }

    // 2. Soft glowing dust / genre motes
    for (const m of this.motes) {
      m.phase += 0.015 * dtScale;
      m.x += (m.vx + Math.sin(m.phase) * 0.12) * dtScale;
      m.y += m.vy * dtScale;
      if (m.y < -18) m.y = h + 18;
      if (m.y > h + 18) m.y = -18;
      if (m.x < -18) m.x = w + 18;
      if (m.x > w + 18) m.x = -18;

      this.ctx.save();
      this.ctx.globalAlpha = m.alpha * (0.7 + 0.3 * Math.sin(m.phase));
      this.ctx.fillStyle = this.color;
      this.ctx.shadowColor = this.color;
      this.ctx.shadowBlur = 10;
      this.ctx.beginPath();
      if (this.mode === "petals") {
        this.ctx.ellipse(m.x, m.y, m.r * 1.4, m.r * 0.75, m.phase, 0, Math.PI * 2);
      } else {
        this.ctx.arc(m.x, m.y, m.r * 0.65, 0, Math.PI * 2);
      }
      this.ctx.fill();
      this.ctx.restore();
    }
    this.ctx.globalAlpha = 1;
  }

  loop(now) {
    if (document.hidden || this.reducedMotion) {
      this.rafId = null;
      return;
    }
    const elapsed = Math.min(48, Math.max(8, now - (this.lastFrame || now)));
    this.lastFrame = now;
    const dtScale = elapsed / 16.6667;
    this.drawFrame(dtScale);
    this.rafId = requestAnimationFrame((t) => this.loop(t));
  }
}
