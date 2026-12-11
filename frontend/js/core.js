// Núcleo "estrela" em Canvas 2D: coroa, fotosfera, anel de onda, anéis de calibração, satélites e campo estelar.
// Cada estado do assistente tem parâmetros próprios; as transições são interpoladas suavemente.

const TAU = Math.PI * 2;

const STATES = {
  booting:    { color: [65, 227, 255],  speed: 0.6, energy: 0.35, spread: 1.25, pulse: 0.5, sweep: 0, glitch: 0, dash: 0 },
  standby:    { color: [40, 150, 190],  speed: 0.18, energy: 0.22, spread: 1.0, pulse: 0.17, sweep: 0, glitch: 0, dash: 0 },
  listening:  { color: [65, 227, 255],  speed: 0.55, energy: 0.65, spread: 0.92, pulse: 0.6, sweep: 0, glitch: 0, dash: 0 },
  processing: { color: [255, 181, 71],  speed: 1.6, energy: 0.6, spread: 0.96, pulse: 1.2, sweep: 0, glitch: 0, dash: 0 },
  searching:  { color: [77, 255, 195],  speed: 1.1, energy: 0.6, spread: 1.05, pulse: 0.8, sweep: 1, glitch: 0, dash: 0 },
  speaking:   { color: [200, 245, 255], speed: 0.7, energy: 0.75, spread: 0.98, pulse: 0.4, sweep: 0, glitch: 0, dash: 0 },
  executing:  { color: [161, 139, 255], speed: 1.3, energy: 0.65, spread: 1.0, pulse: 0.9, sweep: 0, glitch: 0, dash: 1 },
  awaiting:   { color: [190, 236, 255], speed: 0.3, energy: 0.4, spread: 1.04, pulse: 0.35, sweep: 0, glitch: 0, dash: 1 },
  error:      { color: [255, 77, 100],  speed: 0.9, energy: 0.55, spread: 1.0, pulse: 2.0, sweep: 0, glitch: 1, dash: 0 },
};

const lerp = (a, b, t) => a + (b - a) * t;
const rgba = (c, a) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a})`;

// Ruído suave 1D por soma de senos (barato e determinístico)
function wobble(a, t, seed) {
  return Math.sin(a * 3 + t * 1.3 + seed) * 0.5 + Math.sin(a * 7 - t * 2.1 + seed * 2) * 0.3 + Math.sin(a * 13 + t * 3.7) * 0.2;
}

export class CoreScene {
  constructor(canvas) {
    this.c = canvas;
    this.g = canvas.getContext("2d", { alpha: false });
    this.state = "booting";
    this.p = { ...STATES.booting, color: [...STATES.booting.color] };
    this.level = 0; this.levelTarget = 0;
    this.t = 0; this.last = performance.now();
    this.rot = [0, 0, 0, 0];
    this.boot = 0;            // 0..1 animação de montagem
    this.layout = { x: 0.5, y: 0.47, scale: 1 };
    this.pos = { x: 0.5, y: 0.47, scale: 1 };
    this.waves = new Float32Array(128);
    this.glitchUntil = 0;
    this.reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.running = true;
    this.resize();
    addEventListener("resize", () => this.resize());
    document.addEventListener("visibilitychange", () => {
      this.running = !document.hidden;
      if (this.running) { this.last = performance.now(); requestAnimationFrame((t) => this.frame(t)); }
    });
    requestAnimationFrame((t) => this.frame(t));
  }

  resize() {
    const dpr = Math.min(2, devicePixelRatio || 1);
    this.dpr = dpr;
    this.w = innerWidth; this.h = innerHeight;
    this.c.width = this.w * dpr; this.c.height = this.h * dpr;
    this.g.setTransform(dpr, 0, 0, dpr, 0, 0);
    const n = Math.round(Math.min(260, (this.w * this.h) / 6500));
    this.stars = Array.from({ length: n }, () => ({
      x: Math.random(), y: Math.random(), z: Math.random() * 0.8 + 0.2, tw: Math.random() * TAU,
    }));
    this.sats = Array.from({ length: 7 }, (_, i) => ({
      r: 1.25 + i * 0.13, tilt: (i * 0.9) % Math.PI, speed: (0.25 + Math.random() * 0.5) * (i % 2 ? 1 : -1),
      a: Math.random() * TAU, size: 1.2 + Math.random() * 1.6,
    }));
  }

  setState(s) {
    if (!STATES[s]) return;
    this.state = s;
    if (s === "error") this.glitchUntil = this.t + 1.5;
  }
  setLevel(v) { this.levelTarget = Math.max(0, Math.min(1, v)); }
  setLayout(mode) {
    const small = this.w < 640;
    if (mode === "news") this.layout = { x: small ? 0.85 : 118 / this.w, y: small ? 0.09 : (64 + 84) / this.h, scale: small ? 0.22 : 0.34 };
    else if (small) this.layout = { x: 0.5, y: 0.27, scale: 0.62 };
    else this.layout = { x: 0.5, y: 0.45, scale: 1 };
  }

  frame(now) {
    if (!this.running) return;
    const dt = Math.min(0.05, (now - this.last) / 1000); this.last = now;
    this.t += dt;
    const target = STATES[this.state];
    const k = 1 - Math.pow(0.02, dt);
    for (const key of ["speed", "energy", "spread", "pulse", "sweep", "glitch", "dash"]) this.p[key] = lerp(this.p[key], target[key], k);
    for (let i = 0; i < 3; i++) this.p.color[i] = lerp(this.p.color[i], target.color[i], k);
    this.level = lerp(this.level, this.levelTarget, 1 - Math.pow(0.0005, dt));
    this.levelTarget *= Math.pow(0.25, dt);   // decai se não chegarem novos níveis
    for (const key of ["x", "y", "scale"]) this.pos[key] = lerp(this.pos[key], this.layout[key], 1 - Math.pow(0.04, dt));
    this.boot = Math.min(1, this.boot + dt * 0.55);
    this.draw(dt);
    requestAnimationFrame((t) => this.frame(t));
  }

  draw(dt) {
    const g = this.g, w = this.w, h = this.h, p = this.p, t = this.t, col = p.color;
    // Fundo
    const bg = g.createRadialGradient(w * 0.5, h * 0.45, 0, w * 0.5, h * 0.45, Math.max(w, h) * 0.8);
    bg.addColorStop(0, "#081521"); bg.addColorStop(0.55, "#040a12"); bg.addColorStop(1, "#020408");
    g.fillStyle = bg; g.fillRect(0, 0, w, h);

    const cx = this.pos.x * w, cy = this.pos.y * h;
    const R = Math.min(w, h) * 0.14 * this.pos.scale * (this.w < 640 ? 1.25 : 1);
    const ease = 1 - Math.pow(1 - this.boot, 3);

    // Campo estelar com paralaxe
    g.save();
    for (const s of this.stars) {
      const px = ((s.x + t * 0.002 * s.z) % 1) * w, py = s.y * h;
      const a = (0.25 + 0.35 * Math.sin(t * 1.5 + s.tw)) * s.z * ease;
      g.fillStyle = `rgba(190,230,255,${a})`;
      g.fillRect(px, py, s.z * 1.4, s.z * 1.4);
    }
    g.restore();

    // Grade polar tênue
    g.save();
    g.strokeStyle = rgba(col, 0.045 * ease); g.lineWidth = 1;
    for (let i = 1; i <= 5; i++) { g.beginPath(); g.arc(cx, cy, R * (1.2 + i * 0.75), 0, TAU); g.stroke(); }
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * TAU;
      g.beginPath(); g.moveTo(cx + Math.cos(a) * R * 1.9, cy + Math.sin(a) * R * 1.9);
      g.lineTo(cx + Math.cos(a) * R * 5, cy + Math.sin(a) * R * 5); g.stroke();
    }
    g.restore();

    let gx = 0, gy = 0;
    if (t < this.glitchUntil && !this.reduce) { gx = (Math.random() - 0.5) * 10; gy = (Math.random() - 0.5) * 4; }
    g.save(); g.translate(cx + gx, cy + gy);
    g.globalCompositeOperation = "lighter";

    const breathe = 0.5 + 0.5 * Math.sin(t * TAU * p.pulse * 0.5);
    const lvl = this.level;
    const energy = p.energy + lvl * 0.5;

    // Coroa
    const cor = g.createRadialGradient(0, 0, R * 0.2, 0, 0, R * (2.6 + breathe * 0.3 + lvl));
    cor.addColorStop(0, rgba(col, 0.32 * energy * ease)); cor.addColorStop(0.35, rgba(col, 0.1 * energy * ease)); cor.addColorStop(1, rgba(col, 0));
    g.fillStyle = cor; g.beginPath(); g.arc(0, 0, R * 3.2, 0, TAU); g.fill();

    // Anéis de calibração
    for (let i = 0; i < 4; i++) this.rot[i] += dt * p.speed * [0.25, -0.4, 0.15, -0.9][i];
    const rings = [1.32, 1.55, 1.86].map((m) => m * R * p.spread * (0.6 + 0.4 * ease));
    g.lineWidth = 1;
    rings.forEach((rr, i) => {
      g.save(); g.rotate(this.rot[i]);
      g.strokeStyle = rgba(col, 0.22 * ease); g.beginPath(); g.arc(0, 0, rr, 0, TAU * ease); g.stroke();
      const step = [5, 15, 45][i], n = 360 / step;
      for (let j = 0; j < n; j++) {
        const a = (j / n) * TAU, len = j % 3 === 0 ? 7 : 3.5;
        g.strokeStyle = rgba(col, (j % 3 === 0 ? 0.55 : 0.28) * ease);
        g.beginPath(); g.moveTo(Math.cos(a) * rr, Math.sin(a) * rr); g.lineTo(Math.cos(a) * (rr + len), Math.sin(a) * (rr + len)); g.stroke();
      }
      // Arcos segmentados
      g.lineWidth = i === 1 ? 3 : 2;
      const segs = [3, 5, 2][i];
      for (let j = 0; j < segs; j++) {
        const start = (j / segs) * TAU, span = (TAU / segs) * (0.35 + 0.15 * Math.sin(t * 0.7 + j + i));
        let a = 0.75;
        if (p.dash > 0.5) a *= 0.4 + 0.6 * ((Math.floor(t * 4) + j) % segs === 0 ? 1 : 0.3);
        g.strokeStyle = rgba(col, a * ease); g.shadowColor = rgba(col, 0.9); g.shadowBlur = 8;
        g.beginPath(); g.arc(0, 0, rr + (i === 1 ? -6 : 4), start, start + span); g.stroke();
      }
      g.shadowBlur = 0; g.lineWidth = 1;
      g.restore();
    });

    // Anel externo pontilhado (aguardando/executando)
    g.save(); g.rotate(this.rot[3]);
    g.setLineDash([2, 9]); g.strokeStyle = rgba(col, 0.35 * ease * (0.4 + p.dash));
    g.beginPath(); g.arc(0, 0, R * 2.15 * p.spread, 0, TAU); g.stroke();
    g.setLineDash([]); g.restore();

    // Varredura de radar (pesquisando)
    if (p.sweep > 0.02) {
      const a = t * 2.4;
      const sw = g.createConicGradient ? g.createConicGradient(a, 0, 0) : null;
      if (sw) {
        sw.addColorStop(0, rgba(col, 0.28 * p.sweep)); sw.addColorStop(0.12, rgba(col, 0)); sw.addColorStop(1, rgba(col, 0));
        g.fillStyle = sw; g.beginPath(); g.arc(0, 0, R * 2.6, 0, TAU); g.fill();
      }
      g.strokeStyle = rgba(col, 0.6 * p.sweep); g.beginPath(); g.moveTo(0, 0); g.lineTo(Math.cos(a) * R * 2.6, Math.sin(a) * R * 2.6); g.stroke();
    }

    // Satélites em órbitas inclinadas (pseudo-3D)
    for (const s of this.sats) {
      s.a += dt * s.speed * (0.4 + p.speed);
      const ex = Math.cos(s.a) * R * s.r * p.spread, ey = Math.sin(s.a) * R * s.r * 0.32;
      const x = ex * Math.cos(s.tilt) - ey * Math.sin(s.tilt), y = ex * Math.sin(s.tilt) + ey * Math.cos(s.tilt);
      const depth = 0.5 + 0.5 * Math.sin(s.a);
      g.fillStyle = rgba(col, (0.25 + 0.6 * depth) * ease);
      g.beginPath(); g.arc(x, y, s.size * (0.6 + depth * 0.6), 0, TAU); g.fill();
    }

    // Anel de onda (voz)
    const N = this.waves.length, base = R * 1.08;
    for (let i = 0; i < N; i++) {
      const a = (i / N) * TAU;
      const target = lvl * (0.35 + 0.65 * Math.abs(wobble(a, t * 3, i * 0.13))) + 0.04 * energy * Math.abs(Math.sin(a * 6 + t));
      this.waves[i] = lerp(this.waves[i], target, 0.35);
    }
    g.strokeStyle = rgba(col, 0.75 * ease); g.lineWidth = 1.3;
    g.beginPath();
    for (let i = 0; i <= N; i++) {
      const j = i % N, a = (j / N) * TAU, r = base + this.waves[j] * R * 0.55;
      const x = Math.cos(a) * r, y = Math.sin(a) * r;
      i ? g.lineTo(x, y) : g.moveTo(x, y);
    }
    g.closePath(); g.stroke();
    g.lineWidth = 1;
    for (let i = 0; i < N; i += 2) {
      const a = (i / N) * TAU, v = this.waves[i];
      if (v < 0.05) continue;
      g.strokeStyle = rgba(col, 0.25 + v * 0.5);
      g.beginPath(); g.moveTo(Math.cos(a) * base, Math.sin(a) * base);
      g.lineTo(Math.cos(a) * (base + v * R * 0.8), Math.sin(a) * (base + v * R * 0.8)); g.stroke();
    }

    // Fotosfera com borda viva
    const pr = R * (0.62 + 0.05 * breathe + lvl * 0.16) * (0.3 + 0.7 * ease);
    g.beginPath();
    for (let i = 0; i <= 90; i++) {
      const a = (i / 90) * TAU, r = pr * (1 + 0.035 * wobble(a, t * (0.8 + p.speed), 1.7) * (1 + lvl * 2));
      const x = Math.cos(a) * r, y = Math.sin(a) * r;
      i ? g.lineTo(x, y) : g.moveTo(x, y);
    }
    const ph = g.createRadialGradient(-pr * 0.25, -pr * 0.3, pr * 0.05, 0, 0, pr * 1.05);
    ph.addColorStop(0, `rgba(255,255,255,${0.95 * ease})`);
    ph.addColorStop(0.35, rgba(col.map((c) => lerp(c, 255, 0.55)), 0.75 * ease));
    ph.addColorStop(0.8, rgba(col, 0.35 * ease));
    ph.addColorStop(1, rgba(col, 0.05));
    g.fillStyle = ph; g.fill();
    g.strokeStyle = rgba(col, 0.8 * ease); g.lineWidth = 1.2; g.stroke();

    // Núcleo interno
    g.fillStyle = `rgba(255,255,255,${(0.55 + 0.4 * breathe) * ease})`;
    g.beginPath(); g.arc(0, 0, pr * 0.18 * (1 + lvl * 0.6), 0, TAU); g.fill();

    g.restore();
    g.globalCompositeOperation = "source-over";

    // Linhas de varredura do erro
    if (t < this.glitchUntil && !this.reduce) {
      g.fillStyle = "rgba(255,77,100,0.06)";
      for (let i = 0; i < 6; i++) g.fillRect(0, Math.random() * h, w, 2 + Math.random() * 6);
    }
  }
}
