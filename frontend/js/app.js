// Interface principal: liga o núcleo visual, o chat, a telemetria, as notícias e as confirmações ao WebSocket.
import { CoreScene, THEMES } from "./core.js";
import { Link } from "./ws.js";
import { NewsBoard } from "./news.js";
import { BrainMap } from "./brain.js";
import { Briefing, Toasts } from "./briefing.js";
import { Sfx } from "./sfx.js";

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const STATE_LABEL = { booting: "INICIALIZANDO", standby: "EM ESPERA", listening: "ESCUTANDO", processing: "PROCESSANDO",
  searching: "PESQUISANDO", speaking: "FALANDO", executing: "EXECUTANDO", awaiting: "AGUARDANDO", error: "FALHA" };
const TOOL_LABEL = { market_quote: "Cotação", market_overview: "Mercado", radar_status: "Radar", open_app: "Abrir aplicativo", close_app: "Fechar aplicativo", open_url: "Abrir endereço", browser_search: "Pesquisa no navegador",
  open_folder: "Abrir pasta", list_installed_apps: "Listar aplicativos", system_info: "Informações do sistema", disk_usage: "Espaço em disco",
  list_processes: "Processos", get_datetime: "Data e hora", media_control: "Controle de mídia", set_volume: "Volume", set_autostart: "Inicialização automática",
  find_files: "Buscar arquivos", read_file: "Ler arquivo", file_info: "Informações do arquivo", create_folder: "Criar pasta", write_text_file: "Salvar arquivo",
  move_file: "Mover arquivo", delete_file: "Excluir arquivo", plan_organize_folder: "Planejar organização", apply_organize_plan: "Organizar pasta",
  web_search: "Pesquisa na web", read_webpage: "Ler página", wikipedia: "Wikipédia", get_news: "Notícias", play_music: "Tocar música", set_reminder: "Lembrete", list_reminders: "Lembretes", cancel_reminder: "Cancelar lembrete", weather: "Previsão do tempo", window_control: "Janelas", daily_briefing: "Resumo do dia", screenshot: "Captura de tela",
  spotify_connect: "Conectar Spotify", memory_save: "Guardar memória", memory_search: "Buscar memória", memory_forget: "Apagar memória", ui_mode: "Interface",
  vault_search: "Busca nas notas", vault_read: "Ler nota", list_skills: "Habilidades", show_brain_map: "Mapa neural", study_now: "Estudar",
  news_search: "Notícias do assunto", deep_research: "Pesquisa aprofundada", currency_convert: "Câmbio", calculate: "Cálculo",
  convert_units: "Conversão", holidays: "Feriados", cep_lookup: "CEP", clipboard: "Área de transferência" };

const scene = new CoreScene($("#scene"));
window.__core = scene;
let briefing = null;     // apresentação de notícias (criada mais abaixo)   // depuração/testes visuais
function savePref(k, v) { localStorage.setItem("sexta." + k, typeof v === "boolean" ? (v ? "1" : "0") : v); if (typeof link !== "undefined") link.send("ui.prefs", { [k]: v }); }
function applyTheme(name, save = true) {
  if (!THEMES[name]) name = "azul";
  scene.setTheme(name); document.body.dataset.theme = name; if (save) savePref("theme", name);
  const sel = $("#set-theme"); if (sel) sel.value = name;
}
function applyPrefs(p) {   // preferências salvas no servidor (data/ui_prefs.json) valem mais que o localStorage
  if (!p) return;
  applyTheme(p.theme, false); scene.setStyle(p.orb); $("#set-orb").value = p.orb;
  document.body.classList.toggle("lowfx", !!p.lowfx); $("#set-lowfx").checked = !!p.lowfx;
  sfx.set(!!p.sfx); $("#set-sfx").checked = !!p.sfx;
  for (const [k, v] of Object.entries(p)) localStorage.setItem("sexta." + k, typeof v === "boolean" ? (v ? "1" : "0") : v);
}
applyTheme(localStorage.getItem("sexta.theme") || "azul", false);
scene.setStyle(localStorage.getItem("sexta.orb") || "fios");
document.body.classList.toggle("lowfx", localStorage.getItem("sexta.lowfx") === "1");
const link = new Link();
const ui = { state: "booting", streaming: null, voice: {}, layout: "conversation", confirmTimer: null, captionTimer: null };

// ------------------------------------------------------------------ inicialização visual
const bootSteps = ["NÚCLEO", "MEMÓRIA", "FERRAMENTAS", "PERMISSÕES", "VOZ", "REDE"];
function bootSequence(hello, ms = 2500, sub = "Inicializando sistemas") {
  ui.hello = hello;
  $(".boot-sub").textContent = sub;
  const list = $("#boot-list"); list.innerHTML = "";
  const status = {
    "NÚCLEO": ["online", true], "MEMÓRIA": ["online", true], "FERRAMENTAS": [`${hello.tools?.length || 0} disponíveis`, true],
    "PERMISSÕES": ["política ativa", true],
    "VOZ": hello.voice?.mic ? [`microfone · ${hello.voice.wake || "sem wake word"}`, !!hello.voice.wake] : ["microfone indisponível", false],
    "REDE": [hello.provider ? hello.provider.label : "verificando…", !(hello.provider?.limited)],
  };
  bootSteps.forEach((s, i) => {
    const li = document.createElement("li");
    li.style.animationDelay = `${(0.15 + i * 0.18) * ms / 2500}s`;
    const [txt, ok] = status[s];
    li.innerHTML = `<span>${s}</span><b class="${ok ? "" : "warn"}">${esc(txt)}</b>`;
    list.append(li);
  });
  const pct = $("#boot-pct"), t0 = performance.now();
  (function tick(t) {
    const k = Math.min(1, (t - t0) / (ms - 300)), v = Math.round(100 * (1 - Math.pow(1 - k, 3)));
    pct.textContent = String(v).padStart(3, "0") + "%";
    if (k < 1) requestAnimationFrame(tick);
  })(t0);
  setTimeout(() => document.body.classList.remove("booting"), ms);
}

// Painel estava oculto na bandeja (segundo plano) e foi chamado: sequência curta de "despertar".
function revealSequence() {
  if (!ui.hello || document.body.classList.contains("booting")) return;
  document.body.classList.add("booting", "waking");
  scene.boot = 0;
  sfx.play("wake");
  bootSequence(ui.hello, 1700, "Despertando");
  setTimeout(() => document.body.classList.remove("waking"), 2600);
}

// ------------------------------------------------------------------ relógio
function tick() {
  const d = new Date();
  $("#clock-time").textContent = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  $("#clock-date").textContent = d.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "long" });
}
tick(); setInterval(tick, 10000);

// ------------------------------------------------------------------ estado
function setState(s, detail = "") {
  ui.state = s;
  document.body.dataset.state = s;
  scene.setState(s);
  $("#state-label").textContent = STATE_LABEL[s] || s.toUpperCase();
  $("#state-detail").textContent = detail && !/^[a-z_]+$/.test(detail) ? detail : (TOOL_LABEL[detail] || detail || "");
  $("#btn-listen").classList.toggle("active", s === "listening");
  $("#chip-mic").classList.toggle("live", s === "listening");
}
function setLayout(mode) {
  ui.layout = mode;
  document.body.classList.toggle("layout-news", mode === "news");
  document.body.classList.toggle("layout-briefing", mode === "briefing");
  document.body.classList.toggle("layout-conversation", mode !== "news" && mode !== "briefing");
  if (mode !== "briefing" && briefing?.active) briefing.close();
  scene.setLayout(mode);
}
addEventListener("resize", () => scene.setLayout(ui.layout));

function caption(text, cls = "", hold = 9000) {
  const el = $("#caption");
  el.className = "caption " + cls; el.textContent = text;
  clearTimeout(ui.captionTimer);
  if (hold) ui.captionTimer = setTimeout(() => { if (el.textContent === text) el.textContent = ""; }, hold);
}

// ------------------------------------------------------------------ chat
function addMsg(role, text, extra = {}) {
  const box = $("#messages");
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  el.textContent = text;
  if (extra.meta) { const m = document.createElement("span"); m.className = "meta"; m.textContent = extra.meta; el.append(m); }
  box.append(el);
  while (box.children.length > 80) box.firstChild.remove();
  box.scrollTop = box.scrollHeight;
  return el;
}
function cardFor(display) {
  if (!display) return "";
  const k = display.kind;
  if (k === "files" && display.files?.length) return display.files.slice(0, 8).map((f) => `<div class="row"><b title="${esc(f.path)}">${esc(f.name)}</b><span>${esc(f.modified)}</span></div>`).join("");
  if (k === "search" && display.results?.length) return display.results.slice(0, 5).map((r) => `<div><a href="#" data-url="${esc(r.url)}">${esc(r.title)}</a></div>`).join("");
  if (k === "disk") return `<div class="row"><b>${esc(display.mount)}</b><span>${display.free_gb} GB livres de ${display.total_gb} GB</span></div>`;
  if (k === "system") return (display.disks || []).map((d) => `<div class="row"><b>${esc(d.mount)}</b><span>${d.free_gb}/${d.total_gb} GB livres</span></div>`).join("");
  if (k === "music") return `${display.image ? `<img src="${esc(display.image)}" alt="">` : ""}<div class="row"><b>${esc(display.name)}</b><span>${esc(display.artists)}</span></div>`;
  if (k === "wiki") return `${display.image ? `<img src="${esc(display.image)}" alt="">` : ""}<div><a href="#" data-url="${esc(display.url)}">${esc(display.title)} — Wikipédia</a></div>`;
  if (k === "organize_plan") return Object.entries(display.summary || {}).map(([c, n]) => `<div class="row"><b>${esc(c)}</b><span>${n} arquivo(s)</span></div>`).join("") + `<div class="row"><span>plano ${esc(display.plan_id)} — nada foi alterado</span></div>`;
  if (k === "weather") {
    const c = display.current || {};
    return `<div class="wx-now"><b>${Math.round(c.temperature_2m ?? 0)}°</b><span>${esc(display.place)}<br>sensação ${Math.round(c.apparent_temperature ?? 0)}° · umidade ${c.relative_humidity_2m ?? "?"}% · vento ${c.wind_speed_10m ?? "?"} km/h</span></div>` +
      (display.days || []).map((d) => `<div class="row"><b>${esc(d.data.slice(8, 10) + "/" + d.data.slice(5, 7))} · ${esc(d.condicao)}</b><span>${Math.round(d.min)}°–${Math.round(d.max)}° · chuva ${d["chuva_%"] ?? "?"}%</span></div>`).join("") +
      `<div class="row"><span>fonte: ${esc(display.source)}</span></div>`;
  }
  if (k === "briefing") {
    return (display.weather ? cardFor(display.weather) : "") +
      `<div class="row"><span>lembretes de hoje</span></div>` + (display.reminders?.length ? display.reminders.map((r) => `<div class="row"><b>${esc(r.texto)}</b><span>${esc(r.quando)}</span></div>`).join("") : `<div class="row"><b>nenhum</b></div>`) +
      (display.news?.length ? `<div class="row"><span>manchetes</span></div>` + display.news.map((n) => `<div><a href="#" data-url="${esc(n.link)}">${esc(n.title)}</a> <span class="muted">· ${esc(n.source)}</span></div>`).join("") : "");
  }
  if (k === "market") {
    const fmt = (v) => Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const rows = (display.quotes || []).map((q) => {
      const ch = q.change_pct == null ? "" : `<em class="${q.change_pct >= 0 ? "up" : "down"}">${q.change_pct >= 0 ? "▲" : "▼"} ${fmt(Math.abs(q.change_pct))}%</em>`;
      return `<div class="row mk"><b><a href="#" data-url="${esc(q.url)}">${esc(q.name)}</a></b><span>${fmt(q.price)} ${esc(q.symbol.startsWith("^") ? "pts" : q.currency)} ${ch}</span></div>`;
    }).join("");
    const ind = Object.values(display.indicators || {}).map((i) => `<div class="row"><b>${esc(i.label)}</b><span>${String(i.value).replace(".", ",")} ${esc(i.unit)} · ${esc(i.date.split("-").reverse().join("/"))}</span></div>`).join("");
    const src = [...new Set((display.quotes || []).map((q) => q.source).concat(ind ? ["Banco Central do Brasil (SGS)"] : []))].join(" · ");
    return rows + ind + `<div class="row"><span>fonte: ${esc(src)}</span></div>`;
  }
  if (k === "radar") return (display.news || []).map((n) => `<div class="rnews">${n.image ? `<img src="${esc(n.image)}" alt="" loading="lazy">` : ""}<div><a href="#" data-url="${esc(n.link)}">${esc(n.title)}</a><span class="muted small">${esc(n.source)}${n.age_hours != null ? ` · há ${Math.max(1, Math.round(n.age_hours))} h` : ""}</span></div></div>`).join("");
  if (k === "notes") return (display.results || []).slice(0, 6).map((r) => `<div class="row"><b>${esc(r.title)}</b><span>${esc(r.heading || r.root)}</span></div><div class="muted small">${esc(r.snippet)}</div>`).join("");
  if (k === "reminders") return (display.reminders || []).map((r) => `<div class="row"><b>${esc(r.texto)}</b><span>${esc(r.quando)} · ${esc(r.id)}</span></div>`).join("");
  return "";
}
$("#messages").addEventListener("click", (e) => {
  const a = e.target.closest("a[data-url]"); if (!a) return;
  e.preventDefault(); link.send("ui.open_url", { url: a.dataset.url });
});

// ------------------------------------------------------------------ atividade
const activity = new Map();
function logActivity(id, text, cls) {
  const ol = $("#activity");
  let li = activity.get(id);
  if (!li) { li = document.createElement("li"); ol.prepend(li); activity.set(id, li); }
  li.className = cls;
  li.innerHTML = `<b>${esc(text)}</b><time>${new Date().toLocaleTimeString("pt-BR")}</time>`;
  while (ol.children.length > 40) { const last = ol.lastChild; for (const [k, v] of activity) if (v === last) activity.delete(k); last.remove(); }
}

// ------------------------------------------------------------------ telemetria
function gauge(id, pct) {
  const el = $(id); const v = Math.max(0, Math.min(100, pct || 0));
  el.querySelector("circle.v").style.strokeDashoffset = String(163.4 * (1 - v / 100));
  el.querySelector("b").textContent = `${Math.round(v)}%`;
  el.classList.toggle("hot", v > 85);
}
const hist = { cpu: [], ram: [] };
function drawSpark() {
  const cv = $("#spark"); if (!cv) return;
  const dpr = devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
  if (cv.width !== W * dpr) { cv.width = W * dpr; cv.height = H * dpr; }
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H);
  g.strokeStyle = "rgba(140,220,255,.07)"; g.lineWidth = 1;
  for (let y = 0.25; y < 1; y += 0.25) { g.beginPath(); g.moveTo(0, H * y); g.lineTo(W, H * y); g.stroke(); }
  const css = getComputedStyle(document.body);
  for (const [key, col] of [["ram", css.getPropertyValue("--violet")], ["cpu", css.getPropertyValue("--cyan")]]) {
    const a = hist[key]; if (a.length < 2) continue;
    const step = W / 59, pts = a.map((v, i) => [W - (a.length - 1 - i) * step, H - 4 - (H - 10) * v / 100]);
    g.beginPath(); pts.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
    g.strokeStyle = col.trim(); g.lineWidth = 1.4; g.shadowColor = col.trim(); g.shadowBlur = 6; g.stroke(); g.shadowBlur = 0;
    g.lineTo(pts.at(-1)[0], H); g.lineTo(pts[0][0], H); g.closePath();
    const gr = g.createLinearGradient(0, 0, 0, H); gr.addColorStop(0, col.trim() + "33"); gr.addColorStop(1, "transparent"); g.fillStyle = gr; g.fill();
  }
}
link.on("system.telemetry", (d) => {
  gauge("#g-cpu", d.cpu); gauge("#g-ram", d.ram_percent);
  hist.cpu.push(d.cpu || 0); hist.ram.push(d.ram_percent || 0);
  if (hist.cpu.length > 60) { hist.cpu.shift(); hist.ram.shift(); }
  drawSpark();
  $("#disks").innerHTML = (d.disks || []).slice(0, 4).map((k) => `<div class="disk-row">${esc(k.mount)} · ${k.free_gb} GB livres<div class="bar"><i style="width:${k.used_percent}%"></i></div></div>`).join("");
  const rows = [["Memória", `${d.ram_used_gb}/${d.ram_total_gb} GB`], ["Ligado há", `${d.uptime_h} h`]];
  if (d.battery) rows.push(["Bateria", `${d.battery.percent}%${d.battery.plugged ? " ⚡" : ""}`]);
  $("#sysinfo").innerHTML = rows.map(([a, b]) => `<span>${a}</span><span>${esc(b)}</span>`).join("");
});

// ------------------------------------------------------------------ chips
function chip(id, cls, label, title) {
  const el = $(id); el.classList.remove("on", "warn", "off"); if (cls) el.classList.add(cls);
  if (label) el.querySelector("span").textContent = label;
  if (title) el.title = title;
}
function renderVoice(v) {
  ui.voice = v;
  chip("#chip-mic", v.mic ? (v.wake ? "on" : "warn") : "off", "MIC",
    v.mic ? `Microfone ativo · wake word: ${v.wake || "indisponível"} · STT: ${v.stt || "indisponível"}` : (v.error || "Microfone desligado"));
  const tts = v.tts || {};
  chip("#chip-voice", tts.enabled ? "on" : "warn", "VOZ", tts.enabled ? `Voz: ${tts.provider} (${tts.sink === "ui" ? "pela interface" : "local"})` : "Sem síntese de voz — respostas apenas em texto");
  const hk = ui.config?.activation?.hotkey?.toUpperCase().replace(/\+/g, " + ") || "";
  const phrase = v.armed ? `“${cap(ui.config?.activation?.short_phrase || "")}”` : `“${cap(ui.config?.activation?.full_phrase || "")}”`;
  $("#hint").textContent = v.mic && v.wake ? `Diga ${phrase} · ou ${hk}` : `Digite um comando · ${hk ? "atalho " + hk : ""}`;
}
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
function renderProvider(p) {
  if (!p) return chip("#chip-ai", "warn", "IA", "Verificando…");
  chip("#chip-ai", p.limited ? "warn" : "on", p.limited ? "IA · LIMITADA" : "IA", p.label);
}

// ------------------------------------------------------------------ notícias
const news = new NewsBoard($("#news"), {
  onOpen: (url) => link.send("ui.open_url", { url }),
});
$("#news-search").onsubmit = (e) => {
  e.preventDefault();
  const q = $("#news-q").value.trim();
  if (q.length >= 2) { link.send("ui.text", { text: `notícias sobre ${q}` }); $("#news-q").value = ""; }
};
$("#news-refresh").onclick = () => link.send("ui.news", { categories: news.selectedCategories() });
$("#news-close").onclick = () => setLayout("conversation");
$("#btn-news").onclick = () => { setLayout("news"); link.send("ui.news", {}); };
$("#news-present") && ($("#news-present").onclick = () => link.send("ui.text", { text: "apresente as notícias" }));
link.on("ui.layout", (d) => { if (d.mode === "brain") openBrain(d.highlight || []); else { closeBrain(); setLayout(["news", "briefing"].includes(d.mode) ? d.mode : "conversation"); } });
briefing = new Briefing($("#briefing"), { onOpen: (url) => link.send("ui.open_url", { url }), onClose: () => { link.send("ui.stop"); setLayout("conversation"); },
  onPick: (id) => link.send("ui.news.read", { id }) });
link.on("news.briefing", (d) => {
  if (d.stage === "start") { setLayout("briefing"); briefing.start(d.items || []); }
  else if (d.stage === "end") { if (d.items && !d.items.length) setLayout("conversation"); else briefing.end(); }
});
link.on("brief.loading", (d) => { setLayout("briefing"); briefing.loading(d); });
link.on("news.focus", (d) => { if (!briefing.active) setLayout("briefing"); briefing.focus(d.id); });
link.on("news.progress", (d) => { if (d.stage === "start") news.start(d.feeds); else news.feed(d); });
link.on("news.item", (d) => news.upsert(d));
link.on("news.update", (d) => news.update(d));
link.on("news.done", (d) => news.done(d));

// ------------------------------------------------------------------ confirmação
function showConfirm(c) {
  const m = $("#confirm"), card = m.querySelector(".modal-card");
  card.classList.toggle("high", c.risk === "high");
  $("#confirm-risk").textContent = c.risk === "high" ? "AÇÃO SENSÍVEL · AUTORIZAÇÃO EXPLÍCITA" : "AUTORIZAÇÃO NECESSÁRIA";
  $("#confirm-title").textContent = c.title;
  $("#confirm-op").textContent = `${c.operation} · ferramenta ${c.tool}${c.reversible === false ? " · irreversível" : ""}`;
  $("#confirm-targets").innerHTML = (c.targets || []).map((t) => `<dt>${esc(t.label)}</dt><dd>${esc(t.value)}</dd>`).join("");
  $("#confirm-cons").textContent = c.consequences || "";
  $("#confirm-cons").hidden = !c.consequences;
  $("#confirm-foot").textContent = c.voice_allowed ? "Também é possível dizer “confirmo” ou “cancela”." : "Esta ação só pode ser autorizada com um clique.";
  m.dataset.id = c.id; m.hidden = false;
  const total = Math.max(1, c.expires * 1000 - Date.now());
  const bar = $("#confirm-timer");
  clearInterval(ui.confirmTimer);
  ui.confirmTimer = setInterval(() => {
    const left = c.expires * 1000 - Date.now();
    bar.style.width = `${Math.max(0, (left / total) * 100)}%`;
    if (left <= 0) clearInterval(ui.confirmTimer);
  }, 200);
  setTimeout(() => $("#confirm-no").focus(), 50);
}
function answerConfirm(approved) {
  const m = $("#confirm"); if (m.hidden) return;
  link.send("ui.confirm", { id: m.dataset.id, approved });
  m.hidden = true; clearInterval(ui.confirmTimer);
}
$("#confirm-yes").onclick = () => answerConfirm(true);
$("#confirm-no").onclick = () => answerConfirm(false);
link.on("confirm.request", (c) => { showConfirm(c); logActivity("c" + c.id, `Aguardando autorização: ${c.title}`, "run"); });
link.on("confirm.resolved", (d) => {
  const m = $("#confirm"); if (m.dataset.id === d.id) { m.hidden = true; clearInterval(ui.confirmTimer); }
  logActivity("c" + d.id, d.approved ? "Autorizado" : `Não autorizado — ${d.reason}`, d.approved ? "ok" : "fail");
});

// ------------------------------------------------------------------ sistema
function openStatus() { $("#sysdrawer").hidden = false; $("#sys-body").innerHTML = `<p class="muted">Verificando…</p>`; link.send("ui.status"); }
$("#btn-status").onclick = openStatus;
$("#chip-ai").onclick = openStatus;
$("#chip-voice").onclick = openStatus;
$("#sys-body").addEventListener("click", (e) => {
  if (e.target.id === "sp-connect") { e.target.disabled = true; e.target.textContent = "aguardando autorização no navegador…"; link.send("ui.spotify.connect"); }
});
$("#sys-refresh").onclick = openStatus;
$("#sys-close").onclick = () => { $("#sysdrawer").hidden = true; };
$("#set-speech").onchange = (e) => link.send("ui.setting", { key: "speech", value: e.target.checked });
$("#sys-save").onclick = () => link.send("ui.setting", { key: "speech", value: $("#set-speech").checked, persist: true });
$("#set-theme").onchange = (e) => applyTheme(e.target.value);
$("#set-orb").value = localStorage.getItem("sexta.orb") || "fios";
$("#set-orb").onchange = (e) => { scene.setStyle(e.target.value); savePref("orb", e.target.value); };
$("#set-lowfx").checked = document.body.classList.contains("lowfx");
$("#set-sfx").checked = localStorage.getItem("sexta.sfx") !== "0";
$("#set-sfx").onchange = (e) => { sfx.set(e.target.checked); savePref("sfx", e.target.checked); if (e.target.checked) sfx.play("confirm"); };
$("#set-lowfx").onchange = (e) => { document.body.classList.toggle("lowfx", e.target.checked); savePref("lowfx", e.target.checked); };
$("#set-barge").onchange = (e) => link.send("ui.setting", { key: "barge_in", value: e.target.checked });
$("#set-voice").onchange = (e) => link.send("ui.voice", { voice: e.target.value });
$("#set-preset").onchange = (e) => link.send("ui.voice", { preset: e.target.value });
$("#voice-test").onclick = () => link.send("ui.voice.test");
$("#set-autostart").onchange = (e) => link.send("ui.autostart", { enabled: e.target.checked });
document.querySelectorAll(".keybtn").forEach((b) => b.onclick = () => {
  const inp = document.getElementById(b.dataset.in);
  if (!inp.value.trim()) return;
  link.send("ui.apikey", { name: b.dataset.key, value: inp.value.trim() });
  inp.value = "";
});
function renderVoiceOpts(v) {
  if (!v) return;
  const fill = (sel, list, cur) => {
    sel.innerHTML = list.map((o) => `<option value="${esc(o.id)}">${esc(o.label)}</option>`).join("");
    sel.value = cur;
  };
  fill($("#set-voice"), v.voices || [], v.voice); fill($("#set-preset"), v.presets || [], v.preset);
  $("#row-autostart").hidden = !v.autostart_supported; $("#set-autostart").checked = !!v.autostart;
}
link.on("status", (d) => {
  $("#set-speech").checked = d.settings.speech; $("#set-barge").checked = d.settings.barge_in;
  renderVoiceOpts(d.voice_opts);
  const k = d.keys || {};
  $("#key-gemini-st").textContent = d.gemini_key_rejected ? "chave rejeitada pelo Google" :
    (k.GEMINI_API_KEY ? "configurada" : "não configurada");
  const dot = (ok) => `<i class="dot ${ok ? "ok" : "off"}"></i>`;
  const row = (k, v, ok) => `<div class="srow">${ok === undefined ? "" : dot(ok)}<b>${esc(k)}</b><span>${esc(v)}</span></div>`;
  const v = d.voice;
  const ago = d.news.last_fetch ? `${Math.round((Date.now() / 1000 - d.news.last_fetch) / 60)} min atrás` : "ainda não";
  $("#sys-body").innerHTML =
    `<h3>Inteligência</h3>` + d.llm.map((p) => row(p.label + (p.active ? " · em uso" : ""), p.available ? (p.limited ? "sem IA (regras)" : "disponível") : "indisponível", p.available)).join("") +
    (d.perf && d.perf.turns ? row("Desempenho", `${d.perf.turns} pedidos · mediana ${d.perf.median_s}s · 90% em até ${d.perf.p90_s}s · sucesso ${Math.round(d.perf.ok_rate * 100)}%`) : "") +
    `<h3>Voz</h3>` + row("Microfone", v.mic ? "ativo" : (v.error || "desligado"), v.mic) + row("Palavra de ativação", v.wake || "—", !!v.wake) +
    row("Reconhecimento", v.stt || "—", !!v.stt) + row("Síntese", `${d.tts.provider} (${d.tts.sink})`, d.tts.enabled) +
    row("Cadeia de vozes", d.tts.chain.join(" → ")) + row("Ativação completa feita", v.armed ? "sim" : "não — diga a frase completa", v.armed) +
    `<h3>Serviços</h3>` + row("Spotify", d.spotify.authorized ? "conectado" : d.spotify.configured ? "não autorizado" : "não configurado (docs/SPOTIFY.md)", d.spotify.authorized) +
    (d.spotify.configured && !d.spotify.authorized ? `<button class="btn" id="sp-connect">conectar Spotify</button>` : "") +
    row("Notícias", `${d.news.items} itens · ${ago}`, d.news.items > 0) + row("Lembretes pendentes", String(d.reminders)) +
    `<h3>Segurança</h3>` + row("Ferramentas autorizadas", String(d.tools)) + (d.roots.length ? d.roots.map((r) => row("Pasta permitida", r)).join("") : row("Pastas permitidas", "nenhuma encontrada")) +
    `<p class="muted small">SEXTA-FEIRA ${esc(d.version)} · ${esc(d.platform)}</p>`;
});

// ------------------------------------------------------------------ memória
$("#btn-memory").onclick = () => { $("#drawer").hidden = false; link.send("ui.memory.list"); };
$("#drawer-close").onclick = () => { $("#drawer").hidden = true; };
link.on("memory.changed", () => { if (!$("#drawer").hidden) link.send("ui.memory.list"); });
link.on("history.messages", (d) => {
  const v = $("#conv-view"); v.hidden = false;
  v.innerHTML = `<div class="row"><span>conversa #${d.id}</span><button class="link" id="conv-hide">fechar</button></div>` +
    d.messages.map((m) => `<p class="cm ${m.role === "user" ? "u" : "a"}"><b>${m.role === "user" ? "Você" : "Assistente"}</b> ${esc(m.content)}</p>`).join("");
});
$("#drawer").addEventListener("click", (e) => {
  const open = e.target.closest("[data-conv]"); const del = e.target.closest("[data-delconv]");
  if (del) { if (confirm("Apagar esta conversa do histórico?")) link.send("ui.history.delete", { id: +del.dataset.delconv }); $("#conv-view").hidden = true; }
  else if (open) { e.preventDefault(); link.send("ui.history.get", { id: +open.dataset.conv }); }
  else if (e.target.id === "conv-hide") $("#conv-view").hidden = true;
});
link.on("memory.list", (d) => {
  $("#conv-list").innerHTML = (d.conversations || []).length ? d.conversations.map((c) => `<li><span class="k">${new Date(c.started_at * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}</span><p><a href="#" data-conv="${c.id}">${esc((c.first || "(sem texto)").slice(0, 70))}</a> <span class="muted">· ${c.messages} msg</span></p><button data-delconv="${c.id}" title="Apagar conversa">✕</button></li>`).join("")
    : `<li><p class="muted">Nenhuma conversa registrada.</p></li>`;
  $("#mem-list").innerHTML = d.memories.length ? d.memories.map((m) => `<li><span class="k">${esc(m.kind)}</span><p>${esc(m.content)}</p><button data-del="${m.id}" title="Apagar">✕</button></li>`).join("")
    : `<li><p class="muted">Nenhuma memória guardada ainda. Diga, por exemplo: “lembre que eu prefiro respostas curtas”.</p></li>`;
  $("#audit-list").innerHTML = d.audit.map((a) => `<li>${new Date(a.ts * 1000).toLocaleString("pt-BR")} · <b>${esc(a.tool)}</b> [${esc(a.risk)}] <span class="${a.decision === "denied" ? "denied" : "ok"}">${esc(a.decision)}</span> — ${esc((a.result || "").slice(0, 90))}</li>`).join("");
});
$("#mem-list").addEventListener("click", (e) => { const b = e.target.closest("[data-del]"); if (b) link.send("ui.memory.delete", { id: +b.dataset.del }); });
document.querySelectorAll("[data-clear]").forEach((b) => b.onclick = () => {
  if (confirm(b.dataset.clear === "memories" ? "Apagar todas as memórias?" : "Apagar todo o histórico de conversas?")) link.send("ui.memory.clear", { what: b.dataset.clear });
});

// ------------------------------------------------------------------ áudio da fala (quando tocado pela interface)
const audioEl = $("#tts-audio");
let envTimer = null;
function playWav(d) {
  audioEl.src = `data:audio/wav;base64,${d.wav}`;
  audioEl.play().catch(() => {});
  const env = d.envelope || [], fps = d.fps || 30;
  clearInterval(envTimer);
  envTimer = setInterval(() => {
    if (audioEl.paused || audioEl.ended) { clearInterval(envTimer); scene.setLevel(0); return; }
    scene.setLevel(env[Math.min(env.length - 1, Math.floor(audioEl.currentTime * fps))] || 0);
  }, 1000 / 30);
}
function stopAudio() { audioEl.pause(); clearInterval(envTimer); scene.setLevel(0); }

// ------------------------------------------------------------------ eventos do núcleo
link.on("link", (d) => {
  chip("#chip-link", d.connected ? "on" : "off", "NÚCLEO", d.connected ? "Conectado ao núcleo local" : "Reconectando…");
  if (!d.connected && d.code === 4401) caption("Sessão inválida. Reabra a interface pelo aplicativo.", "", 0);
});
link.on("hello.ok", (d) => {
  ui.config = d.config;
  applyPrefs(d.prefs);
  const name = d.config.assistant.name;
  document.title = name; $("#brand-name").textContent = name; $("#boot-name").textContent = name;
  $("#version").textContent = d.version;
  if (d.config.ui.reduce_motion) document.body.classList.add("reduce-motion");
  news.setCategories(d.config.news_categories || []);
  renderVoice(d.voice); renderProvider(d.provider);
  setState(d.state === "booting" ? "standby" : d.state);
  if (document.body.classList.contains("booting")) bootSequence(d);
  (d.pending || []).forEach(showConfirm);
  if (!$("#messages").children.length) addMsg("system", d.voice.mic ? "Pronta. Use a palavra de ativação, o atalho ou digite abaixo." : "Pronta. Digite um comando abaixo — o microfone não está disponível.");
});
const sfx = new Sfx();
link.on("state.changed", (d) => {
  const prev = ui.state;
  if (d.state === "listening" && prev !== "listening") sfx.play("wake");
  else if (prev === "listening" && d.state === "processing") sfx.play("heard");
  else if (d.state === "error" && prev !== "error") sfx.play("error");
  setState(d.state, d.detail);
});
link.on("brain.provider", renderProvider);
link.on("brain.error", (d) => logActivity("be" + Date.now(), `Provedor ${d.provider} falhou: ${d.error}`, "fail"));
link.on("voice.status", renderVoice);
link.on("voice.tts", (d) => { ui.voice.tts = d; renderVoice(ui.voice); });
link.on("activation.armed", () => { ui.voice.armed = true; renderVoice(ui.voice); });
link.on("audio.level", (d) => {
  if (d.source === "mic" && ui.state !== "listening") return;
  scene.setLevel(d.level);
});
link.on("user.message", (d) => { addMsg("user", d.text, { meta: d.source === "voice" ? "voz" : "" }); caption(`“${d.text}”`, "user", 4000); });
link.on("transcript.final", (d) => { if (!d.text) caption("Não entendi. Pode repetir?", "", 3000); });
link.on("assistant.delta", (d) => {
  if (!ui.streaming || ui.streaming.id !== d.id) ui.streaming = { id: d.id, el: addMsg("assistant", ""), text: "" };
  ui.streaming.text += d.text; ui.streaming.el.textContent = ui.streaming.text;
  $("#messages").scrollTop = $("#messages").scrollHeight;
});
link.on("assistant.message", (d) => {
  if (d.kind === "error") { addMsg("error", d.text); caption(d.text, "", 6000); return; }
  if (ui.streaming && ui.streaming.id === d.id) { ui.streaming.el.textContent = d.text; ui.streaming = null; }
  else addMsg("assistant", d.text, { meta: d.provider === "offline" ? "modo limitado" : "" });
  caption(d.text);
});
link.on("speech.start", (d) => { caption(d.text, "", Math.max(4000, (d.duration + 3) * 1000)); if (d.wav) playWav(d); });
link.on("speech.cancel", stopAudio);
link.on("stopped", () => { stopAudio(); logActivity("stop" + Date.now(), "Tudo interrompido", "fail"); });
link.on("tool.started", (d) => logActivity(d.id, `${TOOL_LABEL[d.tool] || d.tool}…`, "run"));
link.on("tool.finished", (d) => {
  logActivity(d.id, `${TOOL_LABEL[d.tool] || d.tool}: ${d.message}`, d.ok ? "ok" : "fail");
  const html = cardFor(d.display);
  if (html) { const el = addMsg("assistant", TOOL_LABEL[d.tool] || d.tool); el.classList.add("tool"); const c = document.createElement("div"); c.className = "card"; c.innerHTML = html; el.append(c); }
});
link.on("activity", (d) => { $("#state-detail").textContent = d.text; });
link.on("activation", () => { setLayout(ui.layout); });
link.on("window.reveal", revealSequence);

// ------------------------------------------------------------------ entrada do usuário
$("#form").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = $("#input").value.trim(); if (!v) return;
  link.send("ui.text", { text: v }); $("#input").value = "";
});
$("#btn-listen").onclick = () => (ui.voice.mic ? link.send("ui.listen") : link.send("ui.activate"));
$("#btn-stop").onclick = () => { stopAudio(); link.send("ui.stop"); };
$("#chip-mic").onclick = () => link.send("ui.mic", { enabled: !ui.voice.mic });
document.querySelectorAll("[data-win]").forEach((b) => b.onclick = () => link.send("ui.window", { mode: b.dataset.win }));
addEventListener("keydown", (e) => {
  if (e.key === "Escape") { if (!$("#confirm").hidden) answerConfirm(false); else if (!$("#drawer").hidden) $("#drawer").hidden = true; else if (!$("#sysdrawer").hidden) $("#sysdrawer").hidden = true; else if (!$("#skdrawer").hidden) $("#skdrawer").hidden = true; else if (!brainEl.hidden) closeBrain(); else if (briefing?.active) { link.send("ui.stop"); setLayout("conversation"); } else { stopAudio(); link.send("ui.stop"); } }
  if (e.key === "/" && document.activeElement !== $("#input")) { e.preventDefault(); $("#input").focus(); }
});

// ------------------------------------------------------------------ cérebro: mapa neural e habilidades
const brainEl = $("#brain");
const brain = new BrainMap($("#brain-canvas"), { onSelect: (n) => showNeuron(n) });
let skillsCache = [];
function themeRGB() { return THEMES[document.body.dataset.theme] || THEMES.azul; }
function openBrain(highlight = []) {
  brainEl.hidden = false; brain.setColor(themeRGB());
  $("#brain-counts").textContent = "sincronizando cérebro…"; $("#brain-info").hidden = true;
  brainEl.dataset.highlight = JSON.stringify(highlight);
  link.send("ui.brain.graph", { highlight }); link.send("ui.skills.list"); brain.start();
}
function closeBrain() { if (brainEl.hidden) return; brainEl.hidden = true; brain.stop(); }
link.on("brain.graph", (g) => {
  brain.load(g);
  const c = g.counts || {};
  $("#brain-counts").textContent = `${c.skills || 0} habilidade(s) · ${c.brain || 0} nota(s) no cérebro` + (c.vault ? ` · ${c.vault} do seu cofre` : "") + ` · ${g.edges.length} sinapses`;
  const fresh = g.nodes.filter((n) => n.new);
  const ban = $("#brain-banner"); ban.hidden = !fresh.length;
  if (fresh.length) { ban.style.animation = "none"; void ban.offsetWidth; ban.style.animation = ""; ban.textContent = fresh.length === 1 ? `Nova habilidade assimilada · ${fresh[0].label}` : `${fresh.length} novas habilidades assimiladas`; }
});
function showNeuron(n) {
  const box = $("#brain-info");
  if (!n) { box.hidden = true; return; }
  const kinds = { core: "núcleo", skill: "habilidade", tag: "tema", note: "nota do cérebro", map: "índice", vault: "nota do seu cofre" };
  const sk = n.skill_id && skillsCache.find((s) => s.id === n.skill_id);
  let html = `<div class="kind">${kinds[n.kind] || n.kind}${n.status ? " · " + esc(n.status) : ""}</div><h4>${esc(n.label)}</h4>`;
  if (n.kind === "core") html += `<p>Centro do cérebro. ${brain.nodes.length - 1} neurônios conectados.</p>`;
  if (sk) html += `<p>${esc(sk.resumo)}</p><b>Passos</b><ol>${sk.passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ol><p class="muted small">usada ${sk.usos}× · v${sk.versao}</p>`;
  else if (n.summary) html += `<p>${esc(n.summary)}</p>`;
  html += `<p class="muted small">${n.nb ? n.nb.length : n.degree} conexão(ões)${n.nb && n.nb.length ? ": " + n.nb.slice(0, 8).map((m) => esc(m.label)).join(", ") : ""}</p>`;
  if (n.kind === "skill") html += `<button class="btn" data-open-skill="${esc(n.skill_id)}">abrir na aba habilidades</button>`;
  box.innerHTML = html; box.hidden = false;
}
$("#brain-info").addEventListener("click", (e) => { const b = e.target.closest("[data-open-skill]"); if (b) openSkills(b.dataset.openSkill); });
$("#brain-close").onclick = closeBrain;
$("#btn-brain").onclick = () => openBrain([]);
$("#brain-skills").onclick = () => openSkills();
$("#brain-study").onclick = () => { link.send("ui.study.now"); $("#brain-study").disabled = true; };

function openSkills(focusId) { $("#skdrawer").hidden = false; $("#skdrawer").dataset.focus = focusId || ""; link.send("ui.skills.list"); }
$("#btn-skills").onclick = () => openSkills();
$("#sk-close").onclick = () => { $("#skdrawer").hidden = true; };
$("#sk-map").onclick = () => { $("#skdrawer").hidden = true; openBrain([]); };
$("#sk-study-now").onclick = () => { link.send("ui.study.now"); $("#sk-study-now").disabled = true; };
$("#sk-q").oninput = () => renderSkills();
link.on("skills.open", () => openSkills());
const fmtDate = (iso) => { if (!iso) return "—"; const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }) + " " + d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }); };
link.on("skills.list", (d) => {
  skillsCache = d.skills || [];
  $("#sk-path").textContent = d.brain_path || "data/cerebro";
  const st = d.study || {};
  const last = st.last_session ? new Date(st.last_session * 1000).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "nunca";
  $("#sk-study").innerHTML = st.running ? `<span class="run">● Estudando agora…</span>` :
    `Estudo autônomo: <b>${st.enabled ? "ligado" : "desligado"}</b> · janela <b>${esc(st.window)}</b> (com o PC ligado e ocioso) · última sessão <b>${esc(last)}</b> · lacunas anotadas <b>${st.gaps || 0}</b>`;
  $("#sk-study-now").disabled = !!st.running; $("#brain-study").disabled = !!st.running;
  renderSkills();
});
function renderSkills() {
  const q = $("#sk-q").value.trim().toLowerCase();
  const list = skillsCache.filter((s) => !q || (s.nome + " " + s.resumo + " " + s.tags.join(" ")).toLowerCase().includes(q));
  const focus = $("#skdrawer").dataset.focus;
  $("#sk-list").innerHTML = list.length ? list.map((s) => `
    <li class="${esc(s.status)}" data-id="${esc(s.id)}">
      <div class="top"><h4>${esc(s.nome)}</h4><span class="badge">${s.status === "nova" ? "nova · revisar" : esc(s.status)}</span></div>
      <p>${esc(s.resumo)}</p>
      <div class="meta">${esc(s.origem)} · aprendida ${esc(fmtDate(s.aprendida))} · usada ${s.usos}× · v${s.versao} · ${s.tags.map((t) => "#" + esc(t)).join(" ")}</div>
      <details ${s.id === focus ? "open" : ""}><summary>como ela aplica</summary>
        ${s.quando_usar ? `<p><b>Quando usar:</b> ${esc(s.quando_usar)}</p>` : ""}
        <ol>${s.passos.map((p) => `<li>${esc(p)}</li>`).join("")}</ol>
        ${s.conhecimento.length ? `<b>Conhecimento</b><ul class="k">${s.conhecimento.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>` : ""}
        ${s.ferramentas.length ? `<p><b>Ferramentas:</b> ${s.ferramentas.map(esc).join(", ")}</p>` : ""}
        ${s.fontes.length ? `<p><b>Fontes (não verificadas):</b><br>${s.fontes.map((u) => `<a href="#" data-url="${esc(u)}">${esc(u.replace(/^https?:\/\//, "").slice(0, 70))}</a>`).join("<br>")}</p>` : ""}
      </details>
      <div class="acts">
        ${s.status !== "aprovada" ? `<button class="btn primary" data-st="aprovada">aprovar</button>` : ""}
        ${s.status !== "desativada" ? `<button class="btn" data-st="desativada">desativar</button>` : ""}
        <button class="btn" data-map="1">ver no mapa</button>
      </div>
    </li>`).join("") : `<li class="sk-empty">${skillsCache.length ? "Nenhuma habilidade com esse filtro." : "Ainda não aprendi nenhuma habilidade. Deixe o PC ligado à noite (com Gemini configurado) ou peça: “estude sobre …”."}</li>`;
  if (focus) $(`#sk-list li[data-id="${CSS.escape(focus)}"]`)?.scrollIntoView({ block: "center" });
}
$("#sk-list").addEventListener("click", (e) => {
  const li = e.target.closest("li[data-id]"); if (!li) return;
  const a = e.target.closest("a[data-url]");
  if (a) { e.preventDefault(); link.send("ui.open_url", { url: a.dataset.url }); return; }
  const b = e.target.closest("button"); if (!b) return;
  if (b.dataset.st) link.send("ui.skills.status", { id: li.dataset.id, status: b.dataset.st });
  if (b.dataset.map) { $("#skdrawer").hidden = true; openBrain([li.dataset.id]); }
});
link.on("learning.started", (d) => { logActivity("learn", `Estudando: ${(d.topics || []).join(", ") || "—"}`, "run"); $("#sk-study-now").disabled = $("#brain-study").disabled = true; });
link.on("learning.progress", (d) => logActivity("learn", `Estudando “${d.topic}” · ${d.step}`, "run"));
link.on("learning.skill", (d) => logActivity("sk" + d.id, `${d.new ? "Aprendi" : "Atualizei"}: ${d.nome}`, "ok"));
link.on("learning.status", (d) => logActivity("learn", d.text, "fail"));
link.on("learning.finished", (d) => {
  logActivity("learn", `Estudo concluído: ${(d.learned || []).length} habilidade(s)`, "ok");
  $("#sk-study-now").disabled = $("#brain-study").disabled = false;
  if (!$("#skdrawer").hidden) link.send("ui.skills.list");
  if (!brainEl.hidden) link.send("ui.brain.graph", { highlight: (d.learned || []).map((l) => l.id) });
});

// ------------------------------------------------------------------ notificações flutuantes
const toasts = new Toasts($("#toasts"));
window.__toasts = toasts;
link.on("learning.skill", () => sfx.play("learn"));
link.on("news.focus", () => sfx.play("focus"));
link.on("confirm.request", () => sfx.play("alert"));
link.on("confirm.resolved", (d) => { if (d.approved) sfx.play("confirm"); });
link.on("reminder.due", () => sfx.play("alert"));
link.on("learning.skill", (d) => toasts.show({ title: d.new ? "Nova habilidade" : "Habilidade atualizada", text: d.nome, kind: "gold", icon: "⌬", ttl: 9000, onClick: () => openBrain([d.id]) }));
link.on("learning.started", (d) => toasts.show({ title: "Estudando", text: (d.topics || []).join(" · "), icon: "◎", ttl: 5000 }));
link.on("radar.alert", (a) => {
  const n = a.item || {};
  sfx.play("toast");
  toasts.show({ title: `Radar · ${n.category_label || "notícia"}`, text: n.title, image: n.image, meta: `${n.source || ""}${n.age_hours != null ? ` · há ${Math.max(1, Math.round(n.age_hours))} h` : ""}`,
    icon: "◉", ttl: 14000, onClick: () => link.send("ui.open_url", { url: n.link }) });
});
link.on("radar.market", (a) => toasts.show({ title: "Mercado", text: a.text, meta: a.quote?.source, kind: (a.quote?.change_pct ?? 0) >= 0 ? "up" : "warn", icon: (a.quote?.change_pct ?? 0) >= 0 ? "▲" : "▼", ttl: 12000,
  onClick: () => link.send("ui.open_url", { url: a.quote?.url }) }));
link.on("reminder.due", (d) => toasts.show({ title: "Lembrete", text: d.text, kind: "warn", icon: "⏰", ttl: 15000 }));
link.on("news.done", (d) => { if (ui.layout !== "news" && !briefing.active && d.items?.length) toasts.show({ title: "Notícias atualizadas", text: `${d.items.length} notícias · toque para apresentar`, icon: "◉", onClick: () => link.send("ui.text", { text: "apresente as notícias" }) }); });
link.on("confirm.request", (c) => { if (document.hidden) return; toasts.show({ title: "Autorização necessária", text: c.title, kind: "warn", icon: "!", ttl: 5000 }); });
link.on("tool.finished", (d) => { if (!d.ok && ui.layout === "briefing") toasts.show({ title: TOOL_LABEL[d.tool] || d.tool, text: d.message, kind: "fail", icon: "×" }); });

// ------------------------------------------------------------------ leituras do HUD (dados reais da sessão)
const t0 = Date.now(); let frames = 0, lastFps = performance.now();
(function countFrames() { frames++; requestAnimationFrame(countFrames); })();
setInterval(() => {
  const s = Math.floor((Date.now() - t0) / 1000), p2 = (n) => String(n).padStart(2, "0");
  $("#hud-session").textContent = `SESSÃO ${p2(Math.floor(s / 3600))}:${p2(Math.floor(s / 60) % 60)}:${p2(s % 60)}`;
  const now = performance.now(); $("#hud-fps").textContent = `${Math.round(frames * 1000 / (now - lastFps))} FPS`; frames = 0; lastFps = now;
  $("#hud-link").textContent = $("#chip-link").classList.contains("on") ? "ENLACE ESTÁVEL" : "ENLACE —";
  $("#hud-state").textContent = `MODO ${(ui.layout || "conversation").replace("conversation", "conversa").replace("news", "notícias").toUpperCase()}`;
}, 1000);
