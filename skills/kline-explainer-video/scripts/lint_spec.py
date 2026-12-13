#!/usr/bin/env python3
"""合规扫描：检查 video.json 里的禁用词、涨幅数字，以及案例结束日距今是否足够久。

用法：
  python3 lint_spec.py video.json [--min-age-days 90] [--today 20261213]
  python3 lint_spec.py video.json --text publish.txt   # 同时扫描发布文案（标题/简介）

退出码非 0 表示发现问题（禁用词 / 涨幅数字 / 案例日期过新）。只做文本和日期扫描，
不能替代人工审核，也不构成合规保证。
"""
import argparse, datetime, json, re, sys

BANNED = ["必涨", "稳赚", "牛股", "抄底", "翻倍", "暴涨", "推荐买入", "买入推荐", "跟我买",
          "带单", "保证", "必看", "必学", "一定赚", "无风险", "满仓"]
GAIN = re.compile(r"(涨幅|上涨|涨了|赚了|收益|盈利)[^，。\n]{0,6}\d+(\.\d+)?\s*(%|个点|倍)"
                  r"|[+＋]\s*\d+(\.\d+)?\s*%")
DATE_KEYS = {"to", "end_date"}


def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--min-age-days", type=int, default=90)
    ap.add_argument("--text", help="额外扫描的文本文件，如抖音标题与简介")
    ap.add_argument("--today", help="YYYYMMDD，默认取系统日期")
    a = ap.parse_args()
    spec = json.load(open(a.spec, encoding="utf-8"))
    today = (datetime.datetime.strptime(a.today, "%Y%m%d").date()
             if a.today else datetime.date.today())
    problems, latest = [], None
    for path, v in walk(spec):
        if isinstance(v, str):
            for w in BANNED:
                if w in v:
                    problems.append(f"禁用词「{w}」 {path}: {v[:40]}")
            if GAIN.search(v):
                problems.append(f"疑似涨幅数字 {path}: {v[:40]}")
            if path.rsplit(".", 1)[-1] in DATE_KEYS and re.fullmatch(r"\d{8}", v):
                d = datetime.datetime.strptime(v, "%Y%m%d").date()
                latest = max(latest, d) if latest else d
    if latest:
        age = (today - latest).days
        print(f"案例最晚日期 {latest}，距今 {age} 天")
        if age < 0:
            problems.append(f"案例结束日 {latest} 晚于今天，不是已走完的历史行情")
        elif age < a.min_age_days:
            problems.append(f"案例结束日距今 {age} 天，不足 {a.min_age_days} 天，可能像在暗示当前该买")
    else:
        print("未找到案例日期字段（to / end_date），跳过日期检查")
    if a.text:
        for i, line in enumerate(open(a.text, encoding="utf-8"), 1):
            for w in BANNED:
                if w in line:
                    problems.append(f"禁用词「{w}」 {a.text}:{i}: {line.strip()[:40]}")
            if GAIN.search(line):
                problems.append(f"疑似涨幅数字 {a.text}:{i}: {line.strip()[:40]}")
    for p in problems:
        print("问题:", p)
    print("通过" if not problems else f"共 {len(problems)} 个问题")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
