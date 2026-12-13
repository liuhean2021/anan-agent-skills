#!/usr/bin/env python3
"""把 narration.json 合成为逐段旁白音频 audio/<key>.aiff，并打印每段时长。

输入二选一：
  --spec video.json        读 segments[].key / segments[].text（推荐，与渲染配置共用一份）
  --narration narration.json   格式 [["s1", "旁白文本"], ["s2a", "..."], ...]

用法：
  python3 tts.py --engine say                       # 本地 macOS say，文本不出本机
  python3 tts.py --engine edge                      # 微软神经语音，文本会发到微软服务器
  python3 tts.py --engine edge --voice zh-CN-YunxiNeural --rate +5%

注意：--engine edge 会把旁白文本发送到外部服务，运行前必须先征得用户同意。
edge 需要 `pip install edge-tts`，并走本机代理（读取 HTTP(S)_PROXY 环境变量）。
"""
import argparse, asyncio, json, os, subprocess, sys


def to_aiff(src: str, dst: str) -> None:
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', src, '-ar', '44100', '-ac', '1', dst], check=True)


def duration(path: str) -> float:
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                   '-of', 'csv=p=0', path])
    return float(out.decode())


def run_say(segs, out_dir, voice, rate):
    for k, text in segs:
        dst = f'{out_dir}/{k}.aiff'
        subprocess.run(['say', '-v', voice, '-r', str(rate), '-o', dst, text], check=True)
        yield k, dst


def run_edge(segs, out_dir, voice, rate):
    try:
        import edge_tts
    except ImportError:
        sys.exit('缺少 edge-tts：先执行 pip install edge-tts')

    async def one(k, text):
        mp3 = f'{out_dir}/{k}.mp3'
        await edge_tts.Communicate(text, voice, rate=rate).save(mp3)
        dst = f'{out_dir}/{k}.aiff'
        to_aiff(mp3, dst)
        return dst

    for k, text in segs:
        yield k, asyncio.run(one(k, text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--spec', default=None, help='video.json；给了就从 segments 里取 key 和 text')
    ap.add_argument('--narration', default='narration.json')
    ap.add_argument('--out', default='audio')
    ap.add_argument('--engine', choices=['say', 'edge'], default='say')
    ap.add_argument('--voice', default=None, help='say 默认 Tingting；edge 默认 zh-CN-XiaoxiaoNeural')
    ap.add_argument('--rate', default=None, help='say 为每分钟字数（默认 185）；edge 为 +0%% 这类百分比')
    a = ap.parse_args()

    if a.spec:
        segs = [[s['key'], s['text']] for s in json.load(open(a.spec, encoding='utf-8'))['segments']]
    else:
        segs = json.load(open(a.narration, encoding='utf-8'))
    os.makedirs(a.out, exist_ok=True)
    if a.engine == 'say':
        gen = run_say(segs, a.out, a.voice or 'Tingting', a.rate or 185)
    else:
        gen = run_edge(segs, a.out, a.voice or 'zh-CN-XiaoxiaoNeural', a.rate or '+0%')

    total = 0.0
    for k, path in gen:
        d = duration(path); total += d
        print(f'{k}\t{d:.2f}s')
    print(f'total\t{total:.1f}s（成片还会加段间停顿与收尾，约再多 10%）')


if __name__ == '__main__':
    main()
