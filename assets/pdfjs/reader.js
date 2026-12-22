/* Self-hosted inline PDF reader for papers.nuclide-research.com (zero external CDNs, zero forced downloads). */
import * as pdfjsLib from "/assets/pdfjs/pdf.min.js";

pdfjsLib.GlobalWorkerOptions.workerSrc = "/assets/pdfjs/pdf.worker.min.js";

const shell = document.getElementById("pdf-reader-shell");
if (shell) {
  const pdfUrl = shell.getAttribute("data-pdf-url") || "";
  const stage = document.getElementById("pdf-stage");
  const pagesHost = document.getElementById("pdf-pages");
  const statusEl = document.getElementById("pdf-status");
  const pageInput = document.getElementById("pdf-page-input");
  const pageTotalEl = document.getElementById("pdf-page-total");
  const prevBtn = document.getElementById("pdf-prev");
  const nextBtn = document.getElementById("pdf-next");
  const zoomOutBtn = document.getElementById("pdf-zoom-out");
  const zoomFitBtn = document.getElementById("pdf-zoom-fit");
  const zoomInBtn = document.getElementById("pdf-zoom-in");
  const fsBtn = document.getElementById("pdf-fs-toggle");
  const heroFsBtn = document.getElementById("open-fullscreen-reader");

  const ZOOM_STEPS = [0.75, 0.9, 1.0, 1.25, 1.5, 1.85, 2.25];
  let zoomIdx = 2; // 1.0 = Fit Width
  let pdfDoc = null;
  let currentPage = 1;
  let renderEpoch = 0;
  let baseAspect = 1.2941; // US Letter default (11 / 8.5)
  const slots = [];
  const activeTasks = new Map();
  let observer = null;

  function setStatus(msg, isError) {
    if (!statusEl) return;
    statusEl.textContent = msg;
    statusEl.classList.toggle("is-error", Boolean(isError));
    statusEl.hidden = !msg;
  }

  function updateToolbar() {
    const total = pdfDoc ? pdfDoc.numPages : 0;
    if (pageInput) {
      pageInput.value = String(currentPage);
      if (total > 0) pageInput.max = String(total);
    }
    if (pageTotalEl && total > 0) {
      pageTotalEl.textContent = "/ " + String(total);
    }
    if (prevBtn) prevBtn.disabled = currentPage <= 1;
    if (nextBtn) nextBtn.disabled = total > 0 && currentPage >= total;
    if (zoomOutBtn) zoomOutBtn.disabled = zoomIdx <= 0;
    if (zoomInBtn) zoomInBtn.disabled = zoomIdx >= ZOOM_STEPS.length - 1;
    if (zoomFitBtn) {
      const z = ZOOM_STEPS[zoomIdx];
      zoomFitBtn.textContent = z === 1.0 ? "Fit" : Math.round(z * 100) + "%";
    }
    const isFs = shell.classList.contains("is-fullscreen");
    if (fsBtn) {
      fsBtn.textContent = isFs ? "Exit full screen" : "Full screen";
      fsBtn.setAttribute("aria-pressed", isFs ? "true" : "false");
    }
  }

  function getTargetWidth() {
    if (!stage) return 760;
    const isFs = shell.classList.contains("is-fullscreen");
    const pad = window.innerWidth <= 640 ? 20 : 40;
    const avail = Math.max(260, stage.clientWidth - pad);
    const maxReadable = isFs ? Math.min(avail, 1080) : Math.min(avail, 880);
    return maxReadable * ZOOM_STEPS[zoomIdx];
  }

  function sizeSlot(slot, aspect) {
    const w = Math.round(getTargetWidth());
    const h = Math.round(w * aspect);
    slot.el.style.width = w + "px";
    slot.el.style.minHeight = h + "px";
  }

  async function renderSlot(slot, epoch) {
    if (!pdfDoc || epoch !== renderEpoch) return;
    if (slot.renderedEpoch === epoch) return;

    const prevTask = activeTasks.get(slot.num);
    if (prevTask) {
      try {
        prevTask.cancel();
      } catch (_e) {
        /* ignore */
      }
      activeTasks.delete(slot.num);
    }

    try {
      const page = await pdfDoc.getPage(slot.num);
      if (epoch !== renderEpoch) return;

      const unscaled = page.getViewport({ scale: 1 });
      const aspect = unscaled.height / unscaled.width;
      slot.aspect = aspect;
      const cssWidth = getTargetWidth();
      const scale = cssWidth / unscaled.width;
      const viewport = page.getViewport({ scale });
      const dpr = Math.min(window.devicePixelRatio || 1, 2.5);

      const canvas = slot.canvas;
      canvas.width = Math.max(1, Math.floor(viewport.width * dpr));
      canvas.height = Math.max(1, Math.floor(viewport.height * dpr));
      canvas.style.width = Math.floor(viewport.width) + "px";
      canvas.style.height = Math.floor(viewport.height) + "px";
      slot.el.style.width = Math.floor(viewport.width) + "px";
      slot.el.style.minHeight = Math.floor(viewport.height) + "px";

      const ctx = canvas.getContext("2d", { alpha: false });
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(0, 0, viewport.width, viewport.height);

      const task = page.render({ canvasContext: ctx, viewport });
      activeTasks.set(slot.num, task);
      await task.promise;
      activeTasks.delete(slot.num);

      if (epoch !== renderEpoch) return;
      slot.renderedEpoch = epoch;
      slot.el.classList.add("is-rendered");
      if (slot.num === 1) {
        setStatus("", false);
      }
    } catch (err) {
      activeTasks.delete(slot.num);
      if (err && err.name === "RenderingCancelledException") return;
      if (slot.num === 1) {
        setStatus("Could not render PDF inline. Use Save Copy above to open locally.", true);
      }
    }
  }

  function rebuildLayoutAndRenderVisible() {
    if (!pdfDoc) return;
    renderEpoch += 1;
    const epoch = renderEpoch;
    for (const s of slots) {
      sizeSlot(s, s.aspect || baseAspect);
    }
    updateToolbar();

    if (observer) observer.disconnect();
    observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const idx = Number(entry.target.getAttribute("data-page-num") || "0") - 1;
          if (idx >= 0 && slots[idx]) {
            renderSlot(slots[idx], epoch);
          }
        }
      },
      { root: stage, rootMargin: "900px 0px", threshold: 0.01 }
    );

    for (const s of slots) {
      observer.observe(s.el);
    }

    // Eagerly render current page and neighbors so first view is immediate
    const eagerSet = [currentPage - 1, currentPage, currentPage - 2].filter(
      (i) => i >= 0 && i < slots.length
    );
    for (const i of eagerSet) {
      renderSlot(slots[i], epoch);
    }
  }

  function jumpToPage(num) {
    if (!pdfDoc) return;
    const clamped = Math.max(1, Math.min(pdfDoc.numPages, Math.floor(num)));
    currentPage = clamped;
    updateToolbar();
    const slot = slots[clamped - 1];
    if (slot && stage) {
      renderSlot(slot, renderEpoch);
      const top = slot.el.offsetTop - 16;
      stage.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
    }
  }

  function setFullscreen(on) {
    const next = Boolean(on);
    shell.classList.toggle("is-fullscreen", next);
    document.body.classList.toggle("pdf-fs-open", next);
    updateToolbar();
    if (pdfDoc) {
      requestAnimationFrame(() => {
        rebuildLayoutAndRenderVisible();
        const slot = slots[currentPage - 1];
        if (slot && stage) {
          stage.scrollTop = Math.max(0, slot.el.offsetTop - 16);
        }
      });
    }
  }

  function updateCurrentPageFromScroll() {
    if (!stage || slots.length === 0) return;
    const mid = stage.scrollTop + stage.clientHeight * 0.35;
    let best = 1;
    for (let i = 0; i < slots.length; i += 1) {
      if (slots[i].el.offsetTop <= mid) {
        best = i + 1;
      } else {
        break;
      }
    }
    if (best !== currentPage) {
      currentPage = best;
      updateToolbar();
    }
  }

  if (prevBtn) prevBtn.addEventListener("click", () => jumpToPage(currentPage - 1));
  if (nextBtn) nextBtn.addEventListener("click", () => jumpToPage(currentPage + 1));
  if (pageInput) {
    pageInput.addEventListener("change", () => {
      const v = parseInt(pageInput.value, 10);
      if (!Number.isNaN(v)) jumpToPage(v);
      else updateToolbar();
    });
  }
  if (zoomOutBtn) {
    zoomOutBtn.addEventListener("click", () => {
      if (zoomIdx > 0) {
        zoomIdx -= 1;
        rebuildLayoutAndRenderVisible();
      }
    });
  }
  if (zoomInBtn) {
    zoomInBtn.addEventListener("click", () => {
      if (zoomIdx < ZOOM_STEPS.length - 1) {
        zoomIdx += 1;
        rebuildLayoutAndRenderVisible();
      }
    });
  }
  if (zoomFitBtn) {
    zoomFitBtn.addEventListener("click", () => {
      zoomIdx = 2;
      rebuildLayoutAndRenderVisible();
    });
  }
  if (fsBtn) {
    fsBtn.addEventListener("click", () => {
      setFullscreen(!shell.classList.contains("is-fullscreen"));
    });
  }
  if (heroFsBtn) {
    heroFsBtn.addEventListener("click", () => {
      setFullscreen(true);
    });
  }

  let scrollRaf = 0;
  if (stage) {
    stage.addEventListener(
      "scroll",
      () => {
        if (scrollRaf) return;
        scrollRaf = requestAnimationFrame(() => {
          scrollRaf = 0;
          updateCurrentPageFromScroll();
        });
      },
      { passive: true }
    );
  }

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && shell.classList.contains("is-fullscreen")) {
      setFullscreen(false);
    } else if (shell.classList.contains("is-fullscreen") && document.activeElement !== pageInput) {
      if (e.key === "ArrowRight" || e.key === "PageDown") {
        e.preventDefault();
        jumpToPage(currentPage + 1);
      } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
        e.preventDefault();
        jumpToPage(currentPage - 1);
      }
    }
  });

  let resizeTimer = 0;
  let lastStageWidth = stage ? stage.clientWidth : 0;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(() => {
      const curW = stage ? stage.clientWidth : 0;
      if (Math.abs(curW - lastStageWidth) >= 24) {
        lastStageWidth = curW;
        rebuildLayoutAndRenderVisible();
      }
    }, 180);
  });

  async function init() {
    if (!pdfUrl || !pagesHost) return;
    setStatus("Loading document...", false);
    try {
      const loadingTask = pdfjsLib.getDocument({
        url: pdfUrl,
        standardFontDataUrl: "/assets/pdfjs/standard_fonts/",
        disableRange: false,
        disableStream: false,
      });
      pdfDoc = await loadingTask.promise;
      const firstPage = await pdfDoc.getPage(1);
      const vp1 = firstPage.getViewport({ scale: 1 });
      baseAspect = vp1.height / vp1.width;

      const frag = document.createDocumentFragment();
      for (let p = 1; p <= pdfDoc.numPages; p += 1) {
        const wrap = document.createElement("div");
        wrap.className = "pdf-page-sheet";
        wrap.setAttribute("data-page-num", String(p));
        wrap.setAttribute("aria-label", "Page " + String(p) + " of " + String(pdfDoc.numPages));

        const canvas = document.createElement("canvas");
        canvas.className = "pdf-page-canvas";
        wrap.appendChild(canvas);

        const badge = document.createElement("span");
        badge.className = "pdf-page-badge";
        badge.textContent = String(p) + " / " + String(pdfDoc.numPages);
        wrap.appendChild(badge);

        const slot = { num: p, el: wrap, canvas, aspect: baseAspect, renderedEpoch: -1 };
        sizeSlot(slot, baseAspect);
        slots.push(slot);
        frag.appendChild(wrap);
      }
      pagesHost.innerHTML = "";
      pagesHost.appendChild(frag);
      lastStageWidth = stage ? stage.clientWidth : 0;
      updateToolbar();
      rebuildLayoutAndRenderVisible();

      const params = new URLSearchParams(window.location.search);
      if (params.get("fullscreen") === "1" || params.get("view") === "fullscreen") {
        setFullscreen(true);
      }
    } catch (_err) {
      setStatus("Could not load inline reader. Use Save Copy above to open locally.", true);
    }
  }

  init();
}
