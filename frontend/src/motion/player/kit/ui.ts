// The clean product look (kit/ui.ts): the Zema Global product walkthrough, as parts and moves for any plain
// brand kit (the paper look has its own p-* parts). Everything takes the kit's colours, fonts and radius.
//
// One set of tokens (on .scene-root, below) drives every part, so the parts agree with each other and with
// the kit: the hairline, the three shadow depths, the highlight, the highlighter fill and the ink on it, the leader-line
// colour, the product screen's own light palette. Each reads a kit extra when the kit names one (--c-border,
// --c-tint, --c-on-accent, --c-marker, --c-hl-ink, --c-lead, --c-shadow, --c-navy, --c-screen...) and falls back to a value
// made from the six palette roles, so a kit that names none still looks right.
//
// Pages (sizes meet the plain theme's 30 px minimum on a 1080 px stage):
//   ui-eyebrow / ui-title (sm, xs) / ui-sub / ui-meta   the title block: small accent caps after a short
//                                                       rule, the heavy headline, the muted line, small print
//   ui-rule             a short accent rule under a headline
//   ui-card (top, flat, ink)   a surface card, hairline edge, soft shadow (top: an accent bar; flat: no
//                       shadow, for a card inside a card; ink: the dark emphasis card)
//   ui-mono             an identifier, a file name, a feed
//   ui-pill             an accent pill with a highlight dot (a row of features)
//   ui-callout          an ink note with a highlight dot (fx.callout places one and draws its leader)
//   ui-chip done|run|late|fail|idle, ui-tag, ui-lines (<i></i> rows), ui-spark (an SVG polyline)
//   ui-file             a file card with a folded corner
//   ui-stat             <div class="ui-stat"><b>536M</b><span>hours a day</span></div>: a big number, its label
//   ui-list (num)       <ul class="ui-list"><li>..</li></ul>: ticked rows (num: numbered steps)
//   ui-quote            <blockquote class="ui-quote">words<cite>who, where</cite></blockquote>
//   ui-key              <span class="ui-key">a phrase</span> inside a sentence, for fx.sweep / fx.underline
//   ui-chapter          a chapter card: <div class="ui-chapter"><div class="ui-chapter-num">2</div>
//                       <div><div class="ui-eyebrow">Chapter 2</div><h1 class="ui-title sm">Build the list</h1>
//                       <p class="ui-sub">...</p></div></div>
//
// The product itself (a screen of the app, drawn in HTML; it is read through camera zooms, so its text is
// screen-sized: 18-22 px, 40 px numbers). It is a light screen whatever the page (as a real screenshot is):
//   ui-app with ui-app-top (ui-app-brand, ui-app-menu, ui-app-search, ui-app-avatar), ui-app-side
//   (ui-side-group, ui-side-item, .on for the current page) and ui-app-main; inside: ui-crumbs, ui-h, ui-p,
//   ui-tabs (span.on, b for a count), ui-kpis of ui-kpi (.k label, .v value, .s note), ui-table, ui-btn
//   (primary, danger), ui-input (.focus) with ui-label and ui-help, ui-check (.on), ui-seg (span.on),
//   ui-modal over a ui-backdrop, ui-toast, ui-steps (span.done, span.now), ui-progress (<i style="width:40%">),
//   ui-note (warn, info).
//
// The moves (on fx), each pinned to the scene's timeline:
//   fx.spotlight(els, at, {pad, until, keep})   greys the page and keeps the target bright (clears at the next cue)
//   fx.callout(el, text, at, {side, gap, until, keep})   an ink note beside it, with a leader line to it
//   fx.cursor() -> {moveTo(el | {x, y}, at, seconds), click(at), hide(at)}   the pointer, moving and clicking
//   fx.press(el, at)                             a button pressed (a dip and a focus ring)
//   fx.words(el, at, {each, mask})               a headline coming in word by word (mask: rising out of a slot)
// and the editing moves, for any page:
//   fx.reveal(els, at, {from, seconds})          a mask wipe uncovering it (from left, right, up or down)
//   fx.blurIn(els, at, {seconds})                a focus pull: blurred and a touch large, to sharp
//   fx.sweep(el, at, {seconds})                  a highlight band sweeping in behind a phrase (its words
//                                                turn to the highlight's ink as the band passes them)
//   fx.underline(el, at, {seconds})              an accent line drawn under a phrase
//   fx.shine(el, at, {seconds})                  one light sweep across a card, a pill or a button
//   fx.lowerThird(title, sub, at, {until, keep}) a name strap bottom-left in the safe area, held about
//                                                4.5 s (or to `until`), for a person, a company or a source

import { gsap } from "gsap";
import { restBox, union, type Box } from "../geometry";
import { highlightEnd, type HighlightOpts } from "../paper";
import type { KitModule } from "./types";

const CSS = `
/* the tokens every ui part reads: from the kit's extras when it names them, else made from its palette
   (on the shadow host too, so a carried copy outside .scene-root has them) */
:host, .scene-root {
  --ui-line: var(--c-border, color-mix(in srgb, var(--ink) 11%, transparent));
  --ui-tint: var(--c-tint, color-mix(in srgb, var(--accent) 9%, var(--surface)));
  --ui-on-accent: var(--c-on-accent, #ffffff);
  --ui-hl: var(--accent2);
  --ui-mark: var(--c-marker, var(--accent2));
  --ui-hl-ink: var(--c-hl-ink, var(--ink));
  --ui-lead: var(--c-lead, var(--accent2));
  --ui-shadow-ink: var(--c-shadow, #0a1633);
  --ui-shadow-1: 0 1px 2px color-mix(in srgb, var(--ui-shadow-ink) 7%, transparent), 0 4px 12px color-mix(in srgb, var(--ui-shadow-ink) 6%, transparent);
  --ui-shadow-2: 0 1px 2px color-mix(in srgb, var(--ui-shadow-ink) 7%, transparent), 0 14px 34px color-mix(in srgb, var(--ui-shadow-ink) 10%, transparent);
  --ui-shadow-3: 0 2px 4px color-mix(in srgb, var(--ui-shadow-ink) 7%, transparent), 0 30px 70px color-mix(in srgb, var(--ui-shadow-ink) 18%, transparent);
  --ui-r-sm: calc(var(--radius) * 0.6);
  /* the product screen: a light app whatever the page */
  --ui-screen: var(--c-screen, #ffffff);
  --ui-screen-ink: var(--c-screen-ink, #0f172a);
  --ui-screen-muted: var(--c-screen-muted, #5b6476);
  --ui-screen-line: var(--c-screen-line, #e3e7ee);
  --ui-screen-soft: var(--c-screen-soft, #f4f6fa);
  --ui-chrome: var(--c-navy, #1c3596);
}

/* page text */
.ui-eyebrow { font: 700 30px/1.1 var(--font-body); letter-spacing: 0.12em; text-transform: uppercase; color: var(--accent); }
.ui-eyebrow::before { content: ""; display: inline-block; width: 36px; height: 4px; margin-right: 16px; border-radius: 2px; background: currentColor; vertical-align: 0.3em; }
.ui-title { font: 800 88px/1.04 var(--font-display); letter-spacing: -0.025em; color: var(--ink); margin: 0; text-wrap: balance; }
.ui-title.sm { font-size: 64px; line-height: 1.08; }
.ui-title.xs { font-size: 48px; line-height: 1.12; letter-spacing: -0.015em; }
.ui-sub { font: 400 40px/1.35 var(--font-body); color: var(--muted); margin: 0; text-wrap: pretty; }
.ui-meta { font: 400 30px/1.3 var(--font-body); color: var(--muted); }
.ui-rule { display: block; width: 96px; height: 6px; border-radius: 3px; background: var(--accent); }

/* cards */
.ui-card {
  position: relative; background: var(--surface); border: 1px solid var(--ui-line);
  border-radius: var(--radius); padding: 28px 32px; color: var(--ink); font: 500 32px/1.3 var(--font-body);
  box-shadow: var(--ui-shadow-2);
}
.ui-card.top { border-top: 6px solid var(--accent); }
.ui-card.flat { box-shadow: none; background: var(--ui-tint); border-color: transparent; }
.ui-card.ink { background: var(--ink); color: var(--bg); border-color: transparent; box-shadow: var(--ui-shadow-3); }
.ui-card.ink .ui-sub, .ui-card.ink .ui-meta, .ui-card.ink .ui-stat > span, .ui-card.ink .ui-quote cite { color: color-mix(in srgb, var(--bg) 72%, var(--ink)); }
.ui-card.ink :is(.ui-title, .ui-quote, .ui-list) { color: var(--bg); }
.ui-card.ink .ui-stat > b { color: var(--ui-mark); }
.ui-card.ink .ui-quote { border-left-color: var(--ui-mark); }
.ui-mono { font-family: var(--font-mono); font-weight: 600; letter-spacing: -0.01em; }
.ui-pill, .ui-callout {
  position: relative; display: inline-flex; align-items: center; gap: 12px; border-radius: 999px; white-space: nowrap;
}
.ui-pill { padding: 14px 30px 14px 24px; background: var(--accent); color: var(--ui-on-accent); font: 700 34px/1.1 var(--font-body);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18), var(--ui-shadow-1); }
.ui-callout { padding: 14px 28px 14px 22px; background: var(--c-callout, var(--ink)); color: var(--bg); font: 600 32px/1.1 var(--font-body); box-shadow: var(--ui-shadow-3); }
.ui-pill::before, .ui-callout::before { content: ""; flex: none; width: 12px; height: 12px; border-radius: 50%; background: var(--ui-hl); }
.ui-callout[data-point]::after {
  content: ""; position: absolute; width: 12px; height: var(--lead, 46px);
  background: linear-gradient(var(--ui-lead), var(--ui-lead)) center top / 3px calc(100% - 11px) no-repeat,
    radial-gradient(circle, var(--ui-lead) 5px, transparent 5.5px) center bottom / 12px 12px no-repeat;
}
.ui-callout[data-point="down"]::after { left: calc(50% - 6px); top: 100%; }
.ui-callout[data-point="up"]::after { left: calc(50% - 6px); bottom: 100%; transform: rotate(180deg); }
.ui-callout[data-point="right"]::after { top: calc(50% - var(--lead, 46px) / 2); left: calc(100% + var(--lead, 46px) / 2 - 6px); transform: rotate(-90deg); }
.ui-callout[data-point="left"]::after { top: calc(50% - var(--lead, 46px) / 2); right: calc(100% + var(--lead, 46px) / 2 - 6px); transform: rotate(90deg); }
.ui-chip {
  display: inline-flex; align-self: flex-start; align-items: center; gap: 10px; padding: 8px 18px; border-radius: 999px; white-space: nowrap;
  font: 600 32px/1.1 var(--font-body); color: var(--muted); background: color-mix(in srgb, var(--muted) 13%, transparent);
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
  box-shadow: var(--ui-shadow-2);
  clip-path: polygon(0 0, calc(100% - 44px) 0, 100% 44px, 100% 100%, 0 100%); }
.ui-file::after { content: ""; position: absolute; right: 0; top: 0; width: 44px; height: 44px; background: var(--ui-line); border-bottom-left-radius: 8px; }

/* numbers, lists, quotes */
.ui-stat { display: flex; flex-direction: column; gap: 10px; }
.ui-stat > b { font: 800 96px/1 var(--font-display); letter-spacing: -0.03em; color: var(--accent); font-variant-numeric: tabular-nums; }
.ui-stat > span { font: 500 30px/1.25 var(--font-body); color: var(--muted); }
.ui-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 20px; counter-reset: ui-li;
  font: 500 34px/1.3 var(--font-body); color: var(--ink); }
.ui-list > li { position: relative; padding-left: 60px; }
.ui-list > li::before { content: ""; position: absolute; left: 0; top: 0; width: 40px; height: 40px; border-radius: 50%; background: var(--accent);
  display: flex; align-items: center; justify-content: center; font: 700 22px/1 var(--font-display); color: var(--ui-on-accent); }
.ui-list > li::after { content: ""; position: absolute; left: 15px; top: 9px; width: 9px; height: 17px; border: solid var(--ui-on-accent); border-width: 0 3.5px 3.5px 0; transform: rotate(45deg); }
.ui-list.num > li::before { counter-increment: ui-li; content: counter(ui-li); }
.ui-list.num > li::after { display: none; }
.ui-quote { margin: 0; padding: 6px 0 6px 40px; border-left: 6px solid var(--accent); font: 600 44px/1.3 var(--font-display); letter-spacing: -0.01em; color: var(--ink); text-wrap: pretty; }
.ui-quote cite { display: block; margin-top: 20px; font: 500 30px/1.3 var(--font-body); font-style: normal; color: var(--muted); }
.ui-key { position: relative; white-space: nowrap; } /* a key phrase stays on one line */

/* chapter cards: the tilted badge in the highlight with the big numeral, then the eyebrow, title and sub */
.ui-chapter { display: flex; align-items: center; gap: 72px; }
.ui-chapter > div:last-child { display: flex; flex-direction: column; gap: 24px; }
.ui-chapter-num { position: relative; flex: none; width: 190px; height: 190px; display: flex; align-items: center; justify-content: center;
  font: 800 150px/1 var(--font-display); color: var(--ui-hl-ink); isolation: isolate; }
.ui-chapter-num::before { content: ""; position: absolute; inset: 14px; z-index: -1; background: var(--ui-mark);
  transform: rotate(-14deg) skewX(-8deg); clip-path: polygon(10% 0, 100% 8%, 90% 100%, 0 92%); }

/* the product: one screen of the app */
.ui-app { position: absolute; display: grid; grid-template-columns: 250px 1fr; grid-template-rows: 64px 1fr; overflow: hidden;
  background: var(--ui-screen); border-radius: 14px; color: var(--ui-screen-ink); font: 400 20px/1.4 var(--font-body);
  box-shadow: var(--ui-shadow-3); }
.ui-app-top { grid-column: 1 / -1; display: flex; align-items: center; gap: 30px; padding: 0 22px; background: var(--ui-chrome); color: #fff; font: 600 19px/1 var(--font-body); }
.ui-app-brand { font: 800 19px/1 var(--font-body); letter-spacing: 0.16em; text-transform: uppercase; width: 206px; flex: none; }
.ui-app-menu { opacity: 0.92; white-space: nowrap; }
.ui-app-menu::after { content: " \\25BE"; font-size: 14px; opacity: 0.8; }
.ui-app-search { margin-left: auto; width: 360px; padding: 10px 16px; border-radius: 9px; background: rgba(255, 255, 255, 0.14); font: 400 17px/1 var(--font-body); opacity: 0.9; white-space: nowrap; }
.ui-app-avatar { width: 34px; height: 34px; border-radius: 50%; background: rgba(255, 255, 255, 0.22); display: flex; align-items: center; justify-content: center; font: 700 14px/1 var(--font-body); }
.ui-app-side { background: var(--ui-chrome); color: rgba(255, 255, 255, 0.82); padding: 18px 14px; display: flex; flex-direction: column; gap: 4px; font: 500 18px/1.2 var(--font-body); }
.ui-side-group { margin-top: 14px; padding: 8px 12px; font-weight: 700; color: #fff; }
.ui-side-group:first-child { margin-top: 0; }
.ui-side-item { padding: 9px 12px 9px 28px; border-radius: 8px; white-space: nowrap; }
.ui-side-item.on { background: rgba(255, 255, 255, 0.14); color: #fff; font-weight: 700; box-shadow: inset 3px 0 0 var(--ui-mark); }
.ui-app-main { position: relative; padding: 26px 34px; display: flex; flex-direction: column; gap: 18px; overflow: hidden; background: var(--ui-screen); }
.ui-crumbs { font: 400 16px/1 var(--font-body); color: var(--ui-screen-muted); }
.ui-h { font: 700 30px/1.15 var(--font-display); color: var(--ui-screen-ink); margin: 0; letter-spacing: -0.01em; }
.ui-p { font: 400 18px/1.4 var(--font-body); color: var(--ui-screen-muted); margin: 0; }
.ui-tabs { display: flex; gap: 30px; border-bottom: 1px solid var(--ui-screen-line); font: 500 19px/1 var(--font-body); color: var(--ui-screen-muted); }
.ui-tabs > span { padding: 12px 2px 14px; white-space: nowrap; }
.ui-tabs > span.on { color: var(--accent); font-weight: 700; box-shadow: inset 0 -3px 0 var(--accent); }
.ui-tabs b { margin-left: 8px; padding: 2px 8px; border-radius: 6px; background: var(--ui-screen-soft); color: var(--ui-screen-muted); font-size: 15px; }
.ui-kpis { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 16px; }
.ui-kpi { border: 1px solid var(--ui-screen-line); border-radius: 12px; padding: 16px 20px; background: var(--ui-screen); }
.ui-kpi .k { font: 500 16px/1.2 var(--font-body); color: var(--ui-screen-muted); }
.ui-kpi .v { font: 700 40px/1.15 var(--font-display); color: var(--ui-screen-ink); margin: 6px 0 4px; font-variant-numeric: tabular-nums; }
.ui-kpi .s { font: 400 15px/1.2 var(--font-body); color: var(--ui-screen-muted); }
.ui-table { width: 100%; border-collapse: collapse; font: 400 18px/1.3 var(--font-body); color: var(--ui-screen-ink); }
.ui-table th { text-align: left; font: 600 16px/1.2 var(--font-body); color: var(--ui-screen-muted); background: var(--ui-screen-soft); padding: 11px 14px; border-bottom: 1px solid var(--ui-screen-line); white-space: nowrap; }
.ui-table td { padding: 12px 14px; border-bottom: 1px solid color-mix(in srgb, var(--ui-screen-line) 70%, var(--ui-screen)); white-space: nowrap; }
.ui-table .link { color: var(--accent); font-family: var(--font-mono); font-weight: 600; }
.ui-table .ui-chip, .ui-table .ui-tag, .ui-app .ui-chip, .ui-app .ui-tag { font-size: 15px; padding: 3px 10px; }
.ui-app .ui-chip::before { width: 8px; height: 8px; }
.ui-btn { display: inline-flex; align-items: center; gap: 8px; padding: 10px 18px; border-radius: 9px; white-space: nowrap;
  font: 600 19px/1 var(--font-body); color: var(--ui-screen-ink); background: var(--ui-screen); border: 1px solid var(--ui-screen-line); }
.ui-btn.primary { background: var(--accent); border-color: var(--accent); color: var(--ui-on-accent); }
.ui-btn.danger { color: var(--c-bad, #dc2626); }
.ui-label { font: 600 17px/1.2 var(--font-body); color: var(--ui-screen-ink); margin-bottom: 8px; }
.ui-input { min-height: 46px; padding: 11px 14px; border: 1.5px solid var(--ui-screen-line); border-radius: 9px; background: var(--ui-screen); font: 400 19px/1.3 var(--font-body); color: var(--ui-screen-ink); white-space: nowrap; overflow: hidden; }
.ui-input.focus { border-color: var(--accent); box-shadow: 0 0 0 4px color-mix(in srgb, var(--accent) 16%, transparent); }
.ui-input.focus::after { content: ""; display: inline-block; width: 2px; height: 1.1em; margin-left: 2px; vertical-align: -0.15em; background: var(--accent); }
.ui-help { font: 400 15px/1.3 var(--font-body); color: var(--ui-screen-muted); margin-top: 6px; }
.ui-check { display: inline-block; width: 20px; height: 20px; border: 1.5px solid color-mix(in srgb, var(--ui-screen-muted) 55%, var(--ui-screen)); border-radius: 5px; vertical-align: -4px; position: relative; background: var(--ui-screen); }
.ui-check.on { background: var(--accent); border-color: var(--accent); }
.ui-check.on::after { content: ""; position: absolute; left: 6px; top: 2px; width: 5px; height: 10px; border: solid #fff; border-width: 0 2.5px 2.5px 0; transform: rotate(45deg); }
.ui-seg { display: inline-flex; gap: 2px; padding: 4px; border-radius: 10px; background: var(--ui-screen-soft); font: 500 17px/1 var(--font-body); color: var(--ui-screen-muted); }
.ui-seg > span { padding: 9px 15px; border-radius: 7px; white-space: nowrap; }
.ui-seg > span.on { background: var(--ui-screen); color: var(--ui-screen-ink); font-weight: 600; box-shadow: var(--ui-shadow-1); }
.ui-backdrop { position: absolute; inset: 0; background: color-mix(in srgb, var(--ui-shadow-ink) 38%, transparent); }
.ui-modal { position: absolute; background: var(--ui-screen); border-radius: 16px; padding: 30px 32px; display: flex; flex-direction: column; gap: 16px; color: var(--ui-screen-ink);
  box-shadow: var(--ui-shadow-3); font: 400 19px/1.4 var(--font-body); }
.ui-modal-h { font: 700 26px/1.2 var(--font-display); margin: 0; }
.ui-modal-p { font: 400 18px/1.4 var(--font-body); color: var(--ui-screen-muted); margin: 0; }
.ui-modal-foot { display: flex; justify-content: flex-end; gap: 12px; margin-top: 8px; }
.ui-toast { position: absolute; display: flex; gap: 14px; align-items: flex-start; padding: 18px 22px; background: var(--ui-screen); border: 1px solid var(--ui-screen-line); border-radius: 14px;
  box-shadow: var(--ui-shadow-3); font: 400 17px/1.35 var(--font-body); color: var(--ui-screen-muted); }
.ui-toast b { display: block; font: 700 20px/1.25 var(--font-body); color: var(--ui-screen-ink); }
.ui-toast::before { content: "\\2713"; flex: none; width: 30px; height: 30px; border-radius: 50%; border: 2px solid var(--c-good, #16a34a); color: var(--c-good, #16a34a);
  display: flex; align-items: center; justify-content: center; font: 700 17px/1 var(--font-body); }
.ui-steps { display: flex; gap: 26px; counter-reset: ui-step; font: 500 18px/1 var(--font-body); color: var(--ui-screen-muted); }
.ui-steps > span { display: inline-flex; align-items: center; gap: 10px; white-space: nowrap; }
.ui-steps > span::before { counter-increment: ui-step; content: counter(ui-step); width: 30px; height: 30px; border-radius: 50%; border: 1.5px solid color-mix(in srgb, var(--ui-screen-muted) 55%, var(--ui-screen));
  display: inline-flex; align-items: center; justify-content: center; font: 700 15px/1 var(--font-body); color: var(--ui-screen-muted); }
.ui-steps > span.done { color: var(--c-good, #16a34a); }
.ui-steps > span.done::before { background: var(--c-good, #16a34a); border-color: var(--c-good, #16a34a); color: #fff; }
.ui-steps > span.now { color: var(--accent); font-weight: 700; }
.ui-steps > span.now::before { border: 2px solid var(--accent); color: var(--accent); }
.ui-progress { height: 8px; border-radius: 4px; background: var(--ui-screen-soft); overflow: hidden; }
.ui-progress > i { display: block; height: 100%; border-radius: 4px; background: var(--accent); }
.ui-note { padding: 14px 18px; border-radius: 10px; font: 400 17px/1.4 var(--font-body); color: var(--ui-screen-ink); }
.ui-note.warn { background: color-mix(in srgb, var(--c-warn, #b45309) 12%, var(--ui-screen)); }
.ui-note.info { background: color-mix(in srgb, var(--accent) 9%, var(--ui-screen)); }

/* the moves' own layer: the spotlight's veil, callouts with their leaders, the pointer */
.ui-layer { position: absolute; left: 0; top: 0; width: var(--stage-w); height: var(--stage-h); pointer-events: none; z-index: 40; overflow: visible; }
.ui-spot { position: absolute; border-radius: 12px; outline: 2px solid rgba(255, 255, 255, 0.95);
  box-shadow: 0 0 0 6px color-mix(in srgb, var(--accent) 30%, transparent), 0 0 0 6000px color-mix(in srgb, var(--ui-shadow-ink) 34%, transparent); }
.ui-layer .ui-callout { position: absolute; }
.ui-lead { position: absolute; background: var(--ui-lead); }
.ui-lead-dot { position: absolute; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius: 50%; background: var(--ui-lead); box-shadow: 0 0 0 3px var(--surface); }
.ui-pointer { position: absolute; left: 0; top: 0; width: 34px; height: 44px; z-index: 2; filter: drop-shadow(0 2px 3px rgba(0, 0, 0, 0.3)); }
.ui-pointer svg { width: 100%; height: 100%; display: block; }
.ui-ripple { position: absolute; width: 56px; height: 56px; margin: -28px 0 0 -28px; border-radius: 50%; border: 3px solid var(--accent); }

/* the editing moves' pieces: the sweep's band (with the words again in the highlight's ink), the underline,
   the shine, the lower third */
.ui-sweep { position: absolute; left: -0.16em; right: -0.16em; top: -0.02em; bottom: -0.02em; z-index: 1; pointer-events: none;
  background: var(--ui-mark); color: var(--ui-hl-ink); border-radius: 0.16em; }
/* the copy of the words: on one line for a phrase; a wrapped block keeps its width, with 2 px of slack so a
   rounding difference never wraps a word the original kept */
.ui-sweep > span { position: absolute; left: 0.16em; top: 0.02em; width: calc(100% - 0.32em + 2px); white-space: inherit; }
.ui-underline { position: absolute; left: 0; right: 0; bottom: -0.1em; height: max(4px, 0.09em); border-radius: 99px; background: var(--accent); transform-origin: 0 50%; pointer-events: none; }
.ui-shine { position: absolute; inset: 0; overflow: hidden; border-radius: inherit; pointer-events: none; z-index: 2; }
.ui-shine > i { position: absolute; top: -10%; bottom: -10%; left: 0; width: 36%;
  background: linear-gradient(100deg, transparent 0%, color-mix(in srgb, var(--accent) 10%, transparent) 30%, rgba(255, 255, 255, 0.62) 50%, color-mix(in srgb, var(--accent) 10%, transparent) 70%, transparent 100%); }
.ui-lower { position: absolute; z-index: 45; display: flex; pointer-events: none; }
.ui-lower-bg { position: absolute; left: 10px; top: 0; right: 0; bottom: 0; background: var(--surface); border: 1px solid var(--ui-line); border-left: 0;
  border-radius: 0 14px 14px 0; box-shadow: var(--ui-shadow-3); transform-origin: 0 50%; }
.ui-lower-bar { position: absolute; left: 0; top: 0; bottom: 0; width: 10px; border-radius: 4px 0 0 4px; background: var(--accent); transform-origin: 50% 100%; }
.ui-lower-text { position: relative; display: flex; flex-direction: column; gap: 6px; padding: 18px 36px 20px 38px; white-space: nowrap; }
.ui-lower-text b { font: 800 36px/1.1 var(--font-display); letter-spacing: -0.01em; color: var(--ink); }
.ui-lower-text span { font: 500 30px/1.2 var(--font-body); color: var(--muted); }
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
    const htmlEls = (t: Element | Element[]) => els(t).filter((e): e is HTMLElement => e instanceof HTMLElement);
    const boxOf = (t: Element | Element[]): Box | null => union(els(t).map((e) => restBox(e, cam, W)));
    const idOf = (t: Element | Element[]) => els(t)[0]?.getAttribute("data-id") || "item";
    /** hidden until `at`, then faded in; faded out at `end` when there is one */
    const showFor = (nodes: HTMLElement[], at: number, end: number | null, seconds = 0.3) => {
      gsap.set(nodes, { autoAlpha: 0 });
      tl.set(nodes, { autoAlpha: 0 }, 0);
      tl.to(nodes, { autoAlpha: 1, duration: seconds, ease: "power1.out" }, at);
      if (end !== null) tl.to(nodes, { autoAlpha: 0, duration: 0.3, ease: "power1.in" }, end);
    };
    /** hidden from the start of the scene to `at` (the editing moves' entrances start from there) */
    const hiddenUntil = (nodes: HTMLElement[]) => {
      gsap.set(nodes, { autoAlpha: 0 });
      tl.set(nodes, { autoAlpha: 0 }, 0);
    };
    const div = (cls: string, css: Record<string, string | number>) => {
      const d = document.createElement("div");
      d.className = cls;
      for (const [k, v] of Object.entries(css)) d.style.setProperty(k, typeof v === "number" ? `${Math.round(v * 10) / 10}px` : v);
      layerEl().appendChild(d);
      return d;
    };
    const accent = () => getComputedStyle(cam).getPropertyValue("--accent").trim() || "#1e3fd2";
    /** an overlay's host: a static element becomes position: relative (no change to its layout) */
    const anchor = (el: HTMLElement) => {
      if (getComputedStyle(el).position === "static") el.style.position = "relative";
    };
    /** the box a phrase's marks sit in: the element itself when it is inline; a block's words go into one
     *  inline-block box first, so the band or line covers the words and not the block's whole width */
    const phraseBox = (el: HTMLElement) => {
      if (getComputedStyle(el).display.startsWith("inline")) {
        anchor(el);
        return el;
      }
      const existing = el.querySelector(":scope > .ui-key[data-ui-phrase]") as HTMLElement | null;
      if (existing) return existing;
      const box = document.createElement("span");
      box.className = "ui-key";
      box.setAttribute("data-ui-phrase", "");
      box.style.display = "inline-block";
      while (el.firstChild) box.appendChild(el.firstChild);
      el.appendChild(box);
      return box;
    };
    /** a mark the layout report shouldn't count as words of the page (a copy of the words, a line, a glint) */
    const uncounted = (node: HTMLElement) => {
      node.setAttribute("data-kit-uncounted", "");
      node.setAttribute("aria-hidden", "true");
      return node;
    };
    const num = (v: unknown, d: number) => (Number.isFinite(Number(v)) && v !== null && v !== undefined ? Number(v) : d);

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
       * An ink note beside an element with a leader line from the note to it (a dot where it lands), in the
       * kit's lead colour: side right (default), left, top or bottom, gap px of leader (56). Clears itself
       * just before the next cue; opts.until or opts.keep change that. Returns the note (data-id callout-<target>).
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
      /**
       * A headline coming in word by word (each word fades and rises, `each` seconds apart). With mask: true
       * each word rises out of a slot of its own height instead (the title-sequence look), with no fade.
       */
      words(el: Element, at: number, opts: { each?: number; seconds?: number; mask?: boolean } = {}) {
        const spans: HTMLElement[] = [];
        const mask = !!opts.mask;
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
                if (mask) {
                  // the slot: as tall as the line, with room below for descenders
                  const slot = document.createElement("span");
                  slot.style.cssText = "display:inline-block;overflow:hidden;vertical-align:top;padding-bottom:0.12em;margin-bottom:-0.12em";
                  slot.appendChild(s);
                  frag.appendChild(slot);
                } else frag.appendChild(s);
              }
              child.replaceWith(frag);
            } else if (child instanceof HTMLElement && !child.hasAttribute("data-id")) walk(child);
          }
        };
        walk(el);
        if (!spans.length) return;
        gsap.set(el, { autoAlpha: 1 });
        const seconds = Number(opts.seconds ?? (mask ? 0.6 : 0.45));
        const each = Number(opts.each ?? (mask ? 0.07 : 0.09));
        if (mask) {
          gsap.set(spans, { yPercent: 110 });
          tl.set(spans, { yPercent: 110 }, 0);
          tl.fromTo(spans, { yPercent: 110 }, { yPercent: 0, duration: seconds, ease: "power3.out", stagger: each, immediateRender: false }, at);
        } else {
          gsap.set(spans, { autoAlpha: 0 });
          tl.set(spans, { autoAlpha: 0 }, 0);
          tl.fromTo(spans, { autoAlpha: 0, y: 18 }, { autoAlpha: 1, y: 0, duration: seconds, ease: "power2.out", stagger: each, immediateRender: false }, at);
        }
        ctx.mark("words", [el], at);
      },

      // ── the editing moves ──

      /**
       * A mask wipe uncovering the element(s): from "left" (default), "right", "up" (from the bottom edge up)
       * or "down", over `seconds` (0.7), several 0.1 s apart. The element is hidden until then.
       */
      reveal(target: Element | Element[], at: number, opts: { from?: "left" | "right" | "up" | "down"; seconds?: number; stagger?: number } = {}) {
        const list = htmlEls(target);
        if (!list.length) return;
        const start = { left: "inset(0% 100% 0% 0%)", right: "inset(0% 0% 0% 100%)", up: "inset(100% 0% 0% 0%)", down: "inset(0% 0% 100% 0%)" }[opts.from ?? "left"] ?? "inset(0% 100% 0% 0%)";
        const seconds = Math.max(0.1, num(opts.seconds, 0.7));
        const gap = num(opts.stagger, 0.1);
        hiddenUntil(list);
        list.forEach((el, i) => {
          const t = at + i * gap;
          tl.set(el, { autoAlpha: 1, clipPath: start }, t);
          tl.to(el, { clipPath: "inset(0% 0% 0% 0%)", duration: seconds, ease: "power3.inOut" }, t);
          // no clip once it is in: a card's shadow reaches past its edge
          tl.set(el, { clipPath: "none" }, t + seconds);
        });
        ctx.mark("reveal", list, at);
      },
      /** A focus pull: the element(s) come in blurred and a touch large and settle sharp, 0.1 s apart. */
      blurIn(target: Element | Element[], at: number, opts: { seconds?: number; stagger?: number } = {}) {
        const list = htmlEls(target);
        if (!list.length) return;
        const seconds = Math.max(0.1, num(opts.seconds, 0.75));
        hiddenUntil(list);
        list.forEach((el, i) => {
          const t = at + i * num(opts.stagger, 0.1);
          tl.fromTo(el, { autoAlpha: 0, filter: "blur(16px)", scale: 1.05 }, { autoAlpha: 1, filter: "blur(0px)", scale: 1, duration: seconds, ease: "power2.out", immediateRender: false }, t);
          tl.set(el, { filter: "none" }, t + seconds);
        });
        ctx.mark("blurIn", list, at);
      },
      /**
       * A highlight band sweeping in behind a phrase, left to right; the words turn to the highlight's ink as
       * the band passes them (a copy of them rides in the band). Best on a ui-key phrase or one short line;
       * the element is already showing. Returns the band.
       */
      sweep(target: Element, at: number, opts: { seconds?: number } = {}) {
        const el = htmlEls(target)[0];
        if (!el) return null;
        const box = phraseBox(el);
        const band = uncounted(document.createElement("span"));
        band.className = "ui-sweep";
        const ink = document.createElement("span");
        ink.innerHTML = box.innerHTML;
        // the copy is words only: no ids (one element, one id) and none of the original's moving styles
        for (const node of Array.from(ink.querySelectorAll("*"))) {
          node.removeAttribute("data-id");
          node.removeAttribute("style");
        }
        for (const old of Array.from(ink.querySelectorAll(".ui-sweep, .ui-underline, .ui-shine"))) old.remove();
        band.appendChild(ink);
        box.appendChild(band);
        const seconds = Math.max(0.1, num(opts.seconds, 0.55));
        gsap.set(band, { clipPath: "inset(0% 100% 0% 0%)" });
        tl.set(band, { clipPath: "inset(0% 100% 0% 0%)" }, 0);
        tl.to(band, { clipPath: "inset(0% 0% 0% 0%)", duration: seconds, ease: "power2.inOut" }, at);
        ctx.mark("sweep", [el], at);
        return band;
      },
      /** An accent line drawn under a phrase, left to right. Returns the line. */
      underline(target: Element, at: number, opts: { seconds?: number } = {}) {
        const el = htmlEls(target)[0];
        if (!el) return null;
        const box = phraseBox(el);
        const line = uncounted(document.createElement("span"));
        line.className = "ui-underline";
        box.appendChild(line);
        gsap.set(line, { scaleX: 0 });
        tl.set(line, { scaleX: 0 }, 0);
        tl.to(line, { scaleX: 1, duration: Math.max(0.1, num(opts.seconds, 0.5)), ease: "power2.inOut" }, at);
        ctx.mark("underline", [el], at);
        return line;
      },
      /** One light sweep across a card, a pill or a button (it stays inside the element's rounded edge). */
      shine(target: Element, at: number, opts: { seconds?: number } = {}) {
        const el = htmlEls(target)[0];
        if (!el) return null;
        anchor(el);
        const box = uncounted(document.createElement("span"));
        box.className = "ui-shine";
        const glint = document.createElement("i");
        box.appendChild(glint);
        el.appendChild(box);
        gsap.set(glint, { xPercent: -120 });
        tl.set(glint, { xPercent: -120 }, 0);
        tl.to(glint, { xPercent: 360, duration: Math.max(0.2, num(opts.seconds, 0.9)), ease: "power2.inOut" }, at);
        return box;
      },
      /**
       * A lower third: a name strap at the bottom-left of the safe area (outside the camera, so a zoom doesn't
       * move it): the accent bar rises, the panel opens, the title and the line under it slide in. It leaves
       * after about 4.5 s, at opts.until (a scene time), or never with opts.keep. Returns the strap
       * (data-id lower-<n>).
       */
      lowerThird(title: string, sub: string | null, at: number, opts: HighlightOpts & { seconds?: number } = {}) {
        const root = ctx.root;
        const strap = document.createElement("div");
        strap.className = "ui-lower";
        strap.setAttribute("data-id", `lower-${++n}`);
        const bg = document.createElement("i");
        bg.className = "ui-lower-bg";
        const bar = document.createElement("i");
        bar.className = "ui-lower-bar";
        const text = document.createElement("div");
        text.className = "ui-lower-text";
        const b = document.createElement("b");
        b.textContent = String(title);
        text.appendChild(b);
        if (sub) {
          const s = document.createElement("span");
          s.textContent = String(sub);
          text.appendChild(s);
        }
        strap.append(bg, bar, text);
        root.appendChild(strap);
        const [x0, , , y1] = ctx.content;
        strap.style.left = `${Math.round(x0)}px`;
        strap.style.top = `${Math.round(y1 - strap.offsetHeight)}px`;
        const kids = Array.from(text.children) as HTMLElement[];
        hiddenUntil([strap, ...kids]);
        tl.set(strap, { autoAlpha: 1 }, at);
        tl.fromTo(bar, { scaleY: 0 }, { scaleY: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, at);
        tl.fromTo(bg, { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, at + 0.12);
        tl.fromTo(kids, { autoAlpha: 0, x: -16 }, { autoAlpha: 1, x: 0, duration: 0.4, ease: "power2.out", stagger: 0.08, immediateRender: false }, at + 0.3);
        const hold = num(opts.seconds, 4.5);
        let end: number | null = opts.keep ? null : opts.until !== undefined && Number.isFinite(Number(opts.until)) ? Number(opts.until) : at + hold;
        if (end !== null && end + 0.5 > ctx.duration - 0.2) end = null; // it would still be leaving at the cut
        if (end !== null) {
          tl.to(kids, { autoAlpha: 0, duration: 0.2, ease: "power1.in" }, end);
          tl.to(bg, { scaleX: 0, duration: 0.35, ease: "power3.in" }, end + 0.1);
          tl.to(bar, { scaleY: 0, duration: 0.2, ease: "power2.in" }, end + 0.35);
          tl.set(strap, { autoAlpha: 0 }, end + 0.55);
        }
        ctx.mark("lowerThird", [strap], at);
        return strap;
      },
    };
  },
};
