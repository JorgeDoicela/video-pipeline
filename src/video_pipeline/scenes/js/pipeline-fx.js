/**
 * Runtime Canvas 2D FX determinista para HyperFrames + GSAP (100% conducido por timeline).
 * Expone window.__vpFx: PRNG seeded, pulsos BPM y capas composables (glow, bokeh, esferas 3D, radar NFC, confeti).
 */
(function (global) {
  "use strict";

  function createRng(seed) {
    let a = (Number(seed) || 1337) >>> 0;
    return function () {
      let t = (a += 0x6d2b79f5);
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function beatPulse(timeSec, bpm, decay) {
    const tempo = Number(bpm) || 0;
    if (tempo <= 0) return 0;
    const period = 60.0 / tempo;
    const phase = (((timeSec % period) + period) % period) / period;
    return Math.exp(-phase * (Number(decay) || 5.0));
  }

  function _drawGlossySphere(ctx, x, y, r, style, alpha) {
    ctx.save();
    ctx.globalAlpha = alpha;
    const sh = ctx.createRadialGradient(x, y + r * 0.22, r * 0.1, x, y + r * 0.22, r * 1.45);
    sh.addColorStop(0, style === "coral" ? "rgba(185,28,28,0.22)" : "rgba(60,40,30,0.14)");
    sh.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = sh;
    ctx.beginPath();
    ctx.arc(x, y + r * 0.22, r * 1.45, 0, Math.PI * 2);
    ctx.fill();

    const g = ctx.createRadialGradient(x - r * 0.32, y - r * 0.34, r * 0.08, x, y, r);
    if (style === "coral") {
      g.addColorStop(0, "#fecaca");
      g.addColorStop(0.28, "#ef4444");
      g.addColorStop(0.78, "#b91c1c");
      g.addColorStop(1, "#7f1d1d");
    } else if (style === "gold") {
      g.addColorStop(0, "#fef9c3");
      g.addColorStop(0.32, "#facc15");
      g.addColorStop(0.8, "#d97706");
      g.addColorStop(1, "#92400e");
    } else {
      g.addColorStop(0, "#ffffff");
      g.addColorStop(0.45, "#f5ebe0");
      g.addColorStop(0.85, "#d6c7b7");
      g.addColorStop(1, "#a89888");
    }
    ctx.fillStyle = g;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function _compileLayer(layer, width, height) {
    const type = String(layer.type || "bokeh");
    const lStart = layer.start !== undefined ? Number(layer.start) : -1;
    const lEnd = layer.end !== undefined ? Number(layer.end) : 1e9;

    if (type === "ambient_glow") {
      return function (ctx, t) {
        if (t < lStart || t > lEnd) return;
        const pulse = beatPulse(t, layer.bpm || 0, layer.decay || 5.0);
        const alpha = (Number(layer.minAlpha) || 0.06) + pulse * (Number(layer.pulseAlpha) || 0.12);
        const cx = (layer.cx !== undefined ? Number(layer.cx) : 0.5) * width;
        const cy = (layer.cy !== undefined ? Number(layer.cy) : 0.45) * height;
        const rad = (layer.radius !== undefined ? Number(layer.radius) : 0.55) * Math.max(width, height);
        const rgb = String(layer.color || "236, 72, 153");
        const grad = ctx.createRadialGradient(cx, cy, rad * 0.08, cx, cy, rad);
        grad.addColorStop(0, "rgba(" + rgb + "," + alpha.toFixed(3) + ")");
        grad.addColorStop(1, "rgba(" + rgb + ",0)");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, width, height);
      };
    }

    if (type === "bokeh") {
      const rand = createRng(layer.seed || 101);
      const count = Math.min(80, Math.max(1, Number(layer.count) || 32));
      const colors = Array.isArray(layer.colors) && layer.colors.length ? layer.colors : ["244, 114, 182", "167, 139, 250"];
      const minR = Number(layer.minRadius) || 4;
      const maxR = Number(layer.maxRadius) || 36;
      const spd = Number(layer.speed) || 1.0;
      const items = [];
      for (let i = 0; i < count; i++) {
        items.push({
          x: rand() * width,
          y: rand() * height,
          r: minR + rand() * (maxR - minR),
          vx: (rand() - 0.5) * 32 * spd,
          vy: (-10 - rand() * 24) * spd,
          rgb: colors[i % colors.length],
          alpha: 0.04 + rand() * 0.14,
          phase: rand() * Math.PI * 2,
        });
      }
      return function (ctx, t) {
        if (t < lStart || t > lEnd) return;
        const pulse = beatPulse(t, layer.bpm || 0, 5.0);
        const pad = maxR + 20;
        const spanW = width + pad * 2;
        const spanH = height + pad * 2;
        for (let i = 0; i < items.length; i++) {
          const p = items[i];
          const px = (((p.x + p.vx * t) % spanW) + spanW) % spanW - pad;
          const py = (((p.y + p.vy * t) % spanH) + spanH) % spanH - pad;
          const a = p.alpha * (0.65 + 0.35 * Math.sin(t * 2.1 + p.phase) + pulse * 0.25);
          const g = ctx.createRadialGradient(px, py, 0, px, py, p.r);
          g.addColorStop(0, "rgba(" + p.rgb + "," + a.toFixed(3) + ")");
          g.addColorStop(1, "rgba(" + p.rgb + ",0)");
          ctx.fillStyle = g;
          ctx.beginPath();
          ctx.arc(px, py, p.r, 0, Math.PI * 2);
          ctx.fill();
        }
      };
    }

    if (type === "glossy_spheres") {
      const list = Array.isArray(layer.spheres) ? layer.spheres : [];
      const baseAlpha = layer.alpha !== undefined ? Number(layer.alpha) : 0.92;
      return function (ctx, t) {
        if (t < lStart || t > lEnd) return;
        for (let i = 0; i < list.length; i++) {
          const s = list[i];
          const ph = Number(s.phase) || i * 1.1;
          const sx = Number(s.x) + Math.sin(t * 0.85 + ph) * (Number(s.ampX) || 26);
          const sy = Number(s.y) + Math.cos(t * 0.72 + ph) * (Number(s.ampY) || 20);
          _drawGlossySphere(ctx, sx, sy, Number(s.r) || 32, String(s.style || "coral"), baseAlpha);
        }
      };
    }

    if (type === "radar_ripples") {
      const rings = Math.max(1, Number(layer.rings) || 4);
      const maxR = Number(layer.maxRadius) || 380;
      const speed = Number(layer.speed) || 1.15;
      const rgb = String(layer.color || "255, 255, 255");
      return function (ctx, t) {
        if (t < lStart || t > lEnd) return;
        const dt = Math.max(0, t - Math.max(0, lStart));
        const cx = (layer.cx !== undefined ? Number(layer.cx) : 0.5) * width;
        const cy = (layer.cy !== undefined ? Number(layer.cy) : 0.5) * height;
        ctx.save();
        for (let k = 0; k < rings; k++) {
          const phase = (dt * speed + k / rings) % 1;
          const r = 32 + phase * maxR;
          ctx.strokeStyle = "rgba(" + rgb + "," + ((1 - phase) * 0.65).toFixed(3) + ")";
          ctx.lineWidth = Number(layer.lineWidth) || 3.5;
          ctx.beginPath();
          ctx.arc(cx, cy, r, 0, Math.PI * 2);
          ctx.stroke();
        }
        ctx.fillStyle = "rgba(" + rgb + ",1)";
        ctx.beginPath();
        ctx.arc(cx, cy, Number(layer.coreRadius) || 18, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      };
    }

    if (type === "confetti") {
      const rand = createRng(layer.seed || 202);
      const count = Math.min(120, Math.max(1, Number(layer.count) || 42));
      const dur = Math.max(0.2, Number(layer.duration) || 1.5);
      const cx0 = (layer.cx !== undefined ? Number(layer.cx) : 0.5) * width;
      const cy0 = (layer.cy !== undefined ? Number(layer.cy) : 0.3) * height;
      const palette = Array.isArray(layer.colors) && layer.colors.length
        ? layer.colors
        : ["#ef4444", "#f59e0b", "#10b981", "#3b82f6", "#ec4899"];
      const pieces = [];
      for (let i = 0; i < count; i++) {
        pieces.push({
          x: cx0 + (rand() - 0.5) * 380,
          y: cy0 + (rand() - 0.5) * 140,
          vx: (rand() - 0.5) * 280,
          vy: -160 - rand() * 180,
          w: 8 + rand() * 8,
          h: 12 + rand() * 10,
          rot: rand() * Math.PI * 2,
          vrot: (rand() - 0.5) * 8,
          color: palette[i % palette.length],
        });
      }
      return function (ctx, t) {
        if (t < lStart || t > lStart + dur) return;
        const dt = t - lStart;
        const fade = Math.max(0, 1 - dt / dur);
        ctx.save();
        ctx.globalAlpha = fade;
        for (let i = 0; i < pieces.length; i++) {
          const p = pieces[i];
          const px = p.x + p.vx * dt;
          const py = p.y + p.vy * dt + 360 * dt * dt;
          ctx.save();
          ctx.translate(px, py);
          ctx.rotate(p.rot + p.vrot * dt);
          ctx.fillStyle = p.color;
          ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
          ctx.restore();
        }
        ctx.restore();
      };
    }

    return function () {};
  }

  function bindCanvas(tl, selectorOrEl, config) {
    const el = typeof selectorOrEl === "string" ? document.querySelector(selectorOrEl) : selectorOrEl;
    if (!el || !tl) return null;
    const ctx = el.getContext("2d");
    if (!ctx) return null;

    const cfg = config || {};
    const width = el.width || 1920;
    const height = el.height || 1080;
    const start = Number(cfg.start) || 0;
    const duration = Math.max(0.1, Number(cfg.duration) || 10);
    const compiled = (Array.isArray(cfg.layers) ? cfg.layers : []).map(function (l) {
      return _compileLayer(l, width, height);
    });

    function renderAt(t) {
      ctx.clearRect(0, 0, width, height);
      for (let i = 0; i < compiled.length; i++) {
        compiled[i](ctx, t);
      }
    }

    const proxy = { t: start };
    tl.to(
      proxy,
      {
        t: start + duration,
        duration: duration,
        ease: "none",
        onUpdate: function () {
          renderAt(proxy.t);
        },
      },
      start
    );
    renderAt(start);
    return { renderAt: renderAt };
  }

  global.__vpFx = {
    createRng: createRng,
    beatPulse: beatPulse,
    bindCanvas: bindCanvas,
  };
})(window);
