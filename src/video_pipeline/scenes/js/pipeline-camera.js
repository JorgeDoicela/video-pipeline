/**
 * Runtime determinista de cámara virtual 2.5D/3D y motion blur direccional para HyperFrames.
 *
 * Evalúa transformaciones 3D y derivadas de velocidad como función pura del tiempo `t`
 * conducido por `window.__timelines["main"]` (cero requestAnimationFrame).
 */
(function () {
  "use strict";

  const EASE_FNS = {
    none: (t) => t,
    linear: (t) => t,
    "sine.inOut": (t) => -(Math.cos(Math.PI * t) - 1) / 2,
    "power2.out": (t) => 1 - Math.pow(1 - t, 2),
    "power2.inOut": (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
    "power3.out": (t) => 1 - Math.pow(1 - t, 3),
    "power3.inOut": (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2),
    "power4.out": (t) => 1 - Math.pow(1 - t, 4),
    "expo.out": (t) => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  };

  function clamp01(v) {
    return v <= 0 ? 0 : v >= 1 ? 1 : v;
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function evaluateKeyframes(kfs, localT) {
    if (!kfs || kfs.length === 0) {
      return { x: 0, y: 0, z: 0, zoom: 1, rx: 0, ry: 0, rz: 0 };
    }
    if (localT <= kfs[0].at) {
      const f = kfs[0];
      return { x: f.x, y: f.y, z: f.z, zoom: f.zoom, rx: f.rx, ry: f.ry, rz: f.rz };
    }
    const last = kfs[kfs.length - 1];
    if (localT >= last.at) {
      return {
        x: last.x,
        y: last.y,
        z: last.z,
        zoom: last.zoom,
        rx: last.rx,
        ry: last.ry,
        rz: last.rz,
      };
    }

    for (let i = 0; i < kfs.length - 1; i++) {
      const a = kfs[i];
      const b = kfs[i + 1];
      if (localT >= a.at && localT <= b.at) {
        const span = Math.max(0.0001, b.duration != null ? b.duration : b.at - a.at);
        const startT = b.duration != null ? Math.max(a.at, b.at - span) : a.at;
        const raw = clamp01((localT - startT) / span);
        const easeFn = EASE_FNS[b.ease] || EASE_FNS["power3.inOut"];
        const e = easeFn(raw);
        return {
          x: lerp(a.x, b.x, e),
          y: lerp(a.y, b.y, e),
          z: lerp(a.z, b.z, e),
          zoom: lerp(a.zoom, b.zoom, e),
          rx: lerp(a.rx, b.rx, e),
          ry: lerp(a.ry, b.ry, e),
          rz: lerp(a.rz, b.rz, e),
        };
      }
    }
    return {
      x: last.x,
      y: last.y,
      z: last.z,
      zoom: last.zoom,
      rx: last.rx,
      ry: last.ry,
      rz: last.rz,
    };
  }

  function applyState(el, blurNode, state, prevState, cfg) {
    const persp = cfg.perspective || 1200;
    el.style.transformOrigin = "50% 50%";
    el.style.transform =
      `perspective(${persp}px) ` +
      `translate3d(${state.x.toFixed(2)}px, ${state.y.toFixed(2)}px, ${state.z.toFixed(2)}px) ` +
      `scale(${state.zoom.toFixed(4)}) ` +
      `rotateX(${state.rx.toFixed(3)}deg) ` +
      `rotateY(${state.ry.toFixed(3)}deg) ` +
      `rotateZ(${state.rz.toFixed(3)}deg)`;

    if (cfg.motion_blur && blurNode) {
      const strength = cfg.motion_blur_strength != null ? cfg.motion_blur_strength : 1.0;
      const dx = Math.abs(state.x - prevState.x);
      const dy = Math.abs(state.y - prevState.y);
      const dz = Math.abs(state.zoom - prevState.zoom) * 320;
      const dr =
        (Math.abs(state.rx - prevState.rx) +
          Math.abs(state.ry - prevState.ry) +
          Math.abs(state.rz - prevState.rz)) *
        6.0;
      const vx = Math.min(22, (dx * 0.42 + dz * 0.25 + dr * 0.25) * strength);
      const vy = Math.min(22, (dy * 0.42 + dz * 0.25 + dr * 0.25) * strength);
      if (vx > 0.35 || vy > 0.35) {
        blurNode.setAttribute("stdDeviation", `${vx.toFixed(2)} ${vy.toFixed(2)}`);
        el.style.filter = `url(#${cfg.filterId || "vp-motion-blur"})`;
      } else {
        blurNode.setAttribute("stdDeviation", "0 0");
        el.style.filter = "";
      }
    }
  }

  const customEvaluators = Object.create(null);

  function bindRig(tl, selector, cfg) {
    const el = document.querySelector(selector);
    if (!el) return;
    const filterId = cfg.filterId || "vp-motion-blur";
    const blurNode = document.getElementById(`${filterId}-node`);
    const sortedKfs = (cfg.keyframes || []).slice().sort((a, b) => a.at - b.at);
    const baseStart = cfg.baseStart || 0;
    const totalDuration = Math.max(0.1, cfg.totalDuration || 1);
    const dt = 1 / 60;
    const proxy = { t: 0 };

    const evaluateAt = (localT) => {
      const base = evaluateKeyframes(sortedKfs, localT);
      const customFn = customEvaluators[selector];
      if (typeof customFn === "function") {
        const delta = customFn(localT) || {};
        return {
          x: base.x + (delta.x || 0),
          y: base.y + (delta.y || 0),
          z: base.z + (delta.z || 0),
          zoom: base.zoom * (delta.zoom != null ? delta.zoom : 1),
          rx: base.rx + (delta.rx || 0),
          ry: base.ry + (delta.ry || 0),
          rz: base.rz + (delta.rz || 0),
        };
      }
      return base;
    };

    const renderAt = (localT) => {
      const curr = evaluateAt(localT);
      const prev = evaluateAt(Math.max(0, localT - dt));
      applyState(el, blurNode, curr, prev, cfg);
    };

    renderAt(0);
    tl.to(
      proxy,
      {
        t: totalDuration,
        duration: totalDuration,
        ease: "none",
        onUpdate: () => renderAt(proxy.t),
      },
      baseStart
    );
  }

  function registerEvaluator(selector, fn) {
    customEvaluators[selector] = fn;
  }

  /**
   * Controlador determinista de cámara continua One-Take 2D/2.5D.
   *
   * Garantiza `transform-origin: 0px 0px` y `data-layout-allow-overflow` sobre el contenedor
   * objetivo, y expone `setFocus()` / `focusOn()` con centrado matemático exacto:
   *   x = viewportWidth / 2 - cx * scale
   *   y = viewportHeight / 2 - cy * scale
   */
  function createOneTakeCamera(tl, selector, opts) {
    const cfg = opts || {};
    const viewportW = Number(cfg.width || 1920);
    const viewportH = Number(cfg.height || 1080);
    const el = typeof selector === "string" ? document.querySelector(selector) : selector;
    if (!el) {
      throw new Error("createOneTakeCamera: no se encontró el nodo de cámara '" + selector + "'.");
    }
    el.setAttribute("data-layout-allow-overflow", "");
    el.style.transformOrigin = "0px 0px";

    function coords(cx, cy, scale) {
      const s = Number(scale == null ? 1 : scale);
      return {
        x: viewportW / 2 - Number(cx) * s,
        y: viewportH / 2 - Number(cy) * s,
        scale: s,
      };
    }

    function setFocus(params) {
      const p = params || {};
      const c = coords(
        p.cx == null ? viewportW / 2 : p.cx,
        p.cy == null ? viewportH / 2 : p.cy,
        p.scale == null ? 1 : p.scale
      );
      window.gsap.set(el, {
        x: c.x,
        y: c.y,
        scale: c.scale,
        rotation: p.rotation || 0,
      });
      return c;
    }

    function focusOn(params) {
      const p = params || {};
      const at = Number(p.at || 0);
      const duration = Math.max(0.05, Number(p.duration || 0.85));
      const ease = p.ease || "expo.inOut";
      const blurPeak = Number(p.blurPeak || 0);
      const c = coords(
        p.cx == null ? viewportW / 2 : p.cx,
        p.cy == null ? viewportH / 2 : p.cy,
        p.scale == null ? 1 : p.scale
      );
      const tweenVars = {
        x: c.x,
        y: c.y,
        scale: c.scale,
        duration: duration,
        ease: ease,
      };
      if (p.rotation != null) {
        tweenVars.rotation = Number(p.rotation);
      }
      tl.to(el, tweenVars, at);

      if (blurPeak > 0) {
        const rampIn = duration * 0.28;
        const rampOut = duration * 0.34;
        const peakStart = at + duration * 0.16;
        tl.to(el, { filter: "blur(" + blurPeak.toFixed(1) + "px)", duration: rampIn, ease: "power2.in" }, peakStart);
        tl.to(el, { filter: "blur(0px)", duration: rampOut, ease: "power2.out" }, peakStart + rampIn);
      }
      return c;
    }

    return {
      el,
      coords,
      setFocus,
      focusOn,
    };
  }

  window.__vpCamera = {
    bindRig,
    registerEvaluator,
    evaluateKeyframes,
    createOneTakeCamera,
  };
})();
