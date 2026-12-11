// Conexão WebSocket com o núcleo (token por execução, reconexão automática).
export class Link {
  constructor() {
    const params = new URLSearchParams(location.search);
    this.token = params.get("token") || sessionStorage.getItem("sexta-token") || "";
    if (this.token) sessionStorage.setItem("sexta-token", this.token);
    this.handlers = new Map();
    this.queue = [];
    this.connected = false;
    this.retry = 500;
    this.connect();
  }
  on(type, fn) { (this.handlers.get(type) || this.handlers.set(type, []).get(type)).push(fn); return this; }
  emit(type, data) { for (const fn of [...(this.handlers.get(type) || []), ...(this.handlers.get("*") || [])]) { try { fn(data, type); } catch (e) { console.error(type, e); } } }
  connect() {
    const ws = new WebSocket(`ws://${location.host}/ws`);
    this.ws = ws;
    ws.onopen = () => {
      ws.send(JSON.stringify({ type: "ui.hello", data: { token: this.token } }));
      this.connected = true; this.retry = 500;
      this.emit("link", { connected: true });
      for (const m of this.queue.splice(0)) ws.send(m);
    };
    ws.onmessage = (ev) => { try { const m = JSON.parse(ev.data); this.emit(m.type, m.data || {}); } catch (e) { console.error(e); } };
    ws.onclose = (ev) => {
      this.connected = false; this.emit("link", { connected: false, code: ev.code });
      if (ev.code === 4401) return;   // token inválido: não insiste
      setTimeout(() => this.connect(), this.retry); this.retry = Math.min(8000, this.retry * 1.8);
    };
  }
  send(type, data = {}) {
    const m = JSON.stringify({ type, data });
    if (this.connected && this.ws.readyState === 1) this.ws.send(m); else this.queue.push(m);
  }
}
