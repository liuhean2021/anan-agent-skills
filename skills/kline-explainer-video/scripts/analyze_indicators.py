#!/usr/bin/env python3
"""用 tdx_kline 的原始返回自算周线 MACD(12,26,9) 与日线 KDJ(9,3,3)，逐根打印，用来核对案例段。

输入是 tdx_kline 返回的 JSON（含 Rows，字段 Data/Open/High/Low/Close），建议 tqFlag=0（不复权）。
周线需要覆盖案例前至少 1 年，MACD 才收敛；日线 KDJ 初值取 50，约 30 根后收敛。

用法：
  python3 analyze_indicators.py --daily data/daily_raw.json --weekly data/weekly_raw.json \
      --weekly-from 20260101 --daily-from 20260420 --daily-to 20260720

核对习惯：先用用户给的截图里最新一根的数值验算（如 MACD 的 DIF/DEA/柱），一致后再信后面的结论。
"""
import argparse, json


def load(path):
    d = json.load(open(path, encoding='utf-8'))
    return [{'d': r['Data'], 'o': float(r['Open']), 'h': float(r['High']),
             'l': float(r['Low']), 'c': float(r['Close'])} for r in d['Rows']]


def ema(xs, n):
    k, out = 2 / (n + 1), []
    for i, x in enumerate(xs):
        out.append(x if i == 0 else out[-1] + k * (x - out[-1]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--daily', required=True)
    ap.add_argument('--weekly', required=True)
    ap.add_argument('--weekly-from', default='00000000')
    ap.add_argument('--weekly-to', default='99999999')
    ap.add_argument('--daily-from', default='00000000')
    ap.add_argument('--daily-to', default='99999999')
    a = ap.parse_args()

    w = load(a.weekly)
    c = [r['c'] for r in w]
    dif = [x - y for x, y in zip(ema(c, 12), ema(c, 26))]
    dea = ema(dif, 9)
    print('WEEKLY  date      O      H      L      C   |  DIF    DEA   HIST')
    prev = None
    for r, x, y in zip(w, dif, dea):
        h = 2 * (x - y)
        if a.weekly_from <= r['d'] <= a.weekly_to:
            arrow = '' if prev is None else ('↑' if h > prev else '↓')
            print(f"{r['d']} {r['o']:6.2f} {r['h']:6.2f} {r['l']:6.2f} {r['c']:6.2f} | {x:5.2f} {y:6.2f} {h:6.2f}{arrow}")
        prev = h

    d = load(a.daily)
    K = D = 50.0
    print('\nDAILY   date      O      H      L      C   |   K      D      J')
    for i, r in enumerate(d):
        seg = d[max(0, i - 8):i + 1]
        lo, hi = min(x['l'] for x in seg), max(x['h'] for x in seg)
        rsv = 50 if hi == lo else (r['c'] - lo) / (hi - lo) * 100
        K = 2 / 3 * K + 1 / 3 * rsv
        D = 2 / 3 * D + 1 / 3 * K
        if a.daily_from <= r['d'] <= a.daily_to:
            print(f"{r['d']} {r['o']:6.2f} {r['h']:6.2f} {r['l']:6.2f} {r['c']:6.2f} | {K:5.1f} {D:6.1f} {3 * K - 2 * D:6.1f}")


if __name__ == '__main__':
    main()
