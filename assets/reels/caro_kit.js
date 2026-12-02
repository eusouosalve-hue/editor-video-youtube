/* caro_kit.js — acabamento "caro" para reels no HyperFrames (GSAP). Mesma mecânica do scripts/expensive.py (horizontal).
   Uso:  <script src="assets/caro_kit.js"></script>  depois do GSAP e ANTES do seu script.
         const K = CARO(tl);   K.wave("#frase", 1.2);  K.out("#frase", 3.0);
   O elemento de texto começa com a classe "ck" (opacity 0). Marque o destaque com *asteriscos* no texto.
   CSS mínimo:  .ck{opacity:0} .ck .cw,.ck .cc{display:inline-block;white-space:pre;will-change:transform}
*/
(function () {
  const spring = (decay, freq, D) => (p) => (p >= 1 ? 1 : 1 - Math.exp(-decay * p * D) * Math.cos(2 * Math.PI * freq * p * D));
  const P = { immediateRender: false };
  window.CARO = function (tl) {
    const $ = (s) => (typeof s === "string" ? document.querySelector(s) : s);
    /* quebra em palavras (.cw) e letras (.cc); devolve {el, words, chars, hot} */
    function split(sel) {
      const el = $(sel); if (el.__ck) return el.__ck;
      const raw = el.textContent.trim().replace(/\s+/g, " "); el.textContent = ""; el.setAttribute("aria-label", raw.replace(/\*/g, ""));
      let hot = false; const words = [], chars = [], hots = [];
      raw.split(" ").forEach((w, i, arr) => {
        const s = document.createElement("span"); s.className = "cw";
        for (const ch of w) { if (ch === "*") { hot = !hot; continue; } const c = document.createElement("span"); c.className = "cc"; c.textContent = ch; s.appendChild(c); chars.push(c); if (hot) hots.push(c); }
        el.appendChild(s); words.push(s); if (i < arr.length - 1) el.appendChild(document.createTextNode(" "));
      });
      return (el.__ck = { el, words, chars, hot: hots });
    }
    const show = (o, t) => tl.set(o.el, { opacity: 1 }, t);
    const at = (o, t, times, step) => o.words.map((w, i) => (times && times[i] != null ? times[i] - 0.04 : null)).map((v, i) => (v == null ? t + step * i : v));
    const K = {
      split,
      /* onda: letra por letra, sobe de baixo, passa do ponto e assenta (frase de contexto) */
      wave(sel, t, o = {}) { const k = split(sel), step = o.step || 0.033; show(k, t);
        k.chars.forEach((c, i) => { const T = t + i * step; tl.fromTo(c, { y: "0.72em" }, { y: 0, duration: 0.75, ease: spring(6, 1.9, 0.75), ...P }, T).fromTo(c, { scale: 0.45, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.16, ease: "expo.out", ...P }, T); tl.set(c, { opacity: 0 }, Math.max(0, t - 0.01)); }); return K.hl(sel, o.hl, t + k.chars.length * step, o.hlColor); },
      /* queda invertida: palavra por palavra, vem de longe embaixo (virada, promessa) */
      drop(sel, t, o = {}) { const k = split(sel), T = at(k, t, o.times, o.step || 0.067); show(k, Math.min(...T));
        k.words.forEach((w, i) => { tl.set(w, { opacity: 0 }, Math.max(0, T[0] - 0.01)); tl.fromTo(w, { y: "1.55em", scaleY: 1.35 }, { y: 0, scaleY: 1, duration: 0.7, ease: spring(7, 1.55, 0.7), ...P }, T[i]).fromTo(w, { opacity: 0 }, { opacity: 1, duration: 0.07, ease: "none", ...P }, T[i]); }); return K.hl(sel, o.hl, T[T.length - 1] + 0.1, o.hlColor); },
      /* máquina de escrever, uma letra por vez; com times (início de cada palavra) segue a fala */
      type(sel, t, o = {}) { const k = split(sel), sp = o.speed || 0.042; show(k, t); let q = t;
        k.words.forEach((w, i) => { const a = o.times && o.times[i] != null ? o.times[i] - 0.04 : q, cs = [...w.children]; cs.forEach((c, j) => { tl.set(c, { opacity: 0 }, Math.max(0, t - 0.01)); tl.set(c, { opacity: 1 }, a + j * sp); }); q = a + (cs.length + 1) * sp; }); return K; },
      /* estouro: letra cresce além e volta; combina com degradê */
      pop(sel, t, o = {}) { const k = split(sel), step = o.step || 0.03; show(k, t); k.chars.forEach((c, i) => { tl.set(c, { opacity: 0 }, Math.max(0, t - 0.01)); tl.fromTo(c, { scale: 0.15, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.6, ease: spring(7.5, 1.7, 0.6), ...P }, t + i * step); }); return K; },
      /* golpe: a frase inteira em 3 quadros */
      slam(sel, t) { const k = split(sel); show(k, t); tl.fromTo(k.el, { y: "0.75em", scaleY: 1.5, opacity: 0.2 }, { y: 0, scaleY: 1, opacity: 1, duration: 0.2, ease: "expo.out", ...P }, t); return K; },
      /* troca seca: uma palavra gigante por vez (palavras como filhos empilhados em position:absolute) */
      swap(sels, times, end) { sels.forEach((s, i) => { tl.set(s, { opacity: 1 }, times[i]); tl.set(s, { opacity: 0 }, i + 1 < times.length ? times[i + 1] : end); }); return K; },
      /* lente: nasce gigante e assenta */
      lens(sel, t) { const k = split(sel); show(k, t); tl.fromTo(k.el, { scale: 7 }, { scale: 1, duration: 0.55, ease: "expo.out", ...P }, t); return K; },
      /* palavra atravessa a câmera na saída */
      through(sel, t) { tl.to(sel, { scale: 8, duration: 0.17, ease: "expo.in" }, t - 0.17).to(sel, { opacity: 0, duration: 0.06, ease: "none" }, t - 0.06); return K; },
      out(sel, t) { tl.set(sel, { opacity: 0 }, t); return K; },
      /* destaque varre letra a letra, 1 letra por quadro */
      hl(sel, want, t, color) { const k = split(sel); if (!k.hot.length || want === false) return K; const T = typeof want === "number" ? want : t; k.hot.forEach((c, i) => tl.set(c, { color: color || "#FFE14D" }, T + i * 0.033)); return K; },
      /* deriva: o bloco nunca fica 100% parado em fundo escuro (-1,8%/s) */
      drift(sel, t, dur, rate = -0.018) { tl.fromTo(sel, { scale: 1 }, { scale: 1 + rate * dur, duration: dur, ease: "none", ...P }, t); return K; },
      /* card de vídeo: 0,60 -> 1 em expo-out de 0,30 s, com desfoque e sem overshoot; vários = 70 ms entre eles */
      cards(sels, t, o = {}) { (Array.isArray(sels) ? sels : [sels]).forEach((s, i) => { const T = t + i * 0.07; tl.set(s, { opacity: 1 }, T); tl.fromTo(s, { scale: 0.6, filter: "blur(14px)" }, { scale: 1, filter: "blur(0px)", duration: 0.3, ease: "expo.out", ...P }, T); if (o.end) tl.set(s, { opacity: 0 }, o.end); }); return K; },
      /* íris: 75% do raio nos 4 primeiros quadros */
      iris(sel, t, o = {}) { tl.set(sel, { opacity: 1 }, t); tl.fromTo(sel, { clipPath: "circle(0% at 50% 50%)", scale: 1.07 }, { clipPath: "circle(76% at 50% 50%)", scale: 1, duration: 0.45, ease: "expo.out", ...P }, t); return K; },
      /* mergulho: A acelera para dentro, B chega desacelerando (corte no meio) */
      zoom(a, b, t) { if (a) tl.to(a, { scale: 1.7, duration: 0.17, ease: "expo.in" }, t - 0.17).set(a, { opacity: 0 }, t); tl.set(b, { opacity: 1 }, t).fromTo(b, { scale: 1.38 }, { scale: 1, duration: 0.23, ease: "expo.out", ...P }, t); return K; },
      /* a cena cai no lugar */
      vdrop(sel, t) { tl.set(sel, { opacity: 1 }, t).fromTo(sel, { yPercent: -42, scaleY: 1.12 }, { yPercent: 0, scaleY: 1, duration: 0.34, ease: "expo.out", ...P }, t); return K; },
    };
    return K;
  };
})();
