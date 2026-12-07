// The frame over every page in the kits that aren't the paper look: the brand's logo on the left and its web
// address on the right, and, when the kit asks for it, a border round the page. The paper look has its own
// frame (paper.ts buildChrome); this one returns the same Chrome so the runtime, the thumbnail and the end
// screen treat both alike.
//
// The kit's frame setting (store.normalize_frame) picks the look:
//   compact (the default)  small pills in the kit's own colours (its ink on a see-through pill of its
//                          background) in the stage's margin, outside the safe area, so they read over a black
//                          page, a white screenshot or a photo alike
//   large                  white cards at the paper look's size (its logo card is 226 x 52 on a 1600 stage:
//                          64 px tall here on a 1080 short side), aligned with the safe area's edges; the safe
//                          area moves clear of them (frameBand), so scenes never run under the logo
//   position               bottom (the default) or top; a 9:16 video always has it at the top, where the
//                          platform's buttons don't cover it
//   border                 a hairline in the accent round the page, inset from the edge, with the margin
//                          outside it tinted like a mat round a print

import { iconTag, type Chrome } from "./paper";

export type FrameSpec = { position: "bottom" | "top"; size: "compact" | "large"; border: boolean };

const DEFAULT_FRAME: FrameSpec = { position: "bottom", size: "compact", border: false };

/** The kit's frame setting, every field checked (a kit saved before the setting existed has none). */
export function frameSpec(raw: unknown): FrameSpec {
  const f = (raw && typeof raw === "object" ? raw : {}) as Partial<FrameSpec>;
  return {
    position: f.position === "top" ? "top" : DEFAULT_FRAME.position,
    size: f.size === "large" ? "large" : DEFAULT_FRAME.size,
    border: !!f.border,
  };
}

/** The frame's measurements on this stage (px). All scale with the stage's short side (1080 = 1). */
export function frameLayout(spec: FrameSpec, width: number, height: number, aspect: string) {
  const k = Math.min(width, height) / 1080;
  const tall = aspect === "9:16"; // the platform's buttons cover the bottom of a short: the frame goes on top
  const top = tall || spec.position === "top";
  const large = spec.size === "large";
  const h = Math.round((large ? 64 : 36) * k); // a card's (or a pill's) height
  // from the stage's edge to the card: large cards sit inside the border; compact pills in the margin
  const offset = Math.round((large ? 36 : tall ? 40 : 14) * k);
  return {
    k,
    top,
    large,
    h,
    offset,
    /** how far from the stage's top (or bottom) edge the scenes keep clear: past the cards and a gap */
    band: large ? offset + h + Math.round(30 * k) : 0,
    /** the border: its inset from the stage's edge, its width and its corner radius */
    inset: Math.round(18 * k),
    line: Math.max(1, Math.round(2 * k)),
    radius: Math.round(28 * k),
  };
}

/** The frame's look. Sizes are set per stage in buildPlainChrome (they scale with the stage's short side). */
const PLAIN_FRAME_CSS = `
#chrome { position: absolute; inset: 0; pointer-events: none; z-index: 5; }
#chrome .f-pill { position: absolute; display: inline-flex; align-items: center; box-sizing: border-box; white-space: nowrap;
  color: var(--ink); background: color-mix(in srgb, var(--bg) 74%, transparent); border: 1px solid color-mix(in srgb, var(--ink) 16%, transparent); }
#chrome .f-logo .mo-icon { display: inline-flex; flex: none; }
#chrome .f-logo .mo-icon img, #chrome .f-logo .mo-icon svg { width: 100%; height: 100%; display: block; }
#chrome .f-word { font-family: var(--font-body); font-weight: 800; letter-spacing: -0.2px; }
#chrome .f-url { font-family: var(--font-body); font-weight: 700; letter-spacing: 0.3px; }
/* large: white cards with a hairline edge and a soft two-step shadow, the wordmark in the display face */
#chrome .f-card { position: absolute; display: inline-flex; align-items: center; box-sizing: border-box; white-space: nowrap;
  color: var(--ink); background: var(--surface);
  border: 1px solid var(--c-border, color-mix(in srgb, var(--ink) 12%, transparent));
  box-shadow: 0 1px 2px rgba(10, 22, 51, 0.08), 0 10px 26px rgba(10, 22, 51, 0.10); }
#chrome .f-card .mo-icon { overflow: hidden; }
#chrome .f-card .f-word { font-family: var(--font-display); font-weight: 800; letter-spacing: -0.015em; }
#chrome .f-card.f-url { font-family: var(--font-display); font-weight: 700; letter-spacing: 0; }
#chrome .f-card.f-url svg { flex: none; color: var(--accent); }
/* the page border: a hairline in the accent, inset from the edge; the mat outside it is a shade off the page */
#chrome .f-border { position: absolute; box-sizing: border-box; border-style: solid;
  border-color: color-mix(in srgb, var(--accent) 34%, transparent); }
`;

/** A small globe before the web address on the large card (drawn in the accent); the kit end screen uses it too. */
export const GLOBE = (s: number) =>
  `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true">` +
  `<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19"/><path d="M12 2.5c2.6 2.6 3.9 5.8 3.9 9.5s-1.3 6.9-3.9 9.5c-2.6-2.6-3.9-5.8-3.9-9.5s1.3-6.9 3.9-9.5z"/></svg>`;

/** The frame for a kit that isn't paper. Draws nothing for a part it has nothing for: the logo needs the kit's
 *  icon or logo (a kit without one shows no logo, so the kits that never had a frame stay as they were), and
 *  the web address needs the kit's url. Returns null when nothing shows (no logo, no url, no border). */
export function buildPlainChrome(
  stage: HTMLElement,
  opts: {
    width: number;
    height: number;
    aspect: string;
    wordmark: string;
    iconUrl: string | null;
    logoUrl: string | null;
    url: string;
    showLogo: boolean;
    frame?: unknown;
    /** the safe area's left and right edges (px from the stage's sides): large cards line up with them */
    edges?: { left: number; right: number };
  },
): Chrome | null {
  stage.querySelector("#chrome")?.remove();
  stage.querySelector("#chrome-css")?.remove();
  const spec = frameSpec(opts.frame);
  const logo = opts.showLogo && !!(opts.iconUrl || opts.logoUrl);
  if (!logo && !opts.url && !spec.border) return null;
  const style = document.createElement("style");
  style.id = "chrome-css";
  style.textContent = PLAIN_FRAME_CSS;
  stage.appendChild(style);
  const root = document.createElement("div");
  root.id = "chrome";
  const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  const L = frameLayout(spec, opts.width, opts.height, opts.aspect);
  const { k, h } = L;
  const px = (n: number) => `${Math.round(n * k)}px`;
  const place = L.top ? `top:${L.offset}px;` : `bottom:${L.offset}px;`;
  let html = "";

  if (spec.border) {
    // the mat: a spread shadow outside the rounded border fills the margin up to the stage's edge
    const mat = `color-mix(in srgb, var(--ink) 5%, var(--bg))`;
    html += `<div class="f-border" style="inset:${L.inset}px;border-width:${L.line}px;border-radius:${L.radius}px;box-shadow:0 0 0 ${L.inset + L.radius}px ${mat}"></div>`;
  }

  if (L.large) {
    const left = opts.edges?.left ?? Math.round(0.05 * opts.width);
    const right = opts.edges?.right ?? Math.round(0.05 * opts.width);
    const card = `height:${h}px;border-radius:${px(16)};${place}`;
    if (logo) {
      // the square icon and the wordmark (as the paper look's logo card), or the kit's wide logo image
      const icon = h - Math.round(20 * k);
      const inner = opts.iconUrl
        ? `${iconTag(opts.iconUrl).replace('class="mo-icon"', `class="mo-icon" style="width:${icon}px;height:${icon}px;border-radius:${px(10)}"`)}<span class="f-word" style="font-size:${px(30)}">${esc(opts.wordmark)}</span>`
        : `<img src="${esc(opts.logoUrl!)}" alt="" style="height:${h - Math.round(24 * k)}px;width:auto;display:block">`;
      const pad = opts.iconUrl ? `0 ${px(24)} 0 ${px(10)}` : `0 ${px(20)}`;
      html += `<div class="f-card f-logo" style="${card}left:${left}px;gap:${px(12)};padding:${pad}">${inner}</div>`;
    }
    if (opts.url) {
      html += `<div class="f-card f-url" style="${card}right:${right}px;gap:${px(10)};padding:0 ${px(22)} 0 ${px(18)};font-size:${px(26)}">${GLOBE(Math.round(26 * k))}<span>${esc(opts.url)}</span></div>`;
    }
  } else {
    // compact: 36 px pills on a 1080 px short side, in the margin
    const edge = Math.round(28 * k);
    const pill = `height:${h}px;border-radius:${Math.round(h / 2)}px;${place}`;
    if (logo) {
      const inner = opts.iconUrl
        ? `${iconTag(opts.iconUrl).replace('class="mo-icon"', `class="mo-icon" style="width:${h - Math.round(8 * k)}px;height:${h - Math.round(8 * k)}px"`)}<span class="f-word" style="font-size:${px(19)}">${esc(opts.wordmark)}</span>`
        : `<img src="${esc(opts.logoUrl!)}" alt="" style="height:${h - Math.round(10 * k)}px;width:auto;display:block">`;
      html += `<div class="f-pill f-logo" style="${pill}left:${edge}px;gap:${px(8)};padding:0 ${px(14)} 0 ${px(4)}">${inner}</div>`;
    }
    if (opts.url) html += `<div class="f-pill f-url" style="${pill}right:${edge}px;padding:0 ${px(14)};font-size:${px(18)}">${esc(opts.url)}</div>`;
  }
  root.innerHTML = html;
  stage.appendChild(root);

  // the paper frame's title and part tag have no place here: hidden stand-ins keep the Chrome shape
  const title = document.createElement("div");
  const part = document.createElement("div");
  return {
    root,
    title,
    part,
    setPart() {},
    setVisible(on: boolean) {
      root.style.display = on ? "block" : "none";
    },
    setBare(on: boolean) {
      // a thumbnail is a picture of its own: no logo, web address or border on it
      for (const el of Array.from(root.children) as HTMLElement[]) el.style.visibility = on ? "hidden" : "";
    },
  };
}

/**
 * How far the scenes keep from the frame: the safe area's top (or bottom) grows past large cards. A compact
 * frame sits in the margin outside the safe area already, and a frame that shows nothing takes no room.
 */
export function frameBand(
  brand: { frame?: unknown; iconUrl?: string | null; logoUrl?: string | null; endCard?: { url?: string } | null; showLogo?: boolean; showUrl?: boolean },
  width: number,
  height: number,
  aspect: string,
): { top: number; bottom: number } {
  const spec = frameSpec(brand.frame);
  const shows = (brand.showLogo !== false && !!(brand.iconUrl || brand.logoUrl)) || (brand.showUrl !== false && !!brand.endCard?.url);
  if (spec.size !== "large" || !shows) return { top: 0, bottom: 0 };
  const L = frameLayout(spec, width, height, aspect);
  return L.top ? { top: L.band, bottom: 0 } : { top: 0, bottom: L.band };
}
