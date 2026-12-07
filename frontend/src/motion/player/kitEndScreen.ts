// The end screen for a kit with the large frame (the Zema Global kits): the same look as every other page of the
// video, in the kit's own colours, fonts, cards, highlighter and page border, instead of the classic dark end
// screen (paper.ts endScreen) that the other plain kits keep.
//
// Everything YouTube's end screen needs is there: two 16:9 boxes where its "Watch next" and "More from the series"
// video elements go, the round spot for its subscribe element, the like, share and subscribe ask, and the web
// address. Every colour is a kit token, so the navy kit gets the same screen in its own colours:
//   cards        the ui kit's ui-card (--surface, a --c-border hairline, its two-step shadow) and its parts
//                (ui-eyebrow, ui-title, ui-key)
//   brand        --accent: the play buttons, the Subscribe button, the subscribe spot's ring
//   highlight    the --c-marker band swept behind the last word of the thanks (fx.sweep), the ring drawn round
//                the subscribe spot in --c-lead
//   the web      the frame's own URL card: the globe in the accent, the address in the display face
// The page border is drawn at the stage's own size where the frame draws it on every other page (the frame itself
// is hidden on the end screen, which shows the logo large instead of in the corner).
//
// The layout is designed on a 1920 x 1080 page (1080 x 1920 for a tall video) and scaled to the stage, centred.

import { GLOBE, frameLayout, frameSpec } from "./frame";
import { iconTag } from "./paper";

type EndOpts = {
  wordmark: string;
  tagline: string;
  iconUrl: string | null;
  url: string;
  props: Record<string, unknown>;
  width: number;
  height: number;
  aspect: string;
  frame: unknown;
};

/** Does this kit get the end screen that matches its frame? The kits with the large frame (the Zema look) do. */
export const usesKitEndScreen = (frame: unknown) => frameSpec(frame).size === "large";

const KIT_END_CSS = `
.ke { position: absolute; inset: 0; color: var(--ink); font-family: var(--font-body); }
.ke-border { position: absolute; box-sizing: border-box; border-style: solid; border-color: color-mix(in srgb, var(--accent) 34%, transparent); }
.ke-page { position: absolute; transform-origin: 0 0; }
.ke-row { position: absolute; left: 0; right: 0; display: flex; justify-content: center; }
.ke .mo-icon { display: inline-flex; flex: none; }
.ke .mo-icon img, .ke .mo-icon svg { width: 100%; height: 100%; display: block; border-radius: 24%; }
.ke-logo { display: inline-flex; align-items: center; gap: 16px; height: 84px; padding: 0 32px 0 14px; box-sizing: border-box;
  background: var(--surface); border: 1px solid var(--ui-line); border-radius: 20px; box-shadow: var(--ui-shadow-2); }
.ke-logo .mo-icon { width: 58px; height: 58px; }
.ke-logo .word { font: 800 38px/1 var(--font-display); letter-spacing: -0.015em; white-space: nowrap; }
.ke .ui-eyebrow { font-size: 18px; letter-spacing: 0.22em; }
.ke .ui-eyebrow::before { width: 28px; height: 3px; margin-right: 12px; }
.ke-thanks { font-size: 84px; white-space: nowrap; }
.ke-thanks .ui-key { margin-left: 0.2em; } /* the highlighter band reaches past the word's left edge: keep a gap after the word before it */
.ke-video { position: absolute; box-sizing: border-box; padding: 18px 20px 20px; }
.ke-vhead { display: flex; align-items: center; gap: 14px; margin: 2px 0 16px; font: 700 26px/1 var(--font-display); color: var(--ink); }
.ke-vicon { width: 42px; height: 42px; border-radius: 12px; background: var(--ui-tint); color: var(--accent); display: inline-flex; align-items: center; justify-content: center; }
.ke-vicon svg { width: 20px; height: 20px; stroke: currentColor; fill: none; stroke-width: 2.4; stroke-linecap: round; stroke-linejoin: round; }
.ke-slot { position: relative; border-radius: var(--ui-r-sm); background: var(--ui-tint); border: 2px dashed color-mix(in srgb, var(--accent) 30%, transparent); }
.ke-play { position: absolute; left: 50%; top: 50%; width: 88px; height: 88px; margin: -44px 0 0 -44px; border-radius: 50%;
  background: var(--accent); box-shadow: 0 10px 26px color-mix(in srgb, var(--accent) 35%, transparent); }
.ke-play::after { content: ""; position: absolute; left: 35px; top: 27px; border-left: 28px solid var(--ui-on-accent); border-top: 17px solid transparent; border-bottom: 17px solid transparent; }
.ke-ask { position: absolute; }
.ke-btns { display: flex; gap: 14px; margin-top: 18px; }
.ke-btn { position: relative; height: 56px; display: inline-flex; align-items: center; gap: 10px; padding: 0 24px; box-sizing: border-box; border-radius: 28px;
  background: var(--surface); border: 1px solid var(--ui-line); box-shadow: var(--ui-shadow-1); font: 700 22px/1 var(--font-display); color: var(--ink); overflow: hidden; }
.ke-btn svg { width: 22px; height: 22px; stroke: currentColor; fill: none; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
.ke-btn.sub { background: var(--accent); border-color: var(--accent); color: var(--ui-on-accent); }
.ke-spot { position: absolute; width: 160px; height: 160px; box-sizing: border-box; border-radius: 50%; background: var(--surface);
  border: 6px solid var(--accent); box-shadow: var(--ui-shadow-3); display: flex; align-items: center; justify-content: center; }
.ke-spot .mo-icon { width: 88px; height: 88px; }
.ke-ring { position: absolute; overflow: visible; }
.ke-ring path { fill: none; stroke: var(--ui-lead); stroke-width: 5; stroke-linecap: round; }
.ke-sublabel { position: absolute; text-align: center; font: 800 18px/1 var(--font-body); letter-spacing: 0.24em; color: var(--muted); }
.ke-keep { position: absolute; display: flex; flex-direction: column; }
.ke-url { display: inline-flex; align-items: center; gap: 12px; height: 70px; margin-top: 16px; padding: 0 28px 0 22px; box-sizing: border-box;
  background: var(--surface); border: 1px solid var(--ui-line); border-radius: 18px; box-shadow: var(--ui-shadow-2);
  font: 800 38px/1 var(--font-display); letter-spacing: -0.01em; white-space: nowrap; }
.ke-url svg { flex: none; color: var(--accent); }
.ke-subline { margin-top: 14px; font: 500 22px/1.3 var(--font-body); color: var(--muted); }
`;

const ICONS = {
  play: `<svg viewBox="0 0 24 24"><polygon points="7 4 20 12 7 20 7 4"/></svg>`,
  more: `<svg viewBox="0 0 24 24"><line x1="3" y1="6" x2="17" y2="6"/><line x1="3" y1="12" x2="13" y2="12"/><line x1="3" y1="18" x2="13" y2="18"/><polygon points="17 10 22 14 17 18"/></svg>`,
  like: `<svg viewBox="0 0 24 24"><path d="M7 10v11H3V10h4zM7 10l4-8a3 3 0 0 1 3 3v4h6a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 18.6 21H7"/></svg>`,
  share: `<svg viewBox="0 0 24 24"><path d="M4 17v-1a7 7 0 0 1 7-7h9"/><polyline points="15 4 20 9 15 14"/></svg>`,
  bell: `<svg viewBox="0 0 24 24"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>`,
};

/** Where each part goes on the design page: the wide (1920 x 1080) and the tall (1080 x 1920) layouts. */
const LAYOUTS = {
  wide: {
    w: 1920, h: 1080,
    logo: 60, tagline: 172, thanks: 206,
    // the two video cards side by side: left edge, top, card width, slot size
    cards: [[248, 330], [992, 330]] as [number, number][], cardW: 680, slot: [640, 360],
    ask: [248, 836], spot: [880, 822], sublabel: 1012, keep: { right: 248, top: 836, align: "flex-end" },
  },
  tall: {
    w: 1080, h: 1920,
    logo: 110, tagline: 226, thanks: 262,
    cards: [[160, 392], [160, 932]] as [number, number][], cardW: 760, slot: [720, 405],
    ask: [160, 1478], spot: [760, 1468], sublabel: 1660, keep: { right: 160, top: 1722, align: "flex-end" },
  },
};

export function kitEndScreen(o: EndOpts): { css: string; markup: string; script: string } {
  const esc = (s: unknown) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const p = o.props || {};
  const L = o.height > o.width ? LAYOUTS.tall : LAYOUTS.wide;
  const s = Math.min(o.width / L.w, o.height / L.h);
  const left = (o.width - L.w * s) / 2;
  const top = (o.height - L.h * s) / 2;

  // the page border, as the frame draws it (frame.ts): a hairline in the accent, the margin outside it a mat
  const spec = frameSpec(o.frame);
  const F = frameLayout(spec, o.width, o.height, o.aspect);
  const mat = `color-mix(in srgb, var(--ink) 5%, var(--bg))`;
  const border = spec.border
    ? `<div class="ke-border" style="inset:${F.inset}px;border-width:${F.line}px;border-radius:${F.radius}px;box-shadow:0 0 0 ${F.inset + F.radius}px ${mat}"></div>`
    : "";

  // the last word of the thanks gets the highlighter
  const thanks = String(p.thanks || "Thanks for watching");
  const cut = thanks.lastIndexOf(" ");
  const thanksHtml = cut > 0
    ? `${esc(thanks.slice(0, cut))} <span class="ui-key" data-id="ke-key">${esc(thanks.slice(cut + 1))}</span>`
    : `<span class="ui-key" data-id="ke-key">${esc(thanks)}</span>`;

  const [sw, sh] = L.slot;
  const card = (id: string, [x, y]: [number, number], icon: string, label: string) =>
    `<div class="ui-card ke-video" style="left:${x}px;top:${y}px;width:${L.cardW}px" data-id="${id}">
      <div class="ke-vhead"><span class="ke-vicon">${icon}</span>${esc(label)}</div>
      <div class="ke-slot" style="width:${sw}px;height:${sh}px"><span class="ke-play"></span></div>
    </div>`;
  const [sx, sy] = L.spot;
  const r = 94; // the ring drawn round the 160 px subscribe spot
  const ring = `M ${80 - r} 80 a ${r} ${r} 0 1 0 ${2 * r} 0 a ${r} ${r} 0 1 0 ${-2 * r} 0`;

  const markup = `
  <div class="ke" data-id="end-screen">
    ${border}
    <div class="ke-page" style="left:${left.toFixed(1)}px;top:${top.toFixed(1)}px;width:${L.w}px;height:${L.h}px;transform:scale(${s.toFixed(5)})">
      <div class="ke-row" style="top:${L.logo}px"><div class="ke-logo" data-id="ke-logo">${iconTag(o.iconUrl)}<span class="word">${esc(o.wordmark)}</span></div></div>
      ${o.tagline ? `<div class="ke-row" style="top:${L.tagline}px"><div class="ui-eyebrow" data-id="ke-tagline">${esc(o.tagline)}</div></div>` : ""}
      <div class="ke-row" style="top:${L.thanks}px"><h2 class="ui-title ke-thanks" data-id="ke-thanks">${thanksHtml}</h2></div>
      ${card("ke-next", L.cards[0], ICONS.play, String(p.watchNext || "Watch next"))}
      ${card("ke-more", L.cards[1], ICONS.more, String(p.more || "More from the series"))}
      <div class="ke-ask" style="left:${L.ask[0]}px;top:${L.ask[1]}px" data-id="ke-ask">
        <div class="ui-eyebrow">${esc(p.helped || "If this helped")}</div>
        <div class="ke-btns">
          <span class="ke-btn">${ICONS.like}Like</span>
          <span class="ke-btn">${ICONS.share}Share</span>
          <span class="ke-btn sub" data-id="ke-subbtn">${ICONS.bell}Subscribe</span>
        </div>
      </div>
      <div class="ke-spot" style="left:${sx}px;top:${sy}px" data-id="ke-subscribe">${iconTag(o.iconUrl)}</div>
      <svg class="ke-ring" style="left:${sx}px;top:${sy}px;width:160px;height:160px" viewBox="0 0 160 160" data-id="ke-ring"><path d="${ring}"/></svg>
      <div class="ke-sublabel" style="left:${sx - 40}px;width:240px;top:${L.sublabel}px" data-id="ke-sublabel">${esc(p.subscribe || "SUBSCRIBE")}</div>
      <div class="ke-keep" style="right:${L.keep.right}px;top:${L.keep.top}px;align-items:${L.keep.align}" data-id="ke-keep">
        <div class="ui-eyebrow">${esc(p.keep || "Keep learning")}</div>
        ${o.url ? `<div class="ke-url" data-id="ke-url">${GLOBE(32)}<span>${esc(o.url)}</span></div>` : ""}
        <div class="ke-subline">${esc(p.subline || "The full course, with practice and mock interviews")}</div>
      </div>
    </div>
  </div>`;

  // in step with the closing words: the logo, the thanks with its highlighter, the two video cards, the ask,
  // the subscribe spot with its ring drawn round it, the web address, and a glint across Subscribe
  const script = `
    const T = cue(0);
    fx.pop($('ke-logo'), T);
    const tagline = root.querySelector('[data-id="ke-tagline"]');
    if (tagline) fx.rise(tagline, T + 0.2);
    fx.rise($('ke-thanks'), T + 0.3);
    fx.sweep($('ke-key'), T + 0.9);
    fx.blurIn([$('ke-next'), $('ke-more')], T + 0.7, { stagger: 0.15 });
    fx.rise($('ke-ask'), T + 1.3);
    fx.pop($('ke-subscribe'), T + 1.45);
    fx.draw($('ke-ring').querySelector('path'), T + 1.75, 0.7);
    fx.rise([$('ke-sublabel'), $('ke-keep')], T + 1.6);
    fx.shine($('ke-subbtn'), T + 2.5);`;

  return { css: KIT_END_CSS, markup, script };
}
