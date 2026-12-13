"""封面生成器（配置驱动）：读 video.json 的 covers 段，输出三张封面到 out/。
  out/cover_horizontal_4x3.png   横封面 1600x1200
  out/cover_vertical_3x4.png     竖封面 1080x1440
  out/collection_cover_1080x1080.png   合集封面（≤5MB）
用法（工作目录里，需 indicators.py 同目录）：python3 cover.py
covers 字段格式见 video.example.json；不需要的封面把对应字段删掉即可。
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

import indicators as I

BASE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.environ.get('VIDEO_SPEC', f'{BASE}/video.json'), encoding='utf-8'))
CV = SPEC['covers']
FONT = SPEC.get('font', '/System/Library/Fonts/Hiragino Sans GB.ttc')
PANEL = (22, 25, 37); GRID = (40, 44, 60)
COL = {'txt': (234, 236, 244), 'sub': (150, 157, 180), 'acc': (255, 196, 60), 'blue': (96, 165, 255),
       'up': (240, 72, 78), 'dn': (28, 200, 138), 'red': (255, 90, 95)}
UP, DN = COL['up'], COL['dn']
ROWS = I.load_rows(os.path.join(BASE, SPEC['data']['daily']))
_fc = {}


def font(size, bold=False):
    if (size, bold) not in _fc:
        _fc[(size, bold)] = ImageFont.truetype(FONT, size, index=2 if bold else 0)
    return _fc[(size, bold)]


def text(d, xy, s, size, fill, anchor='la', bold=False):
    d.text(xy, s, font=font(size, bold), fill=fill, anchor=anchor)


def chip(d, xy, s, size, fill, fg=(20, 20, 20)):
    f = font(size, True); l, t, r, b = f.getbbox(s)
    w, h = r - l + 36, size + 16; x, y = xy
    d.rounded_rectangle((x, y, x + w, y + h), 12, fill=fill)
    d.text((x + w / 2, y + h / 2), s, font=f, fill=fg, anchor='mm')
    return (x, y, x + w, y + h)


def tag_fg(name):
    return (255, 255, 255) if name == 'up' else (20, 20, 20)


def base(w, h):
    img = Image.new('RGB', (w, h), (13, 15, 23)); d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h; d.line([(0, y), (w, y)], fill=(int(13 + 10 * k), int(15 + 8 * k), int(23 + 18 * k)))
    return img, d


def candles(d, box, ch, ymin=None, ymax=None, entry=None, fs=36):
    i0, i1 = I.idx_at_or_after(ROWS, ch['from']), I.idx_at_or_after(ROWS, ch['to'])
    seg = ROWS[i0:i1 + 1]
    lo, hi = min(r['l'] for r in seg), max(r['h'] for r in seg); pad = (hi - lo) * 0.08
    ymin = lo - pad if ymin is None else ymin; ymax = hi + pad if ymax is None else ymax
    x0, y0, x1, y1 = box; d.rounded_rectangle(box, 24, fill=PANEL)
    n = i1 - i0 + 1; slot = (x1 - x0 - 40) / n
    xf = lambda i: x0 + 20 + (i - i0 + 0.5) * slot
    yf = lambda p: y1 - 30 - (p - ymin) / (ymax - ymin) * (y1 - y0 - 60)
    for i in range(i0, i1 + 1):
        r = ROWS[i]; col = UP if r['c'] >= r['o'] else DN; x = xf(i); w = slot * 0.6
        d.line([(x, yf(r['h'])), (x, yf(r['l']))], fill=col, width=max(2, int(slot * 0.08)))
        top = yf(max(r['o'], r['c'])); d.rectangle((x - w / 2, top, x + w / 2, max(yf(min(r['o'], r['c'])), top + 2)), fill=col)
    if entry:  # 入场箭头 + 止损线
        ie = I.idx_at_or_after(ROWS, entry['date']); ys = yf(entry['stop']); xe, ye = xf(ie), yf(entry['price'])
        x = xf(ie) - slot
        while x < x1 - 20:
            d.line([(x, ys), (min(x + 16, x1 - 20), ys)], fill=COL['red'], width=4); x += 29
        text(d, (x1 - 24, ys + 8), '止损', fs, (255, 110, 115), 'ra', True)
        d.line([(xe, ys + fs * 0.9), (xe, ye + 10)], fill=UP, width=8)
        d.polygon([(xe, ye + 4), (xe - 12, ye + 26), (xe + 12, ye + 26)], fill=UP)
        chip(d, (xe + 22, ys + 6), '买入', fs, UP, (255, 255, 255))


def horizontal():
    w, h = 1600, 1200; img, d = base(w, h)
    text(d, (90, 70), CV['title']['main'], 230, COL['acc'], bold=True)
    text(d, (96, 350), CV['title']['sub'], 96, COL['txt'], bold=True)
    ch = CV['chart']
    candles(d, (70, 500, w - 70, 960), ch, entry={'date': ch['entry_date'], 'price': ch['entry_price'], 'stop': ch['stop_price']} if 'entry_date' in ch else None, fs=40)
    x = 70
    for t in CV['tags']:
        b = chip(d, (x, 995), t['text'], 52, COL[t['color']], tag_fg(t['color'])); x = b[2] + 24
    text(d, (w / 2, 1140), CV['disclaimer_h'], 32, COL['sub'], 'ma')
    return img


def vertical():
    w, h = 1080, 1440; img, d = base(w, h)
    text(d, (70, 80), CV['title']['main'], 200, COL['acc'], bold=True)
    sub = CV['title']['sub']; half = (len(sub) + 1) // 2
    text(d, (76, 330), sub[:half], 110, COL['txt'], bold=True)
    text(d, (76, 460), sub[half:], 110, COL['txt'], bold=True)
    ch = CV['chart']
    candles(d, (50, 630, w - 50, 1070), ch, entry={'date': ch['entry_date'], 'price': ch['entry_price'], 'stop': ch['stop_price']} if 'entry_date' in ch else None, fs=36)
    y = 1100
    for t in CV['tags']:
        chip(d, (60, y), t['text'], 46, COL[t['color']], tag_fg(t['color'])); y += 84
    text(d, (w / 2, 1380), CV['disclaimer_v'], 30, COL['sub'], 'ma')
    return img


def collection():
    c = CV['collection']; w = h = 1080; img, d = base(w, h)
    text(d, (70, 70), c['line1'], 200, COL['txt'], bold=True)
    text(d, (70, 270), c['line2'], 200, COL['acc'], bold=True)
    text(d, (76, 520), c['subtitle'], 56, COL['sub'])
    candles(d, (50, 620, w - 50, 930), c['chart'])
    x = 60
    for t in c['tags']:
        b = chip(d, (x, 950), t['text'], 38, COL[t['color']], tag_fg(t['color'])); x = b[2] + 18
    text(d, (w / 2, 1030), c['disclaimer'], 26, COL['sub'], 'ma')
    return img


if __name__ == '__main__':
    os.makedirs(f'{BASE}/out', exist_ok=True)
    if 'chart' in CV and 'title' in CV:
        horizontal().save(f'{BASE}/out/cover_horizontal_4x3.png')
        vertical().save(f'{BASE}/out/cover_vertical_3x4.png')
    if 'collection' in CV:
        collection().save(f'{BASE}/out/collection_cover_1080x1080.png')
    print('ok')
