// Apresentação guiada de notícias: a notícia narrada fica no centro; as já apresentadas viram janelas de vidro
// que se acomodam nos arredores (colunas laterais), mantendo o centro limpo para a próxima.
import { fmtDate } from "./news.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ago = (h) => h == null ? "" : h < 1 ? `há ${Math.max(1, Math.round(h * 60))} min` : h < 24 ? `há ${Math.round(h)} h` : `há ${Math.round(h / 24)} d`;

export class Briefing {
  constructor(root, { onOpen, onClose, onPick } = {}) {
    this.root = root; this.stage = root.querySelector(".bf-stage");
    this.counter = root.querySelector(".bf-count"); this.bar = root.querySelector(".bf-bar");
    this.next = root.querySelector(".bf-next");
    this.onOpen = onOpen || (() => {}); this.onClose = onClose || (() => {}); this.onPick = onPick || (() => {});
    this.cards = []; this.focusIdx = -1; this.done = false;
    root.querySelector(".bf-close").onclick = () => this.onClose();
    // clique: janela lateral volta ao centro e é lida de novo; a do centro abre a matéria no navegador
    this.stage.addEventListener("click", (e) => {
      const c = e.target.closest(".gwin"); if (!c) return;
      if (c.classList.contains("focus")) { if (c.dataset.link) this.onOpen(c.dataset.link); }
      else if (c.classList.contains("docked")) this.onPick(c.dataset.id);
    });
    new ResizeObserver(() => this.place()).observe(this.stage);
  }

  get active() { return !this.root.hidden; }

  // Cartão de carregamento no centro (antes do briefing): título, subtítulo e etapas que acendem em sequência.
  loading({ title, subtitle = "", steps = [] } = {}) {
    this.root.hidden = false; this.done = false; this.cards = []; this.focusIdx = -1;
    this.bar.innerHTML = ""; this.counter.textContent = ""; this.next.textContent = "";
    this.stage.innerHTML = `<div class="bf-loading gwin focus"><div class="gw-cat">Briefing matinal</div><h3>${esc(title)}</h3>
      <p>${esc(subtitle)}</p><div class="bf-steps">${steps.map((s, i) => `<span style="--i:${i}">${esc(s)}</span>`).join("")}</div></div>`;
  }

  start(items) {
    this.root.hidden = false; this.done = false; this.focusIdx = -1;
    this.stage.innerHTML = ""; this.cards = [];
    this.bar.innerHTML = items.map(() => "<i></i>").join("");
    items.forEach((it, i) => {
      const el = document.createElement("article");
      const kind = it.kind || "noticia";
      el.className = `gwin queued k-${kind}` + (kind === "noticia" && !it.image ? " noimg" : kind !== "noticia" ? " noimg" : "");
      el.dataset.link = it.link || ""; el.dataset.id = it.id;
      el.title = "Clique para ouvir de novo"; el.style.setProperty("--d", `${i * 40}ms`);
      el.innerHTML = `<span class="gw-corner tl"></span><span class="gw-corner br"></span><span class="gw-sheen"></span>
        <div class="gw-num">${String(i + 1).padStart(2, "0")}</div>${renderCard(it)}`;
      const probe = el.querySelector(".gw-img[style]");
      if (probe) { const im = new Image(); im.onerror = () => { probe.className = "gw-img none"; probe.removeAttribute("style"); el.classList.add("noimg"); this.place(); }; im.src = it.image; }
      this.stage.append(el); this.cards.push({ el, it });
    });
    this.counter.textContent = `00 / ${String(items.length).padStart(2, "0")}`;
    this.next.textContent = "";
    requestAnimationFrame(() => this.place());
  }

  focus(id) {
    const i = this.cards.findIndex((c) => c.it.id === id); if (i < 0) return;
    const replay = this.done || this.cards[i].el.classList.contains("docked");
    this.focusIdx = i;
    if (replay) {   // releitura: só essa vem ao centro; as outras ficam (ou voltam) nas laterais
      this.cards.forEach((c, k) => { c.el.classList.remove("queued"); c.el.classList.toggle("focus", k === i); c.el.classList.toggle("docked", k !== i); });
    } else {
      this.cards.forEach((c, k) => { c.el.classList.toggle("queued", k > i); c.el.classList.toggle("focus", k === i); c.el.classList.toggle("docked", k < i); });
    }
    const el = this.cards[i].el; el.classList.remove("enter"); void el.offsetWidth; el.classList.add("enter");
    [...this.bar.children].forEach((b, k) => { b.className = k < i ? "done" : k === i ? "on" : ""; });
    this.counter.textContent = `${String(i + 1).padStart(2, "0")} / ${String(this.cards.length).padStart(2, "0")}`;
    const nx = this.cards[i + 1];
    this.next.innerHTML = nx ? `<span>a seguir</span> ${esc(nx.it.kind && nx.it.kind !== "noticia" ? nx.it.category_label : nx.it.title)}` : "";
    this.place();
  }

  end() {
    this.done = true; this.focusIdx = this.cards.length;
    this.cards.forEach((c) => { c.el.classList.remove("queued", "focus"); c.el.classList.add("docked"); });
    [...this.bar.children].forEach((b) => { b.className = "done"; });
    this.next.textContent = "";
    this.place();
  }

  close() { this.root.hidden = true; this.stage.innerHTML = ""; this.cards = []; }

  // Geometria: o cartão narrado fica no centro (sobre o núcleo); os já apresentados se alinham numa fileira logo
  // abaixo. No fim, todos formam uma fileira no meio da tela e o centro do núcleo volta a ficar livre.
  place() {
    if (!this.cards.length) return;
    const W = this.stage.clientWidth, H = this.stage.clientHeight, pad = 18, gap = 14;
    const narrow = W < 980;
    const cw = narrow ? W - pad * 2 : Math.min(640, W * 0.44), ch = narrow ? Math.min(H * 0.55, 480) : Math.min(H * 0.56, 470);
    const cx = (W - cw) / 2, cy = narrow ? pad : Math.max(pad, H * 0.36 - ch / 2);
    const docked = this.cards.filter((c) => c.el.classList.contains("docked"));
    const sw = narrow ? (W - pad * 2 - gap) / 2 : Math.min(250, (W - pad * 2) / 6 - gap), sh = narrow ? 96 : 178;
    const perRow = Math.max(1, Math.floor((W - pad * 2 + gap) / (sw + gap)));
    const ending = this.done;
    const shown = ending ? docked : docked.slice(-perRow);
    docked.forEach((c) => { if (!shown.includes(c)) this.set(c.el, -sw - 40, cy + ch + gap * 2, sw, sh, "mini"); });
    const rows = Math.ceil(shown.length / perRow);
    const baseY = ending ? Math.max(pad, H * 0.55 - (rows * (sh + gap)) / 2) : Math.min(H - sh - pad, cy + ch + gap * 2);
    shown.forEach((c, k) => {
      const row = Math.floor(k / perRow), inRow = Math.min(perRow, shown.length - row * perRow), col = k % perRow;
      const x = (W - (inRow * sw + (inRow - 1) * gap)) / 2 + col * (sw + gap);
      this.set(c.el, x, baseY + row * (sh + gap), sw, sh, narrow ? "mini" : "tile");
    });
    this.cards.forEach((c, k) => {
      if (c.el.classList.contains("focus")) this.set(c.el, cx, cy, cw, ch, "full");
      else if (c.el.classList.contains("queued")) this.set(c.el, cx + cw * 0.15, H + 40 + (k - this.focusIdx) * 12, cw * 0.7, ch * 0.5, "tile");
    });
  }

  set(el, x, y, w, h, mode) {
    el.dataset.mode = mode;
    if (mode === "full") {      // altura pelo conteúdo (sem vazio no meio), limitada ao espaço disponível
      const body = el.querySelector(".gw-body"), img = el.querySelector(".gw-img");
      const probe = body.cloneNode(true);
      Object.assign(probe.style, { position: "absolute", visibility: "hidden", width: `${Math.round(w)}px`, height: "auto", flex: "none" });
      el.append(probe);
      const need = probe.scrollHeight + 6; probe.remove();
      const imgH = el.classList.contains("noimg") || !img ? 0 : Math.round(h * 0.5);
      if (img) img.style.height = `${imgH}px`;
      const fit = Math.min(h, imgH + need);
      y += (h - fit) / 2; h = fit;
    }
    el.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    el.style.width = `${Math.round(w)}px`; el.style.height = `${Math.round(h)}px`;
  }
}

const fmtN = (v, nd = 2) => Number(v).toLocaleString("pt-BR", { minimumFractionDigits: nd, maximumFractionDigits: nd });

// Conteúdo de cada tipo de cartão (o "corpo" é medido para a altura do cartão em foco).
function renderCard(it) {
  const kind = it.kind || "noticia";
  const head = `<div class="gw-cat">${esc(it.category_label || it.category || "")}</div><h3>${esc(it.title || "")}</h3>`;
  if (kind === "agenda") {
    const rows = (it.rows || []).map((r) => `<div class="gw-row"><b>${esc(r.hora)}</b><span>${esc(r.texto)}</span></div>`).join("");
    return `<div class="gw-body">${head}${rows || `<div class="gw-empty"><i>▦</i>Nenhum compromisso registrado para hoje.</div>`}</div>`;
  }
  if (kind === "clima") {
    const w = it.weather || {}, c = w.current || {}, d = (w.days || [])[0] || {};
    return `<div class="gw-body">${head}<div class="gw-wx"><i>☀</i><b>${fmtN(c.temperature_2m ?? 0, 1)}°</b><span>${esc(d.condicao || "")}<br>sensação ${Math.round(c.apparent_temperature ?? 0)}°</span></div>
      <div class="gw-row"><b>mín ${Math.round(d.min ?? 0)}° · máx ${Math.round(d.max ?? 0)}°</b><span>chuva ${d["chuva_%"] ?? "?"}% · vento ${c.wind_speed_10m ?? "?"} km/h</span></div>
      <div class="gw-src"><span>fonte: ${esc(w.source || "Open-Meteo")}</span></div></div>`;
  }
  if (kind === "atencao") {
    return `<div class="gw-body">${head}${(it.rows || []).map((r) => `<div class="gw-att"><b>${esc(r.titulo)}</b><span>${esc(r.texto)}</span></div>`).join("")}</div>`;
  }
  if (kind === "mercado") {
    const q = (it.quotes || []).map((x) => `<div class="gw-row"><b>${esc(x.name)}</b><span>${fmtN(x.price)}${x.change_pct == null ? "" : ` <em class="${x.change_pct >= 0 ? "up" : "down"}">${x.change_pct >= 0 ? "▲" : "▼"} ${fmtN(Math.abs(x.change_pct))}%</em>`}</span></div>`).join("");
    const s = it.indicators?.selic ? `<div class="gw-row"><b>Selic</b><span>${fmtN(it.indicators.selic.value)}% a.a.</span></div>` : "";
    return `<div class="gw-body">${head}${q}${s}<div class="gw-src"><span>fonte: ${esc(it.source || "")}</span></div></div>`;
  }
  const pub = fmtDate(it.published);
  const img = it.image ? `<div class="gw-img" style="background-image:url('${esc(it.image)}')"></div>` : `<div class="gw-img none"></div>`;
  return `${img}<div class="gw-body">
      <div class="gw-cat">${esc(it.category_label || it.category)}${it.sources_count > 1 ? ` · ${it.sources_count} fontes` : ""}</div>
      <h3>${esc(it.title)}</h3>
      ${it.summary ? `<p>${esc(it.summary)}</p>` : ""}
      <div class="gw-src"><b>${esc(it.source)}</b>
        <span>Publicado ${pub ? `${pub} · ${ago(it.age_hours)}` : "em data desconhecida"}</span>
        <span>Acontecimento: ${it.event_date ? new Date(it.event_date + "T12:00:00").toLocaleDateString("pt-BR") : "não informado"}</span></div>
      ${it.extra?.also?.length ? `<div class="gw-also">Também em ${esc(it.extra.also.slice(0, 4).join(", "))}</div>` : ""}
    </div>`;
}

// Notificações flutuantes (vidro), empilhadas no canto superior direito; somem sozinhas.
export class Toasts {
  constructor(root) { this.root = root; }
  show({ title, text = "", kind = "info", icon = "◆", ttl = 6000, onClick, image, meta } = {}) {
    const el = document.createElement("div");
    el.className = `toast ${kind}${image ? " has-img" : ""}`;
    const pic = image ? `<img class="t-img" src="${esc(image)}" alt="" referrerpolicy="no-referrer">` : `<span class="t-ico">${esc(icon)}</span>`;
    el.innerHTML = `${pic}<div><b>${esc(title)}</b>${text ? `<p>${esc(text)}</p>` : ""}${meta ? `<small>${esc(meta)}</small>` : ""}</div><i class="t-life" style="animation-duration:${ttl}ms"></i>`;
    const im = el.querySelector(".t-img");
    if (im) im.onerror = () => { im.outerHTML = `<span class="t-ico">${esc(icon)}</span>`; el.classList.remove("has-img"); };
    if (onClick) { el.classList.add("click"); el.onclick = () => { onClick(); this.dismiss(el); }; }
    this.root.prepend(el);
    while (this.root.children.length > 4) this.root.lastElementChild.remove();
    el.timer = setTimeout(() => this.dismiss(el), ttl);
    el.addEventListener("mouseenter", () => clearTimeout(el.timer));
    el.addEventListener("mouseleave", () => { el.timer = setTimeout(() => this.dismiss(el), 2000); });
    return el;
  }
  dismiss(el) { if (!el.isConnected) return; el.classList.add("out"); setTimeout(() => el.remove(), 380); }
}
