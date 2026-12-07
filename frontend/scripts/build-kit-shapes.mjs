/**
 * build-kit-shapes - packs public Excalidraw libraries into one catalogue of ready-drawn shapes, shapes/shapes.json:
 * a relational DB, a cache, a load balancer, a message queue, C4 boxes, flowchart symbols, IT icons and the rest,
 * each as the Excalidraw elements its library draws it with.
 *
 *   node scripts/build-kit-shapes.mjs [--from <folder>] [more output folders...]
 *
 * The libraries come from github.com/excalidraw/excalidraw-libraries (MIT licence, LICENSE.txt here), read at one
 * pinned commit so a rebuild gives the same file. Without --from they are downloaded from that commit; with it they
 * are read from <folder>/<author>_<name>.excalidrawlib (the same files, saved by hand). The catalogue goes to
 * public/assets/motion/kit/shapes (the Motion player draws a shape by id: <div class="x-draw" data-shape="cache">)
 * and to every other folder named (AlgoInsight's client/public/film-art/excalidraw-shapes, where the Film Studio's
 * Add panel lists them).
 *
 * WHAT IS DONE TO EACH ITEM
 *   - Old (version 1) elements are brought up to today's format the way Excalidraw's own restore() does it: the
 *     old freehand type "draw" is a line, strokeSharpness "round" becomes roundness (adaptive on a rectangle,
 *     proportional on anything else), a text without a line height gets the one its height shows.
 *   - Words that are not the shape's own are left out: the lorem-ipsum filler on the phone and browser mock-ups
 *     (3 px, unreadable anyway) and the coloured G-o-o-g-l-e letters in a browser's address bar (a trademark
 *     look-alike; logos come only from the logo library).
 *   - The hand-drawn geometry is made exact (tidy, below): nearly level lines levelled, nearly round ellipses
 *     made circles, edges that nearly line up snapped into line, words centred on what they belong to, captions
 *     kept clear of the drawing, unreadable micro-text left out. The flowchart symbols, drawn freehand in their
 *     library, are drawn again as exact figures on one grid (flowShape), keeping the library's colours.
 *   - The elements are moved so the shape starts at (0, 0), their ids shortened to e1, e2, ... (groups g1, g2,
 *     ...; bindings and labels follow), numbers rounded to 2 places, and only the fields a renderer reads kept.
 *   - Each shape gets an id, a name, a group, search words, its size, its words in reading order and the one
 *     that is its label (the words that match its name, else the largest), so a scene can say what it shows.
 * Items that are a brand's logo (the Kafka and GraphQL drawings) or a legend sheet (C4's "C4 elements") are not
 * taken.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = join(FRONTEND, "public", "assets", "motion", "kit", "shapes");
const COMMIT = "297a349eaff859e678f78d4dbc8e68df5fce42e5"; // excalidraw-libraries main, 2026-09-03
const RAW = `https://raw.githubusercontent.com/excalidraw/excalidraw-libraries/${COMMIT}/`;
const BLOB = `https://github.com/excalidraw/excalidraw-libraries/blob/${COMMIT}/libraries/`;

const args = process.argv.slice(2);
let from = null;
const outs = [OUT];
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--from") from = args[++i];
  else outs.push(args[i]);
}

// ── the libraries and what is taken from each, in the library's own order (null: left out) ──

const SD = "System design";
const BLOCKS = "Ready-made blocks";
const C4 = "C4 model";
const FLOW = "Flowchart";
const IT = "IT icons";
const BPMN = "BPMN";
const GROUPS = [SD, BLOCKS, C4, FLOW, IT, BPMN];

/** [id, name, group, search words] for each item of a library, in the file's order. */
const SOURCES = [
  {
    id: "rohanp", path: "rohanp/system-design", name: "System Design Components", author: "Rohan Pithadiya",
    items: [
      ["box", "Box", SD, "square rectangle node blank"],
      ["application-server", "Application server", SD, "app server backend service api host"],
      ["multi-instance-server", "Multi-instance server", SD, "servers replicas instances cluster scale out horizontal"],
      ["server-bar", "Server (bar)", SD, "server backend host service"],
      ["multi-instance-bar", "Multi-instance (bar)", SD, "servers replicas instances cluster"],
      ["cylinder", "Cylinder", SD, "database storage disk blank"],
      ["relational-db", "Relational DB", SD, "database sql postgres mysql rdbms tables"],
      ["object-storage", "Object storage", SD, "blob files s3 bucket images media"],
      ["cold-storage", "Cold storage", SD, "archive backup glacier frozen"],
      ["document-db", "Document DB", SD, "database nosql mongodb json documents"],
      ["columnar-db", "Columnar DB", SD, "database column store analytics warehouse cassandra"],
      ["graph-db", "Graph DB", SD, "database graph nodes edges neo4j relationships"],
      ["stack-storage", "Stack storage", SD, "storage stack layers disks"],
      ["cache", "Cache", SD, "cache key value redis memcached memory"],
      ["auth-iam", "Auth & IAM", SD, "authentication authorization identity login security lock"],
      ["dns", "DNS", SD, "domain name lookup resolve ip address"],
      ["load-balancer", "Load balancer", SD, "lb balancing traffic split distribute"],
      ["message-queue", "Message queue", SD, "queue messages kafka sqs rabbitmq broker async"],
      ["pipeline", "Pipeline", SD, "pipe stream data flow etl"],
      ["cloud", "Cloud", SD, "cloud internet network"],
      ["cdn", "CDN", SD, "content delivery network edge cache static"],
      ["archive", "Archive", SD, "archive backup boxes storage"],
      ["mobile-app", "Mobile app", SD, "phone client app ios android"],
      ["web-app", "Web application", SD, "browser website client web page"],
    ],
  },
  {
    id: "youritjang", path: "youritjang/software-architecture", name: "Software Architecture", author: "Youri Tjang",
    items: [
      ["service-hexagon", "Service (hexagon)", SD, "microservice service hexagonal component"],
      ["database-stack", "Database (stack)", SD, "database storage disks"],
      ["layers", "Layers", SD, "layers stack tiers levels"],
      ["queue-tube", "Queue (tube)", SD, "queue event bus stream topic pipe"],
      ["document-page", "Document", SD, "document file page text"],
      ["browser", "Browser", SD, "browser website web client globe internet"],
      ["phone", "Phone", SD, "mobile phone client device app"],
    ],
  },
  {
    id: "niknm", path: "niknm/systemdesignicons", name: "System Design Icons", author: "niknm",
    items: [
      ["mapreduce", "MapReduce", SD, "map reduce batch processing hadoop spark steps"],
      ["service-cluster", "Service cluster", SD, "service instances cluster replicas pods"],
      ["cache-layer", "Cache layer", SD, "cache layer redis tier"],
    ],
  },
  {
    id: "pratheeshpm", path: "pratheeshpm/basic-system-design", name: "Basic system design", author: "pratheeshpm",
    items: [
      ["block-media-service", "Media service + CDN", BLOCKS, "media upload object storage cdn images video"],
      ["block-notification-service", "Notification service", BLOCKS, "notifications push fcm apns queue workers"],
      ["block-api-gateway", "API gateway", BLOCKS, "api gateway clients routing"],
      ["block-analytics", "Analytics service", BLOCKS, "analytics spark load balancer cache database"],
      ["block-db-replicas", "Database + replicas", BLOCKS, "database primary replica replication read replicas"],
      ["block-search-service", "Search service", BLOCKS, "search elasticsearch index cache replicas"],
      ["block-lb-db-replicas", "Load balancer + DB replicas", BLOCKS, "load balancer database replicas"],
    ],
  },
  {
    id: "c4", path: "dmitry-burnyshev/c4-architecture", name: "C4 Architecture", author: "Dmitry Burnyshev",
    items: [
      null, // "C4 elements": the library's legend sheet, every item below at once
      ["c4-person", "Person (C4)", C4, "user actor person customer"],
      ["c4-web-app", "Web app (C4)", C4, "container web application"],
      ["c4-mobile-app", "Mobile app (C4)", C4, "container mobile application"],
      ["c4-component", "Component (C4)", C4, "component module"],
      ["c4-system", "System (C4)", C4, "software system"],
      ["c4-existing-system", "Existing system (C4)", C4, "external software system legacy"],
      ["c4-database", "Database (C4)", C4, "container database store"],
      ["c4-boundary", "Boundary (C4)", C4, "group enterprise boundary container"],
      ["c4-relation", "Relation (C4)", C4, "relation arrow uses dependency"],
    ],
  },
  {
    id: "flow", path: "finfin/flow-chart-symbols", name: "Flow Chart Symbols", author: "Fin",
    items: [
      ["flow-off-page", "Off-page connector", FLOW, "flowchart connector page"],
      ["flow-connector", "Connector", FLOW, "flowchart connector circle"],
      ["flow-delay", "Delay", FLOW, "flowchart delay wait"],
      ["flow-preparation", "Preparation", FLOW, "flowchart preparation initialization setup hexagon"],
      ["flow-database", "Database", FLOW, "flowchart database storage"],
      ["flow-or", "Or", FLOW, "flowchart or logic"],
      ["flow-and", "And", FLOW, "flowchart and logic"],
      ["flow-input-output", "Input / output", FLOW, "flowchart input output data parallelogram"],
      ["flow-predefined", "Predefined process", FLOW, "flowchart predefined process subroutine function"],
      ["flow-manual-input", "Manual input", FLOW, "flowchart manual input user"],
      ["flow-documents", "Multiple documents", FLOW, "flowchart documents files"],
      ["flow-document", "Document", FLOW, "flowchart document file"],
      ["flow-decision", "Decision", FLOW, "flowchart decision diamond if condition"],
      ["flow-process", "Process", FLOW, "flowchart process step action"],
      ["flow-start-end", "Start / end", FLOW, "flowchart start end terminal begin stop"],
    ],
  },
  {
    id: "it", path: "mateuszbaransanok/it-icons", name: "IT icons", author: "Mateusz Baran",
    items: [
      ["it-document", "Document", IT, "document file text"],
      ["it-image", "Image", IT, "image picture photo"],
      ["it-folder", "Folder", IT, "folder directory files"],
      ["it-email", "Email", IT, "email mail message envelope"],
      ["it-sound", "Sound", IT, "sound audio music"],
      ["it-video", "Video", IT, "video film movie"],
      ["it-microphone", "Microphone", IT, "microphone voice audio record"],
      ["it-camera", "Camera", IT, "camera photo"],
      ["it-speaker", "Speaker", IT, "speaker audio sound"],
      ["it-model", "Model", IT, "model cube 3d object"],
      ["it-network", "Network", IT, "network topology switch"],
      ["it-internet", "Internet", IT, "internet web globe world"],
      ["it-user", "User", IT, "user person account"],
      ["it-home", "Home", IT, "home house"],
      ["it-pie-chart", "Pie chart", IT, "pie chart share percent"],
      ["it-bar-chart", "Bar chart", IT, "bar chart metrics graph"],
      ["it-firewall", "Firewall", IT, "firewall security wall"],
      ["it-cloud", "Cloud", IT, "cloud"],
      ["it-database", "Database", IT, "database storage"],
      ["it-drive", "Drive", IT, "drive disk storage"],
      ["it-server", "Server", IT, "server host machine"],
      ["it-host", "Host", IT, "host server rack machine"],
      ["it-device", "Device", IT, "device computer laptop"],
      ["it-printer", "Printer", IT, "printer print"],
      ["it-settings", "Settings", IT, "settings gear config"],
      ["it-key", "Key", IT, "key secret password api key"],
      ["it-yes", "Yes", IT, "yes ok tick check success"],
      ["it-no", "No", IT, "no cross fail error"],
      ["bpmn-event", "Event", BPMN, "bpmn event circle"],
      ["bpmn-message", "Message event", BPMN, "bpmn message event envelope"],
      ["bpmn-timer", "Timer event", BPMN, "bpmn timer clock event"],
      ["bpmn-conditional", "Conditional event", BPMN, "bpmn conditional rule event"],
      ["bpmn-link", "Link event", BPMN, "bpmn link event"],
      ["bpmn-signal", "Signal event", BPMN, "bpmn signal triangle event"],
      ["bpmn-error", "Error event", BPMN, "bpmn error event"],
      ["bpmn-escalation", "Escalation event", BPMN, "bpmn escalation event"],
      ["bpmn-compensation", "Compensation event", BPMN, "bpmn compensation rewind event"],
      ["bpmn-cancel", "Cancel event", BPMN, "bpmn cancel event cross"],
      ["bpmn-multiple", "Multiple event", BPMN, "bpmn multiple event pentagon"],
      ["bpmn-parallel-multiple", "Parallel multiple event", BPMN, "bpmn parallel multiple event plus"],
      ["bpmn-gateway", "Gateway", BPMN, "bpmn gateway diamond decision"],
      ["bpmn-exclusive-gateway", "Exclusive gateway", BPMN, "bpmn exclusive gateway xor"],
      ["bpmn-inclusive-gateway", "Inclusive gateway", BPMN, "bpmn inclusive gateway or"],
      ["bpmn-parallel-gateway", "Parallel gateway", BPMN, "bpmn parallel gateway and fork join"],
      ["bpmn-comment", "Comment", BPMN, "bpmn comment annotation note"],
      ["bpmn-block", "Block", BPMN, "bpmn block frame area"],
      ["bpmn-lifeline", "Lifeline", BPMN, "bpmn lifeline sequence task lane"],
      ["bpmn-pool", "Pool", BPMN, "bpmn pool lane swimlane"],
    ],
  },
  {
    id: "data", path: "kvchitrapu/data-sources", name: "Data sources", author: "Kishore",
    items: [
      null, // GraphQL: a brand's logo
      null, // Kafka: a brand's logo
      null, // "Data sources": a sheet of every item, logos included
      ["it-usb", "USB", IT, "usb stick drive device"],
      ["it-email-at", "Email (@)", IT, "email at sign address"],
      ["it-ftp", "FTP", IT, "ftp file transfer"],
    ],
  },
];

// ── reading the libraries ──

async function readLibrary(path) {
  const file = path.replace("/", "_") + ".excalidrawlib";
  if (from) return JSON.parse(readFileSync(join(from, file), "utf8"));
  const res = await fetch(`${RAW}libraries/${path}.excalidrawlib`);
  if (!res.ok) throw new Error(`${path}: ${res.status} ${res.statusText}`);
  return res.json();
}

/** A library's items as element lists: version 2 has {elements}, version 1 a plain list per item. */
const itemsOf = (lib) => (lib.libraryItems ?? lib.library ?? []).map((it) => (Array.isArray(it) ? it : it.elements ?? []));

// ── one item into a shape ──

const r2 = (n) => Math.round(n * 100) / 100;
const GOOGLE = new Set(["#228be6", "#d9480f", "#fab005", "#5c940d"]);
/** Words that are not the shape's own: lorem-ipsum filler, and the coloured letters of a search engine's logo. */
const filler = (e) =>
  e.type === "text" && (/lorem ipsum/i.test(e.text ?? "") || (/^[Gogle]$/.test(e.text ?? "") && GOOGLE.has(String(e.strokeColor).toLowerCase())));

/** An element's box on the page, turned with it (as the Motion renderer's boxOf). */
function boxOf(e) {
  let lx = 0, ly = 0, w = Math.abs(e.width || 0), h = Math.abs(e.height || 0);
  const pts = e.points ?? [];
  if (["line", "arrow", "freedraw"].includes(e.type) && pts.length) {
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    lx = Math.min(...xs); ly = Math.min(...ys);
    w = Math.max(...xs) - lx; h = Math.max(...ys) - ly;
  }
  const x0 = e.x + lx, y0 = e.y + ly, a = Number(e.angle) || 0;
  if (!a) return [x0, y0, x0 + w, y0 + h];
  const cx = x0 + w / 2, cy = y0 + h / 2;
  const c = [[x0, y0], [x0 + w, y0], [x0 + w, y0 + h], [x0, y0 + h]].map(([x, y]) => [
    (x - cx) * Math.cos(a) - (y - cy) * Math.sin(a) + cx,
    (x - cx) * Math.sin(a) + (y - cy) * Math.cos(a) + cy,
  ]);
  return [Math.min(...c.map((p) => p[0])), Math.min(...c.map((p) => p[1])), Math.max(...c.map((p) => p[0])), Math.max(...c.map((p) => p[1]))];
}

/** Excalidraw's restore() for the fields a renderer reads, with short ids and the shape moved to (0, 0). */
function restore(raw, dx, dy, idOf, groupOf) {
  const type = raw.type === "draw" ? "line" : raw.type; // the old freehand tool drew rough lines
  const e = {
    id: idOf(raw.id), type,
    x: r2(raw.x - dx), y: r2(raw.y - dy), width: r2(raw.width || 0), height: r2(raw.height || 0),
    angle: r2(Number(raw.angle) || 0),
    strokeColor: raw.strokeColor ?? "#1e1e1e",
    backgroundColor: raw.backgroundColor ?? "transparent",
    fillStyle: raw.fillStyle ?? "hachure",
    strokeWidth: raw.strokeWidth ?? 1,
    strokeStyle: raw.strokeStyle ?? "solid",
    roughness: raw.roughness ?? 1,
    opacity: raw.opacity ?? 100,
    seed: raw.seed,
  };
  if (raw.groupIds?.length) e.groupIds = raw.groupIds.map(groupOf);
  const round = raw.roundness ? raw.roundness : raw.strokeSharpness === "round" ? { type: ["rectangle", "image"].includes(type) ? 3 : 2 } : null;
  if (round) e.roundness = round;
  if (["line", "arrow", "freedraw"].includes(type)) {
    e.points = (raw.points ?? []).map(([x, y]) => [r2(x), r2(y)]);
    if (type === "freedraw") {
      if (raw.pressures?.length) e.pressures = raw.pressures.map(r2);
      e.simulatePressure = raw.simulatePressure ?? !raw.pressures?.length;
    } else {
      // an arrow saved before the heads could change has its end head
      const end = raw.endArrowhead === undefined ? (type === "arrow" ? "arrow" : null) : raw.endArrowhead;
      if (raw.startArrowhead) e.startArrowhead = raw.startArrowhead;
      if (end) e.endArrowhead = end;
      if (raw.elbowed) e.elbowed = true;
      if (raw.startBinding?.elementId) e.startBinding = { elementId: idOf(raw.startBinding.elementId) };
      if (raw.endBinding?.elementId) e.endBinding = { elementId: idOf(raw.endBinding.elementId) };
    }
  }
  if (type === "text") {
    const text = String(raw.text ?? "");
    const lines = Math.max(1, text.split("\n").length);
    const size = raw.fontSize || 20;
    e.text = text;
    e.fontSize = r2(size);
    e.fontFamily = raw.fontFamily ?? 1;
    e.textAlign = raw.textAlign ?? "left";
    e.verticalAlign = raw.verticalAlign ?? "top";
    // an old text has no line height: the one its own height shows (as restore's detectLineHeight)
    e.lineHeight = r2(raw.lineHeight || (raw.height ? raw.height / lines / size : 1.25));
    if (raw.containerId) e.containerId = idOf(raw.containerId);
  }
  return e;
}

// ── making the hand-drawn geometry exact ──
//
// The libraries were drawn by hand in Excalidraw: lines a few degrees off level, edges that nearly line up, circles
// a little oval, labels placed by eye. The kit's clean look draws every point exactly, so all of it shows. tidy()
// makes each shape what it was meant to be, moving nothing more than a few units and only where the intent is clear:
//   - a tilt within 3 degrees is level; an ellipse within 8 percent of round is a circle
//   - a straight line's segments within 5 degrees of level or upright are made so; a polygon whose ends nearly
//     meet is closed
//   - edges that nearly line up (boxes' sides, straight lines' points) are snapped onto one line: columns and rows
//   - words near a box's middle (or a caption near the drawing's middle) are centred on it exactly, a box's own
//     label in its middle both ways
//   - a caption under the drawing keeps a gap of at least a third of its size
//   - micro-text (a 6 px "Key" inside a cache whose label is 22) is left out: it can't be read at any size
//   - words laid out with runs of spaces (DNS's "www     127.0.0.1", spaced round an arrow in the hand font) become
//     separate words at the same places, so a different font can't run them into the arrow
// The flowchart symbols are drawn again instead (flowShape): each is a standard geometric figure.

const TAN5 = Math.tan((5 * Math.PI) / 180);
const isLine = (e) => e.type === "line" || e.type === "arrow";
/** A straight-segment line (a curved one goes through its points and is left as drawn). */
const straightLine = (e) => isLine(e) && !e.roundness;
const closedLine = (e) => isLine(e) && e.points.length > 2 && Math.hypot(e.points[0][0] - e.points.at(-1)[0], e.points[0][1] - e.points.at(-1)[1]) < 0.5;

/** A line's points made relative to its first point again, and its box worked out from them. */
function normLine(e) {
  const [ox, oy] = e.points[0];
  if (ox || oy) {
    e.x = r2(e.x + ox);
    e.y = r2(e.y + oy);
    e.points = e.points.map(([x, y]) => [r2(x - ox), r2(y - oy)]);
  }
  const xs = e.points.map((p) => p[0]), ys = e.points.map((p) => p[1]);
  e.width = r2(Math.max(...xs) - Math.min(...xs));
  e.height = r2(Math.max(...ys) - Math.min(...ys));
}

function straighten(e, tol) {
  const p = e.points.map((q) => [...q]);
  for (let i = 1; i < p.length; i++) {
    const dx = p[i][0] - p[i - 1][0], dy = p[i][1] - p[i - 1][1];
    if (Math.abs(dy) <= Math.abs(dx) * TAN5) p[i][1] = p[i - 1][1];
    else if (Math.abs(dx) <= Math.abs(dy) * TAN5) p[i][0] = p[i - 1][0];
  }
  const n = p.length - 1;
  if (n > 2 && Math.hypot(p[0][0] - p[n][0], p[0][1] - p[n][1]) <= tol * 2) p[n] = [...p[0]];
  e.points = p;
  normLine(e);
}

/** Coordinates on one axis that nearly line up (within tol) snapped to their mean: boxes' sides, straight points. */
function snapAxis(els, axis, tol) {
  const X = axis === "x";
  const anchors = [];
  for (const e of els) {
    if (e.type === "text" || e.type === "freedraw" || e.angle) continue;
    const size = X ? e.width : e.height;
    if (straightLine(e)) {
      // a short stroke would fold up onto itself
      if (size > 0.01 && size < 3 * tol) continue;
      e.points.forEach((p, i) => anchors.push({ v: (X ? e.x : e.y) + p[X ? 0 : 1], e, i }));
    } else if (!isLine(e)) {
      if (size < 3 * tol) continue;
      const lo = X ? e.x : e.y;
      anchors.push({ v: lo, e, side: 0 }, { v: lo + size, e, side: 1 });
    }
  }
  anchors.sort((a, b) => a.v - b.v);
  const groups = [];
  let g = [];
  for (const a of anchors) {
    if (g.length && (a.v - g[g.length - 1].v > tol || a.v - g[0].v > 2 * tol)) {
      groups.push(g);
      g = [];
    }
    g.push(a);
  }
  if (g.length) groups.push(g);
  const sides = new Map();
  for (const grp of groups) {
    if (grp.length < 2) continue;
    const m = r2(grp.reduce((s, a) => s + a.v, 0) / grp.length);
    for (const a of grp) {
      if (a.i !== undefined) a.e.points[a.i][X ? 0 : 1] = r2(m - (X ? a.e.x : a.e.y));
      else {
        const s = sides.get(a.e) ?? [null, null];
        s[a.side] = m;
        sides.set(a.e, s);
      }
    }
  }
  for (const e of els) if (straightLine(e)) normLine(e);
  for (const [e, [lo, hi]] of sides) {
    const l = lo ?? (X ? e.x : e.y);
    const h = hi ?? (X ? e.x + e.width : e.y + e.height);
    if (X) { e.x = l; e.width = r2(h - l); } else { e.y = l; e.height = r2(h - l); }
  }
}

/** The element's box as [x0, y0, x1, y1] (boxOf for a restored element). */
const boxOfEl = (e) => boxOf({ ...e });

/** Words centred on what they belong to, and a caption kept clear of the drawing (see above). */
function placeWords(els) {
  const shapes = els.filter((e) => e.type !== "text" && !e.angle);
  if (!shapes.length) return;
  const boxes = shapes.map(boxOfEl);
  const U = [Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])), Math.max(...boxes.map((b) => b[2])), Math.max(...boxes.map((b) => b[3]))];
  for (const t of els) {
    if (t.type !== "text" || t.angle) continue;
    const cx = t.x + t.width / 2, cy = t.y + t.height / 2;
    // what the words sit on: their box, else the smallest shape round their middle (of cards stacked one behind
    // another, all about the same size, the one in front: the last drawn)
    const area = (b) => (b[2] - b[0]) * (b[3] - b[1]);
    const round = shapes
      .map((s, k) => [s, boxOfEl(s), k])
      .filter(([s, b]) => (!isLine(s) || closedLine(s)) && cx > b[0] && cx < b[2] && cy > b[1] && cy < b[3] && b[2] - b[0] >= t.width * 0.8);
    const least = Math.min(...round.map(([, b]) => area(b)));
    const holder = t.containerId
      ? els.find((q) => q.id === t.containerId)
      : round.filter(([, b]) => area(b) <= least * 1.25).sort((a, b) => b[2] - a[2])[0]?.[0];
    if (holder) {
      const b = boxOfEl(holder);
      const mid = (b[0] + b[2]) / 2;
      if (Math.abs(mid - cx) <= (b[2] - b[0]) * 0.12) {
        t.textAlign = "center";
        t.x = r2(mid - t.width / 2);
      }
      if (t.containerId && t.verticalAlign === "middle") t.y = r2((b[1] + b[3]) / 2 - t.height / 2);
      continue;
    }
    const below = t.y >= U[3] - t.height * 0.5;
    const above = t.y + t.height <= U[1] + t.height * 0.5;
    if (!below && !above) continue;
    const mid = (U[0] + U[2]) / 2;
    if (Math.abs(mid - cx) <= (U[2] - U[0]) * 0.12) {
      t.textAlign = "center";
      t.x = r2(mid - t.width / 2);
    }
    if (below && t.y - U[3] < t.fontSize * 0.35) t.y = r2(U[3] + t.fontSize * 0.35);
  }
}

/** Words laid out with runs of spaces, split into separate words at the same places. */
function splitSpaced(els, nextId) {
  const out = [];
  for (const e of els) {
    if (e.type !== "text" || e.text.includes("\n") || !/\S\s{3,}\S/.test(e.text)) {
      out.push(e);
      continue;
    }
    const cw = e.width / e.text.length;
    for (const m of e.text.matchAll(/\S+(?:\s{1,2}\S+)*/g)) {
      out.push({ ...e, id: nextId(), text: m[0], x: r2(e.x + m.index * cw), width: r2(m[0].length * cw), textAlign: "left" });
    }
  }
  return out;
}

function tidy(els, nextId) {
  const boxes = els.map(boxOfEl);
  const W = Math.max(...boxes.map((b) => b[2])) - Math.min(...boxes.map((b) => b[0]));
  const H = Math.max(...boxes.map((b) => b[3])) - Math.min(...boxes.map((b) => b[1]));
  const tol = Math.max(1.5, 0.015 * Math.max(W, H));
  // micro-text: too small to read next to the shape's own label
  const biggest = Math.max(0, ...els.filter((e) => e.type === "text").map((e) => e.fontSize));
  els = els.filter((e) => !(e.type === "text" && e.fontSize < 9 && e.fontSize < biggest * 0.35));
  els = splitSpaced(els, nextId);
  for (const e of els) {
    if (Math.abs(e.angle) < 0.055) e.angle = 0;
    if (straightLine(e) && !e.angle) straighten(e, tol);
  }
  snapAxis(els, "x", tol);
  snapAxis(els, "y", tol);
  // nearly round is round: after the snapping, which moves one side at a time and would leave a circle oval
  for (const e of els) {
    if (e.type === "ellipse" && e.width !== e.height && Math.abs(e.width - e.height) / Math.max(e.width, e.height, 1) < 0.08) {
      const d = r2((e.width + e.height) / 2);
      e.x = r2(e.x + (e.width - d) / 2);
      e.y = r2(e.y + (e.height - d) / 2);
      e.width = e.height = d;
    }
  }
  placeWords(els);
  return els;
}

/** One-off fixes a rule can't make. */
const FIXES = {
  // a stray "7" in white, part of the author's drawing of a drawer handle
  archive: (els) => els.filter((e) => !(e.type === "text" && e.text.trim() === "7")),
  // "www -> 127.0.0.1" squeezed under the label in 10 px words: unreadable at any size the shape is used at, and
  // crowding the cloud. The cloud and "DNS" say it.
  dns: (els) => els.filter((e) => e.type !== "arrow" && !(e.type === "text" && /www|127\.0/.test(e.text))),
};

// ── the flowchart symbols, drawn again as exact figures ──
//
// The Flow Chart Symbols library was drawn freehand (a cylinder from 17 hand-placed points, a stadium from 13).
// Each symbol is drawn again here as the standard figure, on one grid: 180 to 200 wide, 90 to 120 tall, a 2 px
// line, the label centred in the hand font at 20 (the kit's look swaps the font). The library's own colours (its
// stroke, fill and word colour) are kept for the hand-drawn look.

function fnvSeed(s) {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return ((h >>> 0) % 2147483645) + 1;
}

function flowShape(shapeId, src) {
  const PI = Math.PI;
  const line = src.find((e) => e.type !== "text") ?? {};
  const word = src.find((e) => e.type === "text") ?? {};
  const stroke = line.strokeColor ?? "#1e1e1e";
  const ink = word.strokeColor ?? stroke;
  const paper = line.backgroundColor && line.backgroundColor !== "transparent" ? line.backgroundColor : null;
  let n = 0;
  const common = (type, filled) => {
    const id = `e${++n}`;
    return {
      id, type, angle: 0, strokeColor: stroke, backgroundColor: filled ? paper ?? "#ffffff" : "transparent", fillStyle: "solid",
      strokeWidth: 2, strokeStyle: "solid", roughness: 1, opacity: 100, seed: fnvSeed(`${shapeId}:${id}`),
    };
  };
  const rect = (x, y, w, h) => ({ ...common("rectangle", !!paper), x, y, width: w, height: h });
  const ellipse = (x, y, w, h) => ({ ...common("ellipse", !!paper), x, y, width: w, height: h });
  const diamond = (x, y, w, h) => ({ ...common("diamond", !!paper), x, y, width: w, height: h });
  const poly = (pts, filled = !!paper) => {
    const e = { ...common("line", filled), x: pts[0][0], y: pts[0][1], points: pts.map(([x, y]) => [r2(x - pts[0][0]), r2(y - pts[0][1])]) };
    normLine(e);
    return e;
  };
  const arc = (cx, cy, rx, ry, a0, a1, steps = 16) =>
    Array.from({ length: steps + 1 }, (_, i) => {
      const a = a0 + ((a1 - a0) * i) / steps;
      return [r2(cx + rx * Math.cos(a)), r2(cy + ry * Math.sin(a))];
    });
  const label = (text, cx, cy, size = 20, containerId) => {
    const lines = text.split("\n");
    const w = r2(Math.max(...lines.map((l) => l.length)) * size * 0.55);
    const h = r2(lines.length * size * 1.25);
    return {
      ...common("text", false), strokeColor: ink, x: r2(cx - w / 2), y: r2(cy - h / 2), width: w, height: h, text,
      fontSize: size, fontFamily: 1, textAlign: "center", verticalAlign: "middle", lineHeight: 1.25, ...(containerId ? { containerId } : {}),
    };
  };
  // a document: a sheet whose bottom edge is one wave, right to left
  const wavyDoc = (x, y, w, h, wave) => [
    [x, y], [x + w, y],
    ...Array.from({ length: 25 }, (_, i) => [r2(x + w * (1 - i / 24)), r2(y + h + wave * Math.sin((2 * PI * i) / 24))]),
    [x, y],
  ];
  const stadium = (w, h) => {
    const r = h / 2;
    return [...arc(w - r, r, r, r, -PI / 2, PI / 2), ...arc(r, r, r, r, PI / 2, (3 * PI) / 2), [w - r, 0]];
  };

  switch (shapeId) {
    case "flow-process": return [rect(0, 0, 180, 90), label("Process", 90, 45, 20, "e1")];
    case "flow-decision": return [diamond(0, 0, 200, 110), label("Decision", 100, 55, 20, "e1")];
    case "flow-start-end": return [poly(stadium(200, 84)), label("Start / End", 100, 42)];
    case "flow-input-output": return [poly([[28, 0], [190, 0], [162, 90], [0, 90], [28, 0]]), label("Input / Output", 95, 45, 18)];
    case "flow-predefined": return [rect(0, 0, 190, 90), poly([[16, 0], [16, 90]], false), poly([[174, 0], [174, 90]], false), label("Predefined\nprocess", 95, 45)];
    case "flow-manual-input": return [poly([[0, 28], [190, 0], [190, 100], [0, 100], [0, 28]]), label("Manual input", 95, 64)];
    case "flow-preparation": return [poly([[28, 0], [162, 0], [190, 45], [162, 90], [28, 90], [0, 45], [28, 0]]), label("Preparation", 95, 45)];
    case "flow-delay": return [poly([[0, 0], [135, 0], ...arc(135, 45, 45, 45, -PI / 2, PI / 2).slice(1), [0, 90], [0, 0]]), label("Delay", 78, 45)];
    case "flow-database": return [
      poly([[0, 14], [0, 106], ...arc(80, 106, 80, 14, PI, 0, 24).slice(1), [160, 14]], false),
      ellipse(0, 0, 160, 28),
      label("Database", 80, 68),
    ];
    case "flow-document": return [poly(wavyDoc(0, 0, 180, 84, 10)), label("Document", 90, 42)];
    case "flow-documents": {
      const els = [16, 8, 0].map((o) => poly(wavyDoc(o, 16 - o, 164, 80, 9), true));
      return [...els, label("Documents", 82, 56)];
    }
    case "flow-connector": return [ellipse(0, 0, 100, 100), label("A", 50, 50, 32, "e1")];
    case "flow-off-page": return [poly([[0, 0], [100, 0], [100, 72], [50, 110], [0, 72], [0, 0]]), label("P2", 50, 42, 28)];
    case "flow-or": return [ellipse(0, 0, 96, 96), poly([[48, 0], [48, 96]], false), poly([[0, 48], [96, 48]], false), label("OR", 48, 120, 18)];
    case "flow-and": {
      const a = 48 - 48 * Math.SQRT1_2, b = 48 + 48 * Math.SQRT1_2;
      return [ellipse(0, 0, 96, 96), poly([[a, a], [b, b]], false), poly([[b, a], [a, b]], false), label("AND", 48, 120, 18)];
    }
    default: return null;
  }
}

const words = (s) => s.toLowerCase().replace(/[^a-z0-9& ]+/g, " ").split(/\s+/).filter(Boolean);

function shapeOf(raw, [id, name, group, tags], source) {
  const live = raw.filter((e) => e && !e.isDeleted && !filler(e) && typeof e.id === "string");
  const boxes = live.map(boxOf);
  const x0 = Math.min(...boxes.map((b) => b[0])), y0 = Math.min(...boxes.map((b) => b[1]));
  const x1 = Math.max(...boxes.map((b) => b[2])), y1 = Math.max(...boxes.map((b) => b[3]));
  const ids = new Map(live.map((e, i) => [e.id, `e${i + 1}`]));
  const groups = new Map();
  const idOf = (old) => ids.get(old) ?? null;
  const groupOf = (g) => {
    if (!groups.has(g)) groups.set(g, `g${groups.size + 1}`);
    return groups.get(g);
  };
  let elements = live.map((e) => restore(e, x0, y0, idOf, groupOf));
  // a binding or a label whose element was left out points at nothing: drop it
  for (const e of elements) {
    if (e.startBinding && !e.startBinding.elementId) delete e.startBinding;
    if (e.endBinding && !e.endBinding.elementId) delete e.endBinding;
    if (e.containerId === null) delete e.containerId;
  }

  // the geometry made exact: a flowchart symbol drawn again, anything else tidied (see above)
  let next = live.length;
  elements = flowShape(id, elements) ?? tidy(elements, () => `e${++next}`);
  if (FIXES[id]) elements = FIXES[id](elements);
  // moved back to (0, 0): tidying can move an edge or a caption
  const bb = elements.map(boxOfEl);
  const bx = Math.min(...bb.map((b) => b[0])), by = Math.min(...bb.map((b) => b[1]));
  for (const e of elements) {
    e.x = r2(e.x - bx);
    e.y = r2(e.y - by);
  }
  const w = Math.ceil(Math.max(...bb.map((b) => b[2])) - bx), h = Math.ceil(Math.max(...bb.map((b) => b[3])) - by);

  // its words in reading order (top to bottom, then left to right), and the one that is its label
  const texts = elements.filter((e) => e.type === "text" && e.text.trim()).sort((a, b) => a.y - b.y || a.x - b.x);
  const want = new Set(words(name.replace(/\(.*?\)/g, "")));
  const score = (e) => words(e.text).filter((w) => want.has(w)).length;
  // never a lone character (a brace, a step number) or a C4 type tag in brackets ([person], [component]), unless
  // that is all the shape has (a connector's letter)
  const named = texts.filter((e) => e.text.trim().length > 1 && !/^\[.*\]$/.test(e.text.trim()));
  const best = (named.length ? named : texts).slice().sort((a, b) => score(b) - score(a) || b.fontSize - a.fontSize)[0];

  return {
    id, name, group, source, tags,
    w, h,
    label: best?.id ?? null,
    texts: texts.map((e) => [e.id, e.text]),
    elements,
  };
}

// ── the catalogue ──

const shapes = [];
const sources = [];
for (const src of SOURCES) {
  const lib = await readLibrary(src.path);
  const items = itemsOf(lib);
  if (items.length !== src.items.length) throw new Error(`${src.path} has ${items.length} items, the table lists ${src.items.length}`);
  let taken = 0;
  items.forEach((raw, i) => {
    const pick = src.items[i];
    if (!pick) return;
    shapes.push(shapeOf(raw, pick, src.id));
    taken++;
  });
  sources.push({ id: src.id, name: src.name, author: src.author, url: `${BLOB}${src.path}.excalidrawlib`, taken, of: items.length });
}
const seen = new Set();
for (const s of shapes) {
  if (seen.has(s.id)) throw new Error(`two shapes are called ${s.id}`);
  seen.add(s.id);
}

const catalogue = { version: 1, commit: COMMIT, licence: "MIT", groups: GROUPS, sources, shapes };
const json = JSON.stringify(catalogue);

const licence = from
  ? readFileSync(join(from, "LICENSE"), "utf8")
  : await (await fetch(`${RAW}LICENSE`)).text();

const sourcesMd = [
  "# Shapes - source",
  "",
  `${shapes.length} ready-drawn shapes from public Excalidraw libraries, github.com/excalidraw/excalidraw-libraries at`,
  `commit ${COMMIT.slice(0, 12)} (MIT licence, LICENSE.txt here). shapes.json is written by video-transcriber's`,
  "frontend/scripts/build-kit-shapes.mjs: each item's elements brought up to today's Excalidraw format, moved to",
  "(0, 0), filler words (lorem ipsum, a search engine's coloured letters) left out, the hand-drawn geometry made",
  "exact (lines levelled, circles round, edges and labels aligned), and the Flow Chart Symbols drawn again as exact",
  "figures in their library's colours.",
  "",
  "| Library | Author | Taken |",
  "| --- | --- | --- |",
  ...sources.map((s) => `| [${s.name}](${s.url}) | ${s.author} | ${s.taken} of ${s.of} |`),
  "",
  "Left out: the Kafka and GraphQL logo drawings and the Data sources sheet that holds them (logos come only from",
  "the logo library), and C4 Architecture's \"C4 elements\" legend sheet (every C4 item at once).",
  "",
].join("\r\n");

for (const dir of outs) {
  mkdirSync(dir, { recursive: true });
  writeFileSync(join(dir, "shapes.json"), json);
  writeFileSync(join(dir, "LICENSE.txt"), licence.replace(/\r?\n/g, "\r\n"));
  writeFileSync(join(dir, "SOURCES.md"), sourcesMd);
  console.log(`wrote ${shapes.length} shapes (${(json.length / 1024).toFixed(0)} KB) to ${dir}`);
}
