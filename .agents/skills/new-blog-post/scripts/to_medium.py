#!/usr/bin/env python3
"""Export an Astro/AstroPaper post to a Medium-ready FOLDER.

Medium strips pasted images (including data URIs), so photos are added by hand.
This produces a folder containing:
  - <slug>.html   : the formatted article to copy-paste (open in Chrome → Cmd+A →
                    Cmd+C → paste into a new Medium story). Formatting comes through;
                    each image becomes a numbered "PHOTO N" placeholder.
  - N-<image>     : the post's photos as separate files, numbered in the order they
                    appear, to drag into the placeholders in Medium.
  - README.txt    : the steps plus five suggested Medium topics.

Usage:
    python3 to_medium.py <post.md> <output_dir> \
      --topic "Topic 1" --topic "Topic 2" --topic "Topic 3" \
      --topic "Topic 4" --topic "Topic 5"
    python3 to_medium.py <post.md> <medium-exports-dir> --next \
      --topic "Topic 1" --topic "Topic 2" --topic "Topic 3" \
      --topic "Topic 4" --topic "Topic 5"   # auto-number: NNNN-<slug>

With --next, the output folder is <medium-exports-dir>/NNNN-<slug>, where NNNN is the highest
existing 4-digit folder prefix + 1 (zero-padded to 4). Each post gets a stable "blog code"
(0001, 0002, …) in publish order.

English only — run it on the en/ post; the Medium export doesn't need a Chinese copy.
"""
import argparse
import base64
import html
import re
import shutil
from pathlib import Path

try:
    import io
    from PIL import Image
    HAVE_PIL = True
except Exception:
    HAVE_PIL = False


def parse_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        return {}, text
    fm = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"^(\w+):\s*(.*)$", line)
        if mm:
            k, v = mm.group(1), mm.group(2).strip()
            if len(v) >= 2 and v[0] in "\"'" and v[-1] == v[0]:
                v = v[1:-1]
            fm[k] = v
    return fm, text[m.end():]


def thumb_uri(img_path, maxw=360):
    """Small JPEG preview (data URI) for local viewing only. Optional."""
    if not HAVE_PIL:
        return None
    try:
        im = Image.open(img_path)
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        w, h = im.size
        if w > maxw:
            im = im.resize((maxw, round(h * maxw / w)))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None


def inline(s: str) -> str:
    codes = []

    def stash(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", stash, s)
    s = html.escape(s, quote=False)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)",
               lambda m: f'<a href="{html.escape(m.group(2), quote=True)}">{m.group(1)}</a>', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", s)
    s = re.sub(r"(?<!\w)__([^_\n]+)__(?!\w)", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<em>\1</em>", s)
    s = re.sub(r"\x00(\d+)\x00",
               lambda m: f"<code>{html.escape(codes[int(m.group(1))], quote=False)}</code>", s)
    return s


def strip_md_inline(s: str) -> str:
    """Plain text for a monospace cell: drop code/link/emphasis markers, keep the text."""
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*]+)\*", r"\1", s)
    s = re.sub(r"(?<!\w)__([^_\n]+)__(?!\w)", r"\1", s)
    s = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", s)
    return s.strip()


def render_table(rows):
    """Medium has no table support and flattens pasted <table>s, so render a markdown
    table as an aligned ASCII table inside a code block — the one tabular format Medium
    keeps on paste. rows = the raw '| a | b |' lines incl. the '| :-- |' separator (row 2)."""
    def cells(r):
        return [strip_md_inline(c) for c in r.strip().strip("|").split("|")]

    header = cells(rows[0])
    body = [cells(r) for r in rows[2:]]
    ncol = len(header)
    grid = [header] + body
    widths = [max((len(r[c]) if c < len(r) else 0) for r in grid) for c in range(ncol)]

    def fmt(r):
        return " | ".join((r[c] if c < len(r) else "").ljust(widths[c]) for c in range(ncol)).rstrip()

    lines_out = [fmt(header), "-+-".join("-" * w for w in widths)] + [fmt(r) for r in body]
    return f"<pre><code>{html.escape(chr(10).join(lines_out), quote=False)}</code></pre>"


def photo_slot(n, description, thumb):
    """A photo slot for Medium: a local thumbnail preview with the ready-to-use caption
    'Photo N - <description>' underneath. Medium strips the thumbnail on paste but keeps the
    caption text, so you drag the matching numbered file (N-…) in above it and the caption is
    already there to use as-is. No 'drag the file' instruction clutters the copy — just the caption."""
    caption = f"Photo {n}" + (f" - {description}" if description else "")
    img = (f'<img src="{thumb}" alt="" style="display:block;max-width:360px;height:auto;'
           f'margin:0 auto;border-radius:6px;">' if thumb else "")
    return (
        '<figure style="margin:1.9em 0;text-align:center;">'
        f'{img}'
        f'<figcaption style="color:#64748b;font-size:.95em;margin-top:8px;">'
        f'{html.escape(caption)}</figcaption></figure>')


def convert_body(body, md_path, out_dir, images):
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    lines = body.split("\n")
    out, i, in_list = [], 0, False

    def close_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    while i < len(lines):
        stripped = lines[i].strip()

        if stripped.startswith("```"):
            close_list()
            code, i = [], i + 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code), quote=False)}</code></pre>")
            continue

        # markdown table: a "| … |" row immediately followed by a "| :--- | --- |" separator
        if (stripped.startswith("|") and i + 1 < len(lines)
                and re.match(r"^\s*\|?[\s:|-]+\|?\s*$", lines[i + 1].strip())
                and "-" in lines[i + 1]):
            close_list()
            rows, i = [], i
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            out.append(render_table(rows))
            continue

        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if m:
            close_list()
            alt, path = m.group(1), m.group(2)
            src_img = (md_path.parent / path).resolve()
            n = len(images) + 1
            dest = f"{n}-{src_img.name}"
            # The photo's caption is the italic line under it in the post; use it as the
            # description (fall back to alt text), and consume it so it isn't repeated below.
            j = i + 1
            while j < len(lines) and lines[j].strip() == "":
                j += 1
            cap_line = lines[j].strip() if j < len(lines) else ""
            has_star_cap = (cap_line.startswith("*") and cap_line.endswith("*")
                            and not cap_line.startswith("**") and len(cap_line) > 2)
            has_underscore_cap = (cap_line.startswith("_") and cap_line.endswith("_")
                                  and not cap_line.startswith("__") and len(cap_line) > 2)
            has_cap = has_star_cap or has_underscore_cap
            description = strip_md_inline(cap_line if has_cap else alt)
            try:
                shutil.copy2(src_img, out_dir / dest)
                images.append((dest, description))
                out.append(photo_slot(n, description, thumb_uri(src_img)))
                i = j + 1 if has_cap else i + 1
            except Exception:
                out.append(f"<p>[image not found: {html.escape(path)}]</p>")
                i += 1
            continue

        if re.match(r"^#{1,6}\s*(table of contents|目錄)\s*$", stripped, re.I):
            i += 1
            continue

        hm = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if hm:
            close_list()
            tag = {1: "h1", 2: "h2", 3: "h3"}.get(len(hm.group(1)), "h4")
            out.append(f"<{tag}>{inline(hm.group(2))}</{tag}>")
            i += 1
            continue

        cm = re.match(r"^>\s*\[!(\w+)\]\s*(.*)$", stripped)
        if cm:
            close_list()
            title = cm.group(2).strip() or cm.group(1).capitalize()
            buf, i = [], i + 1
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            inner = inline(" ".join(b.strip() for b in buf if b.strip()))
            out.append(f"<blockquote><strong>{inline(title)}</strong><br>{inner}</blockquote>")
            continue

        if stripped.startswith(">"):
            close_list()
            buf = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                buf.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            out.append(f"<blockquote>{inline(' '.join(b.strip() for b in buf if b.strip()))}</blockquote>")
            continue

        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", stripped):
            close_list()
            out.append("<hr>")
            i += 1
            continue

        if re.match(r"^[-*]\s+", stripped):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{inline(re.sub(r'^[-*]\\s+', '', stripped))}</li>")
            i += 1
            continue

        if stripped == "":
            close_list()
            i += 1
            continue

        close_list()
        out.append(f"<p>{inline(stripped)}</p>")
        i += 1

    close_list()
    return "\n".join(out)


DOC = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{title} — paste into Medium</title>
<style>
  body{{font-family:-apple-system,'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;line-height:1.7;color:#111;background:#fafafa;margin:0;}}
  .bar{{position:sticky;top:0;z-index:9;background:#0f172a;color:#e5e7eb;padding:11px 18px;font-size:14px;user-select:none;-webkit-user-select:none;}}
  .bar b{{color:#4ade80;}}
  article{{max-width:720px;margin:28px auto 90px;padding:8px 22px 40px;background:#fff;border-radius:8px;}}
  h1{{font-size:2.1em;line-height:1.2;margin:.6em 0 .1em;}}
  .sub{{font-size:1.25em;color:#666;margin:.2em 0 1.2em;}}
  h2{{margin-top:1.7em;}} h3{{margin-top:1.4em;}}
  pre{{background:#0f172a;color:#e2e8f0;padding:14px 16px;border-radius:8px;overflow-x:auto;}}
  code{{font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.9em;}}
  pre code{{display:block;color:inherit;}}
  blockquote{{border-left:3px solid #cbd5e1;margin:1.4em 0;padding:.3em 1.1em;color:#334155;background:#f8fafc;}}
  a{{color:#e11d48;}}
</style></head>
<body>
<div class="bar"><b>Cmd+A → Cmd+C</b>, then paste into a new Medium story.{photo_hint}</div>
<article>
<h1>{title}</h1>
{subtitle}
{body}
</article>
</body></html>
"""

README = """HOW TO POST THIS TO MEDIUM
==========================

1. Open  {slug}.html  in Chrome.
2. Press Cmd+A, then Cmd+C.
3. In Medium, start a NEW story and press Cmd+V.
   Headings, bold, links, code blocks and quotes come through.
{photo_step}{topic_step}. Before publishing, add these five suggested Medium topics.
{topic_list}
{photo_section}
Tip: once the post is live on nam-ai.uk, you can use Medium’s "Import a story"
option with the post URL.
"""

PHOTO_HINT = ' Drag each numbered photo in above its <b>“Photo N - …”</b> caption.'
PHOTO_STEP = """4. Drag each numbered photo from this folder above its “Photo N - …” caption.

"""


def next_code(base: Path) -> str:
    """Highest existing NNNN- folder prefix + 1, zero-padded to 4 digits."""
    used = []
    if base.exists():
        for d in base.iterdir():
            m = re.match(r"(\d{4})-", d.name)
            if d.is_dir() and m:
                used.append(int(m.group(1)))
    return f"{(max(used) + 1) if used else 1:04d}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("post", help="English Markdown post to export")
    parser.add_argument("output_dir", help="Export folder, or medium-exports parent with --next")
    parser.add_argument("--next", action="store_true", help="Create the next NNNN-<slug> folder")
    parser.add_argument(
        "--topic",
        action="append",
        default=[],
        help="Suggested Medium topic; repeat exactly five times",
    )
    args = parser.parse_args()

    topics = [" ".join(topic.split()) for topic in args.topic if topic.strip()]
    if len(topics) != 5:
        parser.error("pass exactly five non-empty --topic values for the Medium README")
    if len({topic.casefold() for topic in topics}) != 5:
        parser.error("the five --topic values must be unique")

    src = Path(args.post)
    slug = src.stem
    base = Path(args.output_dir)
    out_dir = base / f"{next_code(base)}-{slug}" if args.next else base
    out_dir.mkdir(parents=True, exist_ok=True)

    fm, body = parse_frontmatter(src.read_text(encoding="utf-8"))
    images = []
    body_html = convert_body(body, src, out_dir, images)
    subtitle = f'<p class="sub">{html.escape(fm["description"])}</p>' if fm.get("description") else ""

    (out_dir / f"{slug}.html").write_text(
        DOC.format(
            title=html.escape(fm.get("title", slug)),
            subtitle=subtitle,
            body=body_html,
            photo_hint=PHOTO_HINT if images else "",
        ),
        encoding="utf-8",
    )

    photo_section = ""
    if images:
        photo_list = "\n".join(
            f"  {name}   →   Photo {i} - {desc}"
            for i, (name, desc) in enumerate(images, 1)
        )
        photo_section = f"\nPhotos in this folder (in order)\n{photo_list}\n"

    topic_list = "\n".join(f"   - {topic}" for topic in topics)
    (out_dir / "README.txt").write_text(
        README.format(
            slug=slug,
            topic_list=topic_list,
            photo_step=PHOTO_STEP if images else "",
            topic_step=5 if images else 4,
            photo_section=photo_section,
        ),
        encoding="utf-8",
    )

    print(f"Wrote {out_dir}/ — {slug}.html + {len(images)} photo(s) + README.txt")
    print("Open the HTML in Chrome, copy the article, and paste it into Medium.")
    if images:
        print("Drag the numbered photos in above their captions.")


if __name__ == "__main__":
    main()
