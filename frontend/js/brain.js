// Mapa neural do cérebro (cofre Obsidian): habilidades, temas e notas como neurônios em 3D.
// Layout por forças, revelação em onda a partir do núcleo, sinapses com pulsos de dados, destaque para o que é novo.

const KIND = {
  core: { r: 9, label: true },
  skill: { r: 5.2, label: true },
  tag: { r: 3.4, label: true },
  map: { r: 4, label: true },
  note: { r: 2.6, label: false },
  vault: { r: 1.9, label: false },
};
const GOLD = [255, 214, 120];
const MASS = { core: 4, skill: 3, tag: 2, map: 2, note: 1.2, vault: 1 };
const SHELL = { tag: 0.34, map: 0.3, skill: 0.62, note: 0.7, vault: 1.0 };   // camadas: núcleo → temas → habilidades → notas

function hash(s) { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967296; }

export class BrainMap {
  constructor(canvas, { onSelect } = {}) {
    this.cv = canvas; this.ctx = canvas.getContext("2d");
    this.onSelect = onSelect || (() => {});
    this.nodes = []; this.edges = []; this.pulses = [];
    this.color = [65, 227, 255];
    this.yaw = 0; this.pitch = -0.28; this.zoom = 1; this.t0 = 0; this.running = false;
    this.hover = null; this.selected = null; this.drag = null; this.idleSpin = 1;
    this.sprites = new Map();
    canvas.addEventListener("pointerdown", (e) => { this.drag = { x: e.clientX, y: e.clientY, yaw: this.yaw, pitch: this.pitch, moved: false }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", (e) => {
      const r = canvas.getBoundingClientRect(); this.mouse = { x: e.clientX - r.left, y: e.clientY - r.top };
      if (this.drag) {
        const dx = e.clientX - this.drag.x, dy = e.clientY - this.drag.y;
        if (Math.abs(dx) + Math.abs(dy) > 3) this.drag.moved = true;
        this.yaw = this.drag.yaw + dx * 0.006; this.pitch = Math.max(-1.2, Math.min(1.2, this.drag.pitch + dy * 0.006));
        this.idleSpin = 0;
      }
    });
    canvas.addEventListener("pointerup", () => {
      if (this.drag && !this.drag.moved) { this.selected = this.hover; this.onSelect(this.hover); }
      this.drag = null; setTimeout(() => { this.idleSpin = 1; }, 4000);
    });
    canvas.addEventListener("pointerleave", () => { this.mouse = null; });
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); this.zoom = Math.max(0.5, Math.min(2.6, this.zoom * (e.deltaY > 0 ? 0.92 : 1.08))); }, { passive: false });
  }

  setColor(rgb) { this.color = rgb; this.sprites.clear(); }

  load(graph) {
    const byId = new Map();
    const nodes = graph.nodes.map((n) => {
      const k = KIND[n.kind] || KIND.note;
      const u = hash(n.id), v = hash(n.id + "#"), w = hash(n.id + "$");
      const th = u * Math.PI * 2, ph = Math.acos(2 * v - 1), rad = n.kind === "core" ? 0 : n.kind === "tag" ? 0.55 : 0.9 + w * 0.3;
      const o = { ...n, r: k.r + Math.min(4, Math.sqrt(n.degree || 0) * 0.7), lbl: k.label || n.new,
        x: rad * Math.sin(ph) * Math.cos(th), y: rad * Math.cos(ph), z: rad * Math.sin(ph) * Math.sin(th),
        vx: 0, vy: 0, vz: 0, nb: [], depth: 99, phase: u * 6.28 };
      byId.set(n.id, o); return o;
    });
    const edges = [];
    for (const [a, b] of graph.edges) {
      const A = byId.get(a), B = byId.get(b); if (!A || !B) continue;
      A.nb.push(B); B.nb.push(A); edges.push({ a: A, b: B, w: hash(a + b) });
    }
    // profundidade a partir do núcleo (onda de revelação); nós soltos entram por último
    const core = byId.get("core");
    if (core) { core.depth = 0; const q = [core]; while (q.length) { const n = q.shift(); for (const m of n.nb) if (m.depth > n.depth + 1) { m.depth = n.depth + 1; q.push(m); } } }
    const maxD = Math.max(1, ...nodes.filter((n) => n.depth < 99).map((n) => n.depth));
    for (const n of nodes) { if (n.depth === 99) n.depth = maxD + 1; n.reveal = 0.35 + n.depth * 0.55 + hash(n.id + "r") * 0.5; }
    this.layout(nodes, edges, core);
    this.nodes = nodes; this.edges = edges; this.pulses = [];
    this.newNodes = nodes.filter((n) => n.new);
    this.t0 = performance.now() / 1000;
    this.hover = this.selected = null;
  }

  layout(nodes, edges, core) {
    const N = nodes.length, iters = N > 260 ? 110 : 170;
    for (let it = 0; it < iters; it++) {
      const cool = 1 - it / iters;
      for (let i = 0; i < N; i++) {
        const a = nodes[i];
        for (let j = i + 1; j < N; j++) {
          const b = nodes[j];
          let dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z; let d2 = dx * dx + dy * dy + dz * dz + 1e-4;
          const mm = (MASS[a.kind] || 1) * (MASS[b.kind] || 1);
          if (d2 > 0.6 * mm) continue;
          const f = 0.0011 * mm / d2; dx *= f; dy *= f; dz *= f;
          a.vx += dx; a.vy += dy; a.vz += dz; b.vx -= dx; b.vy -= dy; b.vz -= dz;
        }
      }
      for (const e of edges) {
        const { a, b } = e; const rest = a.kind === "core" || b.kind === "core" ? 0.42 : a.kind === "vault" || b.kind === "vault" ? 0.16 : 0.24;
        const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z, d = Math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6;
        const f = (d - rest) * 0.045 / d;
        a.vx += dx * f; a.vy += dy * f; a.vz += dz * f; b.vx -= dx * f; b.vy -= dy * f; b.vz -= dz * f;
      }
      for (const n of nodes) {
        if (n === core) { n.x = n.y = n.z = 0; n.vx = n.vy = n.vz = 0; continue; }
        const rr = Math.hypot(n.x, n.y, n.z) + 1e-6, k = ((SHELL[n.kind] || 0.8) - rr) * 0.05 / rr;   // mola para a camada
        n.vx += n.x * k; n.vy += n.y * k; n.vz += n.z * k;
        n.x += n.vx * cool; n.y += n.vy * cool; n.z += n.vz * cool; n.vx *= 0.55; n.vy *= 0.55; n.vz *= 0.55;
      }
    }
    let m = 0.001; for (const n of nodes) m = Math.max(m, Math.hypot(n.x, n.y, n.z));
    for (const n of nodes) { n.x /= m; n.y /= m; n.z /= m; }
  }

  sprite(rgb, size) {
    const key = rgb.join(",") + size; let c = this.sprites.get(key); if (c) return c;
    c = document.createElement("canvas"); c.width = c.height = size * 2;
    const g = c.getContext("2d"), gr = g.createRadialGradient(size, size, 0, size, size, size);
    gr.addColorStop(0, `rgba(255,255,255,1)`); gr.addColorStop(0.18, `rgba(${rgb},0.95)`); gr.addColorStop(0.45, `rgba(${rgb},0.25)`); gr.addColorStop(1, `rgba(${rgb},0)`);
    g.fillStyle = gr; g.fillRect(0, 0, size * 2, size * 2); this.sprites.set(key, c); return c;
  }

  start() { if (this.running) return; this.running = true; this.last = performance.now(); const loop = (t) => { if (!this.running) return; this.frame(t); requestAnimationFrame(loop); }; requestAnimationFrame(loop); }
  stop() { this.running = false; }

  frame(now) {
    const cv = this.cv, ctx = this.ctx, dpr = Math.min(2, devicePixelRatio || 1);
    const W = cv.clientWidth, H = cv.clientHeight;
    if (cv.width !== Math.round(W * dpr) || cv.height !== Math.round(H * dpr)) { cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    const dt = Math.min(0.05, (now - this.last) / 1000); this.last = now;
    const t = now / 1000 - this.t0;
    this.yaw += dt * 0.07 * this.idleSpin;
    const cy = Math.cos(this.yaw), sy = Math.sin(this.yaw), cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);
    const R = Math.min(W * 0.8, H) * 0.37 * this.zoom, ox = W / 2, oy = H / 2 + 4, col = this.color.join(",");
    const intro = Math.min(1, t / 1.6), scale = 0.55 + 0.45 * (1 - Math.pow(1 - intro, 3));
    for (const n of this.nodes) {
      const breathe = 1 + 0.012 * Math.sin(t * 0.9 + n.phase);
      let x = n.x * breathe, y = n.y * breathe, z = n.z * breathe;
      const x1 = x * cy - z * sy, z1 = x * sy + z * cy;
      const y2 = y * cp - z1 * sp, z2 = y * sp + z1 * cp;
      const p = 2.6 / (2.6 + z2);
      n.sx = ox + x1 * R * p * scale; n.sy = oy + y2 * R * p * scale; n.sz = z2; n.sp = p;
      n.vis = Math.max(0, Math.min(1, (t - n.reveal) / 0.6));
    }
    // hover
    this.hover = null;
    if (this.mouse) { let best = 16; for (const n of this.nodes) { if (n.vis < 0.5) continue; const d = Math.hypot(n.sx - this.mouse.x, n.sy - this.mouse.y); if (d < best) { best = d; this.hover = n; } } }
    cv.style.cursor = this.hover ? "pointer" : this.drag ? "grabbing" : "grab";
    const focus = this.hover || this.selected;
    const lit = new Set(focus ? [focus, ...focus.nb] : []);

    ctx.globalCompositeOperation = "lighter";
    // sinapses
    for (const e of this.edges) {
      const v = Math.min(e.a.vis, e.b.vis); if (v <= 0) continue;
      const depth = (2 - (e.a.sz + e.b.sz) / 2) / 3;
      const hot = lit.has(e.a) && lit.has(e.b) && (e.a === focus || e.b === focus);
      const isNew = e.a.new || e.b.new;
      const rgb = isNew ? GOLD.join(",") : col;
      let a = (e.a.kind === "vault" || e.b.kind === "vault" ? 0.07 : 0.16) * depth * v;
      if (hot) a = 0.7; else if (focus) a *= 0.45; if (isNew) a = Math.max(a, 0.32 * v);
      ctx.strokeStyle = `rgba(${rgb},${a.toFixed(3)})`; ctx.lineWidth = hot || isNew ? 1.3 : 0.7;
      ctx.beginPath(); ctx.moveTo(e.a.sx, e.a.sy);
      const mx = (e.a.sx + e.b.sx) / 2 + (e.w - 0.5) * 14, my = (e.a.sy + e.b.sy) / 2 + (hash(e.b.id) - 0.5) * 14;
      ctx.quadraticCurveTo(mx, my, e.b.sx, e.b.sy); ctx.stroke();
      e.mx = mx; e.my = my;
    }
    // pulsos de dados viajando pelas sinapses (mais frequentes nas novas)
    if (this.edges.length && this.pulses.length < 70) {
      const spawn = Math.random() < 0.6 ? 1 : 0;
      for (let i = 0; i < spawn; i++) {
        const pool = this.newNodes.length && Math.random() < 0.45 ? this.edges.filter((e) => e.a.new || e.b.new) : this.edges;
        const e = pool[(Math.random() * pool.length) | 0];
        if (e && Math.min(e.a.vis, e.b.vis) > 0.9) this.pulses.push({ e, k: 0, dir: Math.random() < 0.5, s: 0.5 + Math.random() * 0.9 });
      }
    }
    this.pulses = this.pulses.filter((p) => (p.k += dt * p.s) < 1);
    for (const p of this.pulses) {
      const { e } = p, k = p.dir ? p.k : 1 - p.k, u = 1 - k;
      const x = u * u * e.a.sx + 2 * u * k * e.mx + k * k * e.b.sx, y = u * u * e.a.sy + 2 * u * k * e.my + k * k * e.b.sy;
      const rgb = e.a.new || e.b.new ? GOLD : this.color, s = 10;
      ctx.globalAlpha = Math.sin(p.k * Math.PI) * 0.9; ctx.drawImage(this.sprite(rgb, 16), x - s, y - s, s * 2, s * 2);
    }
    ctx.globalAlpha = 1;
    // neurônios (de trás para frente)
    const order = [...this.nodes].sort((a, b) => b.sz - a.sz);
    for (const n of order) {
      if (n.vis <= 0) continue;
      const depth = Math.max(0.25, (2 - n.sz) / 2.6);
      const pop = n.vis < 1 ? 1 + Math.sin(n.vis * Math.PI) * 0.8 : 1;
      let r = n.r * n.sp * pop * (n === focus ? 1.5 : 1);
      const rgb = n.new ? GOLD : n.kind === "vault" ? this.color.map((c) => Math.round(c * 0.75 + 30)) : this.color;
      if (n.kind === "core") r *= 1 + 0.08 * Math.sin(t * 2.2);
      const g = r * (n.kind === "core" ? 6 : n.kind === "skill" || n.new ? 4.2 : 3.2);
      ctx.globalAlpha = Math.min(1, depth * n.vis * (focus && !lit.has(n) ? 0.45 : 1));
      ctx.drawImage(this.sprite(rgb, 48), n.sx - g, n.sy - g, g * 2, g * 2);
      if (n.kind === "skill" || n.kind === "core" || n.new) {
        ctx.strokeStyle = `rgba(${rgb.join(",")},${(0.55 * depth).toFixed(3)})`; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(n.sx, n.sy, r * 1.9, 0, Math.PI * 2); ctx.stroke();
      }
      if (n.new) {                                   // habilidade recém-aprendida: ondas de assimilação
        for (let i = 0; i < 3; i++) {
          const k = ((t * 0.55 + i / 3) % 1);
          ctx.strokeStyle = `rgba(${GOLD.join(",")},${((1 - k) * 0.7).toFixed(3)})`;
          ctx.beginPath(); ctx.arc(n.sx, n.sy, r * (2 + k * 9), 0, Math.PI * 2); ctx.stroke();
        }
      }
    }
    ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
    // rótulos
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    const rank = (n) => (n === focus ? 0 : n.kind === "core" ? 1 : n.new ? 2 : lit.has(n) ? 3 : n.kind === "skill" ? 4 + n.sz : 6 + n.sz);
    const placed = [];
    const labelled = this.nodes.filter((n) => n.vis >= 0.7 && (n.lbl || n === focus || lit.has(n))).sort((a, b) => rank(a) - rank(b));
    for (const n of labelled) {
      const w0 = Math.min(34, n.label.length) * 6.2 + 8, off0 = n.r * n.sp * 2.2 + 4;
      const box = [n.sx - w0 / 2, n.sy + off0, n.sx + w0 / 2, n.sy + off0 + (n.new ? 28 : 14)];
      if (rank(n) > 3 && placed.some((b) => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) continue;
      placed.push(box);
      const depth = Math.max(0.3, (2 - n.sz) / 2.4);
      const big = n.kind === "core" || n.new || n === focus;
      ctx.font = `${big ? 600 : 500} ${big ? 12.5 : n.kind === "tag" ? 10 : 11}px "Segoe UI", system-ui, sans-serif`;
      const label = n.label.length > 34 ? n.label.slice(0, 33) + "…" : n.label;
      const a = Math.min(1, depth) * (focus && !lit.has(n) ? 0.35 : 1);
      ctx.fillStyle = n.new ? `rgba(255,232,180,${a})` : n.kind === "tag" ? `rgba(${col},${a * 0.8})` : `rgba(230,250,255,${a * 0.92})`;
      const off = n.r * n.sp * 2.2 + 4;
      ctx.fillText(n.kind === "core" ? label.split("").join(" ") : label, n.sx, n.sy + off);
      if (n.new) { ctx.font = `600 9px "Segoe UI", system-ui, sans-serif`; ctx.fillStyle = `rgba(255,214,120,${a})`; ctx.fillText("NOVA HABILIDADE", n.sx, n.sy + off + 15); }
    }
  }
}
