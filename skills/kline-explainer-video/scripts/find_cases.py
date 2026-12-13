#!/usr/bin/env python3
"""条件检查器：按"三重滤网"式的分层规则，在历史日线里找出所有信号，并如实统计后续走势。

目的有两个：1) 自动挑出干净的案例段，不靠人工翻数据；2) 把所有信号（含失败的）一起列出来，
让用户看到这个信号历史上并不总是成功，避免只挑最好看的一段造成幸存者偏差。

规则文件 rules.json（做多）：
{
  "name": "三重滤网（做多）",
  "screen1": [ {"tf": "weekly", "series": "macd_hist", "op": ">", "value": 0} ],
  "screen2": [ {"tf": "daily",  "series": "kdj_k",     "op": "<", "value": 20} ],
  "trigger": {"window": 3, "buffer": 0.01},
  "stop":    {"buffer": 0.01}
}
- 条件字段：tf(daily|weekly)、series、op、value 或 other(另一条序列名)
  op 取值：> >= < <= rising falling cross_above cross_below
  series 取值见 indicators.SERIES_NAMES（close/ma20/macd_hist/kdj_k/rsi14/boll_up/dc_hi20/atr14 ...）
- screen1：每个交易日评估；weekly 条件取"该日之前最后一根已收盘周线"，避免用到未收盘周线。
- screen2：screen1 全满足后，日线条件全满足的日子叫"回调日"，连续的回调日合并成一段。
- trigger：回调段结束后 window 个交易日内，某日最高价 > 前一日最高价 即触发；
  入场价 = max(开盘价, 前一日最高价 + buffer)（跳空高开按开盘价成交）。
- stop：止损 = 回调段内最低价 - buffer。

用法：
  python3 find_cases.py --daily data/daily_raw.json --weekly data/weekly_raw.json \
      --rules rules.json --horizon 20 [--from 20250101] [--to 20261231]

提示：统计要看足够长的历史，日线建议取 1000 根（tdx_kline wantNum=1000），周线 400 根。
结果只描述历史上这个规则的表现，不是预测，更不构成投资建议。
"""
import argparse, bisect, json, os, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import indicators as I


def cond_true(c, S, i):
    """在序列字典 S 的第 i 根上评估一个条件；数据不足返回 False。"""
    s = S[c['series']]
    if i is None or i < 1 or s[i] is None:
        return False
    op = c['op']
    if op in ('rising', 'falling'):
        if s[i - 1] is None:
            return False
        return s[i] > s[i - 1] if op == 'rising' else s[i] < s[i - 1]
    other = S[c['other']] if 'other' in c else None
    ref = other[i] if other else c['value']
    if ref is None:
        return False
    if op in ('cross_above', 'cross_below'):
        if other is None or s[i - 1] is None or other[i - 1] is None:
            return False
        return (s[i - 1] <= other[i - 1] and s[i] > ref) if op == 'cross_above' else (s[i - 1] >= other[i - 1] and s[i] < ref)
    return {'>': s[i] > ref, '>=': s[i] >= ref, '<': s[i] < ref, '<=': s[i] <= ref}[op]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--daily', required=True)
    ap.add_argument('--weekly', required=True)
    ap.add_argument('--rules', required=True)
    ap.add_argument('--horizon', type=int, default=20, help='入场后观察多少个交易日')
    ap.add_argument('--from', dest='dfrom', default='00000000')
    ap.add_argument('--to', dest='dto', default='99999999')
    a = ap.parse_args()

    rules = json.load(open(a.rules, encoding='utf-8'))
    D, Wk = I.load_rows(a.daily), I.load_rows(a.weekly)
    SD, SW = I.series(D), I.series(Wk)
    wdates = [r['d'] for r in Wk]
    buf_t = rules.get('trigger', {}).get('buffer', 0.01)
    win = rules.get('trigger', {}).get('window', 3)
    buf_s = rules.get('stop', {}).get('buffer', 0.01)

    def eval_conds(conds, di):
        for c in conds:
            if c['tf'] == 'daily':
                if not cond_true(c, SD, di):
                    return False
            else:  # weekly：该日之前最后一根已收盘周线
                wi = bisect.bisect_left(wdates, D[di]['d']) - 1
                if wi < 1 or not cond_true(c, SW, wi):
                    return False
        return True

    # 1) 回调日：screen1 与 screen2 同时满足
    setup = [i for i in range(len(D))
             if a.dfrom <= D[i]['d'] <= a.dto
             and eval_conds(rules['screen1'], i) and eval_conds(rules['screen2'], i)]

    # 2) 合并连续回调日为一段
    runs, cur = [], []
    for i in setup:
        if cur and i - cur[-1] <= 1:
            cur.append(i)
        else:
            if cur:
                runs.append(cur)
            cur = [i]
    if cur:
        runs.append(cur)

    # 3) 触发、止损、后续走势
    signals = []
    for run in runs:
        last = run[-1]
        stop = min(D[i]['l'] for i in run) - buf_s
        for u in range(last + 1, min(last + 1 + win, len(D))):
            trig = D[u - 1]['h'] + buf_t
            if D[u]['h'] > D[u - 1]['h']:
                entry = max(D[u]['o'], trig)
                end = min(u + a.horizon, len(D) - 1)
                stopped, ret, mfe, mae = False, None, 0.0, 0.0
                for j in range(u, end + 1):
                    mfe = max(mfe, D[j]['h'] / entry - 1)
                    mae = min(mae, D[j]['l'] / entry - 1)
                    if D[j]['l'] <= stop:
                        stopped, ret = True, stop / entry - 1
                        break
                complete = (u + a.horizon) <= len(D) - 1
                if ret is None:
                    ret = D[end]['c'] / entry - 1
                signals.append(dict(setup=f"{D[run[0]]['d']}~{D[last]['d']}" if len(run) > 1 else D[last]['d'],
                                    trigger=D[u]['d'], entry=entry, stop=stop, risk=(entry - stop) / entry,
                                    stopped=stopped, ret=ret, mfe=mfe, mae=mae, complete=complete))
                break

    print(f"规则：{rules.get('name', '')}  | 日线 {D[0]['d']}~{D[-1]['d']} 共 {len(D)} 根 | 观察 {a.horizon} 个交易日")
    print(f"回调段 {len(runs)} 个，其中触发入场 {len(signals)} 个\n")
    if not signals:
        print('没有信号：放宽条件、拉长历史，或换标的。')
        return
    print(f"{'回调段':<22}{'触发日':<10}{'入场':>7}{'止损':>7}{'风险%':>7}{'结果':>8}{'收益%':>8}{'最大浮盈%':>10}{'最大回撤%':>10}")
    for s in signals:
        tag = '止损' if s['stopped'] else ('持有' if s['complete'] else '未满期')
        print(f"{s['setup']:<22}{s['trigger']:<10}{s['entry']:7.2f}{s['stop']:7.2f}{s['risk'] * 100:7.1f}"
              f"{tag:>8}{s['ret'] * 100:8.1f}{s['mfe'] * 100:10.1f}{s['mae'] * 100:10.1f}")

    done = [s for s in signals if s['complete'] or s['stopped']]
    if done:
        wins = [s for s in done if s['ret'] > 0]
        print(f"\n统计（仅含已满期或已止损的 {len(done)} 个）：止损 {sum(s['stopped'] for s in done)} 个，"
              f"收益为正 {len(wins)} 个（{len(wins) / len(done) * 100:.0f}%），"
              f"收益中位数 {statistics.median(s['ret'] for s in done) * 100:.1f}%，"
              f"平均风险（入场到止损）{statistics.mean(s['risk'] for s in done) * 100:.1f}%")
    print('\n挑案例的建议：优先选"风险%小、未止损、回调段连续且干净"的信号；但要把失败信号的情况如实告诉用户，'
          '由用户决定要不要放失败案例。')


if __name__ == '__main__':
    main()
