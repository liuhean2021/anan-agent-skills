"""通用指标库：从 tdx_kline 返回的 Rows 算常用技术指标，供找案例、核对、渲染共用。

约定（与通达信公式一致）：
  - MACD(12,26,9)：DIF=EMA12-EMA26，DEA=EMA(DIF,9)，柱=2*(DIF-DEA)
  - KDJ(9,3,3)：RSV 用近 9 根高低价，K/D 初值 50，J=3K-2D
  - RSI(N)：通达信 SMA(X,N,1) 平滑，初值取第一个差值（RSI6 与通达信逐位一致；
    RSI12/24 因平滑初值依赖历史长度，数据只有约 250 根时会有 0.1 以内的偏差，取 1000 根可消除）
  - BOLL(20,2)：中轨 MA20，标准差取样本标准差（除以 N-1，已与通达信 BOLL 核对）
  - 唐奇安通道：dc_hi{N}/dc_lo{N} 取**前 N 根**（不含当根）的最高/最低，便于判断"突破前 N 日高点"
  - ATR(14)：真实波幅的 N 日简单平均
  - 前 N-1 根不足窗口的位置为 None

用法：
    import indicators as I
    rows = I.load_rows('data/daily_raw.json')
    S = I.series(rows)          # dict: 名称 -> 与 rows 等长的列表
    S['macd_hist'][-1], S['kdj_k'][-1]
"""
import json
from math import sqrt

SERIES_NAMES = (
    'open high low close volume vol_ma5 ma5 ma10 ma20 ma60 ema12 ema26 '
    'macd_dif macd_dea macd_hist kdj_k kdj_d kdj_j rsi6 rsi12 rsi14 rsi24 '
    'boll_mid boll_up boll_low dc_hi20 dc_lo20 dc_hi55 dc_lo55 atr14'
).split()


def load_rows(path):
    """读 tdx_kline 的原始 JSON，返回 [{'d','o','h','l','c','v'}, ...]（按时间升序）。"""
    d = json.load(open(path, encoding='utf-8'))
    return [{'d': r['Data'], 'o': float(r['Open']), 'h': float(r['High']), 'l': float(r['Low']),
             'c': float(r['Close']), 'v': float(r.get('Volume', 0) or 0)} for r in d['Rows']]


def sma(xs, n):
    out = [None] * len(xs)
    s = 0.0
    for i, x in enumerate(xs):
        s += x
        if i >= n:
            s -= xs[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(xs, n):
    k, out = 2 / (n + 1), []
    for i, x in enumerate(xs):
        out.append(x if i == 0 else out[-1] + k * (x - out[-1]))
    return out


def macd(close, fast=12, slow=26, sig=9):
    dif = [a - b for a, b in zip(ema(close, fast), ema(close, slow))]
    dea = ema(dif, sig)
    return dif, dea, [2 * (a - b) for a, b in zip(dif, dea)]


def kdj(high, low, close, n=9):
    K = D = 50.0
    ks, ds, js = [], [], []
    for i in range(len(close)):
        lo, hi = min(low[max(0, i - n + 1):i + 1]), max(high[max(0, i - n + 1):i + 1])
        rsv = 50.0 if hi == lo else (close[i] - lo) / (hi - lo) * 100
        K = 2 / 3 * K + 1 / 3 * rsv
        D = 2 / 3 * D + 1 / 3 * K
        ks.append(K); ds.append(D); js.append(3 * K - 2 * D)
    return ks, ds, js


def rsi(close, n=14):
    up = dn = None
    out = [None]
    for i in range(1, len(close)):
        diff = close[i] - close[i - 1]
        g, l = max(diff, 0.0), max(-diff, 0.0)
        up = g if up is None else (g + (n - 1) * up) / n
        dn = l if dn is None else (l + (n - 1) * dn) / n
        out.append(50.0 if up + dn == 0 else up / (up + dn) * 100)
    return out


def boll(close, n=20, k=2.0):
    mid = sma(close, n)
    up, low = [None] * len(close), [None] * len(close)
    for i in range(n - 1, len(close)):
        seg = close[i - n + 1:i + 1]
        sd = sqrt(sum((x - mid[i]) ** 2 for x in seg) / (n - 1))
        up[i], low[i] = mid[i] + k * sd, mid[i] - k * sd
    return mid, up, low


def donchian_prior(high, low, n):
    hi, lo = [None] * len(high), [None] * len(high)
    for i in range(n, len(high)):
        hi[i], lo[i] = max(high[i - n:i]), min(low[i - n:i])
    return hi, lo


def atr(high, low, close, n=14):
    tr = [high[0] - low[0]]
    for i in range(1, len(close)):
        tr.append(max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1])))
    return sma(tr, n)


def series(rows):
    o = [r['o'] for r in rows]; h = [r['h'] for r in rows]; l = [r['l'] for r in rows]
    c = [r['c'] for r in rows]; v = [r['v'] for r in rows]
    S = {'open': o, 'high': h, 'low': l, 'close': c, 'volume': v, 'vol_ma5': sma(v, 5)}
    for n in (5, 10, 20, 60):
        S[f'ma{n}'] = sma(c, n)
    S['ema12'], S['ema26'] = ema(c, 12), ema(c, 26)
    S['macd_dif'], S['macd_dea'], S['macd_hist'] = macd(c)
    S['kdj_k'], S['kdj_d'], S['kdj_j'] = kdj(h, l, c)
    for n in (6, 12, 14, 24):
        S[f'rsi{n}'] = rsi(c, n)
    S['boll_mid'], S['boll_up'], S['boll_low'] = boll(c)
    for n in (20, 55):
        S[f'dc_hi{n}'], S[f'dc_lo{n}'] = donchian_prior(h, l, n)
    S['atr14'] = atr(h, l, c)
    return S


def idx_at_or_after(rows, date):
    """第一根日期 >= date 的下标；都小于则返回最后一根。"""
    for i, r in enumerate(rows):
        if r['d'] >= date:
            return i
    return len(rows) - 1
