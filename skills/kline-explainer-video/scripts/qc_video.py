#!/usr/bin/env python3
"""成片体检：打印时长/分辨率/编码，检查音视频时长差，并按指定秒数抽帧供人工看图。

用法：
  python3 qc_video.py out/video.mp4 --stills 20 50 85 --out frames/check

退出码非 0 表示：缺音频轨、音视频时长差 > 1 秒，或视频不是 H.264/yuv420p（部分平台不兼容）。
"""
import argparse, json, os, subprocess, sys


def probe(path):
    out = subprocess.check_output(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
                                   '-of', 'json', path])
    return json.loads(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--stills', nargs='*', type=float, default=[])
    ap.add_argument('--out', default='frames/check')
    a = ap.parse_args()

    info = probe(a.video)
    v = next((s for s in info['streams'] if s['codec_type'] == 'video'), None)
    au = next((s for s in info['streams'] if s['codec_type'] == 'audio'), None)
    problems = []
    if not v:
        sys.exit('没有视频轨')
    print(f"视频  {v['codec_name']} {v['width']}x{v['height']} {v.get('pix_fmt')} {v['r_frame_rate']}fps")
    if v['codec_name'] != 'h264' or v.get('pix_fmt') != 'yuv420p':
        problems.append('视频不是 h264/yuv420p')
    if au:
        print(f"音频  {au['codec_name']} {au.get('sample_rate')}Hz 声道{au.get('channels')}")
        dv, da = float(v.get('duration', 0)), float(au.get('duration', 0))
        print(f'时长  视频 {dv:.2f}s  音频 {da:.2f}s  差 {abs(dv - da):.2f}s')
        if abs(dv - da) > 1:
            problems.append('音视频时长差超过 1 秒')
    else:
        problems.append('缺音频轨')
    print(f"文件  {int(info['format']['size']) / 1e6:.1f} MB  总时长 {float(info['format']['duration']):.1f}s")

    os.makedirs(a.out, exist_ok=True)
    for t in a.stills:
        dst = f'{a.out}/c_{t:g}.png'
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-ss', str(t), '-i', a.video, '-frames:v', '1', dst], check=True)
        print('抽帧  ', dst)

    if problems:
        print('问题：', '；'.join(problems))
        sys.exit(1)
    print('体检通过')


if __name__ == '__main__':
    main()
