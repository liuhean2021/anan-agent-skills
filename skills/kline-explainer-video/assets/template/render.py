"""K 线讲解视频渲染引擎（配置驱动）：整支视频由 video.json 描述，换主题只改 JSON，不改代码。

用法（在工作目录里运行；需要 indicators.py 同目录，见 SKILL.md）：
  python3 render.py still t1 t2 ...   输出指定秒数的静帧到 frames/（先看静帧再整片渲染）
  python3 render.py video             渲染整片到 out/video.mp4（含旁白与字幕）
  VIDEO_SPEC=other.json python3 render.py video     指定别的配置文件

video.json 顶层字段见 video.example.json 与 references/spec-format.md。要点：
  - segments：按顺序的分镜，每段 {key, text(旁白), extra(收尾停留秒), fade, scene}
  - 时间线自动排：每段时长 = 旁白音频时长(audio/<key>.aiff) + gap + extra，画面随旁白对齐
  - scene.type：schematic(示意图) / cards(卡片) / chart(真实 K 线+指标面板+标注) / page(文字页)
  - scene 可用 "extends": "<更早分镜的 key>" 继承其配置，键名以 + 结尾（如 "annotations+"）表示追加列表
  - scene 为列表时按 until(秒) 分时段切换不同场景

依赖：Pillow、ffmpeg/ffprobe；FONT 为 macOS 的 Hiragino Sans GB（其他系统请改）。16:9 横屏 1920x1080。
"""
import copy, json, math, os, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont

import indicators as I

BASE = os.path.dirname(os.path.abspath(__file__))
SPEC = json.load(open(os.environ.get('VIDEO_SPEC', f'{BASE}/video.json'), encoding='utf-8'))
W, H, FPS = 1920, 1080, SPEC.get('fps', 30)
FONT = SPEC.get('font', '/System/Library/Fonts/Hiragino Sans GB.ttc')

BG = (15, 17, 25); PANEL = (22, 25, 37); GRID = (40, 44, 60)
COL = {'txt': (234, 236, 244), 'sub': (150, 157, 180), 'acc': (255, 196, 60), 'blue': (96, 165, 255),
       'up': (240, 72, 78), 'dn': (28, 200, 138), 'red': (255, 90, 95), 'redtxt': (255, 120, 120),
       'purple': (200, 110, 255), 'white': (255, 255, 255), 'dark': (20, 20, 20), 'grid': GRID}
UP, DN, ACC, BLUE, TXT, SUB = COL['up'], COL['dn'], COL['acc'], COL['blue'], COL['txt'], COL['sub']


def color(c, default='txt'):
    if c is None:
        c = default
    return tuple(c) if isinstance(c, (list, tuple)) else COL[c]


# ---------------------------------------------------------------- 数据
def _load(name):
    p = SPEC.get('data', {}).get(name)
    p = p and (p if os.path.isabs(p) else f'{BASE}/{p}')
    return I.load_rows(p) if p and os.path.exists(p) else []


ROWS = {'daily': _load('daily'), 'weekly': _load('weekly')}
SER = {k: I.series(v) if v else {} for k, v in ROWS.items()}


def idx(rows, date):
    return I.idx_at_or_after(rows, date)


# ---------------------------------------------------------------- 时间线
SEGS = {s['key']: s for s in SPEC['segments']}
ORDER = [s['key'] for s in SPEC['segments']]
GAP = SPEC.get('gap', 0.5)
NARR = {s['key']: s['text'] for s in SPEC['segments']}


def audio_dur(k):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                   '-of', 'csv=p=0', f'{BASE}/audio/{k}.aiff'])
    return float(out.decode())


TL = {}
_t = 0.0
for _k in ORDER:
    _a = audio_dur(_k)
    _d = _a + GAP + SEGS[_k].get('extra', 0)
    TL[_k] = dict(t0=_t, a=_a, dur=_d)
    _t += _d
TOTAL = _t


def seg_at(t):
    for k in ORDER:
        s = TL[k]
        if s['t0'] <= t < s['t0'] + s['dur']:
            return k, t - s['t0']
    return ORDER[-1], TL[ORDER[-1]]['dur']


def split_sentences(text):
    out, cur = [], ''
    for ch in text:
        cur += ch
        if ch in '。？！':
            out.append(cur); cur = ''
    if cur.strip():
        out.append(cur)
    return out


def subtitle_at(k, tl):
    sents = split_sentences(NARR[k]); a = TL[k]['a']
    tot = sum(len(s) for s in sents); acc = 0
    for s in sents:
        acc += len(s)
        if tl <= a * acc / tot + 0.05:
            return s
    return sents[-1] if tl <= a + 0.3 else ''


# ---------------------------------------------------------------- 绘图工具
_fc = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(FONT, size, index=2 if bold else 0)
    return _fc[key]


def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)


def text(d, xy, s, size=36, fill=TXT, anchor='la', bold=False):
    d.text(xy, s, font=font(size, bold), fill=fill, anchor=anchor)


def shade(img, box, rgba):
    x0, y0, x1, y1 = [int(v) for v in box]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        return
    ov = Image.new('RGBA', (x1 - x0, y1 - y0), rgba)
    reg = img.crop((x0, y0, x1, y1)).convert('RGBA')
    img.paste(Image.alpha_composite(reg, ov).convert('RGB'), (x0, y0))


def chip(d, xy, s, size=34, fill=ACC, fg=(20, 20, 20), anchor='la', pad=(18, 8)):
    f = font(size, True); l, t, r, b = f.getbbox(s)
    w, h = r - l + pad[0] * 2, size + pad[1] * 2
    x, y = xy
    if anchor == 'ma': x -= w / 2
    if anchor == 'ra': x -= w
    d.rounded_rectangle((x, y, x + w, y + h), 12, fill=fill)
    d.text((x + w / 2, y + h / 2), s, font=f, fill=fg, anchor='mm')
    return (x, y, x + w, y + h)


def arrow(d, p0, p1, fill=ACC, width=5):
    d.line([p0, p1], fill=fill, width=width)
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0]); L = 18
    for s in (-0.5, 0.5):
        d.line([p1, (p1[0] - L * math.cos(ang + s), p1[1] - L * math.sin(ang + s))], fill=fill, width=width)


def dashed_h(d, y, x0, x1, fill, width=3, dash=16):
    x = x0
    while x < x1:
        d.line([(x, y), (min(x + dash, x1), y)], fill=fill, width=width); x += dash * 1.8


def nice_ticks(lo, hi, n=6):
    span = hi - lo
    for st in (0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20, 50, 100):
        if span / st <= n:
            break
    t = math.ceil(lo / st) * st; out = []
    while t <= hi:
        out.append(round(t, 4)); t += st
    return out


def callout(d, target, s, dx=0, dy=0, size=32, fill='acc', fg='dark', anchor='la', arrow_on=True, arrow_col=None):
    """在 target 附近画标签；target 为 (x,y) 像素；标签位置 = target + (dx,dy)；可选箭头指向 target。"""
    fill_c, fg_c = color(fill), color(fg)
    box = chip(d, (target[0] + dx, target[1] + dy), s, size, fill_c, fg_c, anchor)
    if arrow_on:
        x0, y0, x1, y1 = box
        sx = min(max(target[0], x0), x1); sy = min(max(target[1], y0), y1)
        ex, ey = target
        if (sx, sy) != (ex, ey):
            n = math.hypot(ex - sx, ey - sy)
            ex2, ey2 = ex - (ex - sx) / n * 4, ey - (ey - sy) / n * 4
            arrow(d, (sx, sy), (ex2, ey2), color(arrow_col, 'txt') if arrow_col else fill_c, 5)
    return box


# 版面常量
PX0, PX1 = 90, 1790
PY0, PY1 = 120, 590
IY0, IY1 = 650, 890
SUBY0 = 925


# ---------------------------------------------------------------- 场景：schematic（示意图）
def gen_candles(spec):
    if isinstance(spec, list):
        return spec
    n = spec['n']; out = []
    for i in range(n):  # 目前支持 down：缓慢下跌的示意走势
        c = 100 - i * 1.2 + (2 if i % 3 == 0 else -1); o = c + (2.2 if i % 3 else -1.4)
        out.append((o, c, max(o, c) + 1.2, min(o, c) - 1.2))
    return out


def scene_schematic(img, d, sc, tl, dur):
    text(d, (90, 30), sc.get('title', ''), 46, TXT, bold=True)
    if sc.get('tag'):
        chip(d, (1790, 26), sc['tag'], 36, SUB, (20, 20, 20), anchor='ra')
    box = tuple(sc.get('box', (PX0, 120, 1500, 840))); d.rounded_rectangle(box, 14, fill=PANEL)
    cs = gen_candles(sc['candles']); n = len(cs)
    prog = 1.0 + ease(tl / sc.get('reveal_sec', 4.4)) * (n - 1)
    slot = (box[2] - box[0] - 40) / (n + 1)
    lo, hi = sc['ylim']
    yf = lambda p: box[3] - 30 - (p - lo) / (hi - lo) * (box[3] - box[1] - 60)
    xf = lambda i: box[0] + 40 + (i + 0.5) * slot
    for h in sc.get('hlines', []):
        dashed_h(d, yf(h['price']), box[0] + 20, box[2] - 20, color(h.get('color'), 'acc'), 3)
        if h.get('label'):
            text(d, (box[0] + 30, yf(h['price']) - 34), h['label'], 26, color(h.get('color'), 'acc'))
    for i in range(min(n, int(prog) + 1)):
        o, c, h_, l_ = cs[i]; col = UP if c >= o else DN; x = xf(i); w = slot * 0.6
        d.line([(x, yf(h_)), (x, yf(l_))], fill=col, width=3)
        d.rectangle((x - w / 2, yf(max(o, c)), x + w / 2, yf(min(o, c))), fill=col)
    for c in sc.get('callouts', []):
        if prog >= c.get('appear', 0):
            callout(d, (xf(c['bar']) + c.get('tx', 0), yf(c['price'])), c['text'], c.get('dx', 0), c.get('dy', 0),
                    c.get('size', 32), c.get('color', 'acc'), c.get('fg', 'dark'), arrow_on=c.get('arrow', True))
    for s in sc.get('side', []):
        text(d, tuple(s['pos']), s['text'], s.get('size', 40), color(s.get('color'), 'txt'), bold=s.get('bold', False))
    st = sc.get('stamp')
    if st and tl > st.get('delay', 0):
        chip(d, tuple(st['pos']), st['text'], st.get('size', 90), color(st.get('color'), 'red'),
             color(st.get('fg'), 'white'), pad=(40, 20))


# ---------------------------------------------------------------- 场景：cards（卡片）
def mini_icon(d, kind, cx, cy, col):
    pts = {'up': [(-70, 40), (-30, 10), (-10, 22), (30, -20), (70, -50)],
           'pullback': [(-70, -40), (-30, -10), (0, 30), (30, 10), (70, -30)],
           'breakout': [(-70, 20), (-30, 10), (-5, 20), (15, -10), (70, -50)]}.get(kind)
    if not pts:
        return
    d.line([(cx + x, cy + y) for x, y in pts], fill=col, width=7, joint='curve')
    if kind == 'breakout':
        dashed_h(d, cy - 10, cx - 70, cx + 70, (255, 255, 255), 3, 8)


def scene_cards(img, d, sc, tl, dur):
    text(d, (960, 70), sc.get('title', ''), 62, TXT, 'ma', True)
    shown = sc.get('show', 0)
    for i, cd in enumerate(sc['cards']):
        if i >= shown:
            continue
        y0 = 210 + i * 250; col = color(cd.get('color'))
        newest = (i == shown - 1)
        t_in = ease(tl / 0.5) if newest else 1.0
        off = int((1 - t_in) * 120)
        x0, x1 = 260 + off, 1660 + off
        d.rounded_rectangle((x0, y0, x1, y0 + 200), 24, fill=PANEL, outline=col if newest else GRID, width=5 if newest else 2)
        d.ellipse((x0 + 36, y0 + 50, x0 + 136, y0 + 150), fill=col)
        d.text((x0 + 86, y0 + 100), str(cd.get('num', i + 1)), font=font(64, True), fill=(20, 20, 20), anchor='mm')
        text(d, (x0 + 180, y0 + 40), cd['title'], 52, TXT if newest else SUB, bold=True)
        text(d, (x0 + 180, y0 + 112), cd.get('desc', ''), 38, col if newest else SUB)
        mini_icon(d, cd.get('icon', ''), x1 - 150, y0 + 100, col if newest else SUB)
        if i < len(sc['cards']) - 1 and shown > i + 1:
            arrow(d, (960 + off, y0 + 205), (960 + off, y0 + 245), SUB, 4)


# ---------------------------------------------------------------- 场景：page（文字页）
def scene_page(img, d, sc, tl, dur):
    if sc.get('box'):
        x0, y0, x1, y1 = sc['box']['rect']
        d.rounded_rectangle((x0, y0, x1, y1), 28, fill=PANEL, outline=color(sc['box'].get('border'), 'red'), width=5)
    if sc.get('bg') == 'candles':
        for i in range(40):
            h = 60 + 50 * math.sin(i * 0.5) + i * 3; x = 60 + i * 46; y = 760 - h
            d.rectangle((x, y, x + 20, y + 70), fill=(26, 30, 44))
    if sc.get('icon') == 'warning':
        cx, cy = sc.get('icon_pos', (960, 215))
        d.polygon([(cx, cy - 40), (cx + 50, cy + 47), (cx - 50, cy + 47)], fill=ACC)
        d.text((cx, cy + 23), '!', font=font(46, True), fill=(20, 20, 20), anchor='mm')
    for it in sc.get('items', []):
        text(d, (it.get('x', 960), it['y']), it['text'], it.get('size', 40), color(it.get('color'), 'txt'),
             it.get('anchor', 'ma'), it.get('bold', False))
    c = sc.get('chip')
    if c:
        chip(d, (c.get('x', 960), c['y']), c['text'], c.get('size', 64), color(c.get('color'), 'acc'),
             color(c.get('fg'), 'dark'), c.get('anchor', 'ma'), pad=tuple(c.get('pad', (50, 24))))


# ---------------------------------------------------------------- 场景：chart（真实 K 线）
def parse_at(v, done_t):
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    base, _, off = v.partition('+')
    return (done_t if base == 'done' else 0.0) + (float(off) if off else 0.0)


def chart_state(sc, rows, tl, dur):
    win = sc['window']
    a = idx(rows, win['from']); b = idx(rows, win['to']) + win.get('pad_right', 0)
    ymin, ymax = win.get('ymin'), win.get('ymax')
    z = sc.get('zoom')
    if z:
        zz = ease((tl - z.get('delay', 0)) / z['span'])
        b = b + (idx(rows, z['to_date']) + z.get('pad_right', 0) - b) * zz
        if 'ymax' in z: ymax = ymax + (z['ymax'] - ymax) * zz
        if 'ymin' in z: ymin = ymin + (z['ymin'] - ymin) * zz
    rv = sc['reveal']
    end = idx(rows, rv['end_date']) + 1; start = idx(rows, rv.get('start_date', rv['end_date'])) + 1
    delay = rv.get('delay', 0.0)
    if 'span_sec' in rv: span = rv['span_sec']
    elif 'end_before' in rv: span = max(0.1, dur - rv['end_before'] - delay)
    else: span = rv.get('span', 0.6) * dur
    nrev = start + (end - start) * ease((tl - delay) / span) if tl > delay else start
    return a, b, ymin, ymax, min(nrev, end), delay + span


def draw_price_panel(img, d, rows, S, a, b, ymin, ymax, nrev, overlays):
    box = (PX0, PY0, PX1, PY1); x0, y0, x1, y1 = box
    d.rounded_rectangle((x0, y0, x1 + 90, y1), 14, fill=PANEL)
    slot = (x1 - x0) / (b - a + 1)
    xf = lambda i: x0 + (i - a + 0.5) * slot
    yf = lambda p: y1 - 14 - (p - ymin) / (ymax - ymin) * (y1 - y0 - 28)
    for tk in nice_ticks(ymin, ymax):
        y = yf(tk); d.line([(x0, y), (x1, y)], fill=GRID, width=1)
        text(d, (x1 + 12, y), f'{tk:g}', 24, SUB, 'lm')
    last = min(int(nrev), len(rows))
    lo_i, hi_i = max(0, int(a)), min(last, int(b) + 1)
    ocol = {'ma5': 'txt', 'ma10': 'acc', 'ma20': 'purple', 'ma60': 'dn', 'boll_mid': 'acc', 'boll_up': 'blue',
            'boll_low': 'blue', 'dc_hi20': 'blue', 'dc_lo20': 'blue', 'dc_hi55': 'purple', 'dc_lo55': 'purple'}
    for name in overlays:
        pts = [(xf(i), yf(S[name][i])) for i in range(lo_i, hi_i) if S[name][i] is not None]
        if len(pts) > 1:
            d.line(pts, fill=color(ocol.get(name), 'sub'), width=3)
    for i in range(lo_i, hi_i):
        r = rows[i]; col = UP if r['c'] >= r['o'] else DN
        x = xf(i); w = max(3, slot * 0.6)
        d.line([(x, yf(r['h'])), (x, yf(r['l']))], fill=col, width=2)
        yo, yc = yf(r['o']), yf(r['c']); top, bot = min(yo, yc), max(yo, yc)
        if bot - top < 2: bot = top + 2
        d.rectangle((x - w / 2, top, x + w / 2, bot), fill=col)
    return xf, yf, slot


def date_axis(d, rows, xf, a, b, tf):
    last_m = None
    for i in range(max(0, int(a)), min(int(b) + 1, len(rows))):
        dt = rows[i]['d']; m = int(dt[4:6])
        if tf == 'weekly':
            if m != last_m:
                text(d, (xf(i), PY1 + 8), f'{dt[:4]}年{m}月' if (m == 1 or last_m is None) else f'{m}月', 24, SUB, 'ma')
            last_m = m
        elif i % 5 == 0:
            text(d, (xf(i), PY1 + 8), f'{m}/{int(dt[6:8])}', 22, SUB, 'ma')


def draw_indicator_panel(img, d, rows, S, panel, a, b, nrev, xf, slot):
    ptype = panel['type'] if isinstance(panel, dict) else panel
    opts = panel if isinstance(panel, dict) else {}
    d.rounded_rectangle((PX0, IY0, PX1 + 90, IY1), 14, fill=PANEL)
    last = min(int(nrev), len(rows)); lo_i = max(0, int(a))
    hi_i = min(last, int(b) + 1)
    if ptype == 'macd':
        seg_idx = range(lo_i, min(len(rows), int(b) + 1))
        vm = max([abs(S[k][i]) for k in ('macd_hist', 'macd_dif', 'macd_dea') for i in seg_idx] + [1e-6]) * 1.15
        yi = lambda v: (IY0 + IY1) / 2 - v / vm * (IY1 - IY0 - 30) / 2
        d.line([(PX0, yi(0)), (PX1, yi(0))], fill=(90, 96, 120), width=2)
        text(d, (PX1 + 12, yi(0)), '0', 24, SUB, 'lm')
        text(d, (PX0 + 14, IY0 + 8), 'MACD(12,26,9)  柱 = 红涨/绿跌', 24, SUB)
        for i in range(lo_i, hi_i):
            hv = S['macd_hist'][i]; x = xf(i)
            d.rectangle((x - slot * 0.28, min(yi(0), yi(hv)), x + slot * 0.28, max(yi(0), yi(hv))), fill=UP if hv >= 0 else DN)
        for key, c in (('macd_dif', TXT), ('macd_dea', ACC)):
            pts = [(xf(i), yi(S[key][i])) for i in range(lo_i, hi_i)]
            if len(pts) > 1: d.line(pts, fill=c, width=3)
        return lambda v: yi(v)
    if ptype in ('kdj', 'rsi'):
        yk = lambda v: IY1 - 14 - (max(-12, min(112, v)) + 12) / 124 * (IY1 - IY0 - 28)
        guides = opts.get('guides', [20, 50, 80] if ptype == 'kdj' else [30, 50, 70])
        for lv in guides:
            d.line([(PX0, yk(lv)), (PX1, yk(lv))], fill=GRID, width=1); text(d, (PX1 + 12, yk(lv)), str(lv), 24, SUB, 'lm')
        for z in opts.get('zones', [[0, 20]] if ptype == 'kdj' else []):
            shade(img, (PX0, yk(z[1]), PX1, yk(z[0]) + 14), (28, 200, 138, 40))
        if ptype == 'kdj':
            text(d, (PX0 + 14, IY0 + 8), 'KDJ(9,3,3)   K 白 · D 黄 · J 紫', 24, SUB)
            lines = (('kdj_j', 'purple'), ('kdj_d', 'acc'), ('kdj_k', 'txt'))
        else:
            n = opts.get('n', 14)
            text(d, (PX0 + 14, IY0 + 8), f'RSI({n})', 24, SUB)
            lines = ((f'rsi{n}', 'acc'),)
        for key, c in lines:
            pts = [(xf(i), yk(S[key][i])) for i in range(lo_i, hi_i) if S[key][i] is not None]
            if len(pts) > 1: d.line(pts, fill=color(c), width=3)
        return yk
    if ptype == 'volume':
        vmax = max(S['volume'][i] for i in range(lo_i, min(len(rows), int(b) + 1))) * 1.1 or 1
        yv = lambda v: IY1 - 14 - v / vmax * (IY1 - IY0 - 40)
        text(d, (PX0 + 14, IY0 + 8), '成交量', 24, SUB)
        for i in range(lo_i, hi_i):
            r = rows[i]; x = xf(i)
            d.rectangle((x - slot * 0.3, yv(r['v']), x + slot * 0.3, IY1 - 14), fill=UP if r['c'] >= r['o'] else DN)
        return yv
    return None


def draw_annotations(img, d, sc, rows, tl, done_t, xf, yf, slot, a, b, ypanel):
    compact = sc.get('compact', False)
    for an in sc.get('annotations', []):
        t_a = 99.0 if an.get('settled') else tl - parse_at(an.get('at'), done_t)
        if t_a <= 0:
            continue
        typ = an['type']; hide = compact and an.get('compact_hide')
        if typ == 'band':
            x_l, x_r = xf(idx(rows, an['from'])) - slot * 0.5, xf(idx(rows, an['to'])) + slot * 0.5
            al = ease(t_a / 0.6); c = color(an.get('color'), 'acc')
            shade(img, (x_l, IY0 + 6, x_r, IY1 - 6), (*c, int(an.get('panel_alpha', 50) * al)))
            if an.get('price_alpha'):
                shade(img, (x_l, PY0 + 6, x_r, PY1 - 6), (*c, int(an['price_alpha'] * al)))
            if an.get('box'):
                d.rounded_rectangle((x_l, PY0 + 8, x_r, PY1 - 8), 8, outline=c, width=3)
            if an.get('label') and not hide:
                lc = color(an.get('label_color')) if an.get('label_color') else c
                if an.get('label_at', 'price_top') == 'panel_top':
                    chip(d, (xf(idx(rows, an['from'])) - 20, IY0 - 52), an['label'], 32, lc)
                else:
                    chip(d, (x_l - 10, PY0 + 14), an['label'], 32, lc)
        elif typ == 'callout':
            if hide: continue
            i = idx(rows, an['date']); tgt = (xf(i) + an.get('tx_slots', 0) * slot + an.get('tx', 0), yf(an['price']))
            callout(d, tgt, an['text'], an.get('dx_slots', 0) * slot + an.get('dx', 0), an.get('dy', 0), an.get('size', 32),
                    an.get('color', 'acc'), an.get('fg', 'dark'), an.get('anchor', 'la'), an.get('arrow', True), an.get('arrow_color'))
        elif typ == 'hline':
            p = ease(t_a / 0.9); y = yf(an['price'])
            i = idx(rows, an['from']); xs = xf(i) - slot * 0.5
            if an.get('to_edge'):
                xe_full = PX1 - 20 if an.get('dash') else PX1
            else:
                xe_full = xf(idx(rows, an.get('to', an['from']))) + slot * an.get('extend_slots', 0)
            xe = xs + (xe_full - xs) * p; c = color(an.get('color'), 'blue')
            if an.get('dash'): dashed_h(d, y, xs, xe, c, 4)
            else: d.line([(xs, y), (xe, y)], fill=c, width=3)
            if an.get('label') and p > 0.7:
                chip(d, (PX1 - 20, y - 64), an['label'], 34, c, color(an.get('fg'), 'white'), 'ra')
        elif typ == 'zone':
            p = ease(t_a / 0.9); i = idx(rows, an['from'])
            xs = xf(i) - slot * 0.5; xe = xs + (xf(min(int(b), i + an.get('slots', 12))) - xf(i)) * p + slot * 0.5
            shade(img, (xs, yf(an['price_hi']), xe, yf(an['price_lo'])), (*color(an.get('color'), 'red'), an.get('alpha', 55)))
        elif typ == 'arrow':
            if an.get('only_compact') and not compact: continue
            i = idx(rows, an['date']); x, y = xf(i), yf(an['price']); ln = an.get('len', 36)
            if an.get('dir', 'up') == 'up': arrow(d, (x, y + ln + 8), (x, y + 8), color(an.get('color'), 'up'), 5)
            else: arrow(d, (x, y - ln - 8), (x, y - 8), color(an.get('color'), 'up'), 5)
        elif typ == 'badge':
            if hide: continue
            if an.get('pos', 'price_top_right') == 'price_top_right':
                chip(d, (PX1 - 20, PY0 + 24), an['text'], 38, color(an.get('color'), 'up'), color(an.get('fg'), 'white'), 'ra')
            else:
                chip(d, (an.get('x', PX0 + 20), an.get('y', PY0 + 24)), an['text'], 38, color(an.get('color'), 'up'), color(an.get('fg'), 'white'))
        elif typ == 'text':
            if t_a > 0:
                text(d, (PX1 - 14, IY0 + 10), an['text'], an.get('size', 26), color(an.get('color'), 'acc'), 'ra')


def scene_chart(img, d, sc, tl, dur):
    tf = sc['tf']; rows, S = ROWS[tf], SER[tf]
    text(d, (90, 28), f"{SPEC['stock']['name']}（{SPEC['stock']['code']}）", 44, TXT, bold=True)
    text(d, (540, 40), SPEC.get('disclaimer', '历史行情 · 仅供教学，不构成投资建议'), 28, SUB)
    chip(d, (1790, 26), sc.get('tag', '日线' if tf == 'daily' else '周线'), 40, ACC, anchor='ra')
    a, b, ymin, ymax, nrev, done_t = chart_state(sc, rows, tl, dur)
    if ymin is None or ymax is None:
        end = int(nrev)
        seg = rows[max(0, int(a)):end]
        lo, hi = min(r['l'] for r in seg), max(r['h'] for r in seg)
        pad = sc['window'].get('y_margin', (hi - lo) * 0.08)
        ymin, ymax = lo - pad, hi + pad
    xf, yf, slot = draw_price_panel(img, d, rows, S, a, b, ymin, ymax, nrev, sc.get('overlays', []))
    date_axis(d, rows, xf, a, b, tf)
    ypanel = draw_indicator_panel(img, d, rows, S, sc.get('panel', 'none'), a, b, nrev, xf, slot) if sc.get('panel') != 'none' else None
    draw_annotations(img, d, sc, rows, tl, done_t, xf, yf, slot, a, b, ypanel)


# ---------------------------------------------------------------- 总装
def resolve_scene(key, seen=()):
    sc = SEGS[key]['scene']
    if isinstance(sc, list):
        return sc
    if 'extends' not in sc:
        return copy.deepcopy(sc)
    base = resolve_scene(sc['extends'], seen + (key,))
    if isinstance(base, list):
        raise ValueError('extends 的目标不能是分时段场景列表')
    out = copy.deepcopy(base)
    if sc.get('settle_inherited'):  # 继承来的标注视为已稳定显示，不再重播动画
        for an in out.get('annotations', []):
            an['settled'] = True
    for k, v in sc.items():
        if k in ('extends', 'settle_inherited'): continue
        if k.endswith('+'): out.setdefault(k[:-1], []).extend(copy.deepcopy(v))
        else: out[k] = copy.deepcopy(v)
    return out


SCENE_FN = {'schematic': scene_schematic, 'cards': scene_cards, 'page': scene_page, 'chart': scene_chart}
_RESOLVED = {k: resolve_scene(k) for k in ORDER}


def draw_subtitle(img, d, s):
    if not s:
        return
    shade(img, (0, SUBY0, W, H), (0, 0, 0, 150))
    f = font(52, True); maxw = W - 220
    lines, cur = [], ''
    for ch in s:
        if d.textlength(cur + ch, font=f) > maxw:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    y = (SUBY0 + H) / 2 - (len(lines) - 1) * 34
    for ln in lines:
        d.text((W / 2, y), ln, font=f, fill=(255, 255, 255), anchor='mm'); y += 68


def render(t):
    k, tl = seg_at(t); dur = TL[k]['dur']
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    sc = _RESOLVED[k]
    if isinstance(sc, list):  # 分时段场景
        t_prev = 0.0
        for part in sc:
            until = part.get('until')
            if until is None or tl < until:
                SCENE_FN[part['type']](img, d, part, tl - t_prev, dur); break
            t_prev = until
    else:
        SCENE_FN[sc['type']](img, d, sc, tl, dur)
    d = ImageDraw.Draw(img)
    draw_subtitle(img, d, subtitle_at(k, tl))
    if SEGS[k].get('fade') and tl < 0.3:
        img = Image.blend(img, Image.new('RGB', (W, H), BG), 1 - ease(tl / 0.3))
    return img


def _job(i):
    return render(i / FPS).tobytes()


def build_audio():
    wavs = []
    for k in ORDER:
        out = f'{BASE}/audio/{k}.wav'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{BASE}/audio/{k}.aiff', '-af',
                        f'apad=whole_dur={TL[k]["dur"]:.3f}', '-ar', '44100', '-ac', '1', out], check=True)
        wavs.append(out)
    lst = f'{BASE}/audio/list.txt'
    open(lst, 'w').write(''.join(f"file '{w}'\n" for w in wavs))
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c', 'copy', f'{BASE}/audio/all.wav'], check=True)


def video():
    build_audio()
    os.makedirs(f'{BASE}/out', exist_ok=True)
    n = int(TOTAL * FPS); out = f'{BASE}/out/{SPEC.get("output", "video.mp4")}'
    ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-i', f'{BASE}/audio/all.wav', '-c:v', 'libx264', '-preset', 'medium',
                           '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', out],
                          stdin=subprocess.PIPE)
    with Pool(max(2, (os.cpu_count() or 4) - 2)) as p:
        for i, buf in enumerate(p.imap(_job, range(n), chunksize=4)):
            ff.stdin.write(buf)
            if i % 300 == 0: print(f'{i}/{n}', flush=True)
    ff.stdin.close(); ff.wait()
    print('done', out, 'total', round(TOTAL, 1))


if __name__ == '__main__':
    if sys.argv[1] == 'still':
        os.makedirs(f'{BASE}/frames', exist_ok=True)
        for s in sys.argv[2:]:
            render(float(s)).save(f'{BASE}/frames/still_{float(s):06.2f}.png')
        print('timeline', {k: (round(v['t0'], 1), round(v['dur'], 1)) for k, v in TL.items()}, 'TOTAL', round(TOTAL, 1))
    else:
        video()
