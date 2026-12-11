// Núcleo holográfico em Canvas 2D: esfera neural 3D (nós + filamentos + pulsos de dados), esfera interna,
// anéis giroscópicos inclinados e anéis de HUD com escala graduada. Visual original, inspirado no estilo de
// interfaces holográficas de ficção científica (sem reproduzir elementos de nenhuma obra).
// Cada estado tem parâmetros próprios, interpolados suavemente; o nível de áudio deforma a esfera em ondas.

const TAU = Math.PI * 2;
const GA = Math.PI * (3 - Math.sqrt(5));   // ângulo áureo (distribuição uniforme na esfera)

export const THEMES = {
  azul: [110, 185, 255],
  ciano: [65, 227, 255],
  ambar: [255, 168, 64],
  carmesim: [255, 64, 72],
};

// spin: rotação da esfera · pulses: pulsos de dados/s · chaos: agitação dos nós · ripple: ondas na superfície
const STATES = {
  booting:    { color: null,            speed: 0.6, energy: 0.45, spread: 1.15, spin: 0.35, pulses: 6,  chaos: 0.05, ripple: 0.3, sweep: 0, glitch: 0, dash: 0 },
  standby:    { color: null,            speed: 0.15, energy: 0.25, spread: 1.0, spin: 0.08, pulses: 1,  chaos: 0.0,  ripple: 0.1, sweep: 0, glitch: 0, dash: 0 },
  listening:  { color: null,            speed: 0.55, energy: 0.7, spread: 0.94, spin: 0.25, pulses: 5,  chaos: 0.02, ripple: 1.0, sweep: 0, glitch: 0, dash: 0 },
  processing: { color: [255, 181, 71],  speed: 1.5, energy: 0.75, spread: 0.97, spin: 0.9, pulses: 28, chaos: 0.05, ripple: 0.4, sweep: 0, glitch: 0, dash: 0 },
  searching:  { color: [77, 255, 195],  speed: 1.1, energy: 0.65, spread: 1.04, spin: 0.6, pulses: 18, chaos: 0.03, ripple: 0.3, sweep: 1, glitch: 0, dash: 0 },
  speaking:   { color: null,            speed: 0.7, energy: 0.85, spread: 1.0, spin: 0.3, pulses: 10, chaos: 0.02, ripple: 1.4, sweep: 0, glitch: 0, dash: 0 },
  executing:  { color: [161, 139, 255], speed: 1.3, energy: 0.7, spread: 1.0, spin: 0.7, pulses: 20, chaos: 0.04, ripple: 0.3, sweep: 0, glitch: 0, dash: 1 },
  awaiting:   { color: null,            speed: 0.3, energy: 0.45, spread: 1.03, spin: 0.15, pulses: 3,  chaos: 0.0,  ripple: 0.2, sweep: 0, glitch: 0, dash: 1 },
  error:      { color: [255, 77, 100],  speed: 0.9, energy: 0.6, spread: 1.0, spin: 0.5, pulses: 4,  chaos: 0.35, ripple: 0.2, sweep: 0, glitch: 1, dash: 0 },
};
const KEYS = ["speed", "energy", "spread", "spin", "pulses", "chaos", "ripple", "sweep", "glitch", "dash"];

const lerp = (a, b, t) => a + (b - a) * t;
const rgba = (c, a) => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${Math.max(0, Math.min(1, a))})`;
const mix = (c, d, t) => [lerp(c[0], d[0], t), lerp(c[1], d[1], t), lerp(c[2], d[2], t)];

function fibSphere(n) {
  const pts = [];
  for (let i = 0; i < n; i++) {
    const y = 1 - (2 * (i + 0.5)) / n, r = Math.sqrt(1 - y * y), th = i * GA;
    pts.push({ x: Math.cos(th) * r, y, z: Math.sin(th) * r, seed: Math.random() * TAU, hub: i % 11 === 0 });
  }
  return pts;
}

function nearestEdges(pts, k) {
  const set = new Set(), edges = [];
  pts.forEach((p, i) => {
    const d = pts.map((q, j) => [j, (p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2]).filter(([j]) => j !== i);
    d.sort((a, b) => a[1] - b[1]);
    for (const [j] of d.slice(0, k)) {
      const key = i < j ? `${i}-${j}` : `${j}-${i}`;
      if (!set.has(key)) { set.add(key); edges.push([i, j]); }
    }
  });
  return edges;
}

export class CoreScene {
  constructor(canvas) {
    this.c = canvas;
    this.g = canvas.getContext("2d", { alpha: false });
    this.state = "booting";
    this.themeColor = THEMES.ciano;
    this.p = { ...STATES.booting, color: [...this.themeColor] };
    this.level = 0; this.levelTarget = 0;
    this.t = 0; this.last = performance.now();
    this.rot = [0, 0, 0, 0, 0];
    this.yaw = 0;
    this.boot = 0;
    this.layout = { x: 0.5, y: 0.47, scale: 1 };
    this.pos = { x: 0.5, y: 0.47, scale: 1 };
    this.waves = new Float32Array(96);
    this.glitchUntil = 0;
    this.reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.running = true;
    // Geometria (calculada uma vez)
    this.outer = fibSphere(236);
    this.outerEdges = nearestEdges(this.outer, 3);
    this.inner = fibSphere(54);
    this.innerEdges = nearestEdges(this.inner, 2);
    this.proj = this.outer.map(() => ({ x: 0, y: 0, z: 0 }));
    this.projIn = this.inner.map(() => ({ x: 0, y: 0, z: 0 }));
    this.pulses = []; this.pulseAcc = 0;
    this.gyros = [
      { tx: 1.15, tz: 0.35, r: 1.32, speed: 0.5, beads: 2 },
      { tx: -0.7, tz: 1.05, r: 1.42, speed: -0.35, beads: 1 },
      { tx: 0.25, tz: -1.3, r: 1.24, speed: 0.8, beads: 3 },
    ];
    // Coroa de anéis concêntricos (estilo próprio): cada um gira no seu ritmo e sentido, com padrão distinto.
    // kind: seg = segmentos · dash = tracejado · ticks = régua · twin = linha dupla · blocks = blocos de dados ·
    //       breathe = arco que cresce/encolhe · beads = nós que orbitam
    const RINGS = [
      [1.36, "ticks", 0.05, 72, 0.22], [1.44, "seg", -0.16, 12, 0.5], [1.58, "breathe", 0.3, 3, 0.65],
      [1.64, "dash", -0.07, 0, 0.28], [1.95, "blocks", 0.11, 36, 0.32], [2.02, "twin", -0.04, 0, 0.2],
      [2.24, "seg", 0.09, 7, 0.55], [2.32, "beads", -0.22, 4, 0.8], [2.42, "ticks", -0.03, 120, 0.16],
      [2.55, "breathe", -0.18, 2, 0.5], [2.68, "dash", 0.05, 0, 0.18], [2.8, "seg", -0.06, 24, 0.3],
      [2.94, "blocks", 0.04, 60, 0.2], [3.08, "twin", 0.02, 0, 0.12],
    ];
    this.rings = RINGS.map(([r, kind, speed, n, a], i) => ({ r, kind, speed, n, a, rot: i * 0.7, seed: i * 1.37 }));
    this.style = "fios"; this.blue = true; this.gridKey = "";
    // Fios: laços fechados em planos inclinados, deformados por ondas lentas (cada um com ritmo próprio)
    const rnd = (a, b) => a + Math.random() * (b - a);
    this.strands = Array.from({ length: 24 }, (_, i) => ({
      ax: rnd(-1.4, 1.4), ay: rnd(0, TAU), r0: rnd(0.95, 1.2), amp: rnd(0.04, 0.12), f1: 2 + (i % 3), f2: 3 + (i % 4),
      ph: rnd(0, TAU), sp: rnd(0.15, 0.45) * (i % 2 ? 1 : -1), spin: rnd(0.04, 0.16) * (i % 3 ? 1 : -1),
      a: rnd(0.35, 0.8), w: rnd(0.7, 1.4), spark: Math.random() < 0.35 ? rnd(0, 1) : -1,
    }));
    this.sprite = null; this.spriteKey = "";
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
    const n = Math.round(Math.min(220, (this.w * this.h) / 7500));
    this.stars = Array.from({ length: n }, () => ({
      x: Math.random(), y: Math.random(), z: Math.random() * 0.8 + 0.2, tw: Math.random() * TAU,
    }));
  }

  setTheme(name) { if (THEMES[name]) { this.themeColor = THEMES[name]; this.blue = name === "azul"; this.gridKey = ""; } }
  // "fios": núcleo de fios de energia entrelaçados · "geodesica": esfera de malha com coroa de anéis
  setStyle(name) { this.style = name === "geodesica" ? "geodesica" : "fios"; }
  setState(s) {
    if (!STATES[s]) return;
    this.state = s;
    if (s === "error") this.glitchUntil = this.t + 1.5;
  }
  setLevel(v) { this.levelTarget = Math.max(0, Math.min(1, v)); }
  setLayout(mode) {
    const small = this.w < 640;
    if (mode === "briefing") this.layout = this.style === "fios" && !small ? { x: 0.5, y: 0.4, scale: 1.15 }
      : { x: 0.5, y: small ? 0.08 : (64 + 34) / this.h, scale: small ? 0.14 : 0.16 };
    else if (mode === "news") this.layout = { x: small ? 0.85 : 118 / this.w, y: small ? 0.09 : (64 + 84) / this.h, scale: small ? 0.22 : 0.34 };
    else if (small) this.layout = { x: 0.5, y: 0.27, scale: 0.62 };
    else this.layout = { x: 0.5, y: 0.45, scale: 1 };
  }

  targetColor(s) {
    const c = STATES[s].color;
    if (c) return c;
    const th = this.themeColor;
    if (s === "standby") return th.map((v) => v * 0.62);
    if (s === "speaking") return mix(th, [255, 255, 255], 0.45);
    if (s === "awaiting") return mix(th, [255, 255, 255], 0.25);
    return th;
  }

  frame(now) {
    if (!this.running) return;
    const dt = Math.min(0.05, (now - this.last) / 1000); this.last = now;
    this.t += dt;
    const target = STATES[this.state], tc = this.targetColor(this.state);
    const k = 1 - Math.pow(0.02, dt);
    for (const key of KEYS) this.p[key] = lerp(this.p[key], target[key], k);
    for (let i = 0; i < 3; i++) this.p.color[i] = lerp(this.p.color[i], tc[i], k);
    this.level = lerp(this.level, this.levelTarget, 1 - Math.pow(0.0005, dt));
    this.levelTarget *= Math.pow(0.25, dt);
    for (const key of ["x", "y", "scale"]) this.pos[key] = lerp(this.pos[key], this.layout[key], 1 - Math.pow(0.04, dt));
    this.boot = Math.min(1, this.boot + dt * 0.5);
    this.draw(dt);
    requestAnimationFrame((t) => this.frame(t));
  }

  // Sprite de brilho (gradiente radial) reaproveitado para nós e pulsos: muito mais barato que shadowBlur.
  glow(col) {
    const key = col.map((v) => (v / 12) | 0).join(",");
    if (key !== this.spriteKey) {
      const s = document.createElement("canvas"); s.width = s.height = 64;
      const sg = s.getContext("2d"), gr = sg.createRadialGradient(32, 32, 0, 32, 32, 32);
      gr.addColorStop(0, "rgba(255,255,255,1)"); gr.addColorStop(0.18, rgba(mix(col, [255, 255, 255], 0.5), 0.9));
      gr.addColorStop(0.45, rgba(col, 0.28)); gr.addColorStop(1, rgba(col, 0));
      sg.fillStyle = gr; sg.fillRect(0, 0, 64, 64);
      this.sprite = s; this.spriteKey = key;
    }
    return this.sprite;
  }

  gridSprite() {
    const key = `${this.w}x${this.h}`;
    if (this.gridKey === key && this.grid) return this.grid;
    const c = document.createElement("canvas"); c.width = this.w; c.height = this.h;
    const q = c.getContext("2d"), step = 34;
    q.strokeStyle = "rgba(150,195,255,0.09)"; q.lineWidth = 1;
    q.beginPath();
    for (let x = (this.w / 2) % step; x < this.w; x += step) { q.moveTo(x + 0.5, 0); q.lineTo(x + 0.5, this.h); }
    for (let y = (this.h / 2) % step; y < this.h; y += step) { q.moveTo(0, y + 0.5); q.lineTo(this.w, y + 0.5); }
    q.stroke();
    q.strokeStyle = "rgba(170,210,255,0.15)"; q.beginPath();     // linhas mestras a cada 5 células
    for (let x = (this.w / 2) % (step * 5); x < this.w; x += step * 5) { q.moveTo(x + 0.5, 0); q.lineTo(x + 0.5, this.h); }
    for (let y = (this.h / 2) % (step * 5); y < this.h; y += step * 5) { q.moveTo(0, y + 0.5); q.lineTo(this.w, y + 0.5); }
    q.stroke();
    const v = q.createRadialGradient(this.w / 2, this.h / 2, Math.min(this.w, this.h) * 0.3, this.w / 2, this.h / 2, Math.max(this.w, this.h) * 0.75);
    v.addColorStop(0, "rgba(2,6,28,0)"); v.addColorStop(1, "rgba(1,4,20,0.65)");
    q.fillStyle = v; q.fillRect(0, 0, this.w, this.h);
    this.grid = c; this.gridKey = key;
    return c;
  }

  // Núcleo de fios de energia: ~28 laços fechados, cada um num plano inclinado que gira devagar e se deforma com
  // ondas próprias; a voz (nível de áudio) faz os fios vibrarem. Dois traços por laço = brilho sem shadowBlur.
  drawStrands(g, R, col, ease, energy, lvl, t, dt, motion) {
    const N = 96, spread = this.p.spread * (0.3 + 0.7 * ease), act = 0.6 + this.p.speed * 0.7 + lvl * 1.4;
    const light = mix(col, [235, 248, 255], 0.55);
    for (const s of this.strands) {
      s.ay += dt * s.spin * motion * act;
      s.ph += dt * s.sp * motion * act;
      const ca = Math.cos(s.ax), sa = Math.sin(s.ax), cb = Math.cos(s.ay), sb = Math.sin(s.ay);
      const pts = new Float32Array(N * 2);
      let zsum = 0;
      for (let i = 0; i < N; i++) {
        const th = (i / N) * TAU;
        const rr = R * spread * s.r0 * (1 + s.amp * Math.sin(s.f1 * th + s.ph) + s.amp * 0.6 * Math.sin(s.f2 * th - s.ph * 1.3)
          + lvl * 0.1 * Math.sin(7 * th + t * 9 + s.ph));
        let x = Math.cos(th) * rr, y = Math.sin(th) * rr, z = s.amp * R * 0.6 * Math.sin(3 * th + s.ph);
        const y1 = y * ca - z * sa, z1 = y * sa + z * ca;          // inclinação do plano
        const x2 = x * cb + z1 * sb, z2 = -x * sb + z1 * cb;       // giro em torno do eixo vertical
        const f = 3.4 / (3.4 - z2 / R * 0.5);
        pts[i * 2] = x2 * f; pts[i * 2 + 1] = y1 * f * 0.92; zsum += z2;
      }
      const depth = 0.55 + 0.45 * Math.max(-1, Math.min(1, zsum / N / R + 0.5));
      const a = s.a * depth * ease * (0.55 + 0.5 * energy);
      const path = () => { g.beginPath(); g.moveTo(pts[0], pts[1]); for (let i = 1; i < N; i++) g.lineTo(pts[i * 2], pts[i * 2 + 1]); g.closePath(); };
      path(); g.strokeStyle = rgba(col, a * 0.16); g.lineWidth = s.w * 4.2; g.stroke();
      g.strokeStyle = rgba(light, a * 0.75); g.lineWidth = s.w; g.stroke();
      if (s.spark >= 0) {                                          // centelha percorrendo o fio
        s.spark = (s.spark + dt * 0.12 * act * motion) % 1;
        const k = Math.floor(s.spark * N) * 2;
        g.fillStyle = rgba(light, Math.min(1, a * 1.6)); g.beginPath(); g.arc(pts[k], pts[k + 1], 2, 0, TAU); g.fill();
        g.fillStyle = rgba(col, a * 0.25); g.beginPath(); g.arc(pts[k], pts[k + 1], 7, 0, TAU); g.fill();
      }
    }
  }

  drawRings(g, R, col, ease, energy, t) {
    const maxR = Math.min(this.w, this.h) * 0.5 / Math.max(0.6, this.pos.scale);
    const lite = document.body.classList.contains("lowfx");
    for (const rg of this.rings) {
      if (lite && (rg.kind === "ticks" || rg.kind === "blocks" || rg.kind === "twin")) continue;
      const r = R * rg.r;
      if (r > maxR * 0.98 * this.pos.scale + R) continue;
      const k = (rg.r - 1.3) / 1.8, rev = Math.min(1, Math.max(0, ease * 1.6 - k * 0.6));   // revela de dentro p/ fora
      if (rev <= 0) continue;
      const a = rg.a * rev * (0.75 + 0.35 * energy) * (0.85 + 0.15 * Math.sin(t * 0.9 + rg.seed));
      g.save(); g.rotate(rg.rot);
      g.strokeStyle = rgba(col, a); g.fillStyle = rgba(col, a);
      if (rg.kind === "ticks") {
        g.lineWidth = 1;
        for (let i = 0; i < rg.n * rev; i++) {
          const an = (i / rg.n) * TAU, len = i % 6 === 0 ? 7 : 3;
          g.beginPath(); g.moveTo(Math.cos(an) * r, Math.sin(an) * r); g.lineTo(Math.cos(an) * (r + len), Math.sin(an) * (r + len)); g.stroke();
        }
      } else if (rg.kind === "seg") {
        g.lineWidth = 1.6;
        const gap = Math.min(0.25, TAU / rg.n * 0.3);
        for (let i = 0; i < rg.n; i++) {
          if ((i + Math.floor(rg.seed)) % 5 === 3) continue;
          const st = (i / rg.n) * TAU;
          g.beginPath(); g.arc(0, 0, r, st, st + (TAU / rg.n - gap) * rev); g.stroke();
        }
      } else if (rg.kind === "dash") {
        g.lineWidth = 1; g.setLineDash([2, 5, 14, 5]);
        g.beginPath(); g.arc(0, 0, r, 0, TAU * rev); g.stroke(); g.setLineDash([]);
      } else if (rg.kind === "twin") {
        g.lineWidth = 0.8;
        for (const d of [0, 4]) { g.beginPath(); g.arc(0, 0, r + d, 0.3, 0.3 + (TAU - 0.9) * rev); g.stroke(); }
      } else if (rg.kind === "blocks") {
        for (let i = 0; i < rg.n; i++) {
          const on = Math.sin(i * 12.9898 + rg.seed + Math.floor(t * 1.5 + i * 0.13)) > 0.1;
          if (!on) continue;
          const st = (i / rg.n) * TAU;
          g.lineWidth = 3.2; g.beginPath(); g.arc(0, 0, r, st, st + TAU / rg.n * 0.55); g.stroke();
        }
      } else if (rg.kind === "breathe") {
        g.lineWidth = 2.4;
        for (let i = 0; i < rg.n; i++) {
          const st = (i / rg.n) * TAU, span = (TAU / rg.n) * (0.25 + 0.35 * (0.5 + 0.5 * Math.sin(t * 0.7 + i * 2 + rg.seed)));
          g.beginPath(); g.arc(0, 0, r, st, st + span * rev); g.stroke();
          g.lineWidth = 1;
          g.beginPath(); g.moveTo(Math.cos(st) * (r - 5), Math.sin(st) * (r - 5)); g.lineTo(Math.cos(st) * (r + 5), Math.sin(st) * (r + 5)); g.stroke();
          g.lineWidth = 2.4;
        }
      } else if (rg.kind === "beads") {
        g.lineWidth = 0.6; g.strokeStyle = rgba(col, a * 0.35);
        g.beginPath(); g.arc(0, 0, r, 0, TAU); g.stroke();
        for (let i = 0; i < rg.n; i++) {
          const an = (i / rg.n) * TAU + Math.sin(t * 0.5 + i) * 0.2;
          g.fillStyle = rgba(col, Math.min(1, a * 1.2));
          const bx = Math.cos(an) * r, by = Math.sin(an) * r;
          g.beginPath(); g.arc(bx, by, 2.2, 0, TAU); g.fill();
          g.fillStyle = rgba(col, a * 0.18); g.beginPath(); g.arc(bx, by, 6, 0, TAU); g.fill();
        }
      }
      g.restore();
    }
  }

  project(pts, out, radius, yaw, pitch, deform) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    for (let i = 0; i < pts.length; i++) {
      const q = pts[i], d = deform ? deform(q) : 1;
      const x = q.x * d, y = q.y * d, z = q.z * d;
      const x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
      const y1 = y * cp - z1 * sp, z2 = y * sp + z1 * cp;
      const f = 3.2 / (3.2 - z2);
      const o = out[i]; o.x = x1 * radius * f; o.y = y1 * radius * f; o.z = z2;
    }
  }

  drawEdges(edges, P, col, alphaFront, alphaBack, width) {
    const g = this.g;
    const buckets = [[], [], []];
    for (const [a, b] of edges) {
      const z = (P[a].z + P[b].z) * 0.5;
      buckets[z < -0.35 ? 0 : z < 0.35 ? 1 : 2].push(a, b);
    }
    const al = [alphaBack, (alphaBack + alphaFront) / 2, alphaFront];
    g.lineWidth = width;
    buckets.forEach((bk, i) => {
      if (!bk.length) return;
      g.strokeStyle = rgba(col, al[i]);
      g.beginPath();
      for (let j = 0; j < bk.length; j += 2) { const A = P[bk[j]], B = P[bk[j + 1]]; g.moveTo(A.x, A.y); g.lineTo(B.x, B.y); }
      g.stroke();
    });
  }

  draw(dt) {
    const g = this.g, w = this.w, h = this.h, p = this.p, t = this.t, col = p.color;
    const motion = this.reduce ? 0.35 : 1;
    // Fundo
    const bg = g.createRadialGradient(w * 0.5, h * 0.45, 0, w * 0.5, h * 0.45, Math.max(w, h) * 0.8);
    if (this.blue) { bg.addColorStop(0, "#0b2470"); bg.addColorStop(0.5, "#05134a"); bg.addColorStop(1, "#010720"); }
    else { bg.addColorStop(0, "#081521"); bg.addColorStop(0.55, "#040a12"); bg.addColorStop(1, "#020408"); }
    g.fillStyle = bg; g.fillRect(0, 0, w, h);
    if (this.blue) g.drawImage(this.gridSprite(), 0, 0, w, h);

    const cx = this.pos.x * w, cy = this.pos.y * h;
    const R = Math.min(w, h) * 0.14 * this.pos.scale * (this.w < 640 ? 1.25 : 1);
    const ease = 1 - Math.pow(1 - this.boot, 3);
    const lvl = this.level, energy = p.energy + lvl * 0.5;
    const breathe = 0.5 + 0.5 * Math.sin(t * 1.6);

    // Campo estelar
    for (const s of this.stars) {
      const px = ((s.x + t * 0.002 * s.z) % 1) * w, py = s.y * h;
      g.fillStyle = `rgba(190,230,255,${(0.22 + 0.3 * Math.sin(t * 1.5 + s.tw)) * s.z * ease})`;
      g.fillRect(px, py, s.z * 1.3, s.z * 1.3);
    }

    // Retícula radial tênue
    g.strokeStyle = rgba(col, 0.035 * ease); g.lineWidth = 1;
    for (let i = 0; i < 24; i++) {
      const a = (i / 24) * TAU;
      g.beginPath(); g.moveTo(cx + Math.cos(a) * R * 2.4, cy + Math.sin(a) * R * 2.4);
      g.lineTo(cx + Math.cos(a) * R * (i % 2 ? 3.4 : 4.6), cy + Math.sin(a) * R * (i % 2 ? 3.4 : 4.6)); g.stroke();
    }
    for (let i = 1; i <= 3; i++) { g.beginPath(); g.arc(cx, cy, R * (2.4 + i * 0.85), 0, TAU); g.stroke(); }

    let gx = 0, gy = 0;
    if (t < this.glitchUntil && !this.reduce) { gx = (Math.random() - 0.5) * 10; gy = (Math.random() - 0.5) * 4; }
    g.save(); g.translate(cx + gx, cy + gy);
    g.globalCompositeOperation = "lighter";
    const spr = this.glow(col);

    // Halo
    const halo = g.createRadialGradient(0, 0, R * 0.1, 0, 0, R * (2.3 + lvl * 0.6));
    halo.addColorStop(0, rgba(col, 0.2 * energy * ease)); halo.addColorStop(0.4, rgba(col, 0.06 * energy * ease)); halo.addColorStop(1, rgba(col, 0));
    g.fillStyle = halo; g.beginPath(); g.arc(0, 0, R * 2.9, 0, TAU); g.fill();

    if (this.style === "fios") {
      this.drawStrands(g, R, col, ease, energy, lvl, t, dt, motion);
      g.restore(); g.globalCompositeOperation = "source-over";
      return;
    }

    // ---------------------------------------------------------------- esfera neural
    this.yaw += dt * p.spin * motion * (1 + lvl * 0.8);
    const pitch = 0.42 + 0.12 * Math.sin(t * 0.21);
    const radius = R * 0.98 * p.spread * (0.25 + 0.75 * ease);
    const ripple = p.ripple * lvl, chaos = p.chaos;
    const deform = (q) => 1 + 0.035 * breathe
      + ripple * 0.16 * Math.sin(q.y * 7 - t * 9 + q.seed * 0.3)
      + ripple * 0.08 * Math.sin((q.x + q.z) * 9 + t * 6)
      + chaos * 0.12 * Math.sin(t * 23 + q.seed * 7);
    this.project(this.outer, this.proj, radius, this.yaw, pitch, deform);
    this.project(this.inner, this.projIn, radius * 0.52, -this.yaw * 1.6, pitch + 0.5, (q) => 1 + 0.06 * Math.sin(t * 2 + q.seed));

    // esfera interna (densa, mais tênue)
    this.drawEdges(this.innerEdges, this.projIn, col, 0.32 * ease, 0.06 * ease, 0.8);
    // filamentos externos
    this.drawEdges(this.outerEdges, this.proj, col, (0.42 + 0.25 * energy) * ease, 0.05 * ease, 0.9);

    // nós
    for (let i = 0; i < this.proj.length; i++) {
      const P = this.proj[i], depth = (P.z + 1) / 2, hub = this.outer[i].hub;
      if (depth < 0.35 && !hub) continue;
      const s = (hub ? 9 : 4.5) * (0.5 + depth) * (1 + lvl * 0.6) * (R / 120);
      g.globalAlpha = (0.15 + 0.85 * depth) * ease * (hub ? 0.9 : 0.6);
      g.drawImage(spr, P.x - s, P.y - s, s * 2, s * 2);
    }
    g.globalAlpha = 1;

    // pulsos de dados viajando pelos filamentos
    this.pulseAcc += dt * p.pulses * motion;
    while (this.pulseAcc >= 1) {
      this.pulseAcc -= 1;
      if (this.pulses.length < 60) this.pulses.push({ e: (Math.random() * this.outerEdges.length) | 0, u: 0, v: 1.2 + Math.random() * 1.6, hops: 2 + (Math.random() * 4 | 0) });
    }
    g.lineWidth = 1.6;
    for (let i = this.pulses.length - 1; i >= 0; i--) {
      const q = this.pulses[i];
      q.u += dt * q.v * (0.6 + p.speed * 0.6);
      if (q.u >= 1) {
        // continua por um filamento vizinho (efeito de "pensamento" percorrendo a rede)
        if (--q.hops <= 0) { this.pulses.splice(i, 1); continue; }
        const end = this.outerEdges[q.e][1];
        const next = this.outerEdges.findIndex(([a, b], j) => j !== q.e && (a === end || b === end));
        if (next < 0) { this.pulses.splice(i, 1); continue; }
        if (this.outerEdges[next][0] !== end) this.outerEdges[next].reverse();
        q.e = next; q.u = 0;
      }
      const [a, b] = this.outerEdges[q.e], A = this.proj[a], B = this.proj[b];
      const x = lerp(A.x, B.x, q.u), y = lerp(A.y, B.y, q.u), z = lerp(A.z, B.z, q.u), depth = (z + 1) / 2;
      const tail = Math.max(0, q.u - 0.35);
      g.strokeStyle = rgba(mix(col, [255, 255, 255], 0.5), (0.25 + 0.7 * depth) * ease);
      g.beginPath(); g.moveTo(lerp(A.x, B.x, tail), lerp(A.y, B.y, tail)); g.lineTo(x, y); g.stroke();
      const s = 6 * (0.5 + depth) * (R / 120);
      g.globalAlpha = (0.3 + 0.7 * depth) * ease;
      g.drawImage(spr, x - s, y - s, s * 2, s * 2);
      g.globalAlpha = 1;
    }

    // núcleo
    const coreR = R * (0.2 + 0.04 * breathe + lvl * 0.12) * ease;
    g.drawImage(spr, -coreR * 2.2, -coreR * 2.2, coreR * 4.4, coreR * 4.4);
    g.fillStyle = `rgba(255,255,255,${0.85 * ease})`;
    g.beginPath(); g.arc(0, 0, coreR * 0.32, 0, TAU); g.fill();

    // ---------------------------------------------------------------- anéis giroscópicos (3D)
    const cpt = Math.cos(pitch * 0.6), spt = Math.sin(pitch * 0.6);
    this.gyros.forEach((gy3, gi) => {
      const spin = t * gy3.speed * (0.4 + p.speed) * motion;
      const rr = R * gy3.r * p.spread * (0.5 + 0.5 * ease);
      const ctx = Math.cos(gy3.tx), stx = Math.sin(gy3.tx), ctz = Math.cos(gy3.tz + t * 0.05 * gy3.speed), stz = Math.sin(gy3.tz + t * 0.05 * gy3.speed);
      const N = 120, pts = [];
      for (let i = 0; i <= N; i++) {
        const a = (i / N) * TAU + spin;
        let x = Math.cos(a), y = 0, z = Math.sin(a);
        let y1 = y * ctx - z * stx, z1 = y * stx + z * ctx;          // inclinação em X
        let x2 = x * ctz - y1 * stz, y2 = x * stz + y1 * ctz;         // inclinação em Z
        const y3 = y2 * cpt - z1 * spt, z3 = y2 * spt + z1 * cpt;     // câmera
        const f = 3.2 / (3.2 - z3);
        pts.push([x2 * rr * f, y3 * rr * f, z3, a]);
      }
      g.lineWidth = gi === 1 ? 1.4 : 1;
      for (let i = 0; i < N; i++) {
        const A = pts[i], B = pts[i + 1], depth = ((A[2] + B[2]) / 2 + 1) / 2;
        if (i / N > ease) break;
        g.strokeStyle = rgba(col, (0.06 + 0.5 * depth * depth) * ease);
        g.beginPath(); g.moveTo(A[0], A[1]); g.lineTo(B[0], B[1]); g.stroke();
        if (i % 10 === 0) {                                     // marcas
          g.fillStyle = rgba(col, (0.1 + 0.6 * depth) * ease);
          g.fillRect(A[0] - 1, A[1] - 1, 2, 2);
        }
      }
      for (let b = 0; b < gy3.beads; b++) {                     // contas brilhantes
        const P = pts[Math.floor(((b / gy3.beads) * N + t * 14 * (gi + 1) * motion) % N)];
        const depth = (P[2] + 1) / 2, s = 7 * (0.5 + depth) * (R / 120);
        g.globalAlpha = (0.25 + 0.75 * depth) * ease;
        g.drawImage(spr, P[0] - s, P[1] - s, s * 2, s * 2);
      }
      g.globalAlpha = 1;
    });

    // ---------------------------------------------------------------- anéis de HUD (plano da tela)
    for (let i = 0; i < 5; i++) this.rot[i] += dt * p.speed * motion * [0.08, -0.22, 0.4, -0.12, 0.6][i];
    for (const rg of this.rings) rg.rot += dt * rg.speed * motion * (0.6 + p.speed * 0.8 + energy * 0.6);
    this.drawRings(g, R * p.spread, col, ease, energy, t);

    // anel de voz: barras radiais pelo nível de áudio
    const N = this.waves.length, base = R * 1.58 * p.spread;
    for (let i = 0; i < N; i++) {
      const a = (i / N) * TAU;
      const tgt = lvl * (0.3 + 0.7 * Math.abs(Math.sin(a * 5 + t * 7) * Math.cos(a * 3 - t * 4)));
      this.waves[i] = lerp(this.waves[i], tgt, 0.3);
    }
    g.save(); g.rotate(this.rot[3]);
    g.lineWidth = 1.2;
    for (let i = 0; i < N; i++) {
      const a = (i / N) * TAU, v = this.waves[i];
      g.strokeStyle = rgba(col, (0.18 + v * 0.8) * ease);
      g.beginPath(); g.moveTo(Math.cos(a) * base, Math.sin(a) * base);
      g.lineTo(Math.cos(a) * (base + 2 + v * R * 0.5), Math.sin(a) * (base + 2 + v * R * 0.5)); g.stroke();
    }
    g.restore();

    // escala graduada com numeração
    const rs = R * 1.82 * p.spread;
    g.save(); g.rotate(this.rot[0]);
    g.strokeStyle = rgba(col, 0.2 * ease); g.lineWidth = 1;
    g.beginPath(); g.arc(0, 0, rs, 0, TAU * ease); g.stroke();
    for (let d = 0; d < 360; d += 2) {
      const a = (d / 360) * TAU, major = d % 30 === 0, mid = d % 10 === 0;
      if (d / 360 > ease) break;
      const len = major ? 9 : mid ? 5 : 2.5;
      g.strokeStyle = rgba(col, (major ? 0.6 : mid ? 0.35 : 0.18) * ease);
      g.beginPath(); g.moveTo(Math.cos(a) * rs, Math.sin(a) * rs); g.lineTo(Math.cos(a) * (rs + len), Math.sin(a) * (rs + len)); g.stroke();
    }
    if (R > 70) {
      g.fillStyle = rgba(col, 0.45 * ease); g.font = `${Math.max(8, R * 0.07) | 0}px "JetBrains Mono", monospace`;
      g.textAlign = "center"; g.textBaseline = "middle";
      for (let d = 0; d < 360; d += 30) {
        if (d === 90) continue;   // abaixo do núcleo fica o rótulo de estado
        const a = (d / 360) * TAU, rr = rs + 18;
        g.save(); g.translate(Math.cos(a) * rr, Math.sin(a) * rr); g.rotate(a + Math.PI / 2);
        g.fillText(String(d).padStart(3, "0"), 0, 0); g.restore();
      }
    }
    g.restore();

    // arcos segmentados com "colchetes"
    const ra = R * 1.7 * p.spread;
    g.save(); g.rotate(this.rot[1]);
    g.lineWidth = 2.2;
    for (let j = 0; j < 4; j++) {
      const st = (j / 4) * TAU + 0.2, span = (TAU / 4) * (0.42 + 0.12 * Math.sin(t * 0.6 + j));
      let a = 0.7;
      if (p.dash > 0.5) a *= 0.35 + 0.65 * ((Math.floor(t * 4) + j) % 4 === 0 ? 1 : 0.25);
      g.strokeStyle = rgba(col, a * ease);
      g.beginPath(); g.arc(0, 0, ra, st, st + span * ease); g.stroke();
      g.lineWidth = 1;
      for (const e of [st, st + span * ease]) {
        g.beginPath(); g.moveTo(Math.cos(e) * (ra - 6), Math.sin(e) * (ra - 6)); g.lineTo(Math.cos(e) * (ra + 6), Math.sin(e) * (ra + 6)); g.stroke();
      }
      g.lineWidth = 2.2;
    }
    g.restore();

    // anel externo tracejado + scanners
    const ro = R * 2.12 * p.spread;
    g.save(); g.rotate(this.rot[2]);
    g.setLineDash([1, 7]); g.lineWidth = 1; g.strokeStyle = rgba(col, 0.3 * ease);
    g.beginPath(); g.arc(0, 0, ro, 0, TAU); g.stroke(); g.setLineDash([]);
    g.lineWidth = 1.6; g.strokeStyle = rgba(col, (0.45 + 0.4 * energy) * ease);
    for (let j = 0; j < 2; j++) { const st = j * Math.PI; g.beginPath(); g.arc(0, 0, ro, st, st + 0.5); g.stroke(); }
    g.restore();

    // anel interno fino de precisão
    const ri = R * 1.5 * p.spread;
    g.save(); g.rotate(this.rot[4] * 0.5);
    g.strokeStyle = rgba(col, 0.14 * ease); g.lineWidth = 1;
    g.beginPath(); g.arc(0, 0, ri, 0, TAU); g.stroke();
    for (let j = 0; j < 3; j++) {
      const st = (j / 3) * TAU;
      g.strokeStyle = rgba(col, 0.5 * ease);
      g.beginPath(); g.arc(0, 0, ri, st, st + 0.12); g.stroke();
    }
    g.restore();

    // varredura (pesquisando)
    if (p.sweep > 0.02 && g.createConicGradient) {
      const a = t * 2.4 * motion, sw = g.createConicGradient(a, 0, 0);
      sw.addColorStop(0, rgba(col, 0.26 * p.sweep)); sw.addColorStop(0.1, rgba(col, 0)); sw.addColorStop(1, rgba(col, 0));
      g.fillStyle = sw; g.beginPath(); g.arc(0, 0, rs, 0, TAU); g.fill();
    }

    // leitura de nível (valor real do áudio)
    if (R > 70) {
      g.fillStyle = rgba(col, 0.55 * ease); g.font = `${Math.max(9, R * 0.075) | 0}px "JetBrains Mono", monospace`;
      g.textAlign = "left"; g.textBaseline = "middle";
      const lx = Math.cos(-0.62) * (ro + 14), ly = Math.sin(-0.62) * (ro + 14);
      g.fillText(`NV ${String(Math.round(lvl * 100)).padStart(3, "0")}`, lx, ly);
      g.strokeStyle = rgba(col, 0.35 * ease); g.lineWidth = 1;
      g.beginPath(); g.moveTo(Math.cos(-0.62) * ro, Math.sin(-0.62) * ro); g.lineTo(lx - 4, ly); g.stroke();
    }

    g.restore();
    g.globalCompositeOperation = "source-over";

    if (t < this.glitchUntil && !this.reduce) {
      g.fillStyle = "rgba(255,77,100,0.06)";
      for (let i = 0; i < 6; i++) g.fillRect(0, Math.random() * h, w, 2 + Math.random() * 6);
    }
  }
}
