// Painel de notícias: cartões que surgem progressivamente e se reorganizam (masonry + animação FLIP).
const CAT_LABEL = { internacional: "Internacional", nacional: "Nacional", tecnologia: "Tecnologia", ia: "Inteligência Artificial",
  ciencia: "Ciência", economia: "Economia", entretenimento: "Entretenimento", geral: "Geral" };

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function fmtDate(iso) {
  if (!iso) return null;
  const d = new Date(iso); if (isNaN(d)) return null;
  return d.toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}
function ago(h) {
  if (h == null) return "data desconhecida";
  if (h < 1) return `há ${Math.max(1, Math.round(h * 60))} min`;
  if (h < 24) return `há ${Math.round(h)} h`;
  return `há ${Math.round(h / 24)} d`;
}

export class NewsBoard {
  constructor(root, { onOpen, onFilter }) {
    this.grid = root.querySelector("#news-grid");
    this.meta = root.querySelector("#news-meta");
    this.progress = root.querySelector("#news-progress");
    this.filtersEl = root.querySelector("#news-filters");
    this.onOpen = onOpen; this.onFilter = onFilter;
    this.items = new Map();
    this.filter = new Set();
    this.feedsDone = 0; this.feedsTotal = 0;
    this.grid.addEventListener("click", (e) => {
      const card = e.target.closest(".ncard"); if (card) this.onOpen(card.dataset.link);
    });
    new ResizeObserver(() => this.layoutAll()).observe(this.grid);
  }

  setCategories(cats) {
    this.filtersEl.innerHTML = "";
    for (const c of cats) {
      const b = document.createElement("button");
      b.textContent = CAT_LABEL[c] || c; b.dataset.cat = c;
      b.onclick = () => { this.filter.has(c) ? this.filter.delete(c) : this.filter.add(c); b.classList.toggle("on"); this.applyFilter(); };
      this.filtersEl.append(b);
    }
  }
  selectedCategories() { return [...this.filter]; }

  start(total) {
    this.feedsDone = 0; this.feedsTotal = total || 0;
    this.progress.classList.add("loading");
    this.meta.textContent = `Consultando ${total} fontes…`;
    if (!this.items.size) this.grid.innerHTML = `<div class="news-empty">Varrendo fontes de notícias…</div>`;
  }
  feed(d) {
    this.feedsDone++;
    this.meta.textContent = `Fontes: ${this.feedsDone}/${this.feedsTotal}${d.error ? " · " + d.feed + " indisponível" : ""}`;
  }

  upsert(item, animate = true) {
    let el = this.items.get(item.id)?.el;
    const first = this.snapshot();
    if (!el) {
      el = document.createElement("article");
      el.className = "ncard";
      el.tabIndex = 0;
      this.grid.querySelector(".news-empty")?.remove();
      this.grid.append(el);
      if (!animate) el.style.animation = "none";
    }
    this.items.set(item.id, { item, el });
    el.dataset.link = item.link; el.dataset.cat = item.category; el.dataset.rel = item.relevance ?? 0;
    const pub = fmtDate(item.published);
    const bars = Math.round((item.relevance || 0) * 5);
    el.innerHTML = `
      <div class="img ${item.image ? "" : "none"}" ${item.image ? `style="background-image:url('${esc(item.image)}')"` : ""}></div>
      <div class="body">
        <div class="cat"><span>${esc(item.category_label || CAT_LABEL[item.category] || item.category)}</span>
          <span class="rel" title="Relevância">${[0, 1, 2, 3, 4].map((i) => `<i class="${i < bars ? "on" : ""}"></i>`).join("")}</span></div>
        <h4>${esc(item.title)}</h4>
        ${item.summary ? `<p>${esc(item.summary)}</p>` : ""}
        <div class="src"><b>${esc(item.source)}</b>
          <span>Publicado: ${pub ? `${pub} · ${ago(item.age_hours)}` : "data desconhecida"}</span>
          <span>Acontecimento: ${item.event_date ? new Date(item.event_date + "T12:00:00").toLocaleDateString("pt-BR") : "não informado"}</span>
        </div>
        ${item.extra?.also?.length ? `<div class="also">Também em: ${esc(item.extra.also.join(", "))}</div>` : ""}
      </div>`;
    const img = el.querySelector(".img[style]");
    if (img) { const probe = new Image(); probe.onerror = () => { img.className = "img none"; img.removeAttribute("style"); this.layout(el); }; probe.src = item.image; }
    this.sort();
    this.applyFilter(false);
    this.layoutAll();
    this.flip(first);
  }

  update(d) {
    const rec = this.items.get(d.id); if (!rec) return;
    this.upsert({ ...rec.item, ...d }, false);
  }

  done(d) {
    this.progress.classList.remove("loading");
    const ids = new Set(d.items.map((i) => i.id));
    for (const [id, rec] of this.items) if (!ids.has(id)) { rec.el.remove(); this.items.delete(id); }
    for (const it of d.items) this.upsert(it, !this.items.has(it.id));
    const errs = Object.keys(d.errors || {}).length;
    const when = d.fetched_at ? new Date(d.fetched_at).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }) : "";
    if (d.topic) { this.filter.clear(); this.applyFilter(false); }
    this.meta.textContent = d.topic ? `${d.items.length} notícias sobre “${d.topic}” · ${when} · “Atualizar” volta ao geral`
      : `${d.items.length} notícias · atualizado às ${when}${errs ? ` · ${errs} fonte(s) indisponível(is)` : ""}`;
    if (!d.items.length) this.grid.innerHTML = `<div class="news-empty">Nenhuma notícia recente obtida.<br>Verifique a conexão com a internet ou os endereços dos feeds em config/default.toml.</div>`;
  }

  sort() {
    const recs = [...this.items.values()].sort((a, b) => (b.item.relevance || 0) - (a.item.relevance || 0));
    for (const r of recs) this.grid.append(r.el);
  }
  applyFilter(relayout = true) {
    for (const { item, el } of this.items.values()) el.style.display = !this.filter.size || this.filter.has(item.category) ? "" : "none";
    if (relayout) this.layoutAll();
    this.onFilter?.(this.selectedCategories());
  }
  layout(el) {
    const rowH = 8, gap = 14;
    el.style.gridRowEnd = "auto";
    const h = el.getBoundingClientRect().height;
    el.style.gridRowEnd = `span ${Math.ceil((h + gap) / rowH)}`;
  }
  layoutAll() { for (const { el } of this.items.values()) if (el.style.display !== "none") this.layout(el); }
  snapshot() { const m = new Map(); for (const [id, { el }] of this.items) m.set(id, el.getBoundingClientRect()); return m; }
  flip(first) {
    for (const [id, { el }] of this.items) {
      const a = first.get(id); if (!a) continue;
      const b = el.getBoundingClientRect();
      const dx = a.left - b.left, dy = a.top - b.top;
      if (!dx && !dy) continue;
      el.animate([{ transform: `translate(${dx}px,${dy}px)` }, { transform: "none" }], { duration: 520, easing: "cubic-bezier(.2,.8,.2,1)" });
    }
  }
}
