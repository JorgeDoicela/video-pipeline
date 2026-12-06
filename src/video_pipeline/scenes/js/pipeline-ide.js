/**
 * Runtime determinista de IDE vivo (`code_ide_live`) para HyperFrames.
 *
 * Renderiza escritura carácter por carácter, syntax highlighting en vivo,
 * popup de IntelliSense anclado al caret, diagnósticos inline y seguimiento
 * automático de cámara 3D con motion blur direccional — todo como función
 * pura del tiempo `t` conducido por GSAP (cero requestAnimationFrame).
 */
(function () {
  "use strict";

  const KEYWORDS = new Set([
    "const", "let", "var", "function", "return", "if", "else", "for", "while",
    "async", "await", "import", "export", "from", "class", "new", "try", "catch",
    "def", "pass", "yield", "with", "as", "in", "not", "and", "or", "true", "false",
    "null", "undefined", "None", "True", "False", "pub", "fn", "struct", "impl",
  ]);

  function escHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function highlightCode(text, diagWord) {
    if (!text) return "";
    // Detectar comentario de línea completo o al final
    const trimmed = text.trimStart();
    if (trimmed.startsWith("//") || trimmed.startsWith("#")) {
      return `<span class="ide-tok-comment">${escHtml(text)}</span>`;
    }

    const tokenRe =
      /(\/\/.*$|"[^"]*"|'[^']*'|`[^`]*`|\b\d+(?:\.\d+)?\b|[A-Za-z_$][A-Za-z0-9_$]*|\s+|[^\sA-Za-z0-9_$]+)/g;
    const parts = [];
    let match;
    let prevNonWs = "";

    while ((match = tokenRe.exec(text)) !== null) {
      const tok = match[0];
      if (/^\s+$/.test(tok)) {
        parts.push(tok);
        continue;
      }
      let cls = "ide-tok-plain";
      if (tok.startsWith("//")) {
        cls = "ide-tok-comment";
      } else if (
        (tok.startsWith('"') && tok.endsWith('"')) ||
        (tok.startsWith("'") && tok.endsWith("'")) ||
        (tok.startsWith("`") && tok.endsWith("`"))
      ) {
        cls = "ide-tok-string";
      } else if (/^\d/.test(tok)) {
        cls = "ide-tok-number";
      } else if (KEYWORDS.has(tok)) {
        cls = "ide-tok-keyword";
      } else if (/^[A-Za-z_$]/.test(tok)) {
        const rest = text.slice(match.index + tok.length);
        if (rest.startsWith("(")) {
          cls = "ide-tok-fn";
        } else if (prevNonWs === ".") {
          cls = "ide-tok-prop";
        } else {
          cls = "ide-tok-ident";
        }
      } else if (/^[{}()[\].,;:=><!+\-*/|&?]+$/.test(tok)) {
        cls = "ide-tok-punct";
      }

      const isDiag = diagWord && tok === diagWord;
      const extraCls = isDiag ? " ide-squiggle" : "";
      parts.push(`<span class="${cls}${extraCls}">${escHtml(tok)}</span>`);
      prevNonWs = tok;
    }
    return parts.join("");
  }

  function easeOutCubic(t) {
    const c = t <= 0 ? 0 : t >= 1 ? 1 : t;
    return 1 - Math.pow(1 - c, 3);
  }

  function easeInOutCubic(t) {
    const c = t <= 0 ? 0 : t >= 1 ? 1 : t;
    return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
  }

  function computeStateAt(cfg, localT) {
    const lines = (cfg.initial_lines || []).slice();
    const annotations = Object.create(null);
    const diagnostics = Object.create(null);

    let activeLine = Math.max(0, lines.length - 1);
    let caretCol = lines[activeLine] ? lines[activeLine].length : 0;
    let activePopup = null;
    let highlightTokenRange = null;

    const steps = cfg.steps || [];
    for (let i = 0; i < steps.length; i++) {
      const st = steps[i];
      const stAt = Number(st.at || 0);
      const stDur = Math.max(0.05, Number(st.duration || 0.8));
      const lineIdx = Math.max(0, Number(st.line != null ? st.line : i + 1) - 1);

      if (localT < stAt) {
        continue;
      }

      while (lines.length <= lineIdx) {
        lines.push("");
      }

      const fullText = String(st.text || "");
      const prefixBase = st.append ? lines[lineIdx] : "";
      const progress = Math.min(1, Math.max(0, (localT - stAt) / stDur));

      const suggest = st.suggest || null;
      let typedText = fullText;

      if (suggest && progress < 1) {
        const showFrom = Number(suggest.show_from != null ? suggest.show_from : 0.22);
        const acceptAt = Number(suggest.accept_at != null ? suggest.accept_at : 0.82);
        const triggerWord = String(suggest.trigger || suggest.prefix || "");
        const completionWord = String(suggest.completion || (suggest.items && suggest.items[0]) || "");
        const idxInFull = completionWord ? fullText.lastIndexOf(completionWord) : -1;

        if (idxInFull >= 0) {
          const beforeWord = fullText.slice(0, idxInFull);
          const afterWord = fullText.slice(idxInFull + completionWord.length);
          if (progress < showFrom) {
            const p0 = progress / Math.max(0.01, showFrom);
            const targetStr = beforeWord + triggerWord;
            const nChars = Math.max(1, Math.floor(targetStr.length * p0));
            typedText = targetStr.slice(0, nChars);
          } else if (progress < acceptAt) {
            const p1 = (progress - showFrom) / Math.max(0.01, acceptAt - showFrom);
            const shownPrefixLen = Math.max(
              1,
              Math.min(triggerWord.length, Math.ceil(triggerWord.length * (0.4 + 0.6 * p1)))
            );
            const partial = triggerWord.slice(0, shownPrefixLen);
            typedText = beforeWord + partial;
            activePopup = {
              line: lineIdx,
              col: (prefixBase + beforeWord).length,
              prefix: partial,
              items: suggest.items || [completionWord],
              selected: Number(suggest.selected || 0),
            };
            highlightTokenRange = {
              line: lineIdx,
              start: (prefixBase + beforeWord).length,
              end: (prefixBase + beforeWord + partial).length,
            };
          } else {
            const p2 = (progress - acceptAt) / Math.max(0.01, 1 - acceptAt);
            const extraChars = Math.round(afterWord.length * p2);
            typedText = beforeWord + completionWord + afterWord.slice(0, extraChars);
          }
        } else {
          const nChars = Math.round(fullText.length * progress);
          typedText = fullText.slice(0, nChars);
        }
      } else {
        const nChars = progress >= 1 ? fullText.length : Math.round(fullText.length * progress);
        typedText = fullText.slice(0, nChars);
      }

      lines[lineIdx] = prefixBase + typedText;
      activeLine = lineIdx;
      caretCol = lines[lineIdx].length;

      if (st.annotation && progress >= 0.85) {
        annotations[lineIdx] = {
          text: String(st.annotation),
          opacity: easeOutCubic((progress - 0.85) / 0.15),
        };
      }
      if (st.diagnostic && progress >= 0.72) {
        diagnostics[lineIdx] = {
          word: String(st.diagnostic.word || ""),
          message: String(st.diagnostic.message || ""),
          level: String(st.diagnostic.level || "warning"),
          opacity: easeOutCubic((progress - 0.72) / 0.28),
        };
      }
    }

    // Calcular línea focal suave para scroll y seguimiento de cámara 3D
    let smoothLine = Math.max(0, (cfg.initial_lines || []).length - 1);
    for (let i = 0; i < steps.length; i++) {
      const st = steps[i];
      const stAt = Number(st.at || 0);
      const targetLine = Math.max(0, Number(st.line != null ? st.line : i + 1) - 1);
      const moveDur = Number(st.camera_move_duration || 0.42);
      if (localT >= stAt) {
        const p = Math.min(1, (localT - stAt) / Math.max(0.05, moveDur));
        smoothLine = smoothLine + (targetLine - smoothLine) * easeInOutCubic(p);
      }
    }

    return {
      lines,
      activeLine,
      caretCol,
      smoothLine,
      activePopup,
      highlightTokenRange,
      annotations,
      diagnostics,
    };
  }

  function bindIde(tl, sceneId, cfg) {
    const stageEl = document.getElementById(`${sceneId}_ide_stage`);
    const linesEl = document.getElementById(`${sceneId}_ide_lines`);
    const popupEl = document.getElementById(`${sceneId}_ide_popup`);
    if (!stageEl || !linesEl) return;

    const start = Number(cfg.start || 0);
    const dur = Math.max(0.2, Number(cfg.duration || 5));
    const lineHeight = Number(cfg.line_height || 62);
    const followCamera = cfg.follow_camera !== false;
    const baseTiltY = Number(cfg.tilt_y != null ? cfg.tilt_y : -13);
    const baseTiltX = Number(cfg.tilt_x != null ? cfg.tilt_x : 6);
    const baseTiltZ = Number(cfg.tilt_z != null ? cfg.tilt_z : -1.8);
    const baseZoom = Number(cfg.zoom != null ? cfg.zoom : 1.08);
    const filterId = cfg.filter_id || "vp-motion-blur";
    const blurNode =
      document.getElementById(`${filterId}-node`) ||
      document.getElementById("vp-motion-blur-node");
    const useMotionBlur = cfg.motion_blur !== false && !!blurNode;
    const mbStrength = Number(cfg.motion_blur_strength != null ? cfg.motion_blur_strength : 1.25);

    const evalCameraAt = (localT) => {
      const st = computeStateAt(cfg, localT);
      const scrollY = -Math.max(0, st.smoothLine - 2.6) * lineHeight;
      const swayY = Math.sin(localT * 0.55) * 1.4;
      const swayX = Math.cos(localT * 0.42) * 0.8;
      return {
        scrollY,
        x: Math.sin(localT * 0.35) * 10,
        y: scrollY * 0.16,
        zoom: baseZoom + Math.sin(localT * 0.48) * 0.025,
        rx: baseTiltX + swayX,
        ry: baseTiltY + swayY,
        rz: baseTiltZ,
        st,
      };
    };

    const lineCache = [];
    let lastPopupKey = "";

    const renderAt = (localT) => {
      const curr = evalCameraAt(localT);
      const st = curr.st;

      // Renderizar líneas con diffing por línea (DOM estable, sin recrear nodos sin cambios)
      const totalVisible = Math.max(st.lines.length, 6);
      while (linesEl.children.length < totalVisible) {
        const row = document.createElement("div");
        row.className = "ide-line";
        linesEl.appendChild(row);
        lineCache.push("");
      }
      while (linesEl.children.length > totalVisible) {
        linesEl.removeChild(linesEl.lastElementChild);
        lineCache.pop();
      }
      for (let i = 0; i < totalVisible; i++) {
        const rawLine = i < st.lines.length ? st.lines[i] : "";
        const isActive = i === st.activeLine;
        const diag = st.diagnostics[i];
        const ann = st.annotations[i];

        let codeInner = highlightCode(rawLine, diag ? diag.word : "");
        if (st.highlightTokenRange && st.highlightTokenRange.line === i) {
          const r = st.highlightTokenRange;
          const before = rawLine.slice(0, r.start);
          const token = rawLine.slice(r.start, r.end);
          const after = rawLine.slice(r.end);
          codeInner =
            highlightCode(before, "") +
            `<span class="ide-token-box">${escHtml(token)}</span>` +
            highlightCode(after, "");
        }

        const caretHtml =
          isActive && Math.floor(localT * 2.4) % 2 === 0
            ? '<span class="ide-caret" data-layout-ignore></span>'
            : isActive
              ? '<span class="ide-caret ide-caret-dim" data-layout-ignore></span>'
              : "";

        const annHtml = ann
          ? `<span class="ide-inline-ann" style="opacity:${ann.opacity.toFixed(2)};" data-layout-ignore>${escHtml(ann.text)}</span>`
          : "";

        const diagHtml = diag
          ? `<span class="ide-inline-diag ide-diag-${escHtml(diag.level)}" style="opacity:${diag.opacity.toFixed(2)};" data-layout-ignore>${escHtml(diag.message)}</span>`
          : "";

        const rowClass = isActive ? "ide-line ide-line-active" : "ide-line";
        const rowInner =
          `<span class="ide-gutter" data-layout-ignore>${i + 1}</span>` +
          `<span class="ide-code">${codeInner}${caretHtml}${annHtml}${diagHtml}</span>`;
        const cacheKey = `${rowClass}|${rowInner}`;
        if (lineCache[i] !== cacheKey) {
          const rowEl = linesEl.children[i];
          rowEl.className = rowClass;
          rowEl.innerHTML = rowInner;
          lineCache[i] = cacheKey;
        }
      }
      linesEl.style.transform = `translate3d(0, ${curr.scrollY.toFixed(2)}px, 0)`;

      // Popup de IntelliSense anclado al caret
      if (popupEl) {
        if (st.activePopup) {
          const p = st.activePopup;
          const leftPx = Math.min(620, 96 + p.col * 20.5);
          const topPx = 18 + (p.line + 1) * lineHeight + curr.scrollY;
          const popKey = `${p.prefix}|${p.selected}|${p.items.join(",")}`;
          if (popKey !== lastPopupKey) {
            const itemsHtml = p.items
              .map((item, idx) => {
                const str = String(item);
                const isSel = idx === p.selected;
                const pref = p.prefix || "";
                let labelHtml = escHtml(str);
                if (pref && str.toLowerCase().startsWith(pref.toLowerCase())) {
                  labelHtml =
                    `<span class="ide-pop-match">${escHtml(str.slice(0, pref.length))}</span>` +
                    escHtml(str.slice(pref.length));
                }
                return (
                  `<div class="ide-pop-item${isSel ? " ide-pop-selected" : ""}">` +
                  `<span class="ide-pop-dot" data-layout-ignore></span>` +
                  `<span>${labelHtml}</span>` +
                  `</div>`
                );
              })
              .join("");
            popupEl.innerHTML = itemsHtml;
            lastPopupKey = popKey;
          }
          popupEl.style.display = "flex";
          popupEl.style.left = `${leftPx.toFixed(1)}px`;
          popupEl.style.top = `${topPx.toFixed(1)}px`;
        } else {
          popupEl.style.display = "none";
        }
      }

      // Transformación 3D determinista + motion blur por velocidad instantánea
      if (followCamera) {
        const dt = 1 / 60;
        const prev = evalCameraAt(Math.max(0, localT - dt));
        stageEl.style.transform =
          `perspective(1280px) ` +
          `translate3d(${curr.x.toFixed(2)}px, ${curr.y.toFixed(2)}px, 0px) ` +
          `scale(${curr.zoom.toFixed(4)}) ` +
          `rotateX(${curr.rx.toFixed(3)}deg) ` +
          `rotateY(${curr.ry.toFixed(3)}deg) ` +
          `rotateZ(${curr.rz.toFixed(3)}deg)`;

        if (useMotionBlur) {
          const dScroll = Math.abs(curr.scrollY - prev.scrollY);
          const dx = Math.abs(curr.x - prev.x);
          const vy = Math.min(20, dScroll * 0.85 * mbStrength);
          const vx = Math.min(14, (dx * 0.45 + dScroll * 0.25) * mbStrength);
          if (vx > 0.35 || vy > 0.35) {
            blurNode.setAttribute("stdDeviation", `${vx.toFixed(2)} ${vy.toFixed(2)}`);
            stageEl.style.filter = `url(#${filterId})`;
          } else {
            blurNode.setAttribute("stdDeviation", "0 0");
            stageEl.style.filter = "";
          }
        }
      }
    };

    const proxy = { t: 0 };
    renderAt(0);
    tl.to(
      proxy,
      {
        t: dur,
        duration: dur,
        ease: "none",
        onUpdate: () => renderAt(proxy.t),
      },
      start
    );
  }

  window.__vpIde = {
    bindIde,
    highlightCode,
  };
})();
