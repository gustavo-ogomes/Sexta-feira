// Sons de interface sintetizados na hora (WebAudio): sem arquivos de áudio, sem licenças de terceiros.
// Curtos e discretos — sinalizam escuta, confirmação, aviso e erro. Desligáveis no painel Sistema.
export class Sfx {
  constructor() {
    this.enabled = localStorage.getItem("sexta.sfx") !== "0";
    this.ctx = null;
    const unlock = () => { this.ensure(); this.ctx?.resume?.(); };
    addEventListener("pointerdown", unlock, { once: true }); addEventListener("keydown", unlock, { once: true });
  }
  ensure() {
    if (!this.ctx) {
      try {
        this.ctx = new AudioContext();
        this.out = this.ctx.createGain(); this.out.gain.value = 0.16;
        const comp = this.ctx.createDynamicsCompressor(); this.out.connect(comp).connect(this.ctx.destination);
      } catch { this.ctx = null; }
    }
    return this.ctx;
  }
  set(on) { this.enabled = on; localStorage.setItem("sexta.sfx", on ? "1" : "0"); }
  tone(freq, start, dur, { type = "sine", to = null, gain = 1, attack = 0.008 } = {}) {
    const c = this.ctx, t = c.currentTime + start;
    const o = c.createOscillator(), g = c.createGain();
    o.type = type; o.frequency.setValueAtTime(freq, t);
    if (to) o.frequency.exponentialRampToValueAtTime(to, t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(gain, t + attack);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g).connect(this.out); o.start(t); o.stop(t + dur + 0.02);
  }
  play(name) {
    if (!this.enabled || !this.ensure() || this.ctx.state === "suspended") return;
    const T = this.tone.bind(this);
    switch (name) {
      case "wake":    T(660, 0, 0.18, { to: 990, gain: 0.7 }); T(1320, 0.07, 0.22, { gain: 0.35 }); break;      // começou a ouvir
      case "heard":   T(990, 0, 0.12, { to: 740, gain: 0.5 }); break;                                           // fim da escuta
      case "confirm": T(523, 0, 0.12, { gain: 0.5 }); T(659, 0.08, 0.12, { gain: 0.5 }); T(784, 0.16, 0.2, { gain: 0.55 }); break;
      case "alert":   T(880, 0, 0.1, { type: "triangle", gain: 0.6 }); T(880, 0.16, 0.1, { type: "triangle", gain: 0.6 }); break;
      case "error":   T(220, 0, 0.25, { type: "triangle", to: 160, gain: 0.6 }); break;
      case "toast":   T(1480, 0, 0.16, { gain: 0.3 }); T(1976, 0.05, 0.2, { gain: 0.18 }); break;
      case "focus":   T(420, 0, 0.35, { to: 840, gain: 0.25, attack: 0.05 }); break;                            // notícia ao centro
      case "learn":   [523, 659, 784, 1047].forEach((f, i) => T(f, i * 0.07, 0.3, { gain: 0.35 })); break;
    }
  }
}
