"""
Motion projects on disk. Plain JSON and HTML files, so a project can be read, copied or backed up by hand.

motion-data/
  brand-kits/<kitId>/kit.json, <logo file>
  projects/<projectId>/
    project.json          title, aspect, brand kit, settings, version, the ordered scene list
    scenes/<sceneId>.html one self-contained scene (markup + <style> + <script>)
    thumbnail.html        the YouTube thumbnail: one still in the same file format as a scene (its rev and
                          props are project.json's `thumbnail`)
    assets/<name>         uploads (images, audio, documents) referenced as asset://<name>
    chat.json             the conversation with Claude (API messages, a pending style question, totals)
    log.json              what the chat panel shows
    history/<n>/          snapshots taken before each change, for Undo
    renders/              exported MP4s with their captions (.srt, .vtt), the per-scene cache, library
                          posters and the rendered thumbnail (thumbnail-<hash>.jpg)
    voice/<hash>.mp3|json narration clips (content-addressed) with the time of every character
    docs/<name>.md        documents Claude writes for the user (facts, notes; older videos have a YOUTUBE.md)
    source.json           a timed reference transcript (another video on the topic): the video covers every
                          point it makes and runs about as long as it does (2026-11-19); the script may not
                          copy its wording.

Every write bumps the project's `version`. Each scene also has its own `rev`, so a direct edit made from
the page is refused (409) when the scene changed underneath it.

A narrated scene's length comes from its narration: a short lead-in (the page change), the speech, a short
tail and any hold. Before the voice exists the speech is estimated; after Generate voice it is the clip's
real length, and every <cue/> moves to its spoken word. The captions follow the same clock.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import struct
import threading
import time
import urllib.parse
import uuid
from collections import defaultdict
from html import escape as html_escape
from html.parser import HTMLParser
from pathlib import Path

from . import kitdata
from . import publishing as pb
from . import social
from . import voice as vc

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = Path(os.environ.get("MOTION_DATA_DIR") or (ROOT_DIR / "motion-data"))
SEED_DIR = Path(__file__).resolve().parent / "seed"

# The stage is the scene's coordinate system in CSS pixels; the export renders it 1:1 at 1080p.
ASPECTS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}
DEFAULT_ASPECT = "9:16"
FPS = 30
# tear and turn are the paper look's page changes: a new part tears the page away, the next page turns over.
# push, blur, through and brand are the plain look's editing transitions (runtime.ts show): push moves both
# pages along, blur is a focus-pull dissolve, through zooms through the old page into the new one, brand
# sweeps a panel in the kit's accent across the stage
TRANSITIONS = ("cut", "fade", "slide-up", "slide-left", "zoom", "wipe", "tear", "turn", "push", "blur", "through", "brand")
SCENE_KINDS = ("scene", "endscreen", "promo")
# Where a video goes, and what that allows. A Udemy film shows no website, URL, price or platform of ours
# (the film style guide), so the web address, the promo and the end screen are all off. It does carry the
# AlgoInsight logo card (the founder, 2026-11-21: "when video is meant for udemy, then that video will have
# algoinsight logo card"): the icon and the wordmark only, without the kit's tagline (see bundle).
DESTINATIONS = ("youtube", "udemy")
CLOSING_KEYS = ("logo", "url", "promo", "endscreen")
UDEMY_CLOSING = {"logo": True, "url": False, "promo": False, "endscreen": False}  # fixed: the settings can't change it
CLOSING_KINDS = ("promo", "endscreen")  # scenes the video's settings add at the end, never Claude
PROMO_DIR = Path(__file__).resolve().parent / "seed" / "promo"
THEMES = ("plain", "paper")
# The frame over a plain kit's pages (frontend/src/motion/player/frame.ts): the logo card and the web address,
# at the top or the bottom, as compact pills in the margin or as large cards (the paper look's size) with the
# scenes' safe area moved clear of them, and optionally a border round the page
FRAME_POSITIONS = ("bottom", "top")
FRAME_SIZES = ("compact", "large")
DEFAULT_FRAME = {"position": "bottom", "size": "compact", "border": False}
PAPER_STAGE = (1600, 900)  # the daily films' design units (16:9), exported at 1080p or 4K
MOTION_STYLES = ("snappy", "smooth")
MAX_SCENES = 120
MAX_TOTAL_SECONDS = 90 * 60.0  # one-hour lectures (a mock interview) with room for the 150 percent band
LEAD_SECONDS = 0.75  # the page change, before the voice starts
LEAD_CUT_SECONDS = 0.3
TAIL_SECONDS = 0.6  # a breath after the last word
MAX_SCENE_BYTES = 200_000
MAX_ASSET_BYTES = 60 * 1024 * 1024
MAX_SNAPSHOTS = 40
THUMBNAIL_FILE = "thumbnail.html"
THUMBNAIL_WORDS = 4  # a YouTube thumbnail reads at a glance: one to four very large words
THUMBNAIL_SERIES_WORDS = 7  # a series thumbnail (one with a data-diagram): its eyebrow, topic and hook
# A length the user set lands between 90 percent and 150 percent of it: explaining simply takes a little
# longer.
LENGTH_LOW, LENGTH_HIGH = 0.9, 1.5
# A video made from a reference (another creator's video, attached as a timed transcript) runs about as long
# as the reference and covers everything it covers (the founder, 2026-11-19: "a 3 mins original video is
# created of 10 mins and beyond"): with no length of the user's own, the reference's length is the target,
# held to 90 to 120 percent of it.
REF_LOW, REF_HIGH = 0.9, 1.2
COPY_RUN_WORDS = 8  # this many of the reference's words in a row, in the same order, is copying
# The shapes a video can take, so each one is built for its topic rather than one template for every
# video (a channel of look-alike videos reads as mass-produced). Claude names one in its plan with why it
# fits, and sees the shapes of the user's other videos so the channel doesn't repeat itself.
SHAPES = {
    "story": "one real situation followed from start to end; each idea arrives when the story needs it",
    "problem-first": "starts from a failure, a bug or a hard question and works toward the fix",
    "build-along": "builds one real thing step by step, with the real code and the real runs",
    "myth-check": "takes what people believe about the topic and tests each belief against real results",
    "compare": "two or three options side by side, measured on the same task, ending in a choice",
    "interview": "one real interview question answered out loud, with the follow-ups an interviewer asks",
    "deep-dive": "one idea taken apart from the outside in, each layer shown working",
    "questions": "the real questions learners ask about the topic, answered one by one",
    "quick-take": "one sharp idea in a few minutes: the point, one example, what to do with it",
    "paper": "a research paper decoded: the question it asks, what it did, what it found (its own numbers), its limits, what it means",
    "other": "a shape of its own, described in why",
}
# How the narration speaks, picked per video (Video settings); Claude writes the script in it. Every tone
# keeps simple English and true facts; the prompt's Tone section says what each one asks for.
TONES = {
    "normal": "simple, warm English with a little character: an everyday running example, a friendly voice",
    "funny": "the same ideas explained with light, kind humour: small jokes, playful everyday comparisons, a cheerful feel",
    "focused": "knowledge-dense and precise in simple English: every sentence teaches, exact mechanisms, numbers and trade-offs",
    "informational": "research and technical sources decoded in simple English with a calm, normal tone: highly informational",
}
DEFAULT_TONE = "normal"


def tone_of(p: dict) -> str:
    """The video's tone (normal for a video made before tones)."""
    return p.get("tone") if p.get("tone") in TONES else DEFAULT_TONE
PALETTE_ROLES = ("bg", "surface", "ink", "muted", "accent", "accent2")

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
HOLE_RE = re.compile(r"\{\{\s*([\w.-]+)\s*\}\}")
ASSET_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg",  # images
    ".mp3", ".wav", ".m4a", ".aac", ".ogg",  # audio
    ".pdf", ".txt", ".md", ".csv", ".json", ".srt", ".vtt",  # documents
    ".woff", ".woff2", ".ttf", ".otf",  # fonts
    ".excalidraw",  # the user's own Excalidraw drawings (kit/excalidraw.ts draws them in)
}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}
# b-roll clips (broll.py): an upload is converted to an edit-friendly .mp4 in the background
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".m4v"}
ASSET_EXT |= VIDEO_EXT
MAX_VIDEO_BYTES = 1024 * 1024 * 1024  # an uploaded clip, before it is converted


class StoreError(Exception):
    """A request the store refuses. `status` is the HTTP status the API answers with."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ── small helpers ──────────────────────────────────────────────────────────────


def now() -> float:
    return round(time.time(), 3)


def new_id(prefix: str = "") -> str:
    return prefix + uuid.uuid4().hex[:10]


def slugify(text: str, fallback: str = "video") -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:48] or fallback


def _windows_retry(action, tries: int = 40):
    """Windows refuses to replace or open a file that another reader holds open for a moment (a request
    reading the same file, a virus scanner, the search indexer): WinError 5 or 32, a PermissionError.
    Wait a little and try again (up to about 6 seconds) instead of failing Claude's whole turn."""
    for attempt in range(tries):
        try:
            return action()
        except PermissionError:
            if os.name != "nt" or attempt == tries - 1:
                raise
            time.sleep(0.02 + 0.01 * attempt)


def read_json(path: Path, default=None):
    try:
        return json.loads(_windows_retry(lambda: path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return default


def write_json(path: Path, data) -> None:
    """Write through a temporary file, so a crash never leaves half a JSON file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    body = json.dumps(data, ensure_ascii=False, indent=1)
    _windows_retry(lambda: tmp.write_text(body, encoding="utf-8"))
    _windows_retry(lambda: os.replace(tmp, path))


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    _windows_retry(lambda: tmp.write_text(text, encoding="utf-8", newline="\n"))
    _windows_retry(lambda: os.replace(tmp, path))


# ── the reference: its timed lines (research), copying ─────

_CLOCK = r"(?:\d{1,2}:)?\d{1,3}:\d{2}"
_SRC_LINE_RE = re.compile(r"^[\[(]?\s*(" + _CLOCK + r")(?:[.,]\d{1,3})?\s*[\])]?\s*[-:]?\s*(.*)$")
_SRC_CUE_RE = re.compile(r"^(" + _CLOCK + r")(?:[.,]\d{1,3})?\s*-->")
_WORD_RE = re.compile(r"[a-z0-9']+")


def clock_seconds(text: str) -> float:
    """'1:40' -> 100, '1:02:03' -> 3723."""
    parts = [int(x) for x in text.strip().split(":")]
    if parts[-1] >= 60 or (len(parts) == 3 and parts[1] >= 60):
        raise ValueError(text)
    return float(parts[-1] + 60 * parts[-2] + (3600 * parts[0] if len(parts) == 3 else 0))


def parse_source(text: str) -> list[dict]:
    """The timed lines of a transcript ([m:ss] text, m:ss text, or SRT/VTT cues), as [{t, text}].
    An untimed line joins the line before it (a caption that wrapped); lines before the first time (a
    title, a link) are left out."""
    lines: list[dict] = []
    cue_at = None  # an SRT/VTT cue's start, waiting for its text
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            cue_at = None
            continue
        m = _SRC_CUE_RE.match(line)
        if m:
            try:
                cue_at = clock_seconds(m.group(1))
            except ValueError:
                cue_at = None
            continue
        if cue_at is not None:
            if cue_at >= 0:
                lines.append({"t": cue_at, "text": line})
                cue_at = -1.0  # the cue's next lines join this one
            elif lines:
                lines[-1]["text"] = lines[-1]["text"] + " " + line
            continue
        m = _SRC_LINE_RE.match(line)
        if m and m.group(2).strip():
            try:
                lines.append({"t": clock_seconds(m.group(1)), "text": m.group(2).strip()})
                continue
            except ValueError:
                pass
        if line.isdigit():
            continue  # an SRT cue number
        if lines:
            lines[-1]["text"] = (lines[-1]["text"] + " " + line).strip()
    for ln in lines:
        ln["text"] = ln["text"][:400]
    return lines


def clean_plan(raw) -> dict:
    """The video's plan: the shape it takes and the length it needs, each with why (both chosen for the topic,
    never copied from a reference)."""
    if not isinstance(raw, dict):
        raise StoreError("plan must be an object: {shape, why, minutes, lengthWhy}.")
    shape = str(raw.get("shape") or "").strip().lower()
    if shape not in SHAPES:
        raise StoreError("plan.shape must be one of " + ", ".join(SHAPES) + ".")
    why = str(raw.get("why") or "").strip()
    length_why = str(raw.get("lengthWhy") or "").strip()
    if not why or not length_why:
        raise StoreError("plan needs why (why this shape fits the topic) and lengthWhy (why it needs that long).")
    try:
        minutes = float(raw.get("minutes"))
    except (TypeError, ValueError):
        raise StoreError("plan.minutes must be the length the topic needs, in minutes (like 6 or 18).") from None
    if not 0.1 <= minutes <= MAX_TOTAL_SECONDS / 60:
        raise StoreError(f"plan.minutes must be between 0.1 and {MAX_TOTAL_SECONDS / 60:.0f}.")
    return {"shape": shape, "why": why[:300], "minutes": round(minutes, 1), "lengthWhy": length_why[:300]}


def own_words_change(s: dict, sid: str, text: str, replace_own: bool) -> bool:
    """Claude writing a scene's narration: whether it is still the user's own words afterwards. Words the
    user rewrote themselves change only when the user asked for it (replace_own); a storyboard or script
    pass that resends a scene's text unchanged is fine."""
    same = text == (s.get("narration") or "")
    if s.get("byUser") and not same and not replace_own:
        raise StoreError(
            f"Scene {sid}'s narration is in the user's own words (they rewrote it). Change it only when the user "
            "asked you to in this conversation, and then send it again with replaceOwnWords: true; otherwise leave "
            "its narration out."
        )
    return bool(s.get("byUser")) and same


def _words_of(text: str) -> list[str]:
    return _WORD_RE.findall(vc.CUE_RE.sub(" ", text).lower().replace("’", "'"))


def source_grams(lines: list[dict], n: int = COPY_RUN_WORDS) -> set[tuple]:
    words = _words_of(" ".join(ln["text"] for ln in lines))
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def copied_phrases(narration: str, grams: set[tuple], n: int = COPY_RUN_WORDS) -> list[str]:
    """Runs of n or more words that appear in the source in the same order: the narration is copying it."""
    words = _words_of(narration)
    phrases, start, end = [], None, None
    for i in range(len(words) - n + 1):
        if tuple(words[i:i + n]) not in grams:
            continue
        if start is not None and i <= end:
            end = i + n
        else:
            if start is not None:
                phrases.append(" ".join(words[start:end]))
            start, end = i, i + n
    if start is not None:
        phrases.append(" ".join(words[start:end]))
    return phrases


# ── references: screenshots of the source, for looking at (never for showing) ──

MAX_REFERENCES = 120
REF_ASSET_RE = re.compile(r"\bref-\d{2,}m\d{2}s(?:-\d+)?\.jpg\b")


def ref_clock(seconds: float) -> str:
    """A reference's time, rounded down like its asset name: 75.6 -> 1:15 (ref-01m15s.jpg)."""
    s = max(0, int(seconds))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def ref_asset_name(seconds: float) -> str:
    """75.6 -> ref-01m15s.jpg."""
    s = max(0, int(seconds))
    return f"ref-{s // 60:02d}m{s % 60:02d}s.jpg"


def references_markdown(refs: list[dict], title: str | None = None, url: str | None = None) -> str:
    """docs/REFERENCES.md: what the screenshots are for, then a table of time, asset and what is said."""
    lines = ["# References: screenshots of the source", ""]
    if title or url:
        lines += [f"Source: {title or 'the video'}" + (f" ({url})" if url else ""), ""]
    lines += [
        f"{len(refs)} screenshots of the source video, each with what is said around it. They are for looking at, "
        "not for showing: what the source puts on screen at each point and how much fits on one screen. Every page "
        "is designed in our own paper look, and never copies their layout, words, brand, logos, characters, numbers "
        "or images. Claude sees them with view_references.",
        "",
        "| Time | Asset | What is said |",
        "|------|-------|--------------|",
    ]
    for r in refs:
        text = (r.get("text") or "").replace("|", "\\|") or "(no speech)"
        lines.append(f"| {ref_clock(r['t'])} | {r['asset']} | {text} |")
    return "\n".join(lines) + "\n"


def promo_template() -> dict:
    """The AlgoInsight promo (seed/promo/promo.json and its scene files)."""
    return json.loads((PROMO_DIR / "promo.json").read_text(encoding="utf-8"))


def destination_of(p: dict) -> str:
    return p.get("destination") if p.get("destination") in DESTINATIONS else "youtube"


def closing_of(p: dict) -> dict:
    """What the video adds around its own scenes. A project from before these settings keeps what it had:
    the logo and web address on, no promo, and an end screen only if it already has one. A Udemy video always
    has the logo card and nothing else, whatever it saved (the ones made before 2026-11-21 saved it off)."""
    if destination_of(p) == "udemy":
        return dict(UDEMY_CLOSING)
    saved = p.get("closing") if isinstance(p.get("closing"), dict) else None
    if saved is None:
        has_end = any(s.get("kind") == "endscreen" for s in p.get("scenes", []))
        saved = {"logo": True, "url": True, "promo": False, "endscreen": has_end}
    return {k: bool(saved.get(k, k != "promo")) for k in CLOSING_KEYS}


def length_window(target: float) -> tuple[float, float]:
    """The lengths a video with this target may have."""
    return target * LENGTH_LOW, min(MAX_TOTAL_SECONDS, target * LENGTH_HIGH)


def is_hex(value) -> bool:
    return isinstance(value, str) and bool(HEX_RE.match(value.strip()))


def normalize_frame(data, base=None) -> dict:
    """A kit's frame setting, every field checked: what `data` sets, the rest from `base`, then the default
    (the logo and web address as compact pills in the bottom margin, no border: how every kit looked before)."""
    merged = {**DEFAULT_FRAME, **(base if isinstance(base, dict) else {}), **(data if isinstance(data, dict) else {})}
    return {
        "position": merged["position"] if merged.get("position") in FRAME_POSITIONS else DEFAULT_FRAME["position"],
        "size": merged["size"] if merged.get("size") in FRAME_SIZES else DEFAULT_FRAME["size"],
        "border": bool(merged.get("border")),
    }


def safe_asset_name(name: str) -> str:
    """A file name that is safe on disk and in a URL: letters, digits, dot, dash, underscore."""
    base = Path(name).name
    stem, ext = os.path.splitext(base)
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")[:60] or "file"
    ext = ext.lower()
    if ext == ".jpeg":
        ext = ".jpg"
    return stem + ext


def image_size(path: Path) -> tuple[int, int] | None:
    """Width and height of a PNG, JPEG, GIF or WebP from its header (no imaging library needed)."""
    try:
        with open(path, "rb") as f:
            head = f.read(64)
            if head[:8] == b"\x89PNG\r\n\x1a\n":
                return struct.unpack(">II", head[16:24])
            if head[:6] in (b"GIF87a", b"GIF89a"):
                return struct.unpack("<HH", head[6:10])
            if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
                kind = head[12:16]
                if kind == b"VP8X":
                    w = 1 + int.from_bytes(head[24:27], "little")
                    h = 1 + int.from_bytes(head[27:30], "little")
                    return w, h
                if kind == b"VP8 ":
                    w, h = struct.unpack("<HH", head[26:30])
                    return w & 0x3FFF, h & 0x3FFF
                if kind == b"VP8L":
                    b = head[21:25]
                    w = 1 + (((b[1] & 0x3F) << 8) | b[0])
                    h = 1 + (((b[3] & 0xF) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
                    return w, h
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    marker = f.read(2)
                    if len(marker) < 2 or marker[0] != 0xFF:
                        return None
                    if marker[1] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        f.read(3)
                        h, w = struct.unpack(">HH", f.read(4))
                        return w, h
                    size = struct.unpack(">H", f.read(2))[0]
                    f.seek(size - 2, 1)
    except (OSError, struct.error):
        return None
    return None


def asset_kind(name: str) -> str:
    ext = os.path.splitext(name)[1].lower()
    if ext in IMAGE_EXT:
        return "image"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in VIDEO_EXT:
        return "video"
    if ext in {".woff", ".woff2", ".ttf", ".otf"}:
        return "font"
    if ext == ".excalidraw":
        return "drawing"
    return "document"


def parse_drawing(data: bytes | str) -> dict:
    """An Excalidraw file (JSON with an "elements" list), checked: raises StoreError when it isn't one."""
    try:
        doc = json.loads(data.decode("utf-8") if isinstance(data, bytes) else data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise StoreError("That .excalidraw file isn't valid JSON: save it again from Excalidraw (File > Save to...).") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("elements"), list):
        raise StoreError("That .excalidraw file has no drawing in it (no elements list).")
    return doc


def drawing_elements(doc: dict) -> dict:
    """What an Excalidraw drawing holds, for Claude (read_drawing and the project state): its live elements in
    drawing order, each with its id, type, the words it shows (a container's bound text counts as its own),
    its box in the drawing's units, its groups and frame; the drawing's bounds; and every text."""
    live = [e for e in doc.get("elements") or [] if isinstance(e, dict) and not e.get("isDeleted")]
    by_id = {e.get("id"): e for e in live}
    bound: dict[str, str] = {}
    for e in live:
        if e.get("type") == "text" and e.get("containerId") in by_id:
            bound[e["containerId"]] = (e.get("originalText") or e.get("text") or "").strip()

    def box(e: dict) -> tuple[float, float, float, float]:
        x, y = float(e.get("x") or 0), float(e.get("y") or 0)
        pts = e.get("points") if isinstance(e.get("points"), list) else None
        if pts and e.get("type") in ("line", "arrow", "freedraw"):
            xs = [float(p[0]) for p in pts if isinstance(p, list) and len(p) >= 2]
            ys = [float(p[1]) for p in pts if isinstance(p, list) and len(p) >= 2]
            if xs and ys:
                return x + min(xs), y + min(ys), max(xs) - min(xs), max(ys) - min(ys)
        return x, y, float(e.get("width") or 0), float(e.get("height") or 0)

    items, boxes = [], []
    for e in live:
        b = box(e)
        boxes.append(b)
        text = (e.get("originalText") or e.get("text") or "").strip() if e.get("type") == "text" else bound.get(e.get("id"), "")
        items.append(
            {
                "id": e.get("id"),
                "type": e.get("type"),
                "text": text,
                "box": [round(v, 1) for v in b],
                "groups": [g for g in e.get("groupIds") or [] if isinstance(g, str)],
                "frame": e.get("frameId"),
                "container": e.get("containerId") if e.get("type") == "text" else None,
                "name": e.get("name") if e.get("type") in ("frame", "magicframe") else None,
            }
        )
    if boxes:
        x0 = min(b[0] for b in boxes)
        y0 = min(b[1] for b in boxes)
        x1 = max(b[0] + b[2] for b in boxes)
        y1 = max(b[1] + b[3] for b in boxes)
        bounds = [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)]
    else:
        bounds = [0, 0, 0, 0]
    texts = [i["text"] for i in items if i["type"] == "text" and i["text"]]
    return {"elements": items, "bounds": bounds, "texts": texts, "files": len(doc.get("files") or {})}


# ── scene checks (warnings returned to Claude after a write) ──────────────────────


class _SceneScan(HTMLParser):
    """Collects data-ids, elements with visible text but no data-id, and the text itself."""

    TEXTY = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "span", "div", "li", "img", "text", "tspan", "button", "strong", "em", "b", "i", "code", "small", "label"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids: list[str] = []
        self.stack: list[tuple[str, bool, bool]] = []  # (tag, has a data-id here or above, inside a data-badge)
        self.unlabelled: list[str] = []
        self.words = 0
        # words inside a data-badge (a thumbnail's series band, episode badge or logo) or a data-diagram (a series
        # thumbnail's diagram, read as a picture), counted apart
        self.badge_words = 0
        self.diagram = False  # the thumbnail has a diagram: a series design
        self._skip = 0  # inside <style> or <script>

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("style", "script"):
            self._skip += 1
            return
        did = a.get("data-id")
        if did:
            self.ids.append(did)
        inherited = bool(did) or (self.stack[-1][1] if self.stack else False)
        if tag == "img" and not did and not inherited:
            self.unlabelled.append("<img>")
        if tag not in ("img", "br", "hr", "input", "path", "circle", "rect", "line", "polyline", "polygon", "ellipse", "stop", "use"):
            if "data-diagram" in a:
                self.diagram = True
            badge = "data-badge" in a or "data-diagram" in a or (self.stack[-1][2] if self.stack else False)
            self.stack.append((tag, inherited, badge))

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._skip = max(0, self._skip - 1)
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self._skip:
            return
        text = data.strip()
        if not text:
            return
        n = len(HOLE_RE.sub("x", text).split())
        self.words += n
        if self.stack and self.stack[-1][2]:
            self.badge_words += n
        if self.stack and not self.stack[-1][1]:
            self.unlabelled.append(f"<{self.stack[-1][0]}> \"{text[:30]}\"")


FORBIDDEN = [
    (re.compile(r"\bsetTimeout\s*\(|\bsetInterval\s*\("), "setTimeout/setInterval (time must come only from tl)"),
    (re.compile(r"\brequestAnimationFrame\s*\("), "requestAnimationFrame (time must come only from tl)"),
    (re.compile(r"\bDate\.now\s*\(|\bnew\s+Date\s*\(|performance\.now\s*\("), "the clock (Date/performance.now)"),
    (re.compile(r"\bMath\.random\s*\("), "Math.random (use random() so every render matches)"),
    (re.compile(r"\bfetch\s*\(|XMLHttpRequest|import\s*\("), "network access"),
    (re.compile(r"@keyframes|(?<![-\w])animation\s*:|(?<![-\w])transition\s*:"), "CSS animations/transitions (they can't be scrubbed; animate on tl)"),
    (re.compile(r"\.play\s*\(\s*\)|\.repeat\s*\(\s*-1\s*\)|repeat\s*:\s*-1"), "play()/infinite repeats (a scene must be finite and seekable)"),
]


def check_scene(source: str, props: dict) -> list[str]:
    """Warnings about a scene's code: they go back to Claude with the tool result, so it can fix them."""
    warnings: list[str] = []
    scan = _SceneScan()
    try:
        scan.feed(source)
        scan.close()
    except Exception as err:  # noqa: BLE001 - a parser hiccup is only a warning
        warnings.append(f"Could not fully parse the markup: {err}")
    dupes = sorted({i for i in scan.ids if scan.ids.count(i) > 1})
    if dupes:
        warnings.append("Duplicate data-id values (each must be unique): " + ", ".join(dupes))
    if scan.unlabelled:
        warnings.append("Visible elements without a data-id (comments can't target them): " + "; ".join(scan.unlabelled[:6]))
    holes = set(HOLE_RE.findall(source))
    missing = sorted(h for h in holes if not h.startswith("brand.") and h not in props)
    if missing:
        warnings.append("Holes with no matching prop: " + ", ".join("{{" + h + "}}" for h in missing))
    for rx, what in FORBIDDEN:
        if rx.search(source):
            warnings.append(f"Uses {what}.")
    # colours written as hex outside the script; url(#id) and href="#id" references are not colours
    markup = re.sub(r"<script[\s\S]*?</script>", "", source)
    markup = re.sub(r"url\(\s*['\"]?#[^)]*\)|href\s*=\s*['\"]#[^'\"]*['\"]", "", markup)
    hexes = sorted(set(re.findall(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", markup)))
    if hexes:
        warnings.append("Hard-coded colours " + ", ".join(hexes[:6]) + ": use the brand CSS variables (var(--accent) ...) instead.")
    # code shown in a p-code panel is read line by line with the voice, not as words on the page, so its
    # props don't count toward the word budget (the player's layout report leaves them out too)
    code_keys = {
        k
        for block in re.findall(r"<pre\b[^>]*\bp-code\b[^>]*>([\s\S]*?)</pre>", source, re.IGNORECASE)
        for k in HOLE_RE.findall(block)
    }
    prop_words = sum(
        len(str(v).split()) for k, v in props.items() if isinstance(v, str) and k not in code_keys and not str(v).startswith("asset://")
    )
    if scan.words + prop_words > 40:
        warnings.append(f"About {scan.words + prop_words} words of text in this scene: keep each moment to 12 words or fewer.")
    if "<script" not in source:
        warnings.append("No <script>: nothing animates in this scene.")
    warnings += kitdata.unknown_names(source)  # an icon or logo the explainer kit doesn't have
    warnings += kitdata.shape_hints(source)  # a diagram component drawn as a card with an icon, which the library draws
    return warnings


def check_thumbnail(source: str, props: dict) -> list[str]:
    """The scene checks, as they apply to a still: a script is optional (anything it animates must be in
    place by the frame the thumbnail is taken at), and the word limit is the thumbnail's own (3 to 5)."""
    warnings = [w for w in check_scene(source, props) if not w.startswith(("No <script>", "About "))]
    # the words a viewer reads: the markup's text with every {{hole}} filled from the props
    filled = HOLE_RE.sub(lambda m: html_escape(str(props.get(m.group(1), "x"))), source)
    scan = _SceneScan()
    try:
        scan.feed(filled)
        scan.close()
    except Exception:  # noqa: BLE001 - check_scene has already reported a markup problem
        pass
    # the series band, the episode badge and the logo (data-badge) are the series' mark, and a diagram's captions
    # (data-diagram) are read as a picture: neither is the message
    words = scan.words - scan.badge_words
    limit = THUMBNAIL_SERIES_WORDS if scan.diagram else THUMBNAIL_WORDS
    if words > limit:
        what = " (the eyebrow, the topic and the hook)" if scan.diagram else ""
        warnings.append(f"About {words} words on the thumbnail: keep it to 1 to {limit} very large words that add to the title{what}.")
    return warnings


def thumbnail_colour_warnings(stats: dict) -> list[str]:
    """What the colour check (render.thumbnail_feed) says about a thumbnail in YouTube's feed: mostly pale
    (graph paper, white) blends into the white page; too little that is dark or strongly coloured doesn't
    stand out on either page."""
    pale, bold = float(stats.get("pale") or 0), float(stats.get("dark") or 0) + float(stats.get("vivid") or 0)
    out = []
    if pale > 0.5:
        out.append(f"{round(pale * 100)}% of the thumbnail is pale (paper or white): it blends into YouTube's white page. Put a dark or saturated field behind at least half of it.")
    if bold < 0.35:
        out.append(f"Only {round(bold * 100)}% of it is dark or strongly coloured: give it a bold colour field and a bigger hero so it stands out in the feed.")
    return out


# ── the store ──────────────────────────────────────────────────────────────────


class Store:
    def __init__(self, root: Path = DATA_DIR):
        self.root = Path(root)
        self.projects_dir = self.root / "projects"
        self.kits_dir = self.root / "brand-kits"
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.kits_dir.mkdir(parents=True, exist_ok=True)
        self._locks: dict[str, threading.RLock] = defaultdict(threading.RLock)
        self._locks_guard = threading.Lock()
        # the YouTube playlists and Udemy courses the videos are arranged in (collections.json)
        self.collections = pb.Collections(self.root)
        self._seed_kits()

    def lock(self, key: str) -> threading.RLock:
        with self._locks_guard:
            return self._locks[key]

    # ── brand kits ──

    def _seed_kits(self) -> None:
        """Each built-in kit (the two AlgoInsight looks, the two Zema Global ones) is added once. The first run
        gets them all, and a kit added in a later version reaches an existing install too. A built-in kit the
        user deleted stays deleted: `seeded-kits.json` (next to brand-kits, so the kit list never reads it)
        remembers which kits this install was offered."""
        offered_file = self.root / "seeded-kits.json"
        offered = read_json(offered_file)
        if isinstance(offered, dict) and isinstance(offered.get("ids"), list):
            offered_ids = {str(i) for i in offered["ids"]}
        elif any(p.is_dir() for p in self.kits_dir.iterdir()):
            offered_ids = set(LEGACY_SEED_IDS)  # an install from before the list: it had the AlgoInsight kits
        else:
            offered_ids = set()
        self._upgrade_seed_kits()
        before = set(offered_ids) if offered_file.exists() else None
        for kit in SEED_KITS:
            if kit["id"] not in offered_ids and not (self.kits_dir / kit["id"]).exists():
                self._write_seed_kit(kit)
            offered_ids.add(kit["id"])
        if offered_ids != before:
            write_json(offered_file, {"ids": sorted(offered_ids)})

    def _write_seed_kit(self, kit: dict) -> None:
        """Writes one built-in kit and copies its logo and icon from the seed folder."""
        kit = json.loads(json.dumps(kit))
        logo = kit.pop("_logoSeed", None)
        icon = kit.pop("_iconSeed", None)
        folder = self.kits_dir / kit["id"]
        folder.mkdir(parents=True, exist_ok=True)
        if logo and (SEED_DIR / logo).exists():
            shutil.copyfile(SEED_DIR / logo, folder / ("logo" + Path(logo).suffix))
            kit["logo"] = "logo" + Path(logo).suffix
        if icon and (SEED_DIR / icon).exists():
            shutil.copyfile(SEED_DIR / icon, folder / ("icon" + Path(icon).suffix))
            kit["icon"] = "icon" + Path(icon).suffix
        kit["createdAt"] = kit["updatedAt"] = now()
        kit["seedVersion"] = SEED_VERSION
        write_json(folder / "kit.json", kit)

    def _upgrade_seed_kits(self) -> None:
        """Kits seeded by an earlier version catch up with the seed. One the user never edited (its updatedAt is
        still its createdAt) takes the seed as it now is, logo and icon included: the built-in look itself
        changed (the Zema Global kits now follow the Zema walkthrough film). One the user edited only gets the
        fields it is missing; anything they changed stays as it is."""
        for seed in SEED_KITS:
            folder = self.kits_dir / seed["id"]
            kit = read_json(folder / "kit.json")
            if not kit or kit.get("seedVersion", 1) >= SEED_VERSION:
                continue
            if kit.get("updatedAt") == kit.get("createdAt"):
                fresh = json.loads(json.dumps(seed))
                for which in ("logo", "icon"):
                    src = fresh.pop(f"_{which}Seed", None)
                    if src and (SEED_DIR / src).exists():
                        for old in folder.glob(which + ".*"):
                            old.unlink()
                        shutil.copyfile(SEED_DIR / src, folder / (which + Path(src).suffix))
                        fresh[which] = which + Path(src).suffix
                    else:
                        fresh[which] = kit.get(which)
                fresh["createdAt"] = fresh["updatedAt"] = kit.get("createdAt") or now()
                fresh["seedVersion"] = SEED_VERSION
                write_json(folder / "kit.json", fresh)
                continue
            for key in ("theme", "tagline", "wordmark", "style", "background", "frame"):
                if not kit.get(key) and seed.get(key):
                    kit[key] = seed[key]
            kit["fonts"] = {**seed.get("fonts", {}), **(kit.get("fonts") or {})}
            kit["extras"] = {**seed.get("extras", {}), **(kit.get("extras") or {})}
            icon = seed.get("_iconSeed")
            if icon and not kit.get("icon") and (SEED_DIR / icon).exists():
                shutil.copyfile(SEED_DIR / icon, folder / ("icon" + Path(icon).suffix))
                kit["icon"] = "icon" + Path(icon).suffix
            kit["seedVersion"] = SEED_VERSION
            write_json(folder / "kit.json", kit)

    def list_kits(self) -> list[dict]:
        kits = []
        for folder in sorted(self.kits_dir.iterdir()):
            kit = read_json(folder / "kit.json")
            if kit:
                kits.append(kit)
        kits.sort(key=lambda k: (not k.get("builtin"), k.get("name", "").lower()))
        return kits

    def get_kit(self, kit_id: str | None) -> dict | None:
        if not kit_id or not ID_RE.match(kit_id):
            return None
        return read_json(self.kits_dir / kit_id / "kit.json")

    def kit_logo_path(self, kit_id: str, which: str = "logo") -> Path | None:
        """The kit's logo, or with which="icon" the square icon its paper logo card shows."""
        kit = self.get_kit(kit_id)
        if not kit or not kit.get(which):
            return None
        p = self.kits_dir / kit_id / kit[which]
        return p if p.exists() else None

    def normalize_kit(self, data: dict, base: dict | None = None) -> dict:
        """Validates a kit coming from the page or from Claude, filling gaps from `base` or the defaults."""
        base = base or DEFAULT_KIT
        kit: dict = {}
        kit["name"] = str(data.get("name") or base.get("name") or "Brand kit").strip()[:60]
        palette = dict(base.get("palette", {}))
        for role in PALETTE_ROLES:
            value = (data.get("palette") or {}).get(role)
            if value is not None:
                if not is_hex(value):
                    raise StoreError(f"palette.{role} must be a hex colour like #1a2b3c, not {value!r}")
                palette[role] = value.strip().lower()
        kit["palette"] = palette
        extras = {}
        for key, value in ((data.get("extras") if data.get("extras") is not None else base.get("extras")) or {}).items():
            name = re.sub(r"[^a-z0-9-]+", "-", str(key).lower()).strip("-")[:24]
            if name and is_hex(value):
                extras[name] = value.strip().lower()
        kit["extras"] = dict(list(extras.items())[:16])
        theme = data.get("theme", base.get("theme", "plain"))
        kit["theme"] = theme if theme in THEMES else "plain"
        kit["tagline"] = str(data.get("tagline", base.get("tagline", "")) or "")[:80]
        kit["wordmark"] = str(data.get("wordmark", base.get("wordmark", "")) or "")[:40]
        fonts = dict(base.get("fonts", {}))
        for role in ("display", "body", "mono", "hand"):
            value = (data.get("fonts") or {}).get(role)
            if value:
                fonts[role] = re.sub(r"[^\w .'-]+", "", str(value)).strip()[:60] or fonts.get(role)
        kit["fonts"] = fonts
        radius = data.get("radius", base.get("radius", 12))
        kit["radius"] = max(0, min(64, int(radius))) if isinstance(radius, (int, float)) else 12
        motion = data.get("motion", base.get("motion", "snappy"))
        kit["motion"] = motion if motion in MOTION_STYLES else "snappy"
        kit["background"] = str(data.get("background", base.get("background", "")) or "")[:2000]
        kit["style"] = str(data.get("style", base.get("style", "")) or "")[:2000]
        kit["frame"] = normalize_frame(data.get("frame"), base.get("frame"))
        end = {**(base.get("endCard") or {}), **(data.get("endCard") or {})}
        kit["endCard"] = {
            "enabled": bool(end.get("enabled", True)),
            "headline": str(end.get("headline", ""))[:120],
            "cta": str(end.get("cta", ""))[:120],
            "url": str(end.get("url", ""))[:120],
        }
        return kit

    def create_kit(self, data: dict, base_id: str | None = None) -> dict:
        base = self.get_kit(base_id) if base_id else None
        kit = self.normalize_kit(data, base)
        kit_id = slugify(kit["name"], "kit")[:30] + "-" + uuid.uuid4().hex[:4]
        kit.update(id=kit_id, builtin=False, logo=None, icon=None, createdAt=now(), updatedAt=now())
        folder = self.kits_dir / kit_id
        folder.mkdir(parents=True)
        for which in ("logo", "icon"):
            if base and base.get(which) and (self.kits_dir / base["id"] / base[which]).exists():
                shutil.copyfile(self.kits_dir / base["id"] / base[which], folder / base[which])
                kit[which] = base[which]
        write_json(folder / "kit.json", kit)
        return kit

    def update_kit(self, kit_id: str, data: dict) -> dict:
        with self.lock("kit:" + kit_id):
            old = self.get_kit(kit_id)
            if not old:
                raise StoreError("No such brand kit.", 404)
            kit = self.normalize_kit(data, old)
            kit.update(id=kit_id, builtin=old.get("builtin", False), logo=old.get("logo"), icon=old.get("icon"), createdAt=old.get("createdAt", now()), updatedAt=now())
            write_json(self.kits_dir / kit_id / "kit.json", kit)
            return kit

    def set_kit_logo(self, kit_id: str, filename: str | None, data: bytes | None) -> dict:
        with self.lock("kit:" + kit_id):
            kit = self.get_kit(kit_id)
            if not kit:
                raise StoreError("No such brand kit.", 404)
            folder = self.kits_dir / kit_id
            if kit.get("logo") and (folder / kit["logo"]).exists():
                (folder / kit["logo"]).unlink()
            kit["logo"] = None
            if data:
                ext = os.path.splitext(filename or "")[1].lower()
                if ext not in IMAGE_EXT:
                    raise StoreError("The logo must be a PNG, JPG, WebP, GIF or SVG image.")
                if len(data) > 5 * 1024 * 1024:
                    raise StoreError("The logo is larger than 5 MB.")
                name = "logo" + (".jpg" if ext == ".jpeg" else ext)
                (folder / name).write_bytes(data)
                kit["logo"] = name
            kit["updatedAt"] = now()
            write_json(folder / "kit.json", kit)
            return kit

    def delete_kit(self, kit_id: str) -> None:
        if not self.get_kit(kit_id):
            raise StoreError("No such brand kit.", 404)
        shutil.rmtree(self.kits_dir / kit_id)

    # ── projects ──

    def _dir(self, pid: str) -> Path:
        if not pid or not re.match(r"^[a-z0-9]{6,32}$", pid):
            raise StoreError("No such video.", 404)
        d = self.projects_dir / pid
        if not (d / "project.json").exists():
            raise StoreError("No such video.", 404)
        return d

    def list_projects(self) -> list[dict]:
        out = []
        for folder in self.projects_dir.iterdir():
            p = read_json(folder / "project.json")
            if not p:
                continue
            total = sum(s["duration"] for s in p["scenes"])
            renders = folder / "renders"
            exported = renders.exists() and any(".part" not in f.name and ".audio" not in f.name for f in renders.glob("*.mp4"))
            details = p.get("details") or {}
            out.append(
                {
                    "id": p["id"],
                    "title": p["title"],
                    "aspect": p["aspect"],
                    "scenes": len(p["scenes"]),
                    "duration": round(total, 2),
                    "version": p["version"],
                    "createdAt": p["createdAt"],
                    "updatedAt": p["updatedAt"],
                    "brandKitId": p.get("brandKitId"),
                    # where it goes and how far it has got (the library groups and tags by these)
                    "destination": destination_of(p),
                    "tone": tone_of(p),
                    "collection": p.get("collection"),
                    "status": p.get("status") or {},
                    "progress": self.progress(p, exported),
                    "details": {k: bool(details.get(k)) for k in DESTINATIONS},
                }
            )
        out.sort(key=lambda x: x["updatedAt"], reverse=True)
        return out

    def create_project(
        self,
        title: str = "",
        aspect: str = DEFAULT_ASPECT,
        brand_kit_id: str | None = None,
        settings: dict | None = None,
        target_seconds: float | None = None,
        tone: str | None = None,
        destination: str | None = None,
        collection: dict | None = None,
        script_review: bool | None = None,
    ) -> dict:
        """A new video. What the user chose before making it (the new-video dialog): where it goes (YouTube or
        Udemy, and which playlist or course, at which episode and in which Udemy section), the tone, the
        length, and whether Claude waits for their own words before building scenes."""
        pid = uuid.uuid4().hex[:12]
        if aspect not in ASPECTS:
            aspect = DEFAULT_ASPECT
        if brand_kit_id and not self.get_kit(brand_kit_id):
            brand_kit_id = None
        if brand_kit_id is None:
            kits = self.list_kits()
            brand_kit_id = kits[0]["id"] if kits else None
        kit = self.get_kit(brand_kit_id)
        paper = bool(kit and kit.get("theme") == "paper")
        if paper:
            aspect = "16:9"  # the paper look is the daily films' 16:9 frame
        project = {
            "destination": "youtube",
            # the end screen by default in the paper look (a short in another kit gets one when Claude plans
            # it, or from the settings); the promo is a choice
            "closing": {"logo": True, "url": True, "promo": False, "endscreen": paper},
            "id": pid,
            "title": (title or "Untitled video").strip()[:120],
            "aspect": aspect,
            "fps": FPS,
            "brandKitId": brand_kit_id,
            "brief": {},
            "audio": None,
            "settings": {"model": None, "effort": None, "engine": None, **(settings or {})},
            "targetSeconds": round(float(target_seconds), 1) if target_seconds else None,
            # Claude decides everything and builds in one go (the founder, 2026-11-19: no "Your words" step);
            # the field is kept for older videos, and script_state ignores it
            "scriptReview": False,
            "script": {"approved": False},
            "tone": tone if tone in TONES else DEFAULT_TONE,
            "pronunciations": [dict(p) for p in DEFAULT_PRONUNCIATIONS],
            "voice": json.loads(json.dumps(vc.VOICE)),
            "scenes": [],
            "version": 1,
            "createdAt": now(),
            "updatedAt": now(),
        }
        if destination == "udemy":
            project["destination"] = "udemy"
            project["closing"] = dict(UDEMY_CLOSING)
        if collection:
            # a playlist or course decides the destination (a Udemy course: the logo card, but no web address,
            # promo or end screen)
            self._place(project, collection)
        folder = self.projects_dir / pid
        (folder / "scenes").mkdir(parents=True)
        (folder / "assets").mkdir()
        write_json(folder / "project.json", project)
        if project.get("collection"):
            project["collection"]["order"] = self._renumber(project["collection"]["id"], moved=pid).get(pid, project["collection"]["order"])
        return project

    def get_project(self, pid: str) -> dict:
        p = read_json(self._dir(pid) / "project.json")
        if p is not None:
            # settings a project from before them gets filled in (and saved with its next change)
            p["destination"] = destination_of(p)
            p["closing"] = closing_of(p)
        return p

    def _save(self, pid: str, project: dict) -> dict:
        self._derive(pid, project)
        project["version"] = int(project.get("version", 0)) + 1
        project["updatedAt"] = now()
        write_json(self._dir(pid) / "project.json", project)
        return project

    # ── narration timing ──

    def stage_size(self, p: dict) -> tuple[int, int]:
        kit = self.get_kit(p.get("brandKitId"))
        if kit and kit.get("theme") == "paper":
            return PAPER_STAGE
        return ASPECTS[p["aspect"]]

    def voice_of(self, p: dict, s: dict | None = None) -> dict:
        """The voice a scene is read in: the project's narrator voice, or, for a scene with a speaker, that
        speaker's voice (voice.speaker_voice). A speaker without a voice yet gets a stand-in id, so its scenes
        never look voiced by a narrator clip of the same words; the voice job asks for the voice first."""
        base = p.get("voice") or vc.VOICE
        speaker = (s or {}).get("speaker") or ""
        v = vc.speaker_voice(base, p.get("voices"), speaker)
        return v if v is not None else {**base, "id": f"no-voice-yet-{speaker}", "name": speaker, "missing": True}

    def speakers(self, p: dict) -> list[dict]:
        """Who speaks in this video besides the narrator: [{id, label, scenes, voice}] in order of first line,
        voice None until the user picks one (Voice > Speakers)."""
        people = kitdata.cast_people()
        out: dict[str, dict] = {}
        for s in p["scenes"]:
            for sp in self.scene_speakers(s):
                row = out.setdefault(sp, {"id": sp, "label": (people.get(sp) or {}).get("label") or sp.capitalize(), "scenes": 0,
                                          "voice": ((p.get("voices") or {}).get(sp) or None)})
                row["scenes"] += 1
        return list(out.values())

    def set_voices(self, pid: str, voices: dict) -> dict:
        """The speakers' voices: {speaker: {id, name}}; an empty id removes that speaker's voice. Scenes in a
        changed voice need their audio again (their clip hash changes)."""
        if not isinstance(voices, dict):
            raise StoreError("voices must be an object: {speaker: {id, name}}")
        with self.lock(pid):
            p = self.get_project(pid)
            current = dict(p.get("voices") or {})
            for speaker, v in voices.items():
                sp = self._speaker(speaker)
                if not sp:
                    raise StoreError("The narrator's voice is the video's own voice, not a speaker's.")
                vid = str(v.get("id") or "").strip() if isinstance(v, dict) else ""
                if not vid:
                    current.pop(sp, None)
                    continue
                if not vc.VOICE_ID_RE.match(vid):
                    raise StoreError(f'"{vid}" is not an ElevenLabs voice id (8-40 letters and digits).')
                current[sp] = {"id": vid, "name": str(v.get("name") or sp)[:60]}
            p["voices"] = current
            return self._save(pid, p)

    @staticmethod
    def _speaker(value) -> str:
        try:
            return vc.clean_speaker(value)
        except ValueError as err:
            raise StoreError(str(err)) from err

    def timing(self, pid: str, p: dict, s: dict) -> dict:
        """How a scene's narration sits in time: where the voice starts (lead), how long it speaks, whether the
        audio is current, and each cue's time in seconds from the scene's start."""
        narration = s.get("narration") or ""
        lead = LEAD_SECONDS if s.get("transition", "fade") != "cut" else LEAD_CUT_SECONDS
        if not narration.strip() or s.get("kind") == "endscreen":
            return {"narrated": False, "lead": lead, "speech": 0.0, "voiced": False, "stale": False, "hash": None, "cues": [lead], "words": 0, "chars": 0}
        table = p.get("pronunciations") or []
        text, offsets = vc.spoken(narration, table)
        parts = self.spoken_turns(s, table, text)
        if len(parts) > 1:
            # several voices in one scene (<as meera/>): each turn in its speaker's voice, joined with pauses
            h = vc.turns_hash([(self.voice_of(p, {"speaker": sp}), t) for sp, t in parts])
        else:
            h = vc.clip_hash(text, self.voice_of(p, {**s, "speaker": parts[0][0] if parts else s.get("speaker", "")}))
        clip = vc.load_clip(self._dir(pid) / "voice", h) if (s.get("voice") or {}).get("hash") == h else None
        speech = clip["seconds"] if clip else vc.estimate_seconds(text) + vc.TURN_GAP * max(0, len(parts) - 1)
        cues = [lead] + [round(lead + t, 3) for t in vc.cue_times(text, offsets, speech, clip["charTimes"] if clip else None)]
        out = {
            "narrated": True,
            "lead": lead,
            "speech": round(speech, 3),
            "voiced": bool(clip),
            "stale": bool(s.get("voice")) and not clip,
            "hash": h,
            "cues": cues,
            "words": vc.words(text),
            "chars": len(text),
            "spoken": text,
        }
        if len(parts) > 1:
            out["turns"] = [list(x) for x in parts]
        return out

    @staticmethod
    def spoken_turns(s: dict, table: list[dict], text: str) -> list[tuple[str, str]]:
        """The scene's turns [(speaker, spoken text)]; a mark that isn't a cast id leaves the scene one turn (the
        narration check reports it). When the turns don't join back into the scene's spoken text exactly (a
        pronunciation across a voice change), the scene is one turn too, so cues never drift."""
        try:
            parts = vc.spoken_turns(s.get("narration") or "", table, s.get("speaker") or "")
        except ValueError:
            return [(s.get("speaker") or "", text)]
        if len(parts) > 1 and " ".join(t for _, t in parts) != text:
            return [(parts[0][0], text)]
        return parts

    @staticmethod
    def scene_speakers(s: dict) -> list[str]:
        """Everyone who speaks in a scene besides the narrator, in order (the scene's speaker and its voice changes)."""
        try:
            parts = vc.turns(s.get("narration") or "", s.get("speaker") or "")
        except ValueError:
            parts = [(s.get("speaker") or "", s.get("narration") or "")]
        seen: list[str] = []
        for sp, _ in parts:
            if sp and sp not in seen:
                seen.append(sp)
        return seen

    def _derive(self, pid: str, p: dict) -> None:
        """Narrated scenes take their length from the speech (snapped to whole frames)."""
        for s in p["scenes"]:
            s.setdefault("kind", "scene")
            t = self.timing(pid, p, s)
            if t["narrated"]:
                total = t["lead"] + t["speech"] + TAIL_SECONDS + float(s.get("hold") or 0)
                s["duration"] = round(math.ceil(total * FPS - 1e-6) / FPS, 3)

    def delete_project(self, pid: str) -> None:
        cid = ((read_json(self._dir(pid) / "project.json") or {}).get("collection") or {}).get("id")
        shutil.rmtree(self._dir(pid))
        if cid:
            self._renumber(cid)  # the episodes after it move up one

    def update_project(self, pid: str, fields: dict, base_version: int | None = None) -> dict:
        """Title, aspect, brand kit, soundtrack or Claude settings, from the page or from Claude."""
        with self.lock(pid):
            p = self.get_project(pid)
            if base_version is not None and base_version != p["version"]:
                raise StoreError("The video changed in the meantime. Reload and try again.", 409)
            old_cid = (p.get("collection") or {}).get("id")
            if "title" in fields:
                p["title"] = str(fields["title"] or "Untitled video").strip()[:120]
            if "aspect" in fields:
                if fields["aspect"] not in ASPECTS:
                    raise StoreError("aspect must be one of " + ", ".join(ASPECTS))
                p["aspect"] = fields["aspect"]
            if "brandKitId" in fields:
                kit = self.get_kit(fields["brandKitId"]) if fields["brandKitId"] else None
                if fields["brandKitId"] and not kit:
                    raise StoreError("No such brand kit.", 404)
                p["brandKitId"] = fields["brandKitId"]
                if kit and kit.get("theme") == "paper":
                    p["aspect"] = "16:9"
            if "targetSeconds" in fields:
                v = fields["targetSeconds"]
                p["targetSeconds"] = round(max(10.0, min(MAX_TOTAL_SECONDS, float(v))), 1) if v else None
            if "scriptReview" in fields:
                p["scriptReview"] = bool(fields["scriptReview"])
            if "tone" in fields:
                if fields["tone"] not in TONES:
                    raise StoreError("tone must be one of " + ", ".join(TONES))
                p["tone"] = fields["tone"]
            if "pronunciations" in fields:
                p["pronunciations"] = _clean_pronunciations(fields["pronunciations"])
            if "audio" in fields:
                audio = fields["audio"]
                if audio and not (self._dir(pid) / "assets" / audio).exists():
                    raise StoreError("No such audio file in this video's assets.")
                p["audio"] = audio or None
            if "brief" in fields and isinstance(fields["brief"], dict):
                p["brief"] = {k: str(v)[:300] for k, v in fields["brief"].items() if v not in (None, "")}
            if "settings" in fields and isinstance(fields["settings"], dict):
                p["settings"] = {**p.get("settings", {}), **{k: v for k, v in fields["settings"].items() if k in ("model", "effort", "engine")}}
            if "destination" in fields:
                d = fields["destination"]
                if d not in DESTINATIONS:
                    raise StoreError("destination must be youtube or udemy")
                if d == "youtube" and destination_of(p) == "udemy":
                    # back from Udemy: our logo, web address and end screen return; the promo stays a choice
                    p["closing"] = {"logo": True, "url": True, "promo": False, "endscreen": True}
                p["destination"] = d
            if "closing" in fields:
                c = fields["closing"]
                if not isinstance(c, dict):
                    raise StoreError("closing must be an object like {promo: true}")
                if destination_of(p) == "udemy" and any(k in c and bool(c[k]) != UDEMY_CLOSING[k] for k in CLOSING_KEYS):
                    raise StoreError("A Udemy video always shows the AlgoInsight logo card, and never our web address, promo or end screen. Switch it to YouTube to change these.")
                current = closing_of(p)
                for k in CLOSING_KEYS:
                    if k in c:
                        current[k] = bool(c[k])
                p["closing"] = current
            if "collection" in fields:
                # {id, order?, section?} puts it in a playlist or course (the end of it unless an episode number is
                # given); null takes it out
                if fields["collection"]:
                    self._place(p, fields["collection"])
                else:
                    p["collection"] = None
            if "status" in fields:
                p["status"] = self._status_change(p, fields["status"])
            if "details" in fields:
                # the user's own edits on the Details page: merged into what is there, platform by platform
                d = fields["details"]
                if not isinstance(d, dict):
                    raise StoreError("details must be an object like {youtube: {...}, udemy: {...}}")
                p["details"] = self._merge_details(p, d.get("youtube"), d.get("udemy"), replace=False, blog=d.get("blog"))
            if any(k in fields for k in ("destination", "closing", "brandKitId", "collection")):
                self._apply_closing(pid, p)
                self._check_total(pid, p)
            saved = self._save(pid, p)
        if "collection" in fields:
            # the episode numbers close up where it left and make room where it went (outside this video's lock:
            # renumbering takes each other video's own)
            new_cid = (saved.get("collection") or {}).get("id")
            if old_cid and old_cid != new_cid:
                self._renumber(old_cid)
            if new_cid:
                saved["collection"]["order"] = self._renumber(new_cid, moved=pid).get(pid, saved["collection"]["order"])
        return saved

    # ── scenes ──

    @staticmethod
    def _find(p: dict, sid: str) -> dict:
        for s in p["scenes"]:
            if s["id"] == sid:
                return s
        raise StoreError(f"No scene with id {sid!r}. Scenes: " + (", ".join(s["id"] for s in p["scenes"]) or "none yet"), 404)

    def scene_source(self, pid: str, sid: str) -> str | None:
        p = self.get_project(pid)
        s = self._find(p, sid)
        f = self._dir(pid) / s["file"]
        return f.read_text(encoding="utf-8") if f.exists() else None

    @staticmethod
    def _clean_duration(value, default: float = 4.0) -> float:
        try:
            d = float(value)
        except (TypeError, ValueError):
            return default
        return round(max(0.5, min(60.0, d)), 2)

    def write_storyboard(
        self,
        pid: str,
        scenes: list[dict],
        title: str | None = None,
        aspect: str | None = None,
        brief: dict | None = None,
        target_minutes=None,
        plan=None,
        replace_own_words: bool = False,
    ) -> tuple[dict, list[str]]:
        """Sets the ordered scene list. Scenes that keep their id keep their code; dropped scenes are deleted.
        target_minutes changes the length to aim for (only when the user asked for one); plan is the shape
        and length chosen for the topic. A scene's narration in the user's own words changes only with
        replace_own_words."""
        with self.lock(pid):
            p = self.get_project(pid)
            if not isinstance(scenes, list) or not scenes:
                raise StoreError("scenes must be a non-empty list")
            if len(scenes) > MAX_SCENES:
                raise StoreError(f"At most {MAX_SCENES} scenes.")
            old = {s["id"]: s for s in p["scenes"]}
            closing_ids = {sid for sid, s in old.items() if s.get("kind") in CLOSING_KINDS}
            new_list, seen, notes = [], set(), []
            wants_end = False
            for raw in scenes:
                sid = str(raw.get("id", "")).strip().lower()
                # the promo and the end screen come from the video's settings, not the storyboard: an end
                # screen in the plan only turns that setting on (when the video may have one)
                if raw.get("kind") in CLOSING_KINDS or sid in closing_ids:
                    wants_end = wants_end or raw.get("kind") == "endscreen" or old.get(sid, {}).get("kind") == "endscreen"
                    continue
                if not ID_RE.match(sid):
                    raise StoreError(f"Scene id {sid!r} must be lowercase letters, digits and dashes (for example s1 or hook).")
                if sid in seen:
                    raise StoreError(f"Scene id {sid!r} is used twice.")
                seen.add(sid)
                transition = raw.get("transition") or old.get(sid, {}).get("transition") or "fade"
                if transition not in TRANSITIONS:
                    transition = "fade"
                prev = old.get(sid, {})
                kind = raw.get("kind") if raw.get("kind") in SCENE_KINDS else prev.get("kind", "scene")
                narration = str(raw.get("narration") or "")[:6000] if "narration" in raw else prev.get("narration", "")
                own = own_words_change(prev, sid, narration, replace_own_words)
                entry = {
                    **(prev or {"props": {}, "levers": [], "rev": 0, "status": "planned"}),
                    "id": sid,
                    "kind": kind,
                    "name": str(raw.get("name") or sid)[:60],
                    "idea": str(raw.get("idea") or prev.get("idea", ""))[:400],
                    "file": f"scenes/{sid}.html",
                    "duration": self._clean_duration(raw.get("duration"), prev.get("duration", 15.0 if kind == "endscreen" else 4.0)),
                    "transition": transition,
                    "label": str(raw.get("label", prev.get("label", "")) or "")[:80],
                    "part": str(raw.get("part", prev.get("part", "")) or "")[:60],
                    "narration": narration,
                    "speaker": self._speaker(raw["speaker"]) if "speaker" in raw else prev.get("speaker", ""),
                    "byUser": own,
                }
                new_list.append(entry)
            if not new_list:
                raise StoreError("The storyboard needs at least one scene of the video's own (the promo and the end screen come from its settings).")
            p["scenes"] = new_list + [old[sid] for sid in old if sid in closing_ids]
            if wants_end and destination_of(p) == "youtube" and not closing_of(p)["endscreen"]:
                p["closing"] = {**closing_of(p), "endscreen": True}
            self._apply_closing(pid, p)
            if len(p["scenes"]) > MAX_SCENES:
                raise StoreError(f"At most {MAX_SCENES} scenes, counting the promo and the end screen.")
            self._derive(pid, p)
            total = sum(s["duration"] for s in p["scenes"])
            if total > MAX_TOTAL_SECONDS:
                raise StoreError(f"The video would be {total / 60:.1f} min long; the limit is {MAX_TOTAL_SECONDS / 60:.0f} min.")
            final = {s["id"] for s in p["scenes"]}
            for sid in old:
                if sid not in final:
                    f = self._dir(pid) / old[sid]["file"]
                    if f.exists():
                        f.unlink()
                    if sid not in closing_ids:
                        notes.append(f"removed scene {sid}")
            if title:
                p["title"] = str(title).strip()[:120]
            if aspect:
                if aspect not in ASPECTS:
                    raise StoreError("aspect must be one of " + ", ".join(ASPECTS))
                kit = self.get_kit(p.get("brandKitId"))
                if kit and kit.get("theme") == "paper" and aspect != "16:9":
                    notes.append("the paper look is 16:9, so the aspect stays 16:9")
                else:
                    p["aspect"] = aspect
            if isinstance(brief, dict):
                p["brief"] = {k: str(v)[:300] for k, v in brief.items() if v not in (None, "")}
            if target_minutes is not None:
                try:
                    minutes = float(target_minutes)
                except (TypeError, ValueError):
                    raise StoreError("targetMinutes must be a number of minutes, like 0.75 or 12.") from None
                p["targetSeconds"] = round(max(10.0, min(MAX_TOTAL_SECONDS, minutes * 60)), 1) if minutes > 0 else None
            if plan is not None:
                p["plan"] = clean_plan(plan)
            return self._save(pid, p), notes

    def write_scene(
        self,
        pid: str,
        sid: str,
        source: str,
        props: dict | None = None,
        levers: list | None = None,
        name: str | None = None,
        text: dict | None = None,
    ) -> tuple[dict, list[str]]:
        with self.lock(pid):
            p = self.get_project(pid)
            s = self._find(p, sid)
            if not isinstance(source, str) or not source.strip():
                raise StoreError("html must be the scene's full source")
            if len(source.encode("utf-8")) > MAX_SCENE_BYTES:
                raise StoreError(f"The scene is larger than {MAX_SCENE_BYTES // 1000} KB; split it or simplify it.")
            props = props if isinstance(props, dict) else s.get("props", {})
            if text and isinstance(text.get("narration"), str):
                # before the file is written: words the user rewrote are theirs, and a refusal saves nothing
                s["byUser"] = own_words_change(s, sid, text["narration"][:6000], bool(text.get("replaceOwnWords")))
            write_text(self._dir(pid) / s["file"], source)
            s["props"] = _clean_props(props)
            for key in ("narration", "label", "part"):
                if text and isinstance(text.get(key), str):
                    s[key] = text[key][:6000 if key == "narration" else 80]
            if text and isinstance(text.get("speaker"), str):
                s["speaker"] = self._speaker(text["speaker"])
            if isinstance(levers, list):
                s["levers"] = _clean_levers(levers)
            if name:
                s["name"] = str(name)[:60]
            s["status"] = "written"
            s["rev"] = int(s.get("rev", 0)) + 1
            return self._save(pid, p), self._scene_warnings(p, s, source)

    def patch_scene(self, pid: str, sid: str, edits: list[dict]) -> tuple[dict, list[str], int]:
        """Exact find-and-replace edits, applied all or none. Returns (project, warnings, replacements)."""
        with self.lock(pid):
            p = self.get_project(pid)
            s = self._find(p, sid)
            f = self._dir(pid) / s["file"]
            if not f.exists():
                raise StoreError(f"Scene {sid} has no code yet; use write_scene first.")
            text = f.read_text(encoding="utf-8")
            if not isinstance(edits, list) or not edits:
                raise StoreError("edits must be a non-empty list of {find, replace}")
            count_total = 0
            for i, e in enumerate(edits, 1):
                find, repl = e.get("find"), e.get("replace")
                if not isinstance(find, str) or not find or not isinstance(repl, str):
                    raise StoreError(f"Edit {i}: find must be non-empty text and replace must be text.")
                n = text.count(find)
                if n == 0:
                    raise StoreError(f"Edit {i}: the text to find is not in scene {sid} (no edit was applied). Call read_scene to see the current code; find must match exactly, including spaces.")
                if n > 1 and not e.get("all"):
                    raise StoreError(f"Edit {i}: the text to find occurs {n} times in scene {sid} (no edit was applied). Add surrounding text so it is unique, or set all: true.")
                text = text.replace(find, repl) if e.get("all") else text.replace(find, repl, 1)
                count_total += n if e.get("all") else 1
            write_text(f, text)
            s["rev"] = int(s.get("rev", 0)) + 1
            return self._save(pid, p), self._scene_warnings(p, s, text), count_total

    def set_props(self, pid: str, sid: str, props: dict, replace: bool = False) -> dict:
        with self.lock(pid):
            p = self.get_project(pid)
            s = self._find(p, sid)
            if not isinstance(props, dict):
                raise StoreError("props must be an object")
            s["props"] = _clean_props(props if replace else {**s.get("props", {}), **props})
            s["rev"] = int(s.get("rev", 0)) + 1
            return self._save(pid, p)

    def update_timeline(self, pid: str, changes: list[dict] | None = None, order: list[str] | None = None) -> dict:
        """Durations and transitions per scene, and/or a new order (every scene id once)."""
        with self.lock(pid):
            p = self.get_project(pid)
            for c in changes or []:
                s = self._find(p, str(c.get("id")))
                if "duration" in c:
                    self._set_length(pid, p, s, c["duration"])
                if "transition" in c:
                    if c["transition"] not in TRANSITIONS:
                        raise StoreError("transition must be one of " + ", ".join(TRANSITIONS))
                    s["transition"] = c["transition"]
                if "name" in c:
                    s["name"] = str(c["name"])[:60]
                s["rev"] = int(s.get("rev", 0)) + 1
            if order:
                # the closing scenes (promo, end screen) always stay last, so order lists only the rest
                tail = [s for s in p["scenes"] if s.get("kind") in CLOSING_KINDS]
                order = [i for i in order if i not in {s["id"] for s in tail}]
                ids = [s["id"] for s in p["scenes"] if s.get("kind") not in CLOSING_KINDS]
                if sorted(order) != sorted(ids):
                    raise StoreError("order must list every scene id exactly once: " + ", ".join(ids))
                by_id = {s["id"]: s for s in p["scenes"]}
                p["scenes"] = [by_id[i] for i in order] + tail
            self._check_total(pid, p)
            return self._save(pid, p)

    def edit_scene(self, pid: str, sid: str, fields: dict, base_rev: int | None) -> dict:
        """A direct edit from the page's properties panel or code view."""
        with self.lock(pid):
            p = self.get_project(pid)
            s = self._find(p, sid)
            if base_rev is not None and base_rev != s.get("rev", 0):
                raise StoreError("This scene changed in the meantime (Claude or Undo edited it). Your view is now up to date; make the change again.", 409)
            if "source" in fields:
                source = fields["source"]
                if not isinstance(source, str) or not source.strip():
                    raise StoreError("The code can't be empty.")
                if len(source.encode("utf-8")) > MAX_SCENE_BYTES:
                    raise StoreError("The scene is too large.")
                write_text(self._dir(pid) / s["file"], source)
                s["status"] = "written"
            if "props" in fields:
                if not isinstance(fields["props"], dict):
                    raise StoreError("props must be an object")
                s["props"] = _clean_props(fields["props"])
            if "narration" in fields:
                text = str(fields["narration"] or "")[:6000]
                if text != s.get("narration", ""):
                    s["byUser"] = True  # the user's own words: Claude changes them only when asked
                s["narration"] = text
            for key, limit in (("label", 80), ("part", 60)):
                if key in fields:
                    s[key] = str(fields[key] or "")[:limit]
            if "speaker" in fields:
                s["speaker"] = self._speaker(fields["speaker"])
            if "hold" in fields:
                s["hold"] = round(max(0.0, min(30.0, float(fields["hold"] or 0))), 2)
            if "duration" in fields:
                self._set_length(pid, p, s, fields["duration"])
            if "transition" in fields:
                if fields["transition"] not in TRANSITIONS:
                    raise StoreError("transition must be one of " + ", ".join(TRANSITIONS))
                s["transition"] = fields["transition"]
            if "name" in fields:
                s["name"] = str(fields["name"] or s["id"])[:60]
            self._check_total(pid, p)
            s["rev"] = int(s.get("rev", 0)) + 1
            return self._save(pid, p)

    # ── narration, pronunciation, voice, documents ──

    def _set_length(self, pid: str, p: dict, s: dict, wanted) -> None:
        """A narrated scene can't be shorter than its speech: a longer length becomes a hold after the words."""
        t = self.timing(pid, p, s)
        if t["narrated"]:
            base = t["lead"] + t["speech"] + TAIL_SECONDS
            s["hold"] = round(max(0.0, min(30.0, float(wanted) - base)), 2)
        else:
            s["duration"] = self._clean_duration(wanted, s["duration"])

    def _check_total(self, pid: str, p: dict) -> None:
        self._derive(pid, p)
        total = sum(x["duration"] for x in p["scenes"])
        if total > MAX_TOTAL_SECONDS:
            raise StoreError(f"The video would be {total / 60:.1f} min long; the limit is {MAX_TOTAL_SECONDS / 60:.0f} min.")

    def _scene_warnings(self, p: dict, s: dict, source: str) -> list[str]:
        warnings = check_scene(source, s.get("props", {}))
        warnings += vc.check_narration(s.get("narration", ""))
        cues = vc.count_cues(s.get("narration", ""))
        used = [int(n) for n in re.findall(r"\bcue\(\s*(\d+)", source)]
        if used and max(used) > cues:
            warnings.append(f"The script uses cue({max(used)}) but the narration has {cues} <cue/> mark{'s' if cues != 1 else ''}.")
        # a screenshot of the source is for looking at only: it never appears in the video
        refs = self.reference_assets(p)
        shown = sorted({n for n in REF_ASSET_RE.findall(source + " " + json.dumps(s.get("props", {}))) if n in refs})
        if shown:
            warnings.append(f"{', '.join(shown)} {'is a screenshot' if len(shown) == 1 else 'are screenshots'} of the source: a layout reference to look at, never to show. Remove it and draw your own page.")
        return warnings

    def write_script(self, pid: str, entries: list[dict], replace_own_words: bool = False) -> tuple[dict, list[str]]:
        """Narration (and label, part) for many scenes at once: the script, before the scenes' code. A scene's
        narration in the user's own words changes only with replace_own_words."""
        with self.lock(pid):
            p = self.get_project(pid)
            if not isinstance(entries, list) or not entries:
                raise StoreError("scenes must be a non-empty list of {id, narration}")
            notes = []
            for e in entries:
                s = self._find(p, str(e.get("id")))
                if isinstance(e.get("narration"), str):
                    text = e["narration"][:6000]
                    s["byUser"] = own_words_change(s, s["id"], text, replace_own_words)
                    s["narration"] = text
                for key, limit in (("label", 80), ("part", 60)):
                    if isinstance(e.get(key), str):
                        s[key] = e[key][:limit]
                if isinstance(e.get("speaker"), str):
                    s["speaker"] = self._speaker(e["speaker"])
                s["rev"] = int(s.get("rev", 0)) + 1
                for w in vc.check_narration(s.get("narration", "")):
                    notes.append(f"{s['id']}: {w}")
            self._check_total(pid, p)
            return self._save(pid, p), notes

    def set_pronunciations(self, pid: str, entries: list, replace: bool = False) -> dict:
        with self.lock(pid):
            p = self.get_project(pid)
            current = {} if replace else {e["written"]: e for e in p.get("pronunciations") or []}
            for e in _clean_pronunciations(entries):
                current[e["written"]] = e
            p["pronunciations"] = [e for e in current.values() if e["spoken"]]
            return self._save(pid, p)

    def link_voice(self, pid: str, sid: str, h: str) -> dict:
        """Marks a scene as voiced by clip `h` (after Generate voice made or found it)."""
        with self.lock(pid):
            p = self.get_project(pid)
            s = self._find(p, sid)
            s["voice"] = {"hash": h}
            return self._save(pid, p)

    def voice_dir(self, pid: str) -> Path:
        d = self._dir(pid) / "voice"
        d.mkdir(exist_ok=True)
        return d

    @property
    def voice_cache_dir(self) -> Path:
        """Clips shared by every video (content-addressed like each video's own): the same words in the same
        voice are paid for once, so the promo's minute of narration costs nothing after the first video."""
        return self.root / "voice-cache"

    def find_clip(self, pid: str, h: str) -> dict | None:
        """This video's clip for a hash, copying it from the shared cache when only the cache has it."""
        folder = self.voice_dir(pid)
        clip = vc.load_clip(folder, h)
        if clip is None and vc.load_clip(self.voice_cache_dir, h) is not None:
            for ext in (".mp3", ".json"):
                shutil.copyfile(self.voice_cache_dir / f"{h}{ext}", folder / f"{h}{ext}")
            clip = vc.load_clip(folder, h)
        return clip

    def share_clip(self, pid: str, h: str) -> None:
        """Puts a newly made clip in the shared cache."""
        self.voice_cache_dir.mkdir(parents=True, exist_ok=True)
        for ext in (".mp3", ".json"):
            src = self._dir(pid) / "voice" / f"{h}{ext}"
            if src.exists() and not (self.voice_cache_dir / f"{h}{ext}").exists():
                shutil.copyfile(src, self.voice_cache_dir / f"{h}{ext}")

    # ── what the video adds at its end: the promo and the end screen ──

    def _promo_entries(self, pid: str, p: dict, existing: dict) -> list[dict]:
        tpl = promo_template()
        out = []
        for t in tpl["scenes"]:
            s = existing.get(t["id"])
            if s is None:
                write_text(self._dir(pid) / "scenes" / f"{t['id']}.html", (PROMO_DIR / t["file"]).read_text(encoding="utf-8"))
                s = {
                    "id": t["id"], "kind": "promo", "name": t["name"], "idea": t["idea"], "file": f"scenes/{t['id']}.html",
                    "duration": 10.0, "transition": t["transition"], "label": t["label"], "part": tpl["part"], "narration": t["narration"],
                    "props": {}, "levers": [], "rev": 1, "status": "written", "promoVersion": tpl["version"],
                }
            out.append(s)
        # the voice must say the promo's short forms right; an entry the user already has wins
        have = {e["written"] for e in p.get("pronunciations") or []}
        p["pronunciations"] = (p.get("pronunciations") or []) + [dict(e) for e in tpl.get("pronunciations", []) if e["written"] not in have]
        return out

    def _apply_closing(self, pid: str, p: dict) -> None:
        """Puts the closing scenes the settings ask for after the video's own scenes: the AlgoInsight promo
        (paper look only), then the end screen. Turning one off removes its scenes; turning it on again
        rebuilds them (and any voice already made for them is reused for free). A video with no scenes of
        its own gets none yet."""
        closing = closing_of(p)
        p["closing"] = closing
        p["destination"] = destination_of(p)
        kit = self.get_kit(p.get("brandKitId"))
        paper = bool(kit and kit.get("theme") == "paper")
        body = [s for s in p["scenes"] if s.get("kind") not in CLOSING_KINDS]
        old = {s["id"]: s for s in p["scenes"] if s.get("kind") in CLOSING_KINDS}
        tail: list[dict] = []
        if body:
            if closing["promo"] and paper:
                tail += self._promo_entries(pid, p, old)
            if closing["endscreen"]:
                end = next((s for s in old.values() if s.get("kind") == "endscreen"), None)
                if end is None:
                    eid = "end" if all(s["id"] != "end" for s in body) else "end-screen"
                    end = {
                        "id": eid, "kind": "endscreen", "name": "End screen", "idea": "The end screen", "file": f"scenes/{eid}.html",
                        "duration": 18.0, "transition": "tear" if paper else "fade", "label": "", "part": "", "narration": "",
                        "props": {}, "levers": [], "rev": 1, "status": "written",
                    }
                tail.append(end)
        keep = {s["id"] for s in tail}
        for sid, s in old.items():
            if sid not in keep:
                f = self._dir(pid) / s["file"]
                if f.exists():
                    f.unlink()
        p["scenes"] = body + tail

    def docs_dir(self, pid: str) -> Path:
        d = self._dir(pid) / "docs"
        d.mkdir(exist_ok=True)
        return d

    def write_doc(self, pid: str, name: str, content: str) -> str:
        stem = re.sub(r"[^A-Za-z0-9_-]+", "-", os.path.splitext(Path(str(name)).name)[0]).strip("-")[:60] or "notes"
        if not isinstance(content, str) or not content.strip():
            raise StoreError("The document is empty.")
        write_text(self.docs_dir(pid) / f"{stem}.md", content[:400_000])
        return f"{stem}.md"

    def list_docs(self, pid: str) -> list[dict]:
        return [{"name": f.name, "bytes": f.stat().st_size, "at": round(f.stat().st_mtime, 3)} for f in sorted(self.docs_dir(pid).glob("*.md"))]

    def read_doc(self, pid: str, name: str) -> str:
        f = self.docs_dir(pid) / Path(name).name
        if not f.exists():
            raise StoreError("No such document.", 404)
        return f.read_text(encoding="utf-8")

    # ── the reference and the script's review ──

    def set_source(self, pid: str, name: str, text: str) -> dict | None:
        """Keeps a timed transcript's lines as this video's reference: what the video covers (all of it), how long
        it runs (about as long, see length_target), and the wording the script may not copy. None when it has no
        times."""
        lines = parse_source(text)
        if len(lines) < 3:
            return None
        src = {"name": name, "seconds": max(ln["t"] for ln in lines), "lines": lines, "at": now()}
        with self.lock(pid):
            write_json(self._dir(pid) / "source.json", src)
        return src

    def get_source(self, pid: str) -> dict | None:
        return read_json(self._dir(pid) / "source.json")

    def add_references(self, pid: str, frames: list[dict], title: str | None = None, url: str | None = None) -> list[dict]:
        """Screenshots of the source ({t, path, text}, from a transcription) become this video's references:
        each JPEG is copied into the assets as ref-<mm>m<ss>s.jpg, docs/REFERENCES.md lists them, and
        project.references = [{t, asset, text}] in time order. Replaces earlier references. They are layout
        references for Claude (view_references), never assets to show in the video."""
        with self.lock(pid):
            p = self.get_project(pid)
            refs = []
            for f in sorted(frames, key=lambda x: float(x.get("t") or 0))[:MAX_REFERENCES]:
                path = Path(f.get("path") or "")
                if path.suffix.lower() not in (".jpg", ".jpeg") or not path.is_file():
                    continue
                t = max(0.0, float(f.get("t") or 0))
                item = self.save_asset(pid, ref_asset_name(t), path.read_bytes())
                refs.append({"t": round(t, 2), "asset": item["name"], "text": re.sub(r"\s+", " ", str(f.get("text") or "")).strip()[:400]})
            if not refs:
                return []
            p["references"] = refs
            self.write_doc(pid, "REFERENCES.md", references_markdown(refs, title, url))
            self._save(pid, p)
            return refs

    def reference_assets(self, p: dict) -> set[str]:
        """The asset names that are references (screenshots of the source)."""
        return {r["asset"] for r in p.get("references") or [] if isinstance(r, dict) and r.get("asset")}

    def length_target(self, pid: str, p: dict) -> tuple[float | None, str | None, tuple[float, float] | None]:
        """The length a video must land on: (seconds, where it comes from, (lowest, highest)).
        A length the user set wins (90 to 150 percent of it); else a reference's own length (90 to 120 percent:
        the video covers everything the reference covers in about the same time); else none."""
        target = p.get("targetSeconds")
        if target:
            return target, "user", length_window(target)
        src = self.get_source(pid)
        if src and src.get("seconds"):
            t = float(src["seconds"])
            return t, "reference", (t * REF_LOW, min(MAX_TOTAL_SECONDS, t * REF_HIGH))
        return None, None, None

    def plan_review(self, pid: str, p: dict | None = None) -> dict:
        """Where the script stands before any scene code (the plan, shape and length, is asked for in the prompt
        but no longer holds the scenes back: the words step it belonged to is gone):
        - its length: a length the user set (90 to 150 percent of it), else the reference's own length (90 to
          120 percent of it; see length_target);
        - the reference: the narration may not repeat it word for word;
        - no place left for the user's own words ([[you: ...]]): Claude writes everything itself.
        Claude may write scene code only when `problems` is empty."""
        p = p or self.get_project(pid)
        self._derive(pid, p)
        # the length is about the video's own scenes, without the promo and the end screen
        own = [s for s in p["scenes"] if s.get("kind") not in CLOSING_KINDS]
        total = sum(s["duration"] for s in own)
        narrated = [s for s in own if (s.get("narration") or "").strip()]
        problems: list[str] = []
        out: dict = {"total": total, "window": None, "copied": {}, "problems": problems, "waiting": None}
        target, by, window = self.length_target(pid, p)
        if target and window and narrated:
            lo, hi = window
            out["window"] = (lo, hi)
            whose = "the length the user set" if by == "user" else "the reference's length"
            if total < lo - 0.5:
                problems.append(
                    f"The video is {fmt_clock(total)} but {whose} ({fmt_clock(target)}) needs at least {fmt_clock(lo)}. "
                    + ("Add what the topic is still missing (a real example, a real run, a step the viewer needs); never pad."
                       if by == "user" else "Check every point the reference makes is covered; never pad.")
                )
            elif total > hi + 0.5:
                problems.append(
                    f"The video is {fmt_clock(total)} but {whose} ({fmt_clock(target)}) allows at most {fmt_clock(hi)}. "
                    + ("Tighten the script." if by == "user" else
                       "Tighten it: every point the reference makes, each said once and plainly, in fewer and shorter scenes; "
                       "drop extra stories, recaps and asides, never one of its points.")
                )
        # Claude writes the whole script itself: a place left for the user's words would be read out as it stands
        left = [(s["id"], vc.slots(s["narration"])) for s in narrated]
        left = [(sid, asks) for sid, asks in left if asks]
        if left:
            n = sum(len(a) for _, a in left)
            problems.append(
                f"{n} place{'s' if n != 1 else ''} for the user's own words left ({', '.join(sid for sid, _ in left[:12])}): write each one yourself "
                "with write_script (the take, the opinion, the line to remember, in the narrator's voice; a story as a worked example with "
                "someone from the cast, never an invented memory of the user's)."
            )
        src = self.get_source(pid)
        if src:
            grams = source_grams(src["lines"])
            for s in narrated:
                phrases = copied_phrases(s["narration"], grams)
                if phrases:
                    out["copied"][s["id"]] = phrases
            if out["copied"]:
                shown = "; ".join(f'{sid}: "{ph[0]}"' for sid, ph in list(out["copied"].items())[:10])
                problems.append(
                    f"{len(out['copied'])} scene{'s' if len(out['copied']) != 1 else ''} repeat the reference word for word ({COPY_RUN_WORDS} or more of its words in a row): {shown}. Say it your own way."
                )
        state = self.script_state(pid, p)
        if state["waiting"]:
            out["waiting"] = state
        return out

    def script_state(self, pid: str, p: dict | None = None) -> dict:
        """The script and the user's own words, for the page and for Claude:
        - review: the script waits for the user's rewrite before any scene code (on for new videos);
        - approved: the user approved it;
        - narrated, byUser: the video's own narrated scenes, and how many of them the user rewrote;
        - slots: the places still left for the user's own words, [{id, name, asks}];
        - waiting: Claude stops for the user (the review is on, there is a script, it isn't approved yet, and
          some scene still has no code)."""
        p = p or self.get_project(pid)
        own = [s for s in p["scenes"] if s.get("kind") not in CLOSING_KINDS]
        narrated = [s for s in own if (s.get("narration") or "").strip()]
        slots = []
        for s in narrated:
            asks = vc.slots(s["narration"])
            if asks:
                slots.append({"id": s["id"], "name": s.get("name") or s["id"], "asks": asks})
        # the words step is gone (the founder, 2026-11-19): no video waits for the user, an older one that had
        # it switched on included; Claude writes the whole script itself
        review = False
        approved = bool((p.get("script") or {}).get("approved"))
        unbuilt = any(s.get("status") != "written" for s in own)
        return {
            "review": review,
            "approved": approved,
            "narrated": len(narrated),
            "byUser": sum(1 for s in narrated if s.get("byUser")),
            "slots": slots,
            "waiting": review and bool(narrated) and not approved and unbuilt,
        }

    def approve_script(self, pid: str) -> dict:
        """The user approves the script, in their own words: Claude may build the scenes. Refused while a place
        left for their words is still open (the voice would read the note)."""
        with self.lock(pid):
            p = self.get_project(pid)
            st = self.script_state(pid, p)
            if not st["narrated"]:
                raise StoreError("There is no script to approve yet: Claude writes the draft first.")
            if st["slots"]:
                n = sum(len(x["asks"]) for x in st["slots"])
                shown = ", ".join(x["id"] for x in st["slots"][:12])
                raise StoreError(f"{n} place{'s' if n != 1 else ''} still wait{'' if n != 1 else 's'} for your own words ({shown}). Write them in, or take them out, then approve.")
            p["script"] = {"approved": True, "at": now()}
            return self._save(pid, p)

    def reopen_script(self, pid: str) -> dict:
        """Takes the approval back: Claude waits for the user again before writing more scene code."""
        with self.lock(pid):
            p = self.get_project(pid)
            p["script"] = {"approved": False}
            return self._save(pid, p)

    def other_plans(self, pid: str, limit: int = 6) -> list[dict]:
        """The user's other videos, newest first, with the shape and length each took ({title, shape, minutes};
        shape None for one made before plans), so a new plan can be different."""
        out = []
        for d in self.projects_dir.iterdir() if self.projects_dir.exists() else []:
            if d.name == pid or not d.is_dir():
                continue
            q = read_json(d / "project.json")
            if not isinstance(q, dict) or not q.get("scenes"):
                continue
            plan = q.get("plan") or {}
            seconds = sum(float(s.get("duration") or 0) for s in q["scenes"] if s.get("kind") not in CLOSING_KINDS)
            out.append({"title": q.get("title") or d.name, "shape": plan.get("shape"), "minutes": round(seconds / 60, 1), "at": q.get("createdAt") or 0})
        out.sort(key=lambda x: -float(x["at"] or 0))
        return [{k: v for k, v in x.items() if k != "at"} for x in out[:limit]]

    def script_markdown(self, pid: str) -> str:
        """The narration as a readable script, with parts, labels and timings (the chapters come from parts),
        which scenes are in the user's own words and where their words are still needed."""
        p = self.get_project(pid)
        lines = [f"# {p['title']}", ""]
        start, part = 0.0, None
        total = sum(s["duration"] for s in p["scenes"])
        voiced = sum(1 for s in p["scenes"] if self.timing(pid, p, s)["voiced"])
        lines.append(f"Length {fmt_clock(total)}, {len(p['scenes'])} scenes, {voiced} voiced.")
        plan = p.get("plan")
        if plan:
            lines.append(f"Shape: {plan['shape']} ({plan['why']}). Length: about {plan['minutes']:g} min ({plan['lengthWhy']}).")
        lines.append(f"Tone: {tone_of(p)}.")
        chapters = self.chapters(pid, p)
        if chapters:
            lines += ["", "## Chapters", ""] + [f"{fmt_clock(c['start'])} {c['title']}" for c in chapters]
        for i, s in enumerate(p["scenes"], 1):
            if s.get("part") and s["part"] != part:
                part = s["part"]
                lines += ["", f"## {part}"]
            head = f"### {i}. {s['name']} ({fmt_clock(start)}, {s['duration']:.1f} s)" + (f" - label: {s['label']}" if s.get("label") else "")
            lines += ["", head + (" - your words" if s.get("byUser") else "")]
            if s.get("narration"):
                people = kitdata.cast_people()
                name = lambda sp: (people.get(sp) or {}).get("label") or sp.capitalize()
                try:
                    parts = vc.turns(s["narration"], s.get("speaker") or "")
                except ValueError:
                    parts = [(s.get("speaker") or "", s["narration"])]
                many = len(parts) > 1
                for sp, part in parts:
                    said = vc.CUE_RE.sub(" <cue/> ", part).replace("  ", " ").strip()
                    if sp:
                        said = f"**{name(sp)}:** {said}"
                    elif many:
                        said = f"**Narrator:** {said}"
                    lines.append(said)
            elif s.get("kind") == "endscreen":
                lines.append("(end screen)")
            start += s["duration"]
        if self.get_source(pid):
            copied = self.plan_review(pid, p)["copied"]
            if copied:
                lines += ["", "## Wording copied from the reference", ""]
                lines += [f"- {sid}: \"{phrases[0]}\"" for sid, phrases in copied.items()]
        return "\n".join(lines) + "\n"

    def chapters(self, pid: str, p: dict | None = None) -> list[dict]:
        """YouTube chapters: one per part, at the time its first scene starts (the first at 0:00)."""
        p = p or self.get_project(pid)
        out, start, part = [], 0.0, None
        for s in p["scenes"]:
            if s.get("part") and s["part"] != part:
                part = s["part"]
                out.append({"start": round(start, 2), "title": part})
            start += s["duration"]
        if out:
            out[0]["start"] = 0.0
        return out

    # ── publishing: playlists and courses, each video's place, its status and its details ──

    def _placements(self) -> list[dict]:
        """Every video that sits in a playlist or course: {id, title, cid, order, section, createdAt, status}."""
        out = []
        for d in self.projects_dir.iterdir() if self.projects_dir.exists() else []:
            q = read_json(d / "project.json") if d.is_dir() else None
            place = (q or {}).get("collection") if isinstance(q, dict) else None
            if not place or not place.get("id"):
                continue
            seconds = sum(float(s.get("duration") or 0) for s in q.get("scenes") or [])
            out.append({
                "id": q["id"], "title": q.get("title") or d.name, "cid": place["id"], "order": place.get("order") or 0,
                "section": place.get("section"), "createdAt": q.get("createdAt") or 0, "status": q.get("status") or {},
                "duration": round(seconds, 1),
            })
        return out

    def collection_members(self, cid: str) -> list[dict]:
        """A playlist's or course's videos in episode order."""
        members = [m for m in self._placements() if m["cid"] == cid]
        members.sort(key=lambda m: (m["order"], m["createdAt"]))
        return members

    def _renumber(self, cid: str, moved: str | None = None) -> dict:
        """Numbers a collection's videos 1, 2, 3... again after a move, an addition or a removal (the video just
        moved goes to the number it asked for, the others keep their order around it). Writes only the videos
        whose number changed (their place, nothing else: no version bump). Returns {id: number}."""
        members = self.collection_members(cid)
        m = next((x for x in members if x["id"] == moved), None)
        if m:
            members.remove(m)
            members.insert(min(max(int(m["order"]), 1), len(members) + 1) - 1, m)
        numbers = {}
        for i, m in enumerate(members, 1):
            numbers[m["id"]] = i
            if m["order"] == i:
                continue
            with self.lock(m["id"]):
                f = self.projects_dir / m["id"] / "project.json"
                q = read_json(f)
                if isinstance(q, dict) and (q.get("collection") or {}).get("id") == cid:
                    q["collection"] = {**q["collection"], "order": i}
                    write_json(f, q)
        return numbers

    def _place(self, p: dict, where: dict) -> None:
        """Puts the video in a playlist or course ({id, order?, section?}): at that episode number (the end when
        none is given; the videos from there on move down one when _renumber runs after the save), in that Udemy section (by
        default the one of the video before it). A Udemy course makes it a Udemy video, a playlist a YouTube one."""
        if not isinstance(where, dict) or not where.get("id"):
            raise StoreError("collection must be an object like {id, order, section}")
        c = self.collections.get(str(where["id"]))
        if not c:
            raise StoreError("No such playlist or course.", 404)
        members = [m for m in self.collection_members(c["id"]) if m["id"] != p["id"]]
        order = where.get("order")
        order = int(order) if isinstance(order, (int, float)) and not isinstance(order, bool) and order >= 1 else len(members) + 1
        order = min(order, len(members) + 1)
        current = p.get("collection") or {}
        if "section" in where:
            section = str(where.get("section") or "").strip()[:80] or None
        elif current.get("id") == c["id"]:
            section = current.get("section")
        else:
            before = members[order - 2] if order >= 2 else None
            section = before["section"] if before and c["kind"] == "udemy" else None
        p["collection"] = {"id": c["id"], "order": order, "section": section}
        if c["kind"] != destination_of(p):
            p["destination"] = c["kind"]
            if c["kind"] == "youtube":
                p["closing"] = {"logo": True, "url": True, "promo": False, "endscreen": True}

    def placement(self, pid: str, p: dict | None = None) -> dict | None:
        """Where the video sits: its playlist or course, its episode number of how many, its Udemy section, the
        episodes either side and the whole list. None when it is in none (or its collection was deleted)."""
        p = p or self.get_project(pid)
        place = p.get("collection")
        c = self.collections.get(place["id"]) if place and place.get("id") else None
        if not c:
            return None
        members = self.collection_members(c["id"])
        idx = next((i for i, m in enumerate(members) if m["id"] == pid), None)
        if idx is None:
            return None
        return {
            "collection": c,
            "episode": idx + 1,
            "count": len(members),
            "section": place.get("section"),
            "previous": members[idx - 1]["title"] if idx > 0 else None,
            "next": members[idx + 1]["title"] if idx + 1 < len(members) else None,
            "episodes": [{"id": m["id"], "title": m["title"], "episode": i, "section": m["section"]} for i, m in enumerate(members, 1)],
        }

    def list_collections(self) -> list[dict]:
        """The playlists and courses, each with its videos in order ({id, title, episode, section, status,
        duration}), newest collection last."""
        by: dict[str, list] = defaultdict(list)
        for m in self._placements():
            by[m["cid"]].append(m)
        out = []
        for c in self.collections.list():
            members = sorted(by.get(c["id"], []), key=lambda m: (m["order"], m["createdAt"]))
            out.append({
                **c,
                "videos": [{"id": m["id"], "title": m["title"], "episode": i, "section": m["section"], "status": m["status"], "duration": m["duration"]} for i, m in enumerate(members, 1)],
            })
        return out

    def create_collection(self, kind: str, title: str) -> dict:
        try:
            return self.collections.create(kind, title)
        except pb.PublishingError as e:
            raise StoreError(str(e)) from None

    def update_collection(self, cid: str, fields: dict) -> dict:
        try:
            return self.collections.update(cid, fields)
        except pb.PublishingError as e:
            raise StoreError(str(e), 404 if "No such" in str(e) else 400) from None

    def reorder_collection(self, cid: str, ids: list[str]) -> None:
        """The episode order the user dragged: ids first to last (videos left out keep their order after them)."""
        if not self.collections.get(cid):
            raise StoreError("No such playlist or course.", 404)
        members = self.collection_members(cid)
        known = {m["id"] for m in members}
        wanted = [i for i in ids if i in known]
        rest = [m["id"] for m in members if m["id"] not in wanted]
        for n, vid in enumerate(wanted + rest, 1):
            with self.lock(vid):
                f = self.projects_dir / vid / "project.json"
                q = read_json(f)
                if isinstance(q, dict) and (q.get("collection") or {}).get("id") == cid:
                    q["collection"] = {**q["collection"], "order": n}
                    write_json(f, q)

    def delete_collection(self, cid: str) -> None:
        """Deletes a playlist or course. Its videos stay, in no collection."""
        for m in self.collection_members(cid):
            with self.lock(m["id"]):
                f = self.projects_dir / m["id"] / "project.json"
                q = read_json(f)
                if isinstance(q, dict):
                    q["collection"] = None
                    write_json(f, q)
        self.collections.delete(cid)

    @staticmethod
    def _status_change(p: dict, change) -> dict:
        """The user's own marks: {downloaded: bool, uploaded: bool, uploadUrl: "https://..."}. A link counts as
        uploaded. Downloading is also marked by the app itself, when an MP4 is downloaded."""
        if not isinstance(change, dict):
            raise StoreError("status must be an object like {uploaded: true, uploadUrl: ...}")
        st = dict(p.get("status") or {})
        if "downloaded" in change:
            if change["downloaded"]:
                st["downloadedAt"] = st.get("downloadedAt") or now()
            else:
                st.pop("downloadedAt", None)
                st.pop("downloadedFile", None)
        if "uploadUrl" in change:
            url = str(change.get("uploadUrl") or "").strip()
            if url and not pb.url_ok(url):
                raise StoreError("The upload link must be a full address (https://...).")
            if url:
                st["uploadUrl"] = url[:500]
                st["uploadedAt"] = st.get("uploadedAt") or now()
            else:
                st.pop("uploadUrl", None)
        if "uploaded" in change:
            if change["uploaded"]:
                st["uploadedAt"] = st.get("uploadedAt") or now()
            else:
                st.pop("uploadedAt", None)
                st.pop("uploadUrl", None)
        return st

    def mark_downloaded(self, pid: str, file: str) -> dict:
        """The app marks a video downloaded when its MP4 is downloaded from the page."""
        with self.lock(pid):
            p = self.get_project(pid)
            p["status"] = {**(p.get("status") or {}), "downloadedAt": now(), "downloadedFile": file}
            return self._save(pid, p)

    STAGES = ("script", "built", "voiced", "exported", "downloaded", "uploaded")

    def progress(self, p: dict, exported: bool) -> dict:
        """How far a video has got, step by step, and the furthest step reached (stage; "new" before any)."""
        own = [s for s in p.get("scenes") or [] if s.get("kind") not in CLOSING_KINDS]
        narrated = [s for s in own if (s.get("narration") or "").strip()]
        st = p.get("status") or {}
        steps = {
            "script": bool(narrated),
            "built": bool(own) and all(s.get("status") == "written" for s in own),
            "voiced": bool(narrated) and all((s.get("voice") or {}).get("hash") for s in narrated),
            "exported": bool(exported),
            "downloaded": bool(st.get("downloadedAt")),
            "uploaded": bool(st.get("uploadedAt")),
        }
        stage = "new"
        for k in self.STAGES:
            if steps[k]:
                stage = k
        return {"stage": stage, **steps}

    def _merge_details(self, p: dict, youtube, udemy, replace: bool, blog=None) -> dict:
        """Cleans the publishing details (publishing.YOUTUBE_FIELDS, UDEMY_FIELDS and BLOG_FIELDS) and merges them
        into the video's, field by field (replace: the platform's details become exactly these)."""
        d = dict(p.get("details") or {})
        for key, raw, spec in (("youtube", youtube, pb.YOUTUBE_FIELDS), ("udemy", udemy, pb.UDEMY_FIELDS), ("blog", blog, pb.BLOG_FIELDS)):
            if raw is None:
                continue
            try:
                clean = pb.clean_fields(raw, spec)
            except pb.PublishingError as e:
                raise StoreError(f"{key}: {e}") from None
            d[key] = clean if replace else {**(d.get(key) or {}), **clean}
            # a new description from Claude replaces the text the user edited by hand (their "post")
            rewritten = {"youtube": ("description", "hashtags"), "udemy": ("lectureDescription", "objectives")}.get(key, ())
            if "post" not in clean and any(k in clean for k in rewritten):
                d[key].pop("post", None)
            if key == "youtube" and d[key].get("titles") and d[key].get("title") not in d[key]["titles"] and not (raw or {}).get("title"):
                d[key]["title"] = d[key]["titles"][0]  # the first option until the user picks one
        d["at"] = now()
        return d

    def write_details(self, pid: str, youtube: dict | None = None, udemy: dict | None = None, collection: dict | None = None, replace: bool = False) -> tuple[dict, list[str]]:
        """Claude's publishing details for the video (and, with collection, its playlist's or course's own
        details). Returns the project and what a top creator would still fix."""
        with self.lock(pid):
            p = self.get_project(pid)
            if youtube is not None or udemy is not None:
                p["details"] = self._merge_details(p, youtube, udemy, replace)
                p = self._save(pid, p)
        d = p.get("details") or {}
        warnings = []
        for key, raw in (("youtube", youtube), ("udemy", udemy)):
            if raw is not None:
                warnings += [f"{key}: {w}" for w in pb.details_warnings(key, d.get(key) or {})]
        if collection is not None:
            place = self.placement(pid, p)
            if not place:
                warnings.append("collection details not saved: this video is in no playlist or course")
            else:
                self.update_collection(place["collection"]["id"], {"meta": collection})
                if place["collection"]["kind"] == "udemy":
                    meta = (self.collections.get(place["collection"]["id"]) or {}).get("meta") or {}
                    if len((meta.get("description") or "").split()) < 200:
                        warnings.append("course: the description needs 200 words or more (Udemy's minimum)")
                    if len(meta.get("objectives") or []) < 4:
                        warnings.append("course: at least 4 objectives (Udemy's minimum)")
        return p, warnings

    def details_view(self, pid: str) -> dict:
        """Everything the upload needs, for the Details page: the YouTube and Udemy fields, the description as it
        is pasted (with the chapters, the series lines and the website's links), what is still worth fixing, where
        the video sits and how far it has got; and the launch beyond YouTube: the blog post (its fields, address
        and what to fix), the WhatsApp post and whether the Instagram story can be made yet."""
        p = self.get_project(pid)
        d = p.get("details") or {}
        yt, ud, blog = d.get("youtube") or {}, d.get("udemy") or {}, d.get("blog") or {}
        chapters = self.chapters(pid, p)
        series = self.series_of(pid, p)
        renders = self._dir(pid) / "renders"
        exported = renders.exists() and any(".part" not in f.name and ".audio" not in f.name for f in renders.glob("*.mp4"))
        return {
            "destination": destination_of(p),
            "youtube": yt,
            "udemy": ud,
            "at": d.get("at"),
            "chapters": [{"start": c["start"], "clock": fmt_clock(c["start"]), "title": c["title"]} for c in chapters],
            "youtubeDescription": pb.youtube_description(yt, chapters, fmt_clock, series, self.site_links(pid, p)) if yt else "",
            "udemyDescription": pb.udemy_description(ud) if ud else "",
            "warnings": {"youtube": pb.details_warnings("youtube", yt) if yt else [], "udemy": pb.details_warnings("udemy", ud) if ud else []},
            "placement": self.placement(pid, p),
            "status": p.get("status") or {},
            "progress": self.progress(p, exported),
            "site": pb.site_url(),
            "blog": blog,
            "blogUrl": pb.article_url(blog),
            "blogWarnings": pb.blog_warnings(blog, yt.get("primaryKeyword") or "") if blog else [],
            "whatsapp": self.whatsapp_post(pid, p) if yt else "",
            "story": bool(yt.get("title") and p.get("thumbnail") and (self._dir(pid) / THUMBNAIL_FILE).exists()),
        }

    def details_markdown(self, pid: str) -> str:
        """DETAILS.md: every publishing detail of the video in one file (in the publishing kit)."""
        p = self.get_project(pid)
        place = self.placement(pid, p)
        if place:
            c = place["collection"]
            where = f'{"Lecture" if c["kind"] == "udemy" else "Episode"} {place["episode"]} of {place["count"]} in the {pb.KINDS[c["kind"]]} "{c["title"]}"' + (f', section "{place["section"]}"' if place["section"] else "")
        else:
            where = f"For {destination_of(p).capitalize()}, in no playlist or course."
        return pb.details_markdown(p["title"], where, p.get("details") or {}, self.chapters(pid, p), fmt_clock, self.series_of(pid, p), self.site_links(pid, p))

    # ── the launch beyond YouTube: the blog post, the WhatsApp post and the Instagram story ──

    def write_blog(self, pid: str, blog: dict, replace: bool = False) -> tuple[dict, list[str]]:
        """Claude's blog post for the video (publishing.BLOG_FIELDS). Once the video is up, its slug stays: the
        description on YouTube already links to it. Returns the project and what is still worth fixing."""
        note = []
        with self.lock(pid):
            p = self.get_project(pid)
            old = ((p.get("details") or {}).get("blog") or {}).get("slug")
            p["details"] = self._merge_details(p, None, None, replace, blog=blog)
            new = p["details"]["blog"]
            if old and (p.get("status") or {}).get("uploadedAt") and pb.blog_slug(new) != old:
                new["slug"] = old
                note.append(f'the slug stays "{old}": the video is up and its description links there')
            if not new.get("slug") and new.get("title"):
                new["slug"] = pb.slug_of(new["title"])
            p = self._save(pid, p)
        d = p["details"]
        return p, note + pb.blog_warnings(d.get("blog") or {}, (d.get("youtube") or {}).get("primaryKeyword") or "")

    def site_links(self, pid: str, p: dict | None = None, source: str = "youtube", medium: str = "video") -> dict:
        """The website's addresses where one place shares the video: {"writeup": the blog post ("" before there
        is one), "site": the home page}, each marked with the place and the video's slug for analytics."""
        p = p or self.get_project(pid)
        blog = (p.get("details") or {}).get("blog") or {}
        campaign = pb.blog_slug(blog) or slugify(p["title"])
        url = pb.article_url(blog)
        return {"writeup": pb.tracked(url, source, campaign, medium) if url else "", "site": pb.tracked(pb.site_url() + "/", source, campaign, medium)}

    def whatsapp_post(self, pid: str, p: dict | None = None) -> str:
        """The WhatsApp community post (social.whatsapp_post) from the YouTube details, the playlist place, the
        video's YouTube link (once saved in Details) and the blog post."""
        p = p or self.get_project(pid)
        yt = (p.get("details") or {}).get("youtube") or {}
        url = (p.get("status") or {}).get("uploadUrl") or ""
        links = self.site_links(pid, p, "whatsapp", "social")
        return social.whatsapp_post(yt.get("title") or p["title"], self.series_of(pid, p), yt.get("post") or yt.get("description") or "", url if pb.youtube_id(url) else "", links["writeup"])

    def blog_file(self, pid: str) -> tuple[str, str]:
        """The blog post as the website imports it: (blog-<slug>.md, its text). A 404 before there is one."""
        p = self.get_project(pid)
        blog = (p.get("details") or {}).get("blog") or {}
        if not (blog.get("markdown") or "").strip():
            raise StoreError("This video has no blog post yet: ask Claude to write it (Details, Blog).", 404)
        return f"blog-{pb.blog_slug(blog)}.md", pb.blog_file(blog, pb.blog_nav(self.series_of(pid, p)), (p.get("status") or {}).get("uploadUrl") or "")

    def story_page(self, pid: str, thumbnail_jpeg: bytes, font_base: str) -> str:
        """The Instagram story's page (social.story_html) around the rendered thumbnail. A 404 StoreError before
        the video has a YouTube title."""
        p = self.get_project(pid)
        yt = (p.get("details") or {}).get("youtube") or {}
        if not yt.get("title"):
            raise StoreError("The story shows the video's YouTube title: write the YouTube details first.", 404)
        kit = self.get_kit(p.get("brandKitId"))
        icon = None
        if kit:
            f = self.kit_logo_path(kit["id"], "icon") or self.kit_logo_path(kit["id"], "logo")
            icon = social.data_uri(f.read_bytes(), f.suffix) if f else None
        url = ((kit or {}).get("endCard") or {}).get("url") or urllib.parse.urlsplit(pb.site_url()).hostname or ""
        host = re.sub(r"^https?://", "", url).rstrip("/")
        return social.story_html(
            kit=kit,
            title=yt["title"],
            series=self.series_of(pid, p),
            question=social.description_parts(yt.get("post") or yt.get("description") or "")["question"],
            duration=fmt_clock(sum(s["duration"] for s in p["scenes"])),
            thumbnail_jpeg=thumbnail_jpeg,
            icon_uri=icon,
            site_host=host,
            font_base=font_base,
        )

    # ── undo snapshots ──

    def snapshot(self, pid: str, label: str) -> None:
        """Copies project.json, the scene files and the thumbnail, so Undo can put them back."""
        with self.lock(pid):
            d = self._dir(pid)
            hist = d / "history"
            hist.mkdir(exist_ok=True)
            existing = sorted((int(x.name) for x in hist.iterdir() if x.name.isdigit()))
            n = (existing[-1] + 1) if existing else 1
            target = hist / str(n)
            shutil.copytree(d / "scenes", target / "scenes")
            shutil.copyfile(d / "project.json", target / "project.json")
            if (d / THUMBNAIL_FILE).exists():
                shutil.copyfile(d / THUMBNAIL_FILE, target / THUMBNAIL_FILE)
            write_json(target / "meta.json", {"label": label, "at": now()})
            for old in existing[: max(0, len(existing) + 1 - MAX_SNAPSHOTS)]:
                shutil.rmtree(hist / str(old), ignore_errors=True)

    def undo_info(self, pid: str) -> dict | None:
        hist = self._dir(pid) / "history"
        if not hist.exists():
            return None
        existing = sorted((int(x.name) for x in hist.iterdir() if x.name.isdigit()))
        if not existing:
            return None
        meta = read_json(hist / str(existing[-1]) / "meta.json", {})
        return {"label": meta.get("label", "the last change"), "at": meta.get("at"), "count": len(existing)}

    def undo(self, pid: str) -> dict:
        with self.lock(pid):
            d = self._dir(pid)
            hist = d / "history"
            existing = sorted((int(x.name) for x in hist.iterdir() if x.name.isdigit())) if hist.exists() else []
            if not existing:
                raise StoreError("Nothing to undo.", 409)
            snap = hist / str(existing[-1])
            current = self.get_project(pid)
            restored = read_json(snap / "project.json")
            shutil.rmtree(d / "scenes")
            shutil.copytree(snap / "scenes", d / "scenes")
            # the thumbnail as it was then (a snapshot without one is from before it existed)
            if (snap / THUMBNAIL_FILE).exists():
                shutil.copyfile(snap / THUMBNAIL_FILE, d / THUMBNAIL_FILE)
            else:
                (d / THUMBNAIL_FILE).unlink(missing_ok=True)
            shutil.rmtree(snap)
            # versions only go up, so the page and any running export notice the change
            restored["version"] = current["version"]
            for s in restored["scenes"]:
                s["rev"] = int(s.get("rev", 0)) + 1000
            if restored.get("thumbnail"):
                restored["thumbnail"]["rev"] = int(restored["thumbnail"].get("rev", 0)) + 1000
            if not (d / THUMBNAIL_FILE).exists():
                restored["thumbnail"] = None
            return self._save(pid, restored)

    # ── assets ──

    def assets_dir(self, pid: str) -> Path:
        return self._dir(pid) / "assets"

    def list_assets(self, pid: str) -> list[dict]:
        out = []
        for f in sorted(self.assets_dir(pid).iterdir()):
            if not f.is_file() or f.suffix == ".tmp":
                continue
            item = {"name": f.name, "kind": asset_kind(f.name), "bytes": f.stat().st_size}
            size = image_size(f) if item["kind"] == "image" else None
            if size:
                item["width"], item["height"] = size
            meta = self.asset_meta(pid, f.name)
            if meta:  # a b-roll clip or a stock photo: its length, size and where it came from
                item.update({k: meta[k] for k in ("seconds", "width", "height", "fps", "source", "state") if meta.get(k) is not None})
            out.append(item)
        # clips still converting after an upload (broll.Clips): listed so the page can show them coming
        meta_dir = self.assets_dir(pid) / ".meta"
        if meta_dir.exists():
            for m in sorted(meta_dir.glob("*.json")):
                name = m.name[: -len(".json")]
                meta = read_json(m) or {}
                if meta.get("state") == "converting" and not (self.assets_dir(pid) / name).exists():
                    out.append({"name": name, "kind": meta.get("kind") or "video", "bytes": 0, "state": "converting", "source": meta.get("source")})
        return out

    def asset_meta(self, pid: str, name: str) -> dict | None:
        """What the b-roll import or conversion recorded about an asset (assets/.meta/<name>.json), or None."""
        f = self.assets_dir(pid) / ".meta" / f"{Path(name).name}.json"
        return read_json(f) if f.exists() else None

    def save_asset(self, pid: str, filename: str, data: bytes) -> dict:
        name = safe_asset_name(filename)
        ext = os.path.splitext(name)[1]
        if ext not in ASSET_EXT:
            raise StoreError(f"{ext or 'This file type'} is not supported. Use images, audio, video, PDF, text or font files.")
        if ext in VIDEO_EXT:
            # a clip is converted before it is used (broll.Clips, from the upload route; import_broll for stock)
            raise StoreError("Videos are added through the upload (the paperclip), which converts them for the video, or import_broll for stock clips.")
        if len(data) > MAX_ASSET_BYTES:
            raise StoreError(f"The file is larger than {MAX_ASSET_BYTES // (1024 * 1024)} MB.")
        if ext.lower() == ".excalidraw":
            parse_drawing(data)  # refused when it isn't an Excalidraw drawing
        folder = self.assets_dir(pid)
        stem, i = os.path.splitext(name)[0], 2
        while (folder / name).exists():
            if (folder / name).read_bytes() == data:  # same file again: reuse it
                break
            name = f"{stem}-{i}{ext}"
            i += 1
        (folder / name).write_bytes(data)
        f = folder / name
        item = {"name": name, "kind": asset_kind(name), "bytes": len(data)}
        size = image_size(f) if item["kind"] == "image" else None
        if size:
            item["width"], item["height"] = size
        return item

    def asset_path(self, pid: str, name: str) -> Path:
        safe = Path(name).name
        f = self.assets_dir(pid) / safe
        if safe != name or not f.is_file():
            raise StoreError("No such asset.", 404)
        return f

    def read_drawing(self, pid: str, name: str) -> dict:
        """One of the user's Excalidraw drawings (an uploaded .excalidraw asset): its elements, bounds and texts
        (drawing_elements)."""
        name = name.strip()
        if not name.lower().endswith(".excalidraw"):
            name += ".excalidraw"
        try:
            f = self.asset_path(pid, name)
        except StoreError:
            drawings = [a["name"] for a in self.list_assets(pid) if a["kind"] == "drawing"]
            raise StoreError(f"No drawing named {name}." + (f" Drawings: {', '.join(drawings)}." if drawings else " The user hasn't uploaded one yet."), 404) from None
        return drawing_elements(parse_drawing(f.read_bytes()))

    def delete_asset(self, pid: str, name: str) -> None:
        self.asset_path(pid, name).unlink()
        (self.assets_dir(pid) / ".meta" / f"{Path(name).name}.json").unlink(missing_ok=True)

    # ── chat ──

    # The page reads chat.json (totals, a pending question) while a turn rewrites it after every step. On
    # Windows a file someone is reading can't be replaced (WinError 5), so reads and writes take turns.
    def load_chat(self, pid: str) -> dict:
        with self.lock(f"chat:{pid}"):
            return read_json(self._dir(pid) / "chat.json", {"messages": [], "pending": None, "totals": {}})

    def save_chat(self, pid: str, chat: dict) -> None:
        with self.lock(f"chat:{pid}"):
            write_json(self._dir(pid) / "chat.json", chat)

    def load_log(self, pid: str) -> list[dict]:
        with self.lock(f"log:{pid}"):
            return read_json(self._dir(pid) / "log.json", [])

    def save_log(self, pid: str, log: list[dict]) -> None:
        with self.lock(f"log:{pid}"):
            write_json(self._dir(pid) / "log.json", log)

    def renders_dir(self, pid: str) -> Path:
        d = self._dir(pid) / "renders"
        d.mkdir(exist_ok=True)
        return d

    # ── the YouTube thumbnail ──

    def write_thumbnail(self, pid: str, html: str, props: dict | None = None, base_rev: int | None = None) -> tuple[dict, list[str]]:
        """Saves the thumbnail: one still in the scene file format (style, markup, script), its props in
        project.json's `thumbnail` ({rev, updatedAt, props}). Returns (project, warnings). The caller takes
        the undo snapshot first (Claude's turn does; the page's edit does). base_rev refuses a direct edit
        made over a newer version (409), like a scene's."""
        with self.lock(pid):
            p = self.get_project(pid)
            if not isinstance(html, str) or not html.strip():
                raise StoreError("html must be the thumbnail's full source")
            if len(html.encode("utf-8")) > MAX_SCENE_BYTES:
                raise StoreError(f"The thumbnail is larger than {MAX_SCENE_BYTES // 1000} KB; simplify it.")
            old = p.get("thumbnail") or {}
            if base_rev is not None and base_rev != old.get("rev", 0):
                raise StoreError("The thumbnail changed in the meantime (Claude or Undo edited it). Your view is now up to date; make the change again.", 409)
            clean = _clean_props(props if isinstance(props, dict) else old.get("props") or {})
            write_text(self._dir(pid) / THUMBNAIL_FILE, html)
            p["thumbnail"] = {"rev": int(old.get("rev", 0)) + 1, "updatedAt": now(), "props": clean}
            return self._save(pid, p), check_thumbnail(html, clean)

    def thumbnail_source(self, pid: str) -> str | None:
        f = self._dir(pid) / THUMBNAIL_FILE
        return f.read_text(encoding="utf-8") if f.exists() else None

    def series_thumbnail_episode(self, pid: str, p: dict | None = None) -> tuple[int, str, str] | None:
        """The nearest other episode of the video's YouTube playlist that has a thumbnail, earlier ones first:
        (episode number, title, id). None outside a playlist or when no other episode has one yet."""
        place = self.placement(pid, p)
        if not place or place["collection"]["kind"] != "youtube":
            return None
        eps = place["episodes"]
        i = place["episode"] - 1
        for j in [*range(i - 1, -1, -1), *range(i + 1, len(eps))]:
            if (self._dir(eps[j]["id"]) / THUMBNAIL_FILE).exists():
                return j + 1, eps[j]["title"], eps[j]["id"]
        return None

    def series_thumbnail(self, pid: str) -> dict | None:
        """That episode's thumbnail, for this one to copy the series' design: {episode, title, html, props}."""
        found = self.series_thumbnail_episode(pid)
        if not found:
            return None
        ep, title, qid = found
        q = self.get_project(qid)
        return {"episode": ep, "title": title, "html": self.thumbnail_source(qid) or "", "props": (q.get("thumbnail") or {}).get("props") or {}}

    def series_of(self, pid: str, p: dict | None = None) -> dict | None:
        """The series lines of a YouTube description: the playlist's name, this episode's number of how many, and
        the episodes either side by the title they go up with (their YouTube title, else the video's own name),
        with their link once the user has marked them uploaded. None outside a YouTube playlist."""
        place = self.placement(pid, p)
        if not place or place["collection"]["kind"] != "youtube":
            return None
        eps = place["episodes"]
        i = place["episode"] - 1

        def side(j: int) -> dict | None:
            if not 0 <= j < len(eps):
                return None
            try:
                q = self.get_project(eps[j]["id"])
            except StoreError:
                return None
            yt = (q.get("details") or {}).get("youtube") or {}
            blog = (q.get("details") or {}).get("blog") or {}
            return {
                "episode": j + 1,
                "title": yt.get("title") or q["title"],
                "url": (q.get("status") or {}).get("uploadUrl") or "",
                # its blog post, for the series links at the foot of this one's
                "blogSlug": pb.blog_slug(blog) if (blog.get("markdown") or "").strip() else "",
                "blogTitle": blog.get("title") or "",
            }

        return {"name": place["collection"]["title"], "episode": place["episode"], "count": place["count"], "previous": side(i - 1), "next": side(i + 1)}

    def thumbnail_key(self, pid: str, runtime: str = "") -> str | None:
        """A cheap stand-in for the rendered thumbnail's content hash, from project.json and kit.json alone (no
        scene files, no voice clips): the thumbnail's rev and save time (every write and undo changes them),
        the brand kit and its last change, the closing settings the brand shows, the aspect and the player's
        version. None before there is a thumbnail. The picture is cached under this key, so serving an
        unchanged thumbnail never rebuilds the bundle."""
        p = self.get_project(pid)
        th = p.get("thumbnail")
        if not th or not (self._dir(pid) / THUMBNAIL_FILE).exists():
            return None
        kit = self.get_kit(p.get("brandKitId")) or {}
        raw = [runtime, th.get("rev"), th.get("updatedAt"), p.get("brandKitId"), kit.get("updatedAt"), kit.get("seedVersion"), p.get("aspect"), closing_of(p)]
        return hashlib.sha256(json.dumps(raw, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]

    def thumbnail_view(self, pid: str, runtime: str = "") -> dict:
        """What the page's thumbnail editor shows: {html, props, rev, url}; html and url are None before there
        is one. The url's v changes whenever the picture can (the thumbnail or the brand), so the page may
        cache it for good."""
        p = self.get_project(pid)
        th = p.get("thumbnail") or {}
        html = self.thumbnail_source(pid) if th else None
        key = self.thumbnail_key(pid, runtime) if html is not None else None
        return {
            "html": html,
            "props": th.get("props") or {},
            "rev": th.get("rev", 0),
            "url": f"/api/motion/projects/{pid}/thumbnail.jpg?v={th.get('rev', 0)}-{key[:8]}" if key else None,
        }

    def thumbnail_bundle(self, pid: str) -> dict:
        """The project's bundle with its scenes replaced by the thumbnail alone: a 3 second "thumbnail" scene
        (a still with no frame chrome, label or page change) that the renderer photographs at 2.95 s. The
        stage is 16:9 whatever the video's aspect (1600 x 900 in the paper look, 1920 x 1080 otherwise),
        since YouTube shows the thumbnail at 1280 x 720."""
        th = self.get_project(pid).get("thumbnail")
        source = self.thumbnail_source(pid) if th else None
        if source is None:
            raise StoreError("This video has no thumbnail yet.", 404)
        b = self.bundle(pid)
        if b["theme"] != "paper":
            b["aspect"], b["width"], b["height"] = "16:9", *ASPECTS["16:9"]
        b["scenes"] = [
            {
                "id": "thumbnail",
                "kind": "thumbnail",
                "name": "Thumbnail",
                "idea": "The YouTube thumbnail",
                "start": 0.0,
                "duration": 3.0,
                "transition": "cut",
                "label": "",
                "part": "",
                "narration": "",
                "hold": 0,
                "lead": 0.3,
                "speech": 0.0,
                "cues": [0.3],
                "voiced": False,
                "stale": False,
                "props": th.get("props") or {},
                "levers": [],
                "rev": th.get("rev", 0),
                "status": "written",
                "source": source,
            }
        ]
        b["duration"] = 3.0
        b["narration"] = None  # a still: no voice, music or sounds
        b["audio"] = None
        return b

    # ── what the player and Claude see ──

    def bundle(self, pid: str) -> dict:
        """Everything the player needs to draw the video: settings, brand tokens, scenes with their code."""
        p = self.get_project(pid)
        self._derive(pid, p)
        d = self._dir(pid)
        width, height = self.stage_size(p)
        kit = self.get_kit(p.get("brandKitId")) or {**DEFAULT_KIT, "id": None}
        brand = {k: kit.get(k) for k in ("id", "name", "palette", "extras", "fonts", "radius", "motion", "background", "endCard", "theme", "tagline", "wordmark")}
        brand["frame"] = normalize_frame(kit.get("frame"))
        brand["wordmark"] = brand.get("wordmark") or kit.get("name")
        v = int(kit.get("updatedAt", 0))
        brand["logoUrl"] = f"/api/motion/brand-kits/{kit['id']}/logo?v={v}" if kit.get("logo") and kit.get("id") else None
        brand["iconUrl"] = f"/api/motion/brand-kits/{kit['id']}/icon?v={v}" if kit.get("icon") and kit.get("id") else None
        closing = closing_of(p)
        brand["showLogo"] = closing["logo"]  # the frame's logo card (always on a Udemy film)
        brand["showUrl"] = closing["url"]  # the frame's web address (off on a Udemy film)
        if destination_of(p) == "udemy":
            # the card's icon and wordmark only: the tagline under it ("YOUR MENTOR FROM PREP TO OFFER") sells
            # the platform, which a Udemy film doesn't
            brand["tagline"] = ""
        scenes, start = [], 0.0
        for s in p["scenes"]:
            f = d / s["file"]
            t = self.timing(pid, p, s)
            scenes.append(
                {
                    "id": s["id"],
                    "kind": s.get("kind", "scene"),
                    "name": s["name"],
                    "idea": s.get("idea", ""),
                    "start": round(start, 3),
                    "duration": s["duration"],
                    "transition": s["transition"],
                    "label": s.get("label", ""),
                    "part": s.get("part", ""),
                    "narration": s.get("narration", ""),
                    "hold": s.get("hold", 0),
                    "lead": t["lead"],
                    "speech": t["speech"],
                    "cues": t["cues"],
                    "voiced": t["voiced"],
                    "stale": t["stale"],
                    "props": s.get("props", {}),
                    "levers": s.get("levers", []),
                    "rev": s.get("rev", 0),
                    "status": s.get("status", "planned"),
                    "source": f.read_text(encoding="utf-8") if f.exists() else None,
                }
            )
            start += s["duration"]
        track = self.narration_plan(pid, p)
        return {
            "projectId": pid,
            "version": p["version"],
            "title": p["title"],
            "aspect": p["aspect"],
            "theme": kit.get("theme") or "plain",
            "destination": destination_of(p),
            "closing": closing,
            "width": width,
            "height": height,
            "fps": p.get("fps", FPS),
            "duration": round(start, 3),
            "brand": brand,
            "assetBase": f"/api/motion/projects/{pid}/assets/",
            "themeBase": "/assets/motion/",
            "audio": f"/api/motion/projects/{pid}/assets/{p['audio']}" if p.get("audio") else None,
            "narration": {"url": f"/api/motion/projects/{pid}/narration.m4a?h={track['hash']}", "hash": track["hash"]} if track["clips"] else None,
            "scenes": scenes,
        }

    def narration_plan(self, pid: str, p: dict | None = None) -> dict:
        """Where each voiced scene's clip starts in the video, and a hash of that layout (the track's cache key)."""
        p = p or self.get_project(pid)
        self._derive(pid, p)
        clips, start, keys = [], 0.0, []
        vdir = self._dir(pid) / "voice"
        for s in p["scenes"]:
            t = self.timing(pid, p, s)
            if t["voiced"]:
                clips.append((round(start + t["lead"], 3), vdir / f"{t['hash']}.mp3"))
                keys.append([round(start + t["lead"], 3), t["hash"]])
            start += s["duration"]
        h = hashlib.sha256(json.dumps([keys, round(start, 3)]).encode()).hexdigest()[:16]
        return {"hash": h, "clips": clips, "total": round(start, 3)}

    def caption_cues(self, pid: str, p: dict | None = None) -> list[dict]:
        """The video's captions as cues [{start, end, text}] in seconds: the written narration (no cue marks,
        the pronunciation table not applied, so "LLM" stays "LLM"), timed by the voice. A voiced scene's words
        sit where its clip says them, placed like the narration track (the scene's start plus its lead plus
        the character's time); a narrated scene without its voice yet uses the estimate (2.9 words a second)."""
        p = p or self.get_project(pid)
        self._derive(pid, p)
        table = p.get("pronunciations") or []
        vdir = self._dir(pid) / "voice"
        cues: list[dict] = []
        start = 0.0
        for s in p["scenes"]:
            t = self.timing(pid, p, s)
            words = vc.caption_text(s.get("narration") or "").split() if t["narrated"] else []
            if words:
                clip = vc.load_clip(vdir, t["hash"]) if t["voiced"] else None
                base = start + t["lead"]
                char_times = (clip.get("charTimes") or []) if clip else None  # None: no voice yet, use the estimate
                timed = vc.timed_words(words, table, t["spoken"], t["speech"], char_times)
                # one passage per scene: a caption never runs across a page change
                cues += vc.caption_cues([(w, base + a, base + b) for w, a, b in timed])
            start += s["duration"]
        return vc.settle_cues(cues, start)

    def captions(self, pid: str, fmt: str) -> str:
        """The captions as SRT or WebVTT text (fmt "srt" or "vtt")."""
        if fmt not in ("srt", "vtt"):
            raise StoreError("Captions come as srt or vtt.")
        cues = self.caption_cues(pid)
        return vc.to_srt(cues) if fmt == "srt" else vc.to_vtt(cues)

    def voice_status(self, pid: str) -> dict:
        p = self.get_project(pid)
        rows, chars_needed = [], 0
        for s in p["scenes"]:
            t = self.timing(pid, p, s)
            if not t["narrated"]:
                continue
            # made before (by this video, or by another one with the same words): linking it costs nothing
            exists = vc.load_clip(self._dir(pid) / "voice", t["hash"]) is not None or vc.load_clip(self.voice_cache_dir, t["hash"]) is not None
            state = "voiced" if t["voiced"] else ("ready" if exists else ("changed" if t["stale"] else "none"))
            if state in ("none", "changed"):
                chars_needed += t["chars"]
            rows.append({"id": s["id"], "name": s["name"], "state": state, "words": t["words"], "chars": t["chars"], "seconds": t["speech"]})
        speakers = self.speakers(p)
        return {
            "voice": {k: self.voice_of(p)[k] for k in ("id", "name", "model")},
            "speakers": speakers,
            "missingSpeakers": [x["id"] for x in speakers if not (x["voice"] or {}).get("id")],
            "scenes": rows,
            "charsNeeded": chars_needed,
            "voiced": sum(1 for r in rows if r["state"] == "voiced"),
            "total": len(rows),
            "keySet": vc.api_key() is not None,
        }

    @staticmethod
    def _plain_frame_note(p: dict, kit: dict | None) -> str:
        """What the frame draws in a kit that isn't paper (frontend/src/motion/player/frame.ts): the kit's logo
        on the left and its web address on the right, each only when the kit has it and the settings show it,
        at the top or the bottom (the kit's frame setting; a 9:16 video always at the top), small or large, and
        the page border when the kit has one."""
        closing = closing_of(p)
        frame = normalize_frame((kit or {}).get("frame"))
        top = frame["position"] == "top" or p.get("aspect") == "9:16"
        side = "top" if top else "bottom"
        parts = []
        if closing["logo"] and kit and (kit.get("icon") or kit.get("logo")):
            parts.append(f"the logo {side}-left")
        if closing["url"] and kit and (kit.get("endCard") or {}).get("url"):
            parts.append(f'the web address {kit["endCard"]["url"]} {side}-right')
        border = " and a border round the page" if frame["border"] else ""
        if not parts:
            return f" (the frame draws{border}; keep everything inside the safe area)" if border else ""
        if frame["size"] == "large":
            how = f"as large cards across the {side} of the page; the safe area (--safe-{side}) already starts below them"
            if not top:
                how = f"as large cards across the {side} of the page; the safe area (--safe-{side}) already ends above them"
        else:
            how = "as small pills " + ("at the top" if top else "in the bottom margin") + ", outside the safe area"
        return f" (the frame draws {' and '.join(parts)} {how}{border}; keep every word, source tag and caption inside the safe area)"

    def state_summary(self, pid: str) -> str:
        """The project as text, sent with every message so Claude works from what is really there."""
        p = self.get_project(pid)
        self._derive(pid, p)
        w, h = self.stage_size(p)
        kit = self.get_kit(p.get("brandKitId"))
        total = sum(s["duration"] for s in p["scenes"])
        theme = (kit or {}).get("theme") or "plain"
        lines = [f'<project_state version="{p["version"]}">']
        lines.append(f'title: {p["title"]}')
        lines.append(f'theme: {theme}' + (" (the AlgoInsight daily paper look: the frame draws the logo card, title, part tag and watermark; scenes draw the page)" if theme == "paper" else self._plain_frame_note(p, kit)))
        lines.append(f'aspect: {p["aspect"]} (stage {w} x {h} px), {p.get("fps", FPS)} fps, length now {fmt_clock(total)}')
        closing = closing_of(p)
        if destination_of(p) == "udemy":
            lines.append("made for: Udemy. No website, URL, price or platform of ours (AlgoInsight) in the narration or in your scenes; the frame draws the AlgoInsight logo card (icon and name only, no tagline or web address), and there is no promo or end screen")
        else:
            on = [n for k, n in (("logo", "logo card"), ("url", "web address"), ("promo", "AlgoInsight promo"), ("endscreen", "end screen")) if closing[k]]
            lines.append("made for: YouTube; the video's settings add " + (", ".join(on) if on else "nothing") + " (the promo and the end screen are added after your scenes; never plan, write or edit them)")
        place = self.placement(pid, p)
        if place:
            c = place["collection"]
            unit = "lecture" if c["kind"] == "udemy" else "episode"
            near = [f'before it: "{place["previous"]}"' if place["previous"] else "the first one", f'after it: "{place["next"]}"' if place["next"] else "the last one so far"]
            lines.append(
                f'placement: {unit} {place["episode"]} of {place["count"]} in the {pb.KINDS[c["kind"]]} "{c["title"]}"'
                + (f', section "{place["section"]}"' if place["section"] else "")
                + f' ({"; ".join(near)}). Build on what the earlier ones taught; never teach it again'
            )
            if place["count"] > 1:
                lines.append(f"  the {unit}s in order: " + "; ".join(f'{e["episode"]} "{e["title"]}"' + (f' [{e["section"]}]' if e["section"] else "") for e in place["episodes"][:40]))
            meta = c.get("meta") or {}
            if not meta.get("description"):
                lines.append(f'  the {pb.KINDS[c["kind"]]} has no description yet (write_details collection, at the hand-off)')
        else:
            lines.append("placement: in no playlist or course (the user can place it in Details)")
        review = self.plan_review(pid, p)
        target, by, window = self.length_target(pid, p)
        if target and window:
            lo, hi = window
            if by == "user":
                lines.append(f'length the user set: {fmt_clock(target)}; the whole video must run between {fmt_clock(lo)} and {fmt_clock(hi)}')
            else:
                lines.append(
                    f'length: about the reference\'s own {fmt_clock(target)}; the whole video must run between {fmt_clock(lo)} and {fmt_clock(hi)} '
                    "(at the estimate's pace), covering every point the reference makes"
                )
        tone = tone_of(p)
        lines.append(f"tone: {tone} ({TONES[tone]}); write the narration in it (see Tone)")
        plan = p.get("plan")
        if plan:
            lines.append(f'plan: shape {plan["shape"]} ({plan["why"]}); about {plan["minutes"]:g} min ({plan["lengthWhy"]})')
        elif p.get("scriptReview"):
            lines.append("plan: none yet (write_storyboard plan: the shape and length this topic needs)")
        others = self.other_plans(pid)
        if others:
            lines.append(
                "the user's other videos, newest first (vary the shape): "
                + "; ".join(f'"{o["title"]}" {o["shape"] or "shape not recorded"}, {o["minutes"]:g} min' for o in others)
            )
        src = self.get_source(pid)
        if src:
            lines.append(
                f'reference: {src["name"]}, {fmt_clock(src["seconds"])}, {len(src["lines"])} timed lines (the video covers every point it '
                "makes, in about its length, in our own words and look; read_source reads it)"
            )
        refs = p.get("references") or []
        if refs:
            lines.append(f'references: {len(refs)} screenshots of the source, {ref_clock(refs[0]["t"])}-{ref_clock(refs[-1]["t"])} (view_references; to look at, never to show)')
        if review["problems"]:
            lines.append("before any scene code (write_scene is refused until these are fixed):")
            lines += [f"  - {x}" for x in review["problems"]]
        elif (p.get("targetSeconds") or src or plan) and p["scenes"]:
            lines.append("script check: passes")
        st = self.script_state(pid, p)
        if st["review"]:
            if st["waiting"]:
                slots = sum(len(x["asks"]) for x in st["slots"])
                lines.append(
                    f'script: waiting for the user to put it in their own words and approve it ({st["byUser"]} of {st["narrated"]} narrated scenes rewritten, '
                    f'{slots} place{"s" if slots != 1 else ""} left for their words). write_scene is refused until they approve it in Script > Your words.'
                )
            elif st["approved"]:
                lines.append(f'script: approved by the user ({st["byUser"]} of {st["narrated"]} narrated scenes in their own words; never change those unless asked)')
        if p.get("brief"):
            lines.append("brief: " + json.dumps(p["brief"], ensure_ascii=False, sort_keys=True))
        vs = self.voice_status(pid)
        voice = self.voice_of(p)
        lines.append(f'voice: {voice["name"]} on {voice["model"]}; {vs["voiced"]} of {vs["total"]} narrated scenes voiced (the user makes the audio with Generate voice)')
        if vs["speakers"]:
            lines.append("speakers (scenes read in a person's own voice): " + "; ".join(
                f'{x["id"]} ({x["scenes"]} scenes, ' + (f'voice {x["voice"]["name"]}' if (x["voice"] or {}).get("id") else "no voice yet: the user picks it in Voice > Speakers") + ")"
                for x in vs["speakers"]))
        if p.get("pronunciations"):
            lines.append("pronunciations: " + "; ".join(f'{e["written"]} -> {e["spoken"]}' for e in p["pronunciations"][:60]))
        docs = self.list_docs(pid)
        if docs:
            lines.append("documents: " + ", ".join(d["name"] for d in docs))
        th = p.get("thumbnail")
        if th and (self._dir(pid) / THUMBNAIL_FILE).exists():
            tprops = json.dumps(th.get("props") or {}, ensure_ascii=False, sort_keys=True)
            lines.append(f'thumbnail: written (rev {th.get("rev", 0)}), props {tprops[:300] + "...}" if len(tprops) > 300 else tprops}; write_thumbnail replaces it')
        else:
            lines.append("thumbnail: none yet (design it with write_thumbnail at the hand-off)")
        series = self.series_thumbnail_episode(pid, p)
        if series:
            lines.append(f'series thumbnail: episode {series[0]} "{series[1]}" has the playlist\'s design; read_series_thumbnail gives it to copy')
        dest = destination_of(p)
        det = (p.get("details") or {}).get(dest) or {}
        if det:
            name = det.get("title") or det.get("lectureTitle") or ""
            lines.append(f'publishing details ({dest}): written' + (f', title "{name}"' if name else "") + "; write_details changes them (the user sees and edits them in Details)")
        else:
            lines.append(f"publishing details ({dest}): none yet (write_details at the hand-off, see Publishing details)")
        blog = (p.get("details") or {}).get("blog") or {}
        if (blog.get("markdown") or "").strip():
            words = len(blog["markdown"].split())
            lines.append(f'blog post: written ({words} words), {pb.article_url(blog)}; write_blog changes it (the user sees it in Details, Blog)')
        elif dest == "youtube":
            lines.append("blog post: none yet (write_blog after the details, see The blog post)")
        st = p.get("status") or {}
        if st.get("uploadedAt"):
            lines.append("status: uploaded" + (f' ({st["uploadUrl"]})' if st.get("uploadUrl") else "") + ": changes now need a new upload")
        if kit:
            pal = ", ".join(f"{k} {v}" for k, v in kit["palette"].items())
            ext = ", ".join(f"{k} {v}" for k, v in (kit.get("extras") or {}).items())
            lines.append(f'brand kit: {kit["name"]} (id {kit["id"]}{", has a logo" if kit.get("logo") else ", no logo"})')
            lines.append(f"  palette: {pal}" + (f"; extras: {ext}" if ext else ""))
            lines.append(f'  fonts: display {kit["fonts"].get("display")}, body {kit["fonts"].get("body")}, mono {kit["fonts"].get("mono")}; radius {kit.get("radius")}px; motion {kit.get("motion")}')
            if kit.get("background"):
                lines.append("  background: set (var(--bg-image))")
            if kit.get("style"):
                # the whole notes (a kit keeps up to 2000 characters): cut at 600, Claude never saw most of a look
                lines.append("  style notes: " + kit["style"].replace("\n", " ")[:2000])
            ec = kit.get("endCard") or {}
            if ec.get("enabled"):
                lines.append(f'  end card: headline "{ec.get("headline", "")}", cta "{ec.get("cta", "")}", url "{ec.get("url", "")}"')
        else:
            lines.append("brand kit: none (use the defaults)")
        refs_named = self.reference_assets(p)  # the references have their own line above
        assets = [a for a in self.list_assets(pid) if a["name"] not in refs_named]
        clips = [a for a in assets if a["kind"] == "video"]
        assets = [a for a in assets if a["kind"] != "video"]
        if assets:
            lines.append("assets: " + ", ".join(a["name"] + (f' ({a["width"]}x{a["height"]})' if a.get("width") else f' ({a["kind"]})') for a in assets))
        for a in [a for a in assets if a["kind"] == "drawing"][:8]:
            # the user's Excalidraw drawings, with the words in them (read_drawing lists every element)
            try:
                info = self.read_drawing(pid, a["name"])
            except StoreError as e:
                lines.append(f'drawing {a["name"]}: {e}')
                continue
            words = "; ".join(info["texts"])
            lines.append(f'drawing {a["name"]}: {len(info["elements"])} elements' + (f', texts: {words[:300] + ("..." if len(words) > 300 else "")}' if words else ", no text"))
        if clips:
            # b-roll clips (the user's uploads and imported stock): their length decides what they can sit under
            lines.append(
                "b-roll clips: "
                + ", ".join(
                    a["name"] + (" (still converting)" if a.get("state") == "converting" else f' ({a.get("seconds", 0):.1f} s, {a.get("width")}x{a.get("height")}, {"stock" if a.get("source") in ("pexels", "pixabay") else "the user\'s own"})')
                    for a in clips
                )
            )
        if p.get("audio"):
            lines.append(f'soundtrack: {p["audio"]}')
        if p["scenes"]:
            lines.append("scenes (start, length, transition in, code status, part, label, narration words and cues, voice, props):")
            start = 0.0
            for i, s in enumerate(p["scenes"], 1):
                t = self.timing(pid, p, s)
                props = json.dumps(s.get("props", {}), ensure_ascii=False, sort_keys=True)
                if len(props) > 300:
                    props = props[:300] + "...}"
                extra = []
                if s.get("kind") == "endscreen":
                    extra.append("END SCREEN (drawn by the player, added by the settings)")
                elif s.get("kind") == "promo":
                    extra.append("ALGOINSIGHT PROMO (added by the settings; leave it alone)")
                if s.get("part"):
                    extra.append(f'part "{s["part"]}"')
                if s.get("label"):
                    extra.append(f'label "{s["label"]}"')
                who = self.scene_speakers(s)
                if who:
                    extra.append("spoken by " + " and ".join(who))
                if t["narrated"]:
                    extra.append(f'{t["words"]} words, {vc.count_cues(s["narration"])} cues, ' + ("voiced" if t["voiced"] else "voice changed" if t["stale"] else "estimated timing"))
                if s.get("byUser"):
                    extra.append("narration in the user's own words")
                if t["narrated"] and vc.slots(s["narration"]):
                    extra.append(f'{len(vc.slots(s["narration"]))} place(s) left for the user\'s words')
                lines.append(f'  {i}. {s["id"]} "{s["name"]}" at {fmt_clock(start)}, {s["duration"]:.1f} s, {s["transition"]}, {s.get("status", "planned")}' + (", " + ", ".join(extra) if extra else "") + f", props {props}")
                start += s["duration"]
        else:
            lines.append("scenes: none yet")
        lines.append("</project_state>")
        return "\n".join(lines)


def fmt_clock(seconds: float) -> str:
    s = int(round(seconds or 0))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _clean_pronunciations(entries) -> list[dict]:
    out = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        written = str(e.get("written") or "").strip()[:40]
        said = str(e.get("spoken") or "").strip()[:80]
        if written:
            out.append({"written": written, "spoken": said})
    return out[:200]


# The short forms the AlgoInsight films always say this way (the founder's decisions; more per video).
DEFAULT_PRONUNCIATIONS = [
    {"written": "AI", "spoken": "A-I"},
    {"written": "LLM", "spoken": "L-L-M"},
    {"written": "LLMs", "spoken": "L-L-Ms"},
    {"written": "API", "spoken": "A-P-I"},
    {"written": "APIs", "spoken": "A-P-Is"},
    {"written": "CI/CD", "spoken": "C-I C-D"},
    {"written": "IP", "spoken": "I-P"},
    {"written": "CPU", "spoken": "C-P-U"},
]


def _clean_props(props: dict) -> dict:
    out = {}
    for k, v in list(props.items())[:40]:
        key = re.sub(r"[^\w-]+", "", str(k))[:40]
        if not key:
            continue
        if isinstance(v, (str, int, float, bool)) or v is None:
            out[key] = v if not isinstance(v, str) else v[:2000]
        elif isinstance(v, list):
            out[key] = [x if not isinstance(x, str) else x[:500] for x in v[:50] if isinstance(x, (str, int, float, bool))]
    return out


LEVER_TYPES = ("text", "textarea", "color", "number", "image", "select", "toggle")


def _clean_levers(levers: list) -> list[dict]:
    out = []
    for lv in levers[:30]:
        if not isinstance(lv, dict) or not lv.get("key"):
            continue
        t = lv.get("type") if lv.get("type") in LEVER_TYPES else "text"
        item = {"key": str(lv["key"])[:40], "type": t, "label": str(lv.get("label") or lv["key"])[:60]}
        for k in ("min", "max", "step"):
            if isinstance(lv.get(k), (int, float)):
                item[k] = lv[k]
        if t == "select" and isinstance(lv.get("options"), list):
            item["options"] = [str(o)[:60] for o in lv["options"][:20]]
        out.append(item)
    return out


# ── seed brand kits ────────────────────────────────────────────────────────────

DEFAULT_KIT = {
    "name": "Default",
    "palette": {"bg": "#0f1115", "surface": "#1b1f2a", "ink": "#f5f5f2", "muted": "#9aa1ad", "accent": "#4f8cff", "accent2": "#f5b14c"},
    "extras": {},
    "fonts": {"display": "Inter", "body": "Inter", "mono": "JetBrains Mono", "hand": "Caveat"},
    "radius": 12,
    "motion": "snappy",
    "theme": "plain",
    "tagline": "",
    "background": "",
    "style": "",
    "frame": dict(DEFAULT_FRAME),
    "endCard": {"enabled": False, "headline": "", "cta": "", "url": ""},
}

SEED_VERSION = 7  # bump when the seed kits change, so older installs are upgraded (see _upgrade_seed_kits)

SEED_KITS = [
    {
        "id": "algoinsight",
        "name": "AlgoInsight",
        "builtin": True,
        "theme": "plain",
        "tagline": "YOUR MENTOR FROM PREP TO OFFER",
        "wordmark": "AlgoInsight",
        "_iconSeed": "algoinsight-icon.png",
        "_logoSeed": "algoinsight-logo-white.png",
        "palette": {"bg": "#0b1020", "surface": "#141b34", "ink": "#ffffff", "muted": "#94a3b8", "accent": "#6366f1", "accent2": "#9333ea"},
        "extras": {"lavender": "#c7d2fe", "violet": "#c084fc", "pink": "#f0abfc", "good": "#22c55e", "bad": "#ef4444"},
        "fonts": {"display": "Inter", "body": "Inter", "mono": "JetBrains Mono"},
        "radius": 16,
        "motion": "snappy",
        "background": "radial-gradient(1200px 900px at 15% 10%, rgba(99,102,241,0.28), transparent 60%), radial-gradient(1000px 800px at 90% 85%, rgba(147,51,234,0.22), transparent 60%)",
        "style": "Navy night background with soft indigo and purple glows. Headings in Inter 800 with tight tracking; the key word can take the indigo-to-purple gradient (var(--accent) to var(--accent2)). Cards are var(--surface) with a 1px border in rgba(255,255,255,0.08) and the kit radius. The logo is the white horizontal lockup.",
        "endCard": {"enabled": True, "headline": "Your mentor from prep to offer", "cta": "Learn it properly at", "url": "algoinsight.io"},
    },
    {
        "id": "algoinsight-paper",
        "name": "AlgoInsight Paper",
        "builtin": True,
        "_logoSeed": "algoinsight-logo.png",
        "_iconSeed": "algoinsight-icon.png",
        "theme": "paper",
        "tagline": "YOUR MENTOR FROM PREP TO OFFER",
        "wordmark": "AlgoInsight",
        "palette": {"bg": "#f1f6fd", "surface": "#ffffff", "ink": "#141414", "muted": "#475569", "accent": "#fde047", "accent2": "#e11d48"},
        "extras": {"grid": "#cddef4", "grid-strong": "#aecaec", "lemon": "#fef08a", "sky": "#bfdbfe", "mint": "#bbf7d0", "pink": "#fbcfe8", "peach": "#fed7aa", "pass": "#16a34a", "fail": "#dc2626", "window": "#0b1020", "ink-2": "#475569", "faint": "#94a3b8", "chrome-title": "#334155", "marker": "#fde047", "pen": "#e11d48", "stamp-ok": "#15803d"},
        "fonts": {"display": "Bricolage Grotesque", "body": "Inter", "mono": "JetBrains Mono", "hand": "Caveat"},
        "radius": 18,
        "motion": "snappy",
        "background": "linear-gradient(#aecaec 1.4px, transparent 1.4px) 0 0 / 140px 140px, linear-gradient(90deg, #aecaec 1.4px, transparent 1.4px) 0 0 / 140px 140px, linear-gradient(#cddef4 1px, transparent 1px) 0 0 / 28px 28px, linear-gradient(90deg, #cddef4 1px, transparent 1px) 0 0 / 28px 28px",
        "style": "The AlgoInsight daily films: paper and ink on pale blue graph paper. Use the paper components (p-card, p-sticky, p-head, p-marked, p-note, p-arrow, p-stamp, p-badge, p-window) and the fx entrances. Thick ink edges and hard offset shadows, never soft shadows or gradients. Marker behind key words, red pen for asides, one sticker-like accent at a time. Blue graph paper and cool slate greys, never cream.",
        "endCard": {"enabled": True, "headline": "Your mentor from prep to offer", "cta": "Learn it properly at", "url": "algoinsight.io"},
    },
    # The Zema Global look: the Zema walkthrough film's pages (publisher-walkthrough.mp4, made in the Zema design
    # system) in Zema's own brand colours from zema.global: cobalt #003edd for the brand and the main flow, deep
    # navy for product chrome, mint #84ffc4 as the highlighter (a fill with navy text on it: the sweep band, the
    # chapter badge), indigo for a second series. On the light page the highlight colour (accent2, what scenes
    # use for icons, borders and words that need attention) is the walkthrough film's amber, deepened to
    # #d97706 so it reads on white (3.2:1; mint there is 1.2:1, invisible as an icon); on navy it is the mint. Zema sets its headlines in Lota Grotesque, a paid font Google doesn't serve: Plus
    # Jakarta Sans is the nearest free match (the same geometric grotesque build), Inter the text, JetBrains
    # Mono the identifiers. The frame (frame.ts) is the large one: the logo card top-left and the web address
    # top-right at the paper look's size, and a border round the page. The scenes build the pages from the
    # kit's ui-* parts and moves (kit/ui.ts). The logo and end card are AlgoInsight's (the user's choice).
    {
        "id": "zema-global",
        "name": "Zema Global",
        "builtin": True,
        "theme": "plain",
        "tagline": "",
        "wordmark": "AlgoInsight",
        "_logoSeed": "algoinsight-logo.png",
        "_iconSeed": "algoinsight-icon.png",
        "palette": {"bg": "#f3f6fb", "surface": "#ffffff", "ink": "#0a1633", "muted": "#56627c", "accent": "#003edd", "accent2": "#d97706"},
        "extras": {
            "navy": "#103a8f", "navy-deep": "#0c2e70", "indigo": "#2f28d7", "mint": "#84ffc4",
            "tint": "#e8eefd", "border": "#dde3ee", "dot": "#d2d9e6", "lead": "#003edd", "marker": "#84ffc4",
            "on-accent": "#ffffff", "hl-ink": "#0a1633",
            "good": "#0e9f6e", "warn": "#c27803", "bad": "#e02424", "info": "#1c64f2",
        },
        "fonts": {"display": "Plus Jakarta Sans", "body": "Inter", "mono": "JetBrains Mono"},
        "radius": 16,
        "motion": "smooth",
        "frame": {"position": "top", "size": "large", "border": True},
        "background": "radial-gradient(circle, #d2d9e6 1.6px, transparent 2px) 0 0 / 36px 36px, radial-gradient(1500px 900px at 50% -12%, rgba(0, 62, 221, 0.07), transparent 70%)",
        "style": "The Zema Global walkthrough look: a cool white page with a faint dot grid, cobalt for the brand, amber for what needs attention, mint as the highlighter, navy for product chrome; Plus Jakarta Sans headlines, Inter text, JetBrains Mono for identifiers. The frame (logo card top-left, web address top-right, a border round the page) comes with the kit: keep everything inside the safe area. Every page is one of: (1) a title card: ui-eyebrow, ui-title, ui-sub, ui-meta on the left, a product screen (ui-app) on the right running off the edge; (2) a concept diagram: a ui-title sm headline, its components as library shapes on a d-grid (data-shape, found with find_icons; a ui-card only for a part with no shape), straight cobalt fx.link arrows, ui-stat numbers, a ui-list of steps, a muted ui-sub caption per column; (3) a chapter card per part: ui-chapter (the mint badge, Chapter n, the title by fx.words), entered with the brand transition; (4) product demo pages: one ui-app screen read through fx.focus, fx.spotlight, fx.callout, fx.cursor, fx.type and fx.press; (5) a closing card with a row of ui-pill features. Mark the key phrase with fx.sweep or fx.underline, bring a card in with fx.reveal or fx.blurIn, name a person or a source with fx.lowerThird, catch the eye once with fx.shine. Cobalt var(--accent) is the brand colour; amber var(--accent2) is the one highlight (pill dots, an icon or border that needs attention, a warning); mint var(--c-marker) is only ever a fill (the sweep band, the chapter badge) with var(--c-hl-ink) text on it, never text or thin lines on the light page. Motion is quiet and smooth: fades, short rises, reveals, slow camera zooms; scenes change with fade, push for the next step of the same idea, blur for a jump in time, brand for a new chapter; no pops, bounce, stamps or tears. Add no gradients, glows or textures of your own. Never the paper look's parts. Tone: professional, direct, neutral.",
        "endCard": {"enabled": True, "headline": "Your mentor from prep to offer", "cta": "Learn it properly at", "url": "algoinsight.io"},
    },
    {
        "id": "zema-global-navy",
        "name": "Zema Global Navy",
        "builtin": True,
        "theme": "plain",
        "tagline": "",
        "wordmark": "AlgoInsight",
        "_logoSeed": "algoinsight-logo-white.png",
        "_iconSeed": "algoinsight-icon.png",
        "palette": {"bg": "#0a2259", "surface": "#10306f", "ink": "#f4f7ff", "muted": "#a9b8dc", "accent": "#4d7cff", "accent2": "#84ffc4"},
        "extras": {
            "navy": "#0c2e70", "navy-deep": "#081a45", "indigo": "#8f8bff", "mint": "#84ffc4",
            "tint": "#143577", "border": "#24468a", "dot": "#1b3c7c", "lead": "#84ffc4", "marker": "#84ffc4",
            "on-accent": "#ffffff", "hl-ink": "#0a2259",
            "good": "#4ade80", "warn": "#fbbf24", "bad": "#f87171", "info": "#7aa7ff",
        },
        "fonts": {"display": "Plus Jakarta Sans", "body": "Inter", "mono": "JetBrains Mono"},
        "radius": 16,
        "motion": "smooth",
        "frame": {"position": "top", "size": "large", "border": True},
        "background": "radial-gradient(circle, #1b3c7c 1.6px, transparent 2px) 0 0 / 36px 36px, radial-gradient(1500px 900px at 50% -12%, rgba(77, 124, 255, 0.22), transparent 70%)",
        "style": "The Zema Global walkthrough look on Zema's deep navy: a navy page with a faint dot grid, cobalt for the brand, mint for the highlight; Plus Jakarta Sans headlines, Inter text, JetBrains Mono for identifiers. The frame (logo card top-left, web address top-right, a border round the page) comes with the kit: keep everything inside the safe area. The same pages as the light kit: a title card with a product screen (ui-app, a light screen on the navy page), concept diagrams of library shapes on a d-grid (data-shape, found with find_icons; a ui-card only for a part with no shape) with straight fx.link arrows, ui-stat numbers and ui-list steps, ui-chapter cards (the mint badge, the title by fx.words) entered with the brand transition, product demo pages of one ui-app screen read through fx.focus, fx.spotlight, fx.callout, fx.cursor, fx.type and fx.press, and a closing card with ui-pill features. Mark the key phrase with fx.sweep or fx.underline, bring a card in with fx.reveal or fx.blurIn, name a person or a source with fx.lowerThird, catch the eye once with fx.shine. Cobalt var(--accent) is the brand colour; mint var(--accent2) is the highlight and on navy may also be a thin line (callout leaders) or a short word, with var(--c-hl-ink) text on a mint fill. Motion is quiet and smooth: fades, short rises, reveals, slow camera zooms; scenes change with fade, push for the next step of the same idea, blur for a jump in time, brand for a new chapter; no pops, bounce, stamps or tears. Add no gradients, glows or textures of your own. Never the paper look's parts. Tone: professional, direct, neutral.",
        "endCard": {"enabled": True, "headline": "Your mentor from prep to offer", "cta": "Learn it properly at", "url": "algoinsight.io"},
    },
]

# Built-in kits an install got before it kept the list of kits it was offered (seeded-kits.json).
LEGACY_SEED_IDS = ("algoinsight", "algoinsight-paper")
