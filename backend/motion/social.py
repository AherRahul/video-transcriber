"""
A video's launch beyond YouTube, made by the app from what the video already has (its YouTube details, its
thumbnail, its playlist place and the brand kit), so it costs no Claude run and stays right when they change:

  the WhatsApp community post   plain WhatsApp text (*bold*, _italic_, "- " lists): the title, the series and
                                episode, the hook, what the video covers, the video's link (first, so WhatsApp
                                previews it), the write-up's link and the question for the comments
  the Instagram story picture   1080 x 1920: the brand, NEW VIDEO with the series and episode, the title, the
                                thumbnail as a video card (its length and a player's red bar, nothing over the
                                picture), the question, a Watch on YouTube button and the addresses.
                                Everything sits below Instagram's top bar, and the band under the addresses
                                (above the reply bar) is left for the story's link sticker.

The WhatsApp post's write-up link is marked for analytics (utm_source=whatsapp and the video's slug).
"""

from __future__ import annotations

import base64
import html
import os
import re
import urllib.parse

STORY_WIDTH, STORY_HEIGHT = 1080, 1920
CHANNEL_DEFAULT = "@AlgoInsight_io"
_IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml"}


def data_uri(data: bytes, suffix: str) -> str | None:
    """A picture inline (the kit's icon on the story page), or None for a type a page can't show."""
    mime = _IMAGE_TYPES.get(suffix.lower())
    return f"data:{mime};base64,{base64.b64encode(data).decode()}" if mime and data else None


def channel_handle() -> str:
    """The YouTube channel's handle (MOTION_YOUTUBE_CHANNEL, else AlgoInsight's), with its @."""
    h = (os.environ.get("MOTION_YOUTUBE_CHANNEL") or CHANNEL_DEFAULT).strip()
    h = re.sub(r"[^\w.@-]", "", h)
    return h if h.startswith("@") else "@" + h


def description_parts(text: str) -> dict:
    """What a YouTube description (Claude's, or the user's own post) says, for the other places: the first
    paragraph (the hook), the "In this video:" lines and the "Your turn:" question."""
    text = (text or "").replace("\r\n", "\n")
    paras = [p.strip() for p in re.split(r"\n[ \t]*\n", text) if p.strip()]
    hook = paras[0] if paras else ""
    if re.match(r"^\d{1,2}:\d{2}", hook) or hook.startswith("{chapters}"):
        hook = ""
    points: list[str] = []
    m = re.search(r"(?im)^[ \t]*in this video:?[ \t]*\n((?:[ \t]*[-*•][ \t]+[^\n]+\n?)+)", text)
    if m:
        points = [re.sub(r"^[ \t]*[-*•][ \t]+", "", row).strip() for row in m.group(1).splitlines() if row.strip()]
    question = next((row.strip() for row in text.splitlines() if re.match(r"(?i)^\s*your turn\b", row)), "")
    return {"hook": hook, "points": points[:6], "question": question}


def ask_line(question: str, where: str) -> str:
    """The question with its call to answer pointed at `where` ("Tell me in the comments." becomes "Answer in
    the video's comments.")."""
    q = re.sub(r"(?i)[ \t]*(?:tell|let) (?:me|us)[^.?!]*\bcomments?\b[^.?!]*[.!]?[ \t]*$", "", question).strip()
    return f"{q} {where}".strip() if q else ""


def whatsapp_post(title: str, series: dict | None, description: str, video_url: str, writeup_url: str) -> str:
    """The WhatsApp community post. video_url is the video's YouTube link ("" until it is saved in Details: the
    post then says where it goes); writeup_url the blog post's, already marked for analytics."""
    parts = description_parts(description)
    out = [f"\U0001F3AC *New video: {title}*"]  # clapper board
    if series:
        out.append(f"_{series['name']} · Episode {series['episode']}_")
    if parts["hook"]:
        out += ["", parts["hook"]]
    if parts["points"]:
        out += ["", "*In this video*"] + [f"- {p}" for p in parts["points"]]
    out += ["", f"▶️ Watch: {video_url or '<the YouTube link: save it in Details, Status>'}"]
    if writeup_url:
        out.append(f"\U0001F4D6 Read the write-up: {writeup_url}")
    ask = ask_line(parts["question"], "Answer in the video's comments.")
    if ask:
        out += ["", f"\U0001F4AC {ask}"]
    return "\n".join(out).strip()


_COLOUR = re.compile(r"^#[0-9a-fA-F]{3,8}$")


def _colour(*options: str | None, default: str) -> str:
    return next((c for c in options if c and _COLOUR.match(c)), default)


def story_colours(kit: dict | None) -> dict:
    """The story's colours from the brand kit: a deep field, a lighter glow, the highlight and the ink on it.
    The Zema kits name them (navy-deep, navy, mint, hl-ink); any other kit uses its ink, accent and accent2."""
    kit = kit or {}
    ex, pal = kit.get("extras") or {}, kit.get("palette") or {}
    deep = _colour(ex.get("navy-deep"), pal.get("ink"), default="#0a1633")
    return {
        "deep": deep,
        "mid": _colour(ex.get("navy"), pal.get("accent"), default="#103a8f"),
        "hi": _colour(ex.get("mint"), ex.get("marker"), pal.get("accent2"), default="#84ffc4"),
        "hiInk": _colour(ex.get("hl-ink"), deep, default="#0a1633"),
    }


def story_html(
    *,
    kit: dict | None,
    title: str,
    series: dict | None,
    question: str,
    duration: str,
    thumbnail_jpeg: bytes,
    icon_uri: str | None,
    site_host: str,
    font_base: str,
) -> str:
    """The Instagram story as one self-contained page (1080 x 1920; the pictures inline, the kit's fonts from
    the app's font route at font_base). window.__fit() shrinks the title, and drops the question, until it all
    fits between Instagram's bars."""
    e = html.escape
    c = story_colours(kit)
    fonts = (kit or {}).get("fonts") or {}
    display = re.sub(r"[^A-Za-z0-9 ]", "", fonts.get("display") or "Plus Jakarta Sans") or "Plus Jakarta Sans"
    body = re.sub(r"[^A-Za-z0-9 ]", "", fonts.get("body") or "Inter") or "Inter"
    links = "".join(
        f'<link rel="stylesheet" href="{e(font_base)}/api/motion/fonts.css?family={urllib.parse.quote(f)}">' for f in dict.fromkeys((display, body))
    )
    wordmark = (kit or {}).get("wordmark") or (kit or {}).get("name") or ""
    icon = f'<img src="{e(icon_uri)}" alt="">' if icon_uri and icon_uri.startswith("data:image/") else ""
    thumb = "data:image/jpeg;base64," + base64.b64encode(thumbnail_jpeg).decode()

    # the title: what comes after its first colon in the highlight ("Rate limiter system design: <the full answer>")
    head, sep, tail = title.partition(":")
    # each half is its own block, so each wraps evenly (balanced lines never reach across a <br>)
    title_html = f'<span>{e(head.strip())}:</span><span class="hl">{e(tail.strip())}</span>' if sep and tail.strip() else f"<span>{e(title)}</span>"
    kicker = f'<span class="series">{e(series["name"])} · Episode {series["episode"]}</span>' if series else ""
    ask = ask_line(question, "")
    if ask:
        m = re.match(r"(?i)^(your turn:?)\s*(.*)$", ask)
        ask_html = f"<b>{e(m.group(1))}</b> {e(m.group(2))}" if m else e(ask)
        ask_block = f'<p class="ask">{ask_html}</p>'
    else:
        ask_block = ""
    foot = " · ".join(x for x in (f"youtube.com/{e(channel_handle())}", e(site_host)) if x)

    return f"""<!doctype html><html><head><meta charset="utf-8">{links}<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{STORY_WIDTH}px;height:{STORY_HEIGHT}px;overflow:hidden}}
body{{position:relative;color:#fff;font-family:'{body}',system-ui,sans-serif;
  background:radial-gradient(1500px 1150px at 50% -8%,{c["mid"]} 0%,{c["deep"]} 64%) {c["deep"]}}}
.dots{{position:absolute;inset:0;background-image:radial-gradient(circle,rgba(255,255,255,.10) 2px,transparent 2.6px);
  background-size:40px 40px;-webkit-mask-image:linear-gradient(to bottom,#000 0%,rgba(0,0,0,.2) 100%)}}
.wrap{{position:absolute;left:72px;right:72px;top:230px;bottom:330px;display:flex;flex-direction:column}}
.wrap>*{{flex-shrink:0}}
.brand{{display:flex;align-items:center;gap:20px;font:800 46px/1 '{display}',sans-serif;letter-spacing:-.01em}}
.brand img{{width:76px;height:76px;border-radius:20px;background:#fff;padding:9px;object-fit:contain}}
.kicker{{display:flex;align-items:center;gap:22px;margin-top:36px;flex-wrap:wrap}}
.pill{{background:{c["hi"]};color:{c["hiInk"]};font:800 32px/1 '{display}',sans-serif;letter-spacing:.07em;padding:16px 24px;border-radius:999px}}
.series{{font:600 34px/1.2 '{body}',sans-serif;color:rgba(255,255,255,.84)}}
.title{{margin-top:30px;font:800 76px/1.07 '{display}',sans-serif;letter-spacing:-.02em;text-wrap:balance}}
.title span{{display:block;text-wrap:balance}}
.title .hl{{color:{c["hi"]}}}
.card{{margin-top:36px;position:relative;width:880px;height:495px;align-self:center;border-radius:28px;overflow:hidden;
  box-shadow:0 0 0 5px rgba(255,255,255,.92),0 30px 80px rgba(0,0,0,.45)}}
.card img{{width:100%;height:100%;display:block;object-fit:cover}}
.bar{{position:absolute;left:0;right:0;bottom:0;height:8px;background:rgba(255,255,255,.35)}}
.bar::before{{content:"";position:absolute;left:0;top:0;bottom:0;width:34%;background:#ff0033}}
.bar::after{{content:"";position:absolute;left:34%;top:50%;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;background:#ff0033}}
.dur{{position:absolute;right:18px;bottom:24px;background:rgba(0,0,0,.82);color:#fff;font:700 30px/1 '{body}',sans-serif;padding:10px 14px;border-radius:10px}}
.ask{{margin-top:36px;font:600 38px/1.3 '{body}',sans-serif;padding:24px 30px;border-radius:26px;
  background:rgba(255,255,255,.09);border-left:10px solid {c["hi"]}}}
.ask b{{color:{c["hi"]};font-weight:800}}
.grow{{flex:1 1 auto!important;min-height:24px}}
.cta{{display:flex;align-items:center;justify-content:center;gap:22px;background:#fff;color:#0f0f0f;border-radius:999px;
  padding:30px 36px;font:800 46px/1 '{display}',sans-serif}}
.yt{{width:74px;height:52px;border-radius:14px;background:#ff0033;position:relative;flex:none}}
.yt::after{{content:"";position:absolute;left:28px;top:14px;border-left:22px solid #fff;border-top:12px solid transparent;border-bottom:12px solid transparent}}
.foot{{margin-top:22px;text-align:center;font:600 31px/1.3 '{body}',sans-serif;color:rgba(255,255,255,.82)}}
</style></head><body><div class="dots"></div><div class="wrap">
<div class="brand">{icon}<span>{e(wordmark)}</span></div>
<div class="kicker"><span class="pill">NEW VIDEO</span>{kicker}</div>
<h1 class="title">{title_html}</h1>
<div class="card"><img src="{thumb}" alt=""><span class="bar"></span>{f'<span class="dur">{e(duration)}</span>' if duration else ''}</div>
{ask_block}
<div class="grow"></div>
<div class="cta"><span class="yt"></span>Watch it on YouTube</div>
<p class="foot">{foot}</p>
</div><script>
window.__fit = () => {{
  const wrap = document.querySelector('.wrap'), t = document.querySelector('.title');
  const over = () => wrap.scrollHeight > wrap.clientHeight + 1;
  // the title gives way first, then the question's size; the question goes only when nothing else fits
  let size = 76, ask = 38;
  const q = document.querySelector('.ask');
  while (over() && size > 60) {{ size -= 2; t.style.fontSize = size + 'px'; }}
  while (q && over() && ask > 30) {{ ask -= 2; q.style.fontSize = ask + 'px'; }}
  while (over() && size > 50) {{ size -= 2; t.style.fontSize = size + 'px'; }}
  if (q && over()) q.remove();
  while (over() && size > 44) {{ size -= 2; t.style.fontSize = size + 'px'; }}
  return {{ size, ask: q && q.isConnected ? ask : 0, fits: !over() }};
}};
</script></body></html>"""
