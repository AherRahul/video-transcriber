// Diagram grids (kit/grid.ts): the boxes of a system-design diagram on rows and columns, placed by the player,
// so a diagram is neat the first time instead of after rounds of "move this box left".
//
// Markup: a container the scene places with its CSS (left, top, width; a height, or the grid takes the room
// its rows need), holding the boxes with their cell:
//   <div class="d-grid" data-id="arch" data-cols="3" data-rows="2">
//     <div class="s-box" data-id="client" data-cell="1 1">Client</div>
//     <div class="s-box" data-id="api" data-cell="1 2">API</div>
//     <div class="p-card" data-id="db" data-cell="2 2" data-span="2">Database</div>
//   </div>
// data-cell="row col" counts from 1; data-span is how many columns a box takes (a wide layer). Any element
// works as a box: a sketch shape, a card, a pill, a person.
//
// What it does, before anything is drawn or measured (it runs after the icons and before the sketch look, so a
// sketch box is drawn at its final size):
//   - every box gets the same width and height (the widest and tallest one's), so a row reads as one row;
//     data-size="content" keeps each box's own size. A library shape (an x-draw with data-shape) is the
//     exception: it is sized as a shape first (excalidraw.ts sizeShapeHost: its label the size every shape's
//     label is) and keeps that size, since stretched to a card's box it would shrink to fit inside it;
//   - each box is centred in its cell, so boxes in a row share one centre line and boxes in a column share
//     one: fx.link between neighbours is a straight line, never squeezed round a corner;
//   - without a height, the grid takes its rows' height with data-gap-y between them (96 px by default);
//   - when the cells leave less than ARROW_ROOM between two boxes (too little for an arrow and its head) it
//     reports it, with the numbers, so the grid is widened or the labels shortened before anyone sees it.

import { sizeShapeHost } from "./excalidraw";
import type { KitCtx, KitModule } from "./types";

/** px an arrow needs between two boxes to read as an arrow (its line and its head) */
const ARROW_ROOM = 72;
const GAP_Y = 96;

type Cell = { el: HTMLElement; row: number; col: number; span: number };

function cellsOf(grid: HTMLElement, errors: string[], gid: string): Cell[] {
  const out: Cell[] = [];
  for (const el of Array.from(grid.children) as HTMLElement[]) {
    const spec = el.getAttribute("data-cell");
    if (!spec) continue;
    const [r, c] = spec.trim().split(/[\s,]+/).map((n) => Math.floor(Number(n)));
    if (!(r >= 1) || !(c >= 1)) {
      errors.push(`d-grid ${gid}: data-cell="${spec}" on ${el.getAttribute("data-id") || el.tagName.toLowerCase()} is not "row col" (both from 1)`);
      continue;
    }
    out.push({ el, row: r, col: c, span: Math.max(1, Math.floor(Number(el.getAttribute("data-span")) || 1)) });
  }
  return out;
}

export function layoutGrid(grid: HTMLElement, errors: string[], ctx?: KitCtx): void {
  const gid = grid.getAttribute("data-id") || "grid";
  const cells = cellsOf(grid, errors, gid);
  if (!cells.length) return;
  const cols = Math.max(Math.floor(Number(grid.dataset.cols) || 0), ...cells.map((c) => c.col + c.span - 1));
  const rows = Math.max(Math.floor(Number(grid.dataset.rows) || 0), ...cells.map((c) => c.row));
  if (getComputedStyle(grid).position === "static") grid.style.position = "relative";

  // each box's own size, measured where it will sit (absolutely placed, so it shrinks to its content)
  for (const { el } of cells) {
    el.style.position = "absolute";
    el.style.margin = "0";
    el.style.left = "0px";
    el.style.top = "0px";
  }
  // a library shape is sized as a shape and keeps its size; the other boxes are made one size
  const own = cells.map(({ el }) => !!ctx && sizeShapeHost(el, ctx));
  const sizes = cells.map(({ el }) => ({ w: el.offsetWidth, h: el.offsetHeight }));
  const same = (grid.dataset.size || "same") !== "content";
  const singles = cells.map((c, i) => (c.span === 1 && !own[i] ? sizes[i].w : 0));
  const boxW = Math.max(...singles, 1);
  const boxH = Math.max(...sizes.map((s, i) => (own[i] ? 0 : s.h)), 1);
  // the room every cell needs, shapes included: for the grid's own size and the arrows' room
  const roomW = Math.max(boxW, ...cells.map((c, i) => (c.span === 1 ? sizes[i].w : 0)));
  const roomH = Math.max(boxH, ...sizes.map((s) => s.h));

  const width = grid.clientWidth || cols * (roomW + ARROW_ROOM * 1.5);
  const cellW = width / cols;
  const gapY = Math.max(0, Number(grid.dataset.gapY) || GAP_Y);
  // a height this grid gave itself on an earlier pass (a scene can be built more than once) is not the scene's
  const auto = grid as HTMLElement & { __gridAutoHeight?: boolean };
  if (auto.__gridAutoHeight) grid.style.removeProperty("height");
  let height = grid.clientHeight;
  if (!(height > 0)) {
    // boxes are centred in equal cells, so the gap between two rows is a cell's height less a box's
    height = rows * (roomH + gapY);
    grid.style.height = `${Math.round(height)}px`;
    auto.__gridAutoHeight = true;
  }
  const cellH = height / rows;

  if (cols > 1 && cellW - roomW < ARROW_ROOM) {
    errors.push(
      `d-grid ${gid}: ${cols} columns of ${Math.round(cellW)} px leave ${Math.max(0, Math.round(cellW - roomW))} px between ${Math.round(roomW)} px boxes, too little for an arrow (needs ${ARROW_ROOM}): widen the grid to ${Math.ceil(cols * (roomW + ARROW_ROOM))} px, use fewer columns or shorter labels`,
    );
  }
  if (rows > 1 && cellH - roomH < ARROW_ROOM) {
    errors.push(
      `d-grid ${gid}: ${rows} rows of ${Math.round(cellH)} px leave ${Math.max(0, Math.round(cellH - roomH))} px between ${Math.round(roomH)} px boxes, too little for an arrow (needs ${ARROW_ROOM}): make the grid ${Math.ceil(rows * (roomH + ARROW_ROOM))} px tall or leave out its height`,
    );
  }
  const taken = new Map<string, string>();
  cells.forEach((c, i) => {
    const id = c.el.getAttribute("data-id") || c.el.tagName.toLowerCase();
    for (let k = 0; k < c.span; k++) {
      const key = `${c.row}:${c.col + k}`;
      const other = taken.get(key);
      if (other) errors.push(`d-grid ${gid}: ${id} and ${other} are both in row ${c.row}, column ${c.col + k}`);
      else taken.set(key, id);
    }
    const keep = own[i] || !same;
    const w = keep ? sizes[i].w : c.span === 1 ? boxW : boxW + (c.span - 1) * cellW;
    const h = keep ? sizes[i].h : boxH;
    if (!keep) {
      c.el.style.width = `${Math.round(w)}px`;
      c.el.style.height = `${Math.round(h)}px`;
      c.el.style.boxSizing = "border-box";
    }
    const cx = (c.col - 1 + c.span / 2) * cellW;
    const cy = (c.row - 0.5) * cellH;
    c.el.style.left = `${Math.round(cx - w / 2)}px`;
    c.el.style.top = `${Math.round(cy - h / 2)}px`;
  });
}

export const grid: KitModule = {
  name: "grid",
  css: `.d-grid { box-sizing: border-box; }`,
  prepare(ctx) {
    for (const g of Array.from(ctx.cam.querySelectorAll<HTMLElement>(".d-grid"))) layoutGrid(g, ctx.errors, ctx);
  },
};
