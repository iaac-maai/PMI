/* PMI signature animation.
   Technology: Canvas 2D with a small orthographic axonometric projection written for this page (no library, no network).
   Three PERSISTENT boxes (cobalt, powder, vermilion) are interpolated between three poses:
     pose 0  Gantt modules       : thin bars seen from above (camera pitch 90°), stepped like activities on a time axis
     pose 1  spatial planes      : the same objects become stacked horizontal planes (camera rotates to isometric)
     pose 2  architectural mass  : planes gain thickness; the vermilion plane becomes a platform, the others become blocks
   Extra volumes appear late in the assembly. Progress p∈[0,1] is driven by scroll (reversible), keys, phase buttons.
   Stage weights: 0–18 % Gantt · 18–36 % transformation · 36–75 % assembly · 65–100 % workspace transition.
   The building is a brand identity model, not an uploaded IFC model. */
(() => {
  "use strict";
  const C = { cobalt: "#173CCB", vermilion: "#EF382D", paper: "#FAF9F5", powder: "#C8D6FF", blush: "#FFC6BF" };
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduced) document.body.classList.add("reduced");

  const $ = id => document.getElementById(id);
  const canvas = $("canvas"), ctx = canvas.getContext("2d");
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
  const ease = t => 1 - Math.pow(1 - t, 3);
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const shade = (h, f) => `rgb(${hex(h).map(v => Math.round(v * f)).join(",")})`;
  const rgbMix = (a, b, t) => { const p = s => s.startsWith("#") ? hex(s) : s.match(/\d+/g).map(Number); const A = p(a), B = p(b); return `rgb(${A.map((v, i) => Math.round(lerp(v, B[i], t))).join(",")})`; };

  /* persistent objects: pose keyframes {x,y,z,w,d,h}; col = identity colour; end = colours when assembled */
  const mods = [
    { id: "cobalt", col: C.cobalt, k: [
        { x: -2.6, y: 2.3, z: 0, w: 5.4, d: 1.5, h: .04 }, { x: 0, y: 0, z: 2.9, w: 5.4, d: 5.4, h: .05 }, { x: 2.4, y: -.5, z: .55, w: 3.0, d: 2.4, h: 2.1 }],
      end: { top: C.paper, left: C.powder, right: C.cobalt }, lag: .35 },
    { id: "powder", col: C.powder, k: [
        { x: 0, y: 0, z: 0, w: 5.4, d: 1.5, h: .04 }, { x: 0, y: 0, z: 1.45, w: 5.4, d: 5.4, h: .05 }, { x: -1.9, y: .4, z: .55, w: 4.4, d: 3.4, h: 3.3 }],
      end: { top: C.paper, left: C.powder, right: C.cobalt }, lag: .12 },
    { id: "red", col: C.vermilion, k: [
        { x: 2.6, y: -2.3, z: 0, w: 5.4, d: 1.5, h: .04 }, { x: 0, y: 0, z: 0, w: 5.4, d: 5.4, h: .05 }, { x: 0, y: 0, z: 0, w: 9.4, d: 6.4, h: .55 }],
      end: { top: C.vermilion, left: shade(C.vermilion, .74), right: shade(C.vermilion, .62) }, lag: 0 }
  ];
  const extras = [
    { k: { x: -3.1, y: 1.6, z: 3.85, w: 1.3, d: 1.2, h: 1.5 }, from: .55 },
    { k: { x: 2.4, y: -.5, z: 2.65, w: 1.6, d: 1.4, h: 1.0 }, from: .68 },
    { k: { x: .4, y: -2.3, z: .55, w: 2.2, d: 1.2, h: 1.1 }, from: .6 }
  ];

  let W = 0, H = 0, dpr = 1;
  function resize() {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    W = canvas.clientWidth; H = canvas.clientHeight;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    last = -1;
  }

  function lerpPose(a, b, t) { const o = {}; for (const k of ["x", "y", "z", "w", "d", "h"]) o[k] = lerp(a[k], b[k], t); return o; }

  function project(cam, x, y, z) {
    const xr = x * cam.cy - y * cam.sy, yr = x * cam.sy + y * cam.cy;
    return { sx: cam.ox + cam.s * xr, sy: cam.oy - cam.s * (z * cam.cp + yr * cam.sp), depth: yr * cam.cp - z * cam.sp };
  }

  function poly(pts, fill, stroke) {
    ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p.sx, p.sy) : ctx.moveTo(p.sx, p.sy)); ctx.closePath();
    ctx.fillStyle = fill; ctx.fill();
    if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = 1; ctx.stroke(); }
  }

  function drawBox(cam, b, colors, alpha, edge) {
    if (alpha <= 0.002) return;
    ctx.globalAlpha = alpha;
    const x0 = b.x - b.w / 2, x1 = b.x + b.w / 2, y0 = b.y - b.d / 2, y1 = b.y + b.d / 2, zb = b.z, zt = b.z + b.h;
    const P = (x, y, z) => project(cam, x, y, z);
    const faces = [
      { n: [1, 0], pts: [P(x1, y0, zb), P(x1, y1, zb), P(x1, y1, zt), P(x1, y0, zt)] },
      { n: [-1, 0], pts: [P(x0, y0, zb), P(x0, y1, zb), P(x0, y1, zt), P(x0, y0, zt)] },
      { n: [0, 1], pts: [P(x0, y1, zb), P(x1, y1, zb), P(x1, y1, zt), P(x0, y1, zt)] },
      { n: [0, -1], pts: [P(x0, y0, zb), P(x1, y0, zb), P(x1, y0, zt), P(x0, y0, zt)] }
    ];
    if (b.h * cam.cp > 0.004) {
      for (const f of faces) {
        const yrn = f.n[0] * cam.sy + f.n[1] * cam.cy;       // toward-camera test
        if (yrn >= -1e-6) continue;
        const xrn = f.n[0] * cam.cy - f.n[1] * cam.sy;       // left / right on screen
        poly(f.pts, xrn < 0 ? colors.left : colors.right, edge);
      }
    }
    poly([P(x0, y0, zt), P(x1, y0, zt), P(x1, y1, zt), P(x0, y1, zt)], colors.top, edge);
    ctx.globalAlpha = 1;
  }

  function axis(cam, alpha) {
    if (alpha <= 0.01) return;
    ctx.save(); ctx.globalAlpha = alpha; ctx.strokeStyle = "rgba(23,60,203,.55)"; ctx.fillStyle = C.cobalt; ctx.lineWidth = 1;
    const a = project(cam, -5.6, -3.9, 0), b = project(cam, 5.6, -3.9, 0);
    ctx.beginPath(); ctx.moveTo(a.sx, a.sy); ctx.lineTo(b.sx, b.sy); ctx.stroke();
    ctx.font = "700 10px Helvetica, Arial, sans-serif";
    for (let i = 0; i <= 11; i++) {
      const t = project(cam, -5.6 + i, -3.9, 0);
      ctx.beginPath(); ctx.moveTo(t.sx, t.sy); ctx.lineTo(t.sx, t.sy + (i % 5 === 0 ? 9 : 5)); ctx.stroke();
      if (i % 5 === 0) ctx.fillText(String(i + 1).padStart(2, "0"), t.sx + 3, t.sy + 20);
    }
    ctx.fillText("TIME →", b.sx - 44, a.sy - 8);
    ctx.restore();
  }

  let cur = 0, target = 0, last = -1, born = performance.now(), running = false;

  function render(p, now) {
    ctx.clearRect(0, 0, W, H);
    const t1 = smooth(.18, .36, p), t2 = smooth(.36, .75, p), t3 = smooth(.65, 1, p);
    const e1 = ease(t1);
    const pitch = lerp(90, 35.264, e1) * Math.PI / 180, yaw = lerp(0, 45, e1) * Math.PI / 180 - t2 * 5 * Math.PI / 180;
    const unit = Math.min(W / 17, H / 11.5);
    const cam = { cy: Math.cos(yaw), sy: Math.sin(yaw), cp: Math.cos(pitch), sp: Math.sin(pitch),
      s: unit * lerp(lerp(.8, .8, e1), .82, t3),
      ox: W * lerp(.7, .42, t3), oy: H * lerp(.44, .42, t3) + unit * lerp(0, 1.5, e1) };
    const reveal = clamp((now - born) / 1100);
    axis(cam, (1 - e1) * ease(reveal));

    const items = [];
    mods.forEach((m, i) => {
      const asm = ease(clamp((t2 - m.lag) / (1 - m.lag * 1.0)));
      const base = lerpPose(m.k[0], m.k[1], e1);
      const pose = lerpPose(base, m.k[2], asm);
      const slide = (1 - ease(clamp(reveal * 1.4 - i * .25))) * -4;      // Gantt bars slide in on load
      pose.x += slide * (1 - e1);
      const colors = {
        top: rgbMix(m.col, m.end.top, asm),
        left: rgbMix(shade(m.col, .8), m.end.left, asm),
        right: rgbMix(shade(m.col, .64), m.end.right, asm)
      };
      items.push({ b: pose, colors, alpha: clamp(reveal * 1.6 - i * .2) });
    });
    extras.forEach(ex => {
      const g = ease(clamp((t2 - ex.from) / .25));
      if (g <= 0) return;
      items.push({ b: { ...ex.k, h: ex.k.h * g }, colors: { top: C.paper, left: C.powder, right: C.cobalt }, alpha: g });
    });
    const dcam = cam;
    items.sort((a, b) => depthOf(dcam, b.b) - depthOf(dcam, a.b));
    for (const it of items) drawBox(cam, it.b, it.colors, Math.max(it.alpha, 0), e1 > .02 ? "rgba(23,60,203,.35)" : null);

    // DOM state tied to progress
    $("progress").style.width = (p * 100).toFixed(2) + "%";
    const step = p < .2 ? 0 : p < .4 ? 1 : p < .7 ? 2 : 3;
    document.querySelectorAll("#phases button").forEach((b, i) => i === step ? b.setAttribute("aria-current", "step") : b.removeAttribute("aria-current"));
    const head = $("headline");
    head.style.opacity = String(1 - smooth(.7, .92, p)); head.style.transform = `translateY(${(smooth(.7, .92, p) * 24).toFixed(1)}px)`;
    $("scrollcue").style.opacity = String(1 - smooth(.02, .1, p));
    $("workspace-tags").classList.toggle("on", p > .86);
  }
  function depthOf(cam, b) {
    const x = b.x, y = b.y, z = b.z + b.h / 2;
    return (x * cam.sy + y * cam.cy) * cam.cp - z * cam.sp;
  }

  function frame(now) {
    if (!running) return;
    const settling = Math.abs(target - cur) > 5e-4;
    if (settling) cur += (target - cur) * .11; else cur = target;
    if (settling || Math.abs(cur - last) > 1e-5 || now - born < 1300) { render(cur, now); last = cur; }
    requestAnimationFrame(frame);
  }
  function start() { if (reduced) { resize(); render(.8, born - 5000); $("workspace-tags").classList.add("on"); return; } if (running) return; running = true; born = performance.now(); resize(); requestAnimationFrame(frame); }
  function stop() { running = false; }
  function reset() { cur = target = 0; last = -1; window.scrollTo(0, 0); start(); }

  /* ---- input: scroll, keys, phase buttons ---- */
  const maxScroll = () => Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
  const scrollToP = p => window.scrollTo({ top: p * maxScroll(), behavior: reduced ? "auto" : "smooth" });
  window.addEventListener("scroll", () => { if (document.body.classList.contains("mode-intro") && !reduced) target = clamp(window.scrollY / maxScroll()); }, { passive: true });
  window.addEventListener("resize", () => { if (document.body.classList.contains("mode-intro")) { resize(); if (reduced) render(.8, born - 5000); } });
  document.querySelectorAll("#phases button").forEach(b => b.addEventListener("click", () => scrollToP(parseFloat(b.dataset.p))));
  const STOPS = [0, .3, .62, 1];
  window.addEventListener("keydown", e => {
    if (!document.body.classList.contains("mode-intro") || !$("about").hidden) { if (e.key === "Escape" && !$("about").hidden) $("about").hidden = true; return; }
    if (e.target.closest("input,select,textarea")) return;
    const here = STOPS.reduce((n, s, i) => (target >= s - .02 ? i : n), 0);
    if (["ArrowDown", "PageDown", " ", "ArrowRight"].includes(e.key)) { e.preventDefault(); scrollToP(STOPS[Math.min(3, here + 1)]); }
    else if (["ArrowUp", "PageUp", "ArrowLeft"].includes(e.key)) { e.preventDefault(); scrollToP(STOPS[Math.max(0, here - 1)]); }
    else if (e.key === "Home") { e.preventDefault(); scrollToP(0); }
    else if (e.key === "End") { e.preventDefault(); scrollToP(1); }
    else if (e.key === "Enter") { e.preventDefault(); window.PMIShell?.enter("model"); }
    else if (e.key.toLowerCase() === "s") window.PMIShell?.enter("model");
  });

  window.PMIIntro = { start, stop, reset };
  if (document.readyState !== "loading") start(); else document.addEventListener("DOMContentLoaded", start);
  window.addEventListener("load", () => { resize(); if (!reduced) last = -1; });
})();
