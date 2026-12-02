/* Relógio virtual para gravar componentes HyperMotion (ou outra lib baseada em requestAnimationFrame/timers)
   de forma determinística no HyperFrames.

   NÃO sobrescreve os globais do navegador (o runtime do HyperFrames precisa deles). Em vez disso, o bundle do
   componente passa por `scripts/vclockify.py`, que troca requestAnimationFrame/setTimeout/setInterval/
   performance.now/Date.now por __vcRAF/__vcSetTimeout/.../__vcPerf.now/__vcDate.now, definidos aqui.

   - window.__vclock.seekTo(segundos, onReset, hooks) avança o tempo em passos de 1/FPS chamando os callbacks na
     ordem, como um navegador faria. Seek para trás => onReset() (desmonte/remonte o componente) e simula desde 0.
   - FPS interno: window.__VCLOCK_FPS (padrão 30 = 1 passo por quadro do vídeo). */
(function () {
  const FPS = window.__VCLOCK_FPS || 30;
  const STEP = 1000 / FPS;
  let now = 0, rafId = 0, timerId = 0;
  let rafQ = new Map();
  const timers = new Map();              // id -> {due, fn, args, every}
  const EPOCH = 1763438400000;           // data fixa (determinismo)
  window.__vcRAF = (cb) => { rafId++; rafQ.set(rafId, cb); return rafId; };
  window.__vcCAF = (id) => { rafQ.delete(id); };
  window.__vcPerf = { now: () => now };
  window.__vcDate = { now: () => EPOCH + now };
  window.__vcSetTimeout = (fn, ms, ...args) => { timerId++; timers.set(timerId, { due: now + (+ms || 0), fn, args, every: 0 }); return timerId; };
  window.__vcSetInterval = (fn, ms, ...args) => { timerId++; const e = Math.max(1, +ms || 0); timers.set(timerId, { due: now + e, fn, args, every: e }); return timerId; };
  window.__vcClearTimer = (id) => { timers.delete(id); };

  function runTimers() {
    for (const [id, t] of [...timers.entries()].sort((a, b) => a[1].due - b[1].due)) {
      if (!timers.has(id) || t.due > now) continue;
      if (t.every) t.due += t.every; else timers.delete(id);
      try { if (typeof t.fn === "function") t.fn(...t.args); } catch (e) { console.error(e); }
    }
  }
  function tick() {
    now += STEP;
    runTimers();
    const q = rafQ; rafQ = new Map();
    for (const cb of q.values()) { try { cb(now); } catch (e) { console.error(e); } }
  }
  /* O relógio nunca volta (o GSAP embutido nos bundles trava se o tempo diminuir). "Reiniciar" = abrir uma nova
     época: base = agora, fila e timers limpos; t passa a contar a partir de base. */
  let base = 0;
  window.__vclock = {
    get time() { return (now - base) / 1000; },
    reset() { base = now; rafQ = new Map(); timers.clear(); },
    /* avança até t (s, relativo à época atual). hooks.before(tMs) roda antes de cada passo (ex.: ponteiro sintético). */
    seekTo(t, onReset, hooks) {
      if (base + t * 1000 < now - 0.5) { this.reset(); if (onReset) onReset(); }
      const target = base + t * 1000;
      while (now + STEP <= target + 1e-6) { if (hooks && hooks.before) hooks.before(now - base + STEP); tick(); }
    },
  };
})();
