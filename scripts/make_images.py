#!/usr/bin/env python3
"""Render the hero data graphic (1600x900 PNG) for each article.

Usage: python3 scripts/make_images.py articles/2026-11-16 [more dirs/files]
For every article JSON it writes images/<slug>.png and sets "heroImage" in the JSON,
plus images/<slug>-en.png and images/<slug>-ja.png for the English and Japanese versions.

If images/illust/<slug>.jpg (or .png) exists, the hero is that illustration with a navy band
under it (dataFigure, dataLabel, source, small bars), written as images/<slug>.jpg — see
"Illustration" in CLAUDE.md. The illustration has no text, so the three languages share it.
Without it, the navy card below is used (images/<slug>.png), as before.

Design (matches the B2B Tech Asia Review design mockup): navy card, category label,
big serif number (dataFigure), label (dataLabel), source line (dataSource) and,
if the article has "chart": {"bars": [{"label": "7 Nov", "value": 350600, "display": "351rb"}, ...]},
a bar chart on the right (last bar highlighted).
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / 'assets' / 'fonts'
RAW = 'https://raw.githubusercontent.com/yuiichirosasaki-afk/b2btechasia-review-content/main/images/'

W, H = 1600, 900
NAVY = (11, 42, 74)
PALE = (201, 214, 232)
LIGHT = (227, 234, 243)
BAR = (143, 176, 221)
WHITE = (255, 255, 255)


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def wrap(draw, text, fnt, max_w, cjk=False):
    # Japanese has no spaces: wrap by character (keeping ASCII runs together).
    if cjk:
        import re as _re
        words, sep = _re.findall(r'[A-Za-z0-9.,%$+\-/]+|\s+|.', text), ''
    else:
        words, sep = text.split(), ' '
    lines, cur = [], ''
    for w in words:
        if cjk and w.isspace() and not cur:
            continue
        t = (cur + sep + w).strip() if not cjk else cur + w
        # Japanese line-break rule: these never start a line, so they stay on the current one.
        if draw.textlength(t, font=fnt) <= max_w or (cjk and cur and w in 'ー、。，．・）」』％:：'):
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render(a, out, source_word='Sumber', lang='id'):
    illust = find_illust(a['slug'])
    if illust:
        # photo-like picture: saved as JPEG (about 100 KB; the same picture as PNG is about 500 KB)
        return render_illustrated(a, out.with_suffix('.jpg'), illust, source_word, lang)
    ja = lang == 'ja'
    REG = 'NotoSansJP-Regular.otf' if ja else 'IBMPlexSans-Regular.ttf'
    BOLD = 'NotoSansJP-Bold.otf' if ja else 'IBMPlexSans-Bold.ttf'
    SEMI = 'NotoSansJP-Bold.otf' if ja else 'IBMPlexSans-SemiBold.ttf'
    BIG = 'NotoSansJP-Bold.otf' if ja else 'SourceSerif4-Bold.ttf'
    img = Image.new('RGB', (W, H), NAVY)
    d = ImageDraw.Draw(img)
    pad = 96
    bars = (a.get('chart') or {}).get('bars') or []
    left_w = 760 if bars else W - 2 * pad

    # category label
    cat = f"{a['category'].upper()}  ·  DATA"
    d.text((pad, pad), cat, font=font(BOLD, 30), fill=PALE, spacing=4)

    # big number: shrink to fit
    fig = a.get('dataFigure') or ''
    size = 230
    while size > 90 and d.textlength(fig, font=font(BIG, size)) > left_w:
        size -= 6
    f_big = font(BIG, size)
    label_f = font(REG, 36)
    label_lines = wrap(d, a.get('dataLabel') or '', label_f, min(left_w, 720), ja)[:4]
    src_f = font(REG, 24)
    src_lines = wrap(d, source_word + (u'\uff1a' if ja else ': ') + (a.get('dataSource') or ''), src_f, left_w, ja)[:2]

    src_h = len(src_lines) * 34
    label_h = len(label_lines) * 50
    big_box = d.textbbox((0, 0), fig, font=f_big)
    big_h = big_box[3] - big_box[1]
    y_src = H - pad - src_h
    y_label = y_src - 56 - label_h
    y_big = y_label - 28 - big_h
    d.text((pad, y_big - big_box[1]), fig, font=f_big, fill=WHITE)
    for i, line in enumerate(label_lines):
        d.text((pad, y_label + i * 50), line, font=label_f, fill=LIGHT)
    for i, line in enumerate(src_lines):
        d.text((pad, y_src + i * 34), line, font=src_f, fill=PALE)

    pct = None
    if not bars:
        import re as _re
        m = _re.fullmatch(r'\s*(\d+(?:[.,]\d+)?)\s*%\s*', fig)
        if m:
            pct = float(m.group(1).replace(',', '.'))
    if pct is not None and 0 < pct <= 100:
        # donut on the right
        r, cx, cy, wdt = 250, W - pad - 270, H // 2 + 20, 70
        box = [cx - r, cy - r, cx + r, cy + r]
        d.arc(box, 0, 360, fill=(37, 72, 110), width=wdt)
        d.arc(box, -90, -90 + 360 * pct / 100, fill=WHITE, width=wdt)

    if bars:
        area_x0, area_x1 = W - pad - 600, W - pad
        area_top, area_bottom = pad + 120, H - pad - 50
        n = len(bars)
        gap = 28
        bw = (area_x1 - area_x0 - gap * (n - 1)) / n
        vmax = max(b['value'] for b in bars) or 1
        vf = font(SEMI, 30)
        lf = font(REG, 26)
        for i, b in enumerate(bars):
            x0 = area_x0 + i * (bw + gap)
            h = max(6, (area_bottom - area_top - 50) * b['value'] / vmax)
            y0 = area_bottom - h
            color = WHITE if i == n - 1 else BAR
            d.rectangle([x0, y0, x0 + bw, area_bottom], fill=color)
            disp = b.get('display') or str(b['value'])
            tw = d.textlength(disp, font=vf)
            d.text((x0 + (bw - tw) / 2, y0 - 44), disp, font=vf, fill=WHITE)
            lab = b.get('label') or ''
            lw = d.textlength(lab, font=lf)
            d.text((x0 + (bw - lw) / 2, area_bottom + 14), lab, font=lf, fill=PALE)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, 'PNG', optimize=True)


ILLUST = ROOT / 'images' / 'illust'
BAND_H = 200
AI_NOTE = {'id': 'Ilustrasi dibuat dengan AI', 'en': 'AI-generated illustration', 'ja': 'イラストはAIで作成'}


def find_illust(slug):
    for ext in ('.jpg', '.jpeg', '.png'):
        f = ILLUST / (slug + ext)
        if f.exists():
            return f
    return None


def fit_illust(src, w, h):
    """Fit an illustration into w x h without cutting its subject.

    Finds the drawn area (what differs from the plain background). If the scene does not touch
    the left/right edges, the picture is scaled so the whole scene fits the height and the plain
    background is extended sideways; otherwise it is cover-cropped around the scene."""
    from PIL import ImageChops
    sw, sh = src.size
    bg = src.getpixel((3, sh // 2))
    diff = ImageChops.difference(src, Image.new('RGB', src.size, bg)).convert('L').point(lambda v: 255 if v > 40 else 0)
    box = diff.getbbox() or (0, 0, sw, sh)
    bx0, by0, bx1, by1 = box
    cover = max(w / sw, h / sh)
    touches = bx0 < sw * 0.02 or bx1 > sw * 0.98
    scale = cover if touches else max(h / sh, min(cover, 0.92 * h / max(1, by1 - by0)))
    nw, nh = round(sw * scale), round(sh * scale)
    im = src.resize((nw, nh), Image.LANCZOS)
    cy = (by0 + by1) / 2 * scale
    y0 = int(min(max(0, cy - h / 2), nh - h))
    out = Image.new('RGB', (w, h), bg)
    if nw >= w:
        cx = (bx0 + bx1) / 2 * scale
        x0 = int(min(max(0, cx - w / 2), nw - w))
        out.paste(im.crop((x0, y0, x0 + w, y0 + h)), (0, 0))
    else:
        im = im.crop((0, y0, nw, y0 + h))
        left = (w - nw) // 2
        out.paste(im.crop((0, 0, 1, h)).resize((left, h)), (0, 0))
        out.paste(im.crop((nw - 1, 0, nw, h)).resize((w - left - nw, h)), (left + nw, 0))
        out.paste(im, (left, 0))
    return out


def render_illustrated(a, out, illust, source_word='Sumber', lang='id'):
    """Illustration on top (cover-cropped), navy band below with the key number."""
    ja = lang == 'ja'
    REG = 'NotoSansJP-Regular.otf' if ja else 'IBMPlexSans-Regular.ttf'
    SEMI = 'NotoSansJP-Bold.otf' if ja else 'IBMPlexSans-SemiBold.ttf'
    BIG = 'NotoSansJP-Bold.otf' if ja else 'SourceSerif4-Bold.ttf'
    img = Image.new('RGB', (W, H), NAVY)
    top_h = H - BAND_H
    img.paste(fit_illust(Image.open(illust).convert('RGB'), W, top_h), (0, 0))
    d = ImageDraw.Draw(img)
    pad = 64
    bars = (a.get('chart') or {}).get('bars') or []
    bars_w = 400 if bars else 0

    fig = a.get('dataFigure') or ''
    size = 100
    while size > 56 and d.textlength(fig, font=font(BIG, size)) > 520:
        size -= 4
    f_big = font(BIG, size)
    box = d.textbbox((0, 0), fig, font=f_big)
    fig_w, fig_h = box[2] - box[0], box[3] - box[1]
    cy = top_h + BAND_H // 2
    d.text((pad - box[0], cy - fig_h // 2 - box[1]), fig, font=f_big, fill=WHITE)

    tx = pad + fig_w + 44
    text_w = W - pad - bars_w - (40 if bars else 0) - tx
    label_f, src_f = font(REG, 30), font(REG, 20)
    label_lines = wrap(d, a.get('dataLabel') or '', label_f, text_w, ja)[:3]
    sep = u'\uff1a' if ja else ': '
    note = source_word + sep + (a.get('dataSource') or '') + (u'\u3000' if ja else '  ·  ') + AI_NOTE[lang]
    src_lines = wrap(d, note, src_f, text_w, ja)[:2]
    block_h = len(label_lines) * 40 + 12 + len(src_lines) * 27
    y = cy - block_h // 2
    for line in label_lines:
        d.text((tx, y), line, font=label_f, fill=LIGHT)
        y += 40
    y += 12
    for line in src_lines:
        d.text((tx, y), line, font=src_f, fill=PALE)
        y += 27

    if bars:
        ax0, ax1 = W - pad - bars_w, W - pad
        a_top, a_bottom = top_h + 52, H - 46
        n, gap = len(bars), 14
        bw = (ax1 - ax0 - gap * (n - 1)) / n
        vmax = max(b['value'] for b in bars) or 1
        vf, lf = font(SEMI, 20), font(REG, 18)
        for i, b in enumerate(bars):
            bx = ax0 + i * (bw + gap)
            h = max(4, (a_bottom - a_top) * b['value'] / vmax)
            d.rectangle([bx, a_bottom - h, bx + bw, a_bottom], fill=WHITE if i == n - 1 else BAR)
            disp = b.get('display') or str(b['value'])
            d.text((bx + (bw - d.textlength(disp, font=vf)) / 2, a_bottom - h - 28), disp, font=vf, fill=WHITE)
            lab = b.get('label') or ''
            d.text((bx + (bw - d.textlength(lab, font=lf)) / 2, a_bottom + 8), lab, font=lf, fill=PALE)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, 'JPEG', quality=86, optimize=True)


def main():
    files = []
    for arg in sys.argv[1:] or ['articles']:
        p = Path(arg)
        files += sorted(p.rglob('*.json')) if p.is_dir() else [p]
    for f in files:
        a = json.loads(f.read_text(encoding='utf-8'))
        if not a.get('dataFigure'):
            print(f'{f}: no dataFigure, skipped')
            continue
        ext = '.jpg' if find_illust(a['slug']) else '.png'
        out = ROOT / 'images' / f"{a['slug']}{ext}"
        render(a, out)
        a['heroImage'] = RAW + out.name
        en = a.get('en')
        if en and en.get('dataFigure'):
            en_view = dict(a, dataFigure=en['dataFigure'], dataLabel=en.get('dataLabel', ''),
                           dataSource=en.get('dataSource', a.get('dataSource', '')), chart=en.get('chart', a.get('chart')))
            out_en = ROOT / 'images' / f"{a['slug']}-en{ext}"
            render(en_view, out_en, source_word='Source', lang='en')
            en['heroImage'] = RAW + out_en.name
        ja = a.get('ja')
        if ja and ja.get('dataFigure'):
            ja_view = dict(a, dataFigure=ja['dataFigure'], dataLabel=ja.get('dataLabel', ''),
                           dataSource=ja.get('dataSource', a.get('dataSource', '')), chart=ja.get('chart', a.get('chart')))
            out_ja = ROOT / 'images' / f"{a['slug']}-ja{ext}"
            render(ja_view, out_ja, source_word='出典', lang='ja')
            ja['heroImage'] = RAW + out_ja.name
        f.write_text(json.dumps(a, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'{f}: {out.relative_to(ROOT)}' + (' (illustrated)' if find_illust(a['slug']) else ''))


if __name__ == '__main__':
    main()
