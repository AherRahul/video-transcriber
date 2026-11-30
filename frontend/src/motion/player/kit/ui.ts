// The clean product look (kit/ui.ts): the Zema Global product walkthrough, as parts and moves for any plain
// brand kit (the paper look has its own p-* parts). Everything takes the kit's colours, fonts and radius.
//
// Pages (sizes meet the plain theme's 30 px minimum on a 1080 px stage):
//   ui-eyebrow / ui-title (sm) / ui-sub / ui-meta    the title block: small accent caps, the heavy headline,
//                                                    the muted line under it, small print
//   ui-card (top)       a surface card, hairline edge, soft shadow (top: an accent bar)
//   ui-mono             an identifier, a file name, a feed
//   ui-pill             an accent pill with a highlight dot (a row of features)
//   ui-callout          an ink note with a highlight dot (fx.callout places one and draws its leader)
//   ui-chip done|run|late|fail|idle, ui-tag, ui-lines (<i></i> rows), ui-spark (an SVG polyline)
//   ui-file             a file card with a folded corner
//   ui-chapter          a chapter card: <div class="ui-chapter"><div class="ui-chapter-num">2</div>
//                       <div><div class="ui-eyebrow">Chapter 2</div><h1 class="ui-title sm">Build the list</h1>
//                       <p class="ui-sub">...</p></div></div>
//
// The product itself (a screen of the app, drawn in HTML; it is read through camera zooms, so its text is
// screen-sized: 18-22 px, 40 px numbers):
//   ui-app with ui-app-top (ui-app-brand, ui-app-menu, ui-app-search, ui-app-avatar), ui-app-side
//   (ui-side-group, ui-side-item, .on for the current page) and ui-app-main; inside: ui-crumbs, ui-h, ui-p,
//   ui-tabs (span.on, b for a count), ui-kpis of ui-kpi (.k label, .v value, .s note), ui-table, ui-btn
//   (primary, danger), ui-input (.focus) with ui-label and ui-help, ui-check (.on), ui-seg (span.on),
//   ui-modal over a ui-backdrop, ui-toast, ui-steps (span.done, span.now), ui-progress (<i style="width:40%">),
//   ui-note (warn, info).
//
// The moves (on fx), each pinned to the scene's timeline:
//   fx.spotlight(els, at, {pad, until, keep})   greys the page and keeps the target bright (clears at the next cue)
//   fx.callout(el, text, at, {side, gap, until, keep})   an ink note beside it, with an amber leader to it
//   fx.cursor() -> {moveTo(el | {x, y}, at, seconds), click(at), hide(at)}   the pointer, moving and clicking
//   fx.press(el, at)                             a button pressed (a dip and a focus ring)
//   fx.words(el, at, {each})                     a headline coming in word by word

import { gsap } from "gsap";
import { restBox, union, type Box } from "../geometry";
import { highlightEnd, type HighlightOpts } from "../paper";
import type { KitModule } from "./types";

const CSS = `
.ui-eyebrow { font: 700 30px/1.1 var(--font-body); letter-spacing: 0.12em; text-transform: uppercase; color: var(--accent); }
.ui-title { font: 800 88px/1.04 var(--font-display); letter-spacing: -0.025em; color: var(--ink); margin: 0; }
.ui-title.sm { font-size: 64px; line-height: 1.08; }
.ui-sub { font: 400 40px/1.35 var(--font-body); color: var(--muted); margin: 0; }
.ui-meta { font: 400 30px/1.3 var(--font-body); color: var(--muted); }
.ui-card {
  position: relative; background: var(--surface); border: 1px solid var(--c-border, rgba(15, 23, 42, 0.08));
  border-radius: var(--radius); padding: 28px 32px; color: var(--ink); font: 500 32px/1.3 var(--font-body);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06), 0 14px 34px rgba(15, 23, 42, 0.09);
}
.ui-card.top { border-top: 7px solid var(--accent); }
.ui-mono { font-family: var(--font-mono); font-weight: 600; letter-spacing: -0.01em; }
.ui-pill, .ui-callout {
  position: relative; display: inline-flex; align-items: center; gap: 12px; border-radius: 999px; white-space: nowrap;
}
.ui-pill { padding: 14px 30px 14px 24px; background: var(--accent); color: #fff; font: 700 34px/1.1 var(--font-body); }
.ui-callout { padding: 14px 28px 14px 22px; background: var(--ink); color: #fff; font: 600 32px/1.1 var(--font-body); box-shadow: 0 8px 22px rgba(15, 23, 42, 0.22); }
.ui-pill::before, .ui-callout::before { content: ""; flex: none; width: 12px; height: 12px; border-radius: 50%; background: var(--accent2); }
.ui-callout[data-point]::after {
  content: ""; position: absolute; width: 12px; height: var(--lead, 46px);
  background: linear-gradient(var(--accent2), var(--accent2)) center top / 3px calc(100% - 11px) no-repeat,
    radial-gradient(circle, var(--accent2) 5px, transparent 5.5px) center bottom / 12px 12px no-repeat;
}
.ui-callout[data-point="down"]::after { left: calc(50% - 6px); top: 100%; }
.ui-callout[data-point="up"]::after { left: calc(50% - 6px); bottom: 100%; transform: rotate(180deg); }
.ui-callout[data-point="right"]::after { top: calc(50% - var(--lead, 46px) / 2); left: calc(100% + var(--lead, 46px) / 2 - 6px); transform: rotate(-90deg); }
.ui-callout[data-point="left"]::after { top: calc(50% - var(--lead, 46px) / 2); right: calc(100% + var(--lead, 46px) / 2 - 6px); transform: rotate(90deg); }
.ui-chip {
  display: inline-flex; align-self: flex-start; align-items: center; gap: 10px; padding: 8px 18px; border-radius: 999px; white-space: nowrap;
  font: 600 32px/1.1 var(--font-body); color: var(--muted); background: rgba(100, 116, 139, 0.12);
}
.ui-chip::before { content: ""; width: 11px; height: 11px; border-radius: 50%; background: currentColor; }
.ui-chip.done { color: var(--c-good, #16a34a); background: color-mix(in srgb, var(--c-good, #16a34a) 13%, transparent); }
.ui-chip.run { color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, transparent); }
.ui-chip.late { color: var(--c-warn, #b45309); background: color-mix(in srgb, var(--c-warn, #b45309) 14%, transparent); }
.ui-chip.fail { color: var(--c-bad, #dc2626); background: color-mix(in srgb, var(--c-bad, #dc2626) 12%, transparent); }
.ui-tag {
  display: inline-flex; align-self: flex-start; align-items: center; padding: 5px 14px; border-radius: 8px; white-space: nowrap;
  font: 600 32px/1.2 var(--font-body); color: var(--accent); background: color-mix(in srgb, var(--accent) 12%, transparent);
}
.ui-lines { display: flex; flex-direction: column; gap: 12px; }
.ui-lines > i { display: block; height: 16px; border-radius: 5px; background: color-mix(in srgb, var(--accent) 16%, var(--surface)); }
.ui-lines > i:nth-child(4n + 2) { width: 88%; } .ui-lines > i:nth-child(4n + 3) { width: 94%; } .ui-lines > i:nth-child(4n) { width: 70%; }
.ui-spark { display: block; overflow: visible; }
.ui-spark polyline, .ui-spark path { fill: none; stroke: var(--accent); stroke-width: 3; stroke-linejoin: round; stroke-linecap: round; }
.ui-file { position: relative; background: var(--surface); border-radius: var(--radius); padding: 30px 34px; color: var(--ink);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06), 0 14px 34px rgba(15, 23, 42, 0.09);
  clip-path: polygon(0 0, calc(100% - 44px) 0, 100% 44px, 100% 100%, 0 100%); }
.ui-file::after { content: ""; position: absolute; right: 0; top: 0; width: 44px; height: 44px; background: var(--c-border, #e2e5ee); border-bottom-left-radius: 8px; }

/* chapter cards: the tilted amber badge with the big numeral, then the eyebrow, title and sub */
.ui-chapter { display: flex; align-items: center; gap: 72px; }
.ui-chapter > div:last-child { display: flex; flex-direction: column; gap: 24px; }
.ui-chapter-num { position: relative; flex: none; width: 190px; height: 190px; display: flex; align-items: center; justify-content: center;
  font: 800 150px/1 var(--font-display); color: var(--ink); isolation: isolate; }
.ui-chapter-num::before { content: ""; position: absolute; inset: 14px; z-index: -1; background: var(--accent2);
  transform: rotate(-14deg) skewX(-8deg); clip-path: polygon(10% 0, 100% 8%, 90% 100%, 0 92%); }

/* the product: one screen of the app */
.ui-app { position: absolute; display: grid; grid-template-columns: 250px 1fr; grid-template-rows: 64px 1fr; overflow: hidden;
  background: #fff; border-radius: 14px; color: #0f172a; font: 400 20px/1.4 var(--font-body);
  box-shadow: 0 2px 4px rgba(15, 23, 42, 0.06), 0 30px 70px rgba(15, 23, 42, 0.16); }
.ui-app-top { grid-column: 1 / -1; display: flex; align-items: center; gap: 30px; padding: 0 22px; background: var(--c-navy, #1c3596); color: #fff; font: 600 19px/1 var(--font-body); }
.ui-app-brand { font: 800 19px/1 var(--font-body); letter-spacing: 0.16em; text-transform: uppercase; width: 206px; flex: none; }
.ui-app-menu { opacity: 0.92; white-space: nowrap; }
.ui-app-menu::after { content: " \\25BE"; font-size: 14px; opacity: 0.8; }
.ui-app-search { margin-left: auto; width: 360px; padding: 10px 16px; border-radius: 9px; background: rgba(255, 255, 255, 0.14); font: 400 17px/1 var(--font-body); opacity: 0.9; white-space: nowrap; }
.ui-app-avatar { width: 34px; height: 34px; border-radius: 50%; background: rgba(255, 255, 255, 0.22); display: flex; align-items: center; justify-content: center; font: 700 14px/1 var(--font-body); }
.ui-app-side { background: var(--c-navy, #1c3596); color: rgba(255, 255, 255, 0.82); padding: 18px 14px; display: flex; flex-direction: column; gap: 4px; font: 500 18px/1.2 var(--font-body); }
.ui-side-group { margin-top: 14px; padding: 8px 12px; font-weight: 700; color: #fff; }
.ui-side-group:first-child { margin-top: 0; }
.ui-side-item { padding: 9px 12px 9px 28px; border-radius: 8px; white-space: nowrap; }
.ui-side-item.on { background: rgba(255, 255, 255, 0.14); color: #fff; font-weight: 700; }
.ui-app-main { position: relative; padding: 26px 34px; display: flex; flex-direction: column; gap: 18px; overflow: hidden; background: #fff; }
.ui-crumbs { font: 400 16px/1 var(--font-body); color: #64748b; }
.ui-h { font: 700 30px/1.15 var(--font-display); color: #0f172a; margin: 0; letter-spacing: -0.01em; }
.ui-p { font: 400 18px/1.4 var(--font-body); color: #475569; margin: 0; }
.ui-tabs { display: flex; gap: 30px; border-bottom: 1px solid #e5e7eb; font: 500 19px/1 var(--font-body); color: #475569; }
.ui-tabs > span { padding: 12px 2px 14px; white-space: nowrap; }
.ui-tabs > span.on { color: var(--accent); font-weight: 700; box-shadow: inset 0 -3px 0 var(--accent); }
.ui-tabs b { margin-left: 8px; padding: 2px 8px; border-radius: 6px; background: #eef1f6; color: #475569; font-size: 15px; }
.ui-kpis { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 16px; }
.ui-kpi { border: 1px solid #e5e7eb; border-radius: 12px; padding: 16px 20px; background: #fff; }
.ui-kpi .k { font: 500 16px/1.2 var(--font-body); color: #64748b; }
.ui-kpi .v { font: 700 40px/1.15 var(--font-display); color: #0f172a; margin: 6px 0 4px; }
.ui-kpi .s { font: 400 15px/1.2 var(--font-body); color: #64748b; }
.ui-table { width: 100%; border-collapse: collapse; font: 400 18px/1.3 var(--font-body); color: #0f172a; }
.ui-table th { text-align: left; font: 600 16px/1.2 var(--font-body); color: #64748b; background: #f6f7fb; padding: 11px 14px; border-bottom: 1px solid #e5e7eb; white-space: nowrap; }
.ui-table td { padding: 12px 14px; border-bottom: 1px solid #eef0f4; white-space: nowrap; }
.ui-table .link { color: var(--accent); font-family: var(--font-mono); font-weight: 600; }
.ui-table .ui-chip, .ui-table .ui-tag, .ui-app .ui-chip, .ui-app .ui-tag { font-size: 15px; padding: 3px 10px; }
.ui-app .ui-chip::before { width: 8px; height: 8px; }
.ui-btn { display: inline-flex; align-items: center; gap: 8px; padding: 10px 18px; border-radius: 9px; white-space: nowrap;
  font: 600 19px/1 var(--font-body); color: #0f172a; background: #fff; border: 1px solid #d9dde6; }
.ui-btn.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
.ui-btn.danger { color: var(--c-bad, #dc2626); }
.ui-label { font: 600 17px/1.2 var(--font-body); color: #0f172a; margin-bottom: 8px; }
.ui-input { min-height: 46px; padding: 11px 14px; border: 1.5px solid #d6dae3; border-radius: 9px; background: #fff; font: 400 19px/1.3 var(--font-body); color: #0f172a; white-space: nowrap; overflow: hidden; }
.ui-input.focus { border-color: var(--accent); box-shadow: 0 0 0 4px color-mix(in srgb, var(--accent) 16%, transparent); }
.ui-input.focus::after { content: ""; display: inline-block; width: 2px; height: 1.1em; margin-left: 2px; vertical-align: -0.15em; background: var(--accent); }
.ui-help { font: 400 15px/1.3 var(--font-body); color: #64748b; margin-top: 6px; }
.ui-check { display: inline-block; width: 20px; height: 20px; border: 1.5px solid #c3c9d4; border-radius: 5px; vertical-align: -4px; position: relative; background: #fff; }
.ui-check.on { background: var(--accent); border-color: var(--accent); }
.ui-check.on::after { content: ""; position: absolute; left: 6px; top: 2px; width: 5px; height: 10px; border: solid #fff; border-width: 0 2.5px 2.5px 0; transform: rotate(45deg); }
.ui-seg { display: inline-flex; gap: 2px; padding: 4px; border-radius: 10px; background: #f1f3f7; font: 500 17px/1 var(--font-body); color: #475569; }
.ui-seg > span { padding: 9px 15px; border-radius: 7px; white-space: nowrap; }
.ui-seg > span.on { background: #fff; color: #0f172a; font-weight: 600; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.12); }
.ui-backdrop { position: absolute; inset: 0; background: rgba(30, 35, 50, 0.38); }
.ui-modal { position: absolute; background: #fff; border-radius: 16px; padding: 30px 32px; display: flex; flex-direction: column; gap: 16px; color: #0f172a;
  box-shadow: 0 30px 80px rgba(15, 23, 42, 0.28); font: 400 19px/1.4 var(--font-body); }
.ui-modal-h { font: 700 26px/1.2 var(--font-display); margin: 0; }
.ui-modal-p { font: 400 18px/1.4 var(--font-body); color: #475569; margin: 0; }
.ui-modal-foot { display: flex; justify-content: flex-end; gap: 12px; margin-top: 8px; }
.ui-toast { position: absolute; display: flex; gap: 14px; align-items: flex-start; padding: 18px 22px; background: #fff; border: 1px solid #e5e7eb; border-radius: 14px;
  box-shadow: 0 20px 50px rgba(15, 23, 42, 0.18); font: 400 17px/1.35 var(--font-body); color: #475569; }
.ui-toast b { display: block; font: 700 20px/1.25 var(--font-body); color: #0f172a; }
.ui-toast::before { content: "\\2713"; flex: none; width: 30px; height: 30px; border-radius: 50%; border: 2px solid var(--c-good, #16a34a); color: var(--c-good, #16a34a);
  display: flex; align-items: center; justify-content: center; font: 700 17px/1 var(--font-body); }
.ui-steps { display: flex; gap: 26px; counter-reset: ui-step; font: 500 18px/1 var(--font-body); color: #64748b; }
.ui-steps > span { display: inline-flex; align-items: center; gap: 10px; white-space: nowrap; }
.ui-steps > span::before { counter-increment: ui-step; content: counter(ui-step); width: 30px; height: 30px; border-radius: 50%; border: 1.5px solid #c3c9d4;
  display: inline-flex; align-items: center; justify-content: center; font: 700 15px/1 var(--font-body); color: #64748b; }
.ui-steps > span.done { color: var(--c-good, #16a34a); }
.ui-steps > span.done::before { background: var(--c-good, #16a34a); border-color: var(--c-good, #16a34a); color: #fff; }
.ui-steps > span.now { color: var(--accent); font-weight: 700; }
.ui-steps > span.now::before { border: 2px solid var(--accent); color: var(--accent); }
.ui-progress { height: 8px; border-radius: 4px; background: #e8ebf3; overflow: hidden; }
.ui-progress > i { display: block; height: 100%; border-radius: 4px; background: var(--accent); }
.ui-note { padding: 14px 18px; border-radius: 10px; font: 400 17px/1.4 var(--font-body); color: #334155; }
.ui-note.warn { background: color-mix(in srgb, var(--accent2) 16%, #fff); }
.ui-note.info { background: color-mix(in srgb, var(--accent) 9%, #fff); }

/* the moves' own layer: the spotlight's veil, callouts with their leaders, the pointer */
.ui-layer { position: absolute; left: 0; top: 0; width: var(--stage-w); height: var(--stage-h); pointer-events: none; z-index: 40; overflow: visible; }
.ui-spot { position: absolute; border-radius: 12px; box-shadow: 0 0 0 6000px rgba(56, 62, 78, 0.32); outline: 2px solid rgba(255, 255, 255, 0.95); }
.ui-layer .ui-callout { position: absolute; }
.ui-lead { position: absolute; background: var(--accent2); }
.ui-lead-dot { position: absolute; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius: 50%; background: var(--accent2); box-shadow: 0 0 0 3px #fff; }
.ui-pointer { position: absolute; left: 0; top: 0; width: 34px; height: 44px; z-index: 2; filter: drop-shadow(0 2px 3px rgba(0, 0, 0, 0.3)); }
.ui-pointer svg { width: 100%; height: 100%; display: block; }
.ui-ripple { position: absolute; width: 56px; height: 56px; margin: -28px 0 0 -28px; border-radius: 50%; border: 3px solid var(--accent); }
`;

type Target = Element | Element[] | { x: number; y: number };
type Pt = { x: number; y: number };

export const ui: KitModule = {
  name: "ui",
  css: CSS,
  make(ctx) {
    const { tl, cam, width: W, height: H } = ctx;
    const scene = { cues: ctx.cues, duration: ctx.duration };
    let layer: HTMLDivElement | null = null;
    const layerEl = () => {
      if (!layer) {
        layer = document.createElement("div");
        layer.className = "ui-layer";
        cam.appendChild(layer);
      }
      return layer;
    };
    let n = 0;
    const els = (t: Element | Element[]) => (Array.isArray(t) ? t : [t]).filter((e): e is Element => e instanceof Element);
    const boxOf = (t: Element | Element[]): Box | null => union(els(t).map((e) => restBox(e, cam, W)));
    const idOf = (t: Element | Element[]) => els(t)[0]?.getAttribute("data-id") || "item";
    /** hidden until `at`, then faded in; faded out at `end` when there is one */
    const showFor = (nodes: HTMLElement[], at: number, end: number | null, seconds = 0.3) => {
      gsap.set(nodes, { autoAlpha: 0 });
      tl.set(nodes, { autoAlpha: 0 }, 0);
      tl.to(nodes, { autoAlpha: 1, duration: seconds, ease: "power1.out" }, at);
      if (end !== null) tl.to(nodes, { autoAlpha: 0, duration: 0.3, ease: "power1.in" }, end);
    };
    const div = (cls: string, css: Record<string, string | number>) => {
      const d = document.createElement("div");
      d.className = cls;
      for (const [k, v] of Object.entries(css)) d.style.setProperty(k, typeof v === "number" ? `${Math.round(v * 10) / 10}px` : v);
      layerEl().appendChild(d);
      return d;
    };
    const accent = () => getComputedStyle(cam).getPropertyValue("--accent").trim() || "#1e3fd2";

    return {
      /**
       * Greys the whole page except the target (an element, several, or a box), which stays bright behind a
       * white edge: the walkthrough's way of saying "look here". Clears itself just before the next cue;
       * opts.until (a scene time) holds it, opts.keep keeps it. Returns the veil.
       */
      spotlight(target: Element | Element[] | Box, at: number, opts: HighlightOpts & { pad?: number; radius?: number } = {}) {
        const b = target instanceof Element || Array.isArray(target) ? boxOf(target) : (target as Box);
        if (!b) return null;
        const pad = Number(opts.pad ?? 10);
        const spot = div("ui-spot", { left: b.x - pad, top: b.y - pad, width: b.w + 2 * pad, height: b.h + 2 * pad, "border-radius": Number(opts.radius ?? 12) });
        showFor([spot], at, highlightEnd(scene, at, 0.35, opts), 0.35);
        ctx.mark("spotlight", target instanceof Element ? [target] : Array.isArray(target) ? target : [], at);
        return spot;
      },
      /**
       * An ink note beside an element with an amber leader line from the note to it (a dot where it lands):
       * side right (default), left, top or bottom, gap px of leader (56). Clears itself just before the next
       * cue; opts.until or opts.keep change that. Returns the note (data-id callout-<target>).
       */
      callout(target: Element | Element[], text: string, at: number, opts: HighlightOpts & { side?: "right" | "left" | "top" | "bottom"; gap?: number } = {}) {
        const b = boxOf(target);
        if (!b) return null;
        const side = opts.side ?? "right";
        const gap = Math.max(24, Number(opts.gap ?? 56));
        const pill = document.createElement("span");
        pill.className = "ui-callout";
        pill.textContent = String(text);
        pill.setAttribute("data-id", `callout-${idOf(target)}${++n > 1 ? `-${n}` : ""}`);
        layerEl().appendChild(pill);
        const w = pill.offsetWidth;
        const h = pill.offsetHeight;
        const cx = b.x + b.w / 2;
        const cy = b.y + b.h / 2;
        let x = 0;
        let y = 0;
        let a: Pt;
        let z: Pt;
        if (side === "left" || side === "right") {
          x = side === "right" ? b.x + b.w + gap : b.x - gap - w;
          y = Math.min(H - h - 12, Math.max(12, cy - h / 2));
          a = { x: side === "right" ? b.x + b.w : b.x, y: cy };
          z = { x: side === "right" ? x : x + w, y: cy };
        } else {
          x = Math.min(W - w - 12, Math.max(12, cx - w / 2));
          y = side === "bottom" ? b.y + b.h + gap : b.y - gap - h;
          a = { x: cx, y: side === "bottom" ? b.y + b.h : b.y };
          z = { x: cx, y: side === "bottom" ? y : y + h };
        }
        pill.style.left = `${Math.round(x)}px`;
        pill.style.top = `${Math.round(y)}px`;
        const horiz = a.y === z.y;
        const lead = div("ui-lead", horiz
          ? { left: Math.min(a.x, z.x), top: a.y - 1.5, width: Math.abs(z.x - a.x), height: 3 }
          : { left: a.x - 1.5, top: Math.min(a.y, z.y), width: 3, height: Math.abs(z.y - a.y) });
        const dot = div("ui-lead-dot", { left: a.x, top: a.y });
        const end = highlightEnd(scene, at, 0.6, opts);
        showFor([dot], at, end, 0.15);
        gsap.set(lead, { autoAlpha: 0 });
        tl.set(lead, { autoAlpha: 0 }, 0);
        const origin = horiz ? (a.x < z.x ? "0% 50%" : "100% 50%") : a.y < z.y ? "50% 0%" : "50% 100%";
        tl.fromTo(lead, { autoAlpha: 1, [horiz ? "scaleX" : "scaleY"]: 0, transformOrigin: origin }, { [horiz ? "scaleX" : "scaleY"]: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, at + 0.05);
        gsap.set(pill, { autoAlpha: 0 });
        tl.set(pill, { autoAlpha: 0 }, 0);
        tl.fromTo(pill, { autoAlpha: 0, y: 8 }, { autoAlpha: 1, y: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, at + 0.25);
        if (end !== null) tl.to([lead, pill], { autoAlpha: 0, duration: 0.3, ease: "power1.in" }, end);
        ctx.mark("callout", [pill], at);
        return pill;
      },
      /**
       * The mouse pointer. Call its moves in time order: moveTo(el | {x, y}, at, seconds) glides to an element's
       * centre (or a point in stage px; opts {dx, dy} as fractions of the element, 0.5 = centre), click(at)
       * dips it and rings the spot, hide(at) fades it. It appears at its first move.
       */
      cursor(start: Target = { x: W * 0.62, y: H * 0.72 }) {
        const p = document.createElement("div");
        p.className = "ui-pointer";
        p.innerHTML = '<svg viewBox="0 0 34 44"><path d="M3 2 L3 34 L11 27 L17 41 L23 38 L17 25 L28 25 Z" fill="#0f172a" stroke="#fff" stroke-width="2.4" stroke-linejoin="round"/></svg>';
        layerEl().appendChild(p);
        const pointOf = (t: Target, dx = 0.5, dy = 0.5): Pt => {
          if (t instanceof Element || Array.isArray(t)) {
            const b = boxOf(t);
            return b ? { x: b.x + b.w * dx, y: b.y + b.h * dy } : { x: W / 2, y: H / 2 };
          }
          return { x: Number(t.x), y: Number(t.y) };
        };
        let pos = pointOf(start);
        let shown = false;
        gsap.set(p, { x: pos.x, y: pos.y, autoAlpha: 0 });
        tl.set(p, { x: pos.x, y: pos.y, autoAlpha: 0 }, 0);
        const api = {
          moveTo(t: Target, at: number, seconds = 0.8, o: { dx?: number; dy?: number } = {}) {
            const to = pointOf(t, o.dx ?? 0.5, o.dy ?? 0.5);
            if (!shown) {
              tl.to(p, { autoAlpha: 1, duration: 0.2 }, Math.max(0, at - 0.2));
              shown = true;
            }
            tl.fromTo(p, { x: pos.x, y: pos.y }, { x: to.x, y: to.y, duration: Math.max(0.05, seconds), ease: "power2.inOut", immediateRender: false }, at);
            pos = to;
            return api;
          },
          click(at: number) {
            tl.to(p, { scale: 0.86, duration: 0.08, ease: "power1.out", transformOrigin: "10% 5%" }, at);
            tl.to(p, { scale: 1, duration: 0.14, ease: "power1.out" }, at + 0.08);
            const r = div("ui-ripple", { left: pos.x, top: pos.y });
            gsap.set(r, { autoAlpha: 0 });
            tl.set(r, { autoAlpha: 0 }, 0);
            tl.fromTo(r, { autoAlpha: 0.6, scale: 0.2 }, { autoAlpha: 0, scale: 1.4, duration: 0.5, ease: "power2.out", immediateRender: false }, at);
            ctx.sound("pop", at, 0.25);
            return api;
          },
          hide(at: number) {
            tl.to(p, { autoAlpha: 0, duration: 0.25 }, at);
            shown = false;
            return api;
          },
        };
        return api;
      },
      /** A button pressed: a small dip and a focus ring in the accent colour for a moment. */
      press(el: Element, at: number) {
        const ring = accent();
        tl.to(el, { scale: 0.96, duration: 0.08, ease: "power1.out" }, at);
        tl.to(el, { scale: 1, duration: 0.16, ease: "power1.out" }, at + 0.08);
        tl.fromTo(el, { boxShadow: `0 0 0 0px ${ring}00` }, { boxShadow: `0 0 0 5px ${ring}44`, duration: 0.15, immediateRender: false }, at);
        tl.to(el, { boxShadow: `0 0 0 0px ${ring}00`, duration: 0.3 }, at + 0.6);
        ctx.sound("pop", at, 0.2);
      },
      /** A headline coming in word by word (each word fades and rises, `each` seconds apart). */
      words(el: Element, at: number, opts: { each?: number; seconds?: number } = {}) {
        const spans: HTMLElement[] = [];
        const walk = (node: Node) => {
          for (const child of Array.from(node.childNodes)) {
            if (child.nodeType === Node.TEXT_NODE) {
              const parts = (child.textContent || "").split(/(\s+)/);
              if (!parts.some((s) => s.trim())) continue;
              const frag = document.createDocumentFragment();
              for (const part of parts) {
                if (!part) continue;
                if (!part.trim()) {
                  frag.appendChild(document.createTextNode(part));
                  continue;
                }
                const s = document.createElement("span");
                s.style.display = "inline-block";
                s.textContent = part;
                spans.push(s);
                frag.appendChild(s);
              }
              child.replaceWith(frag);
            } else if (child instanceof HTMLElement && !child.hasAttribute("data-id")) walk(child);
          }
        };
        walk(el);
        if (!spans.length) return;
        gsap.set(el, { autoAlpha: 1 });
        gsap.set(spans, { autoAlpha: 0 });
        tl.set(spans, { autoAlpha: 0 }, 0);
        tl.fromTo(spans, { autoAlpha: 0, y: 18 }, { autoAlpha: 1, y: 0, duration: Number(opts.seconds ?? 0.45), ease: "power2.out", stagger: Number(opts.each ?? 0.09), immediateRender: false }, at);
        ctx.mark("words", [el], at);
      },
    };
  },
};
