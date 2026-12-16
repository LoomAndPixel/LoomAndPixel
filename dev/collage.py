"""Builds the stills-and-videos collage of every project page into _includes/collage/<slug>.html.

Site build helper for LoomAndPixel.
Run after editing a project's images or videos:  python dev/collage.py   (needs Pillow and PyYAML).

RULE: text in an image is never cropped. Projects in EVEN/MOSAIC lay every still out at its own shape
(each tile is as wide as its picture, so a row has one height and nothing is cut). Add a project to EVEN
whenever any of its stills carries text. The page's opening video is laid out by _layouts/project.html.
"""
import io
import re
import urllib.request
from html import escape
from pathlib import Path

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "_includes" / "collage"

# still-only rows: (images used, row width / height, column widths; a list inside = stacked images)
ROWS = [(3, 2.0, [(2, 1), (1, 2)]),                       # one big, two stacked
        (4, 5.6, [(3, 1), (4, 1), (2, 1), (3, 1)]),         # short strip
        (3, 2.0, [(1, 2), (2, 1)]),                       # two stacked, one big
        (3, 3.6, [(5, 1), (3, 1), (4, 1)]),
        (2, 2.7, [(5, 1), (7, 1)])]

def cell(grow, items, kind=""):
    return f'<div class="cell{kind}" style="flex-grow:{grow}">{"".join(items)}</div>'


def row(cells, ratio=None):
    style = f' style="aspect-ratio:{ratio}"' if ratio else ""
    return f'<div class="crow"{style}>{"".join(cells)}</div>'



# RULE: text in an image is never cropped. Pages whose stills carry text (titles, signs, posters, labels,
# watermarks) lay every still out at its own shape: each tile is as wide as its picture is wide, so a row of
# tiles has one height, nothing is cut and nothing is oversized.
EVEN = {"pwc-gartner", "swan-lake", "built-minions"}


def shape(img):
    import io
    from PIL import Image
    src = re.search(r'src="([^"]+)"', img).group(1)
    if src.startswith("http"):   # some stills are hosted on ArtStation
        req = urllib.request.Request(src, headers={"User-Agent": "Mozilla/5.0"})
        source = io.BytesIO(urllib.request.urlopen(req, timeout=30).read())
    else:
        source = ROOT / src.lstrip("/")
    with Image.open(source) as im:
        return im.width / im.height


def natural_row(imgs):
    """One row of whole pictures: widths follow each picture's shape, so all share one height."""
    imgs = [re.sub(r"^<img ", "<img data-whole ", i) for i in imgs]
    shapes = [shape(i) for i in imgs]
    gaps = 10 * (len(imgs) - 1)
    return row([cell(s, [i], " whole") for s, i in zip(shapes, imgs)], round(sum(shapes) * 1900 / (1900 - gaps), 3))


def even_collage(videos, stills):
    rows = []
    while videos:
        video = cell(2, [videos.pop(0)], " film")
        pair = [re.sub(r"^<img ", "<img data-whole ", i) for i in stills[:2]]
        stills = stills[2:]
        rows.append(row([video, cell(1, pair, " whole")] if pair else [video]))
    while stills:
        take = 4 if len(stills) == 4 else 3
        rows.append(natural_row(stills[:take]))
        stills = stills[take:]
    return "".join(rows)


# EVEN pages that mix sizes instead of rows of equal tiles: a large still beside a stacked pair, the pair switching
# sides row by row. All stills must be 16:9 so the stack matches the large one's height and nothing is cropped.
MOSAIC = {"pwc-gartner"}


def mosaic_collage(videos, stills):
    mark = lambda i: re.sub(r"^<img ", "<img data-whole ", i)
    # NOT a grid. The page's opening video is the biggest thing on it and everything below is smaller, in mixed
    # sizes: stacked pairs (small) beside single stills (2x the width of a pair), with the pairs changing sides.
    rows = []
    side = 0
    while videos:   # video left, a stacked pair of stills at each of its right
        a, b = [mark(i) for i in stills[:2]], [mark(i) for i in stills[2:4]]
        stills = stills[4:]
        rows.append(row([cell(2, [videos.pop(0)], " film"), cell(1, a, " whole"), cell(1, b, " whole")]))
        side = 1
    while stills:
        if len(stills) >= 4:   # a small pair, then two larger singles; the pair sits on the opposite side
            pair, one, two = [mark(i) for i in stills[:2]], mark(stills[2]), mark(stills[3])
            stills = stills[4:]
            parts = [cell(1, pair, " whole"), cell(2, [one], " whole"), cell(2, [two], " whole")]
            rows.append(row(parts if side else parts[::-1], 4.49))
            side = 1 - side
        else:
            rows.append(natural_row(stills))
            stills = []
    return "".join(rows)


def collage(videos, stills):
    """Supporting videos and stills as one gapless collage. Videos keep their own shape
    (a player cannot be cropped); the stills beside them stretch to the same height."""
    rows, turn, side = [], 0, 0
    while videos or stills:
        if videos and len(stills) >= 2:
            video, pair = cell(2, [videos.pop(0)], " film"), None
            pair, stills = cell(1, stills[:2]), stills[2:]
            rows.append(row([pair, video] if side % 2 else [video, pair]))
            side += 1
            # a row of stills between two videos, if enough are left for the videos still to come
            spare = len(stills) - 2 * len(videos)
            if not videos or spare < 2:
                continue
        elif videos:
            took = [videos.pop(0) for _ in range(min(2, len(videos)))]
            grow = 2 if len(took) == 1 and stills else 1
            took = [cell(grow, [v], " film") for v in took]
            if stills and not videos:   # a lone still joins the last video row
                took.append(cell(1, [stills.pop(0)]))
            rows.append(row(took))
            continue
        else:
            spare = len(stills)
        if not stills:
            continue
        if len(stills) == 1:
            rows.append(stills.pop(0))
            continue
        fits = lambda n: n <= spare and (videos or len(stills) - n != 1)
        for step in range(len(ROWS)):
            count, ratio, columns = ROWS[(turn + step) % len(ROWS)]
            if fits(count):
                break
        else:
            count, ratio, columns = ROWS[-1]
        turn += step + 1
        cells = []
        for width, n in columns:
            took, stills = stills[:n], stills[n:]
            cells.append(cell(width, took))
        rows.append(row(cells, ratio))
    return "".join(rows)


TITLED = ("kurt-bernardin-shapes-04.", "kurt-bernardin-shapes-01-x.")
# per project: stills moved to a new spot in the collage (name, index), and stills that must never be
# cropped, which end the collage side by side, each exactly 16:9 and shown whole
MOVE = {}   # name, index pairs per project; the T-Rex order is now set in its front matter
WHOLE = {"trex-vision-pro": ("07-rig.", "08-walk.")}            # walk: the head must stay in frame



def front_matter(path):
    return yaml.safe_load(path.read_text(encoding="utf-8").split("---", 2)[1])


def video_markup(v):
    ratio = f' style="--ratio: {v["ratio"]}"' if v.get("ratio") else ""
    cap = escape(v.get("caption", ""))
    if v.get("file"):
        poster = f' poster="{v["poster"]}"' if v.get("poster") else ""
        media = f'<video src="{v["file"]}"{poster} controls playsinline preload="none"></video>'
    else:
        media = (f'<iframe src="{v["src"]}" title="{cap}" loading="lazy" allow="autoplay; fullscreen; picture-in-picture; '
                 f'encrypted-media" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>')
    return f'<figure class="video"{ratio}><div class="video-frame">{media}</div><figcaption>{cap}</figcaption></figure>'


def build(slug, fm):
    title = escape(fm["title"], quote=True)
    videos = [video_markup(v) for v in (fm.get("videos") or [])[1:]]
    stills, wides = [], []
    for item in fm.get("images") or []:
        if isinstance(item, dict) and item.get("wide"):
            wides.append(f'<img class="still-wide" src="{item["src"]}" alt="{title}, panorama" loading="lazy">')
            continue
        n = len(stills) + 1
        if str(item).endswith(".mp4"):
            stills.append(f'<video class="still-loop" src="{item}" muted loop autoplay playsinline preload="metadata" aria-label="{title}, animation {n}"></video>')
        else:
            stills.append(f'<img src="{item}" alt="{title}, still {n}" loading="lazy">')
    if not videos and len(stills) < 2:
        return ""
    lead = tail = ""
    titled = [i for i in stills if any(name in i for name in TITLED)]
    if len(titled) == 2:
        stills = [i for i in stills if i not in titled]
        lead = row([cell(1, [i]) for i in titled], 3.56)
    if slug in WHOLE:
        whole = [next(i for i in stills if name in i) for name in WHOLE[slug]]
        stills = [i for i in stills if i not in whole]
        whole = [re.sub(r"^<(img|video) ", r'<\1 data-whole ', i) for i in whole]
        tail = row([cell(1, [i], " whole") for i in whole], f"{16 * len(whole)} / 9")
    pick = mosaic_collage if slug in MOSAIC else even_collage if slug in EVEN else collage
    body = pick(videos, stills)
    return f'<section class="project-gallery wrap" aria-label="Stills">{lead}{body}{tail}{"".join(wides)}</section>\n'


def main():
    OUT.mkdir(exist_ok=True)
    for path in sorted((ROOT / "_projects").glob("*.md")):
        html = build(path.stem, front_matter(path))
        (OUT / f"{path.stem}.html").write_text(html, encoding="utf-8")
    print("collage:", len(list(OUT.glob("*.html"))), "pages")


if __name__ == "__main__":
    main()
