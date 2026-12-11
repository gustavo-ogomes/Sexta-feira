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

  start(items) {
    this.root.hidden = false; this.done = false; this.focusIdx = -1;
    this.stage.innerHTML = ""; this.cards = [];
    this.bar.innerHTML = items.map(() => "<i></i>").join("");
    items.forEach((it, i) => {
      const el = document.createElement("article");
      el.className = "gwin queued" + (it.image ? "" : " noimg"); el.dataset.link = it.link || ""; el.dataset.id = it.id;
      el.title = "Clique para ouvir de novo"; el.style.setProperty("--d", `${i * 40}ms`);
      const pub = fmtDate(it.published);
      const img = it.image ? `<div class="gw-img" style="background-image:url('${esc(it.image)}')"></div>` : `<div class="gw-img none"></div>`;
      el.innerHTML = `<span class="gw-corner tl"></span><span class="gw-corner br"></span><span class="gw-sheen"></span>
        <div class="gw-num">${String(i + 1).padStart(2, "0")}</div>
        ${img}
        <div class="gw-body">
          <div class="gw-cat">${esc(it.category_label || it.category)}${it.sources_count > 1 ? ` · ${it.sources_count} fontes` : ""}</div>
          <h3>${esc(it.title)}</h3>
          ${it.summary ? `<p>${esc(it.summary)}</p>` : ""}
          <div class="gw-src"><b>${esc(it.source)}</b>
            <span>Publicado ${pub ? `${pub} · ${ago(it.age_hours)}` : "em data desconhecida"}</span>
            <span>Acontecimento: ${it.event_date ? new Date(it.event_date + "T12:00:00").toLocaleDateString("pt-BR") : "não informado"}</span></div>
          ${it.extra?.also?.length ? `<div class="gw-also">Também em ${esc(it.extra.also.slice(0, 4).join(", "))}</div>` : ""}
        </div>`;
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
    this.next.innerHTML = nx ? `<span>a seguir</span> ${esc(nx.it.title)}` : "";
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

  // Geometria: centro reservado à notícia em foco; janelas acomodadas em duas colunas laterais (esquerda/direita
  // alternadas, de cima para baixo). No fim, todas ficam nas laterais e o centro permanece livre.
  place() {
    if (!this.cards.length) return;
    const W = this.stage.clientWidth, H = this.stage.clientHeight, pad = 18, gap = 14;
    const narrow = W < 980;
    const cw = narrow ? W - pad * 2 : Math.min(760, W * 0.5), ch = narrow ? Math.min(H * 0.62, 520) : Math.min(H - 120, 560);
    const cx = (W - cw) / 2, cy = narrow ? H - ch - pad : Math.max(pad, (H - ch) / 2 - 6);
    const docked = this.cards.filter((c) => c.el.classList.contains("docked"));
    const rows = Math.max(3, Math.ceil(docked.length / 2));
    const sw = narrow ? (W - pad * 2 - gap) / 2 : Math.min(330, (W - cw) / 2 - pad - 28);
    const sh = narrow ? 92 : Math.min(172, (H - pad * 2 - gap * (rows - 1)) / rows);
    docked.forEach((c, k) => {
      const col = k % 2, row = Math.floor(k / 2);
      let x, y;
      if (narrow) { x = pad + col * (sw + gap); y = pad + row * (sh + gap); }
      else { x = col === 0 ? pad : W - pad - sw; y = pad + row * (sh + gap); }
      this.set(c.el, x, y, sw, sh, sh < 120 || narrow ? "mini" : "compact");
    });
    this.cards.forEach((c, k) => {
      if (c.el.classList.contains("focus")) this.set(c.el, cx, cy, cw, ch, "full");
      else if (c.el.classList.contains("queued")) this.set(c.el, cx + cw * 0.15, H + 40 + (k - this.focusIdx) * 12, cw * 0.7, ch * 0.5, "compact");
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
      const imgH = el.classList.contains("noimg") ? 0 : Math.round(h * 0.44);
      img.style.height = `${imgH}px`;
      const fit = Math.min(h, imgH + need);
      y += (h - fit) / 2; h = fit;
    }
    el.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
    el.style.width = `${Math.round(w)}px`; el.style.height = `${Math.round(h)}px`;
  }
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
