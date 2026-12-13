---
name: kline-explainer-video
description: 制作"股票/期货技术分析讲解短视频"的完整流程：先出分镜脚本和旁白让用户审，再用通达信 tdx-finance 取真实日线周线、自算指标核对案例段，用 Pillow 重绘带标注的 K 线画面，合成中文旁白与字幕，ffmpeg 输出 mp4，并产出抖音封面（4:3、3:4，另附固定合集封面）与发布文案。当用户要求"做一个介绍某交易系统/技术指标的视频""用某只股票做 K 线实战演示""给新人讲 MACD/KDJ/均线/某某滤网""做教学短视频并配封面和发布文案"时使用，即使没说"视频"二字、只说"做个讲解素材"也适用。不用于实盘荐股、行情预测或任何带单内容。
compatibility: 需要 macOS（字体与 say 语音）、python3、ffmpeg/ffprobe、Pillow；取数依赖通达信 tdx-finance MCP（工具 tdx_kline、tdx_lookup_stock）；更自然的配音用 edge-tts 并需联网和本机代理。仅提供教学演示，不构成投资建议。
metadata:
  author: liuhean
---

# K 线讲解短视频

把"一个交易系统或指标"做成 100 秒左右的新手教学视频：真实 K 线实战 + 旁白字幕 + 封面 + 发布文案。
下面每一步都对应一次真实做片的经验，细节坑见 `references/lessons.md`，合规与发布见
`references/compliance-and-publish.md`。路径都相对本技能目录。

## 铁律

1. **先审脚本，后做画面**。用户没点头前不取数、不渲染、不生成素材。
2. **外发先问**：旁白文本发到微软语音服务（edge-tts）、下载模型文件，都要先征得用户同意。
3. **只用已走完的历史行情**当案例；不报涨幅；风险提示单独成页且不压缩。
4. **如实核对**：自算指标先和用户截图对齐，口径与图形有差距就明说，不硬凑。
5. **教学而非荐股**：案例股票只是标识，不对个股给买卖建议；价位写"信号触发位/假设止损位"。
6. **不改用户项目仓库**：素材放独立工作目录，默认 `~/Movies/Videos/<主题-代码>/`（用户另有指定则按用户的）；脚本和中间文件不进用户的业务项目。

## 流程

### 0. 动手前复述
用大白话复述目标，并问清这些决定（一次只问一个问题）：主题与案例股票、时长目标、
先脚本还是直接成片、放不放失败案例、配音方案、发布平台。可调用 `restate-before-act` 技能。

### 1. 分镜脚本与旁白（交用户审）
- 默认结构（约 100 秒）：痛点 10 秒 → 方法讲解 25 秒 → K 线实战 50 秒 → 观望与风险警示 13 秒
  → 留言引导 8 秒。方法讲解和实战之间保持"为什么这样做"一句话，压缩时最先丢的就是它。
- 输出格式：分镜表（时间 / 画面 / 字幕 / 旁白）。旁白语速按每秒 4 到 5 字估算。
- 只讲一个指标组合、一个完整案例；做多为主，做空一句带过；全程不对具体个股给买卖建议。
- 痛点镜头用**示意 K 线**并标"示意图"，避免和真实案例混淆。
- 让用户审，并把待定项列清楚（口径、有没有失败案例、案例是否要标"教学简化"）。

### 2. 取数、找案例、核对
1. 不确定代码时用 `tdx_lookup_stock`。取数：`tdx_kline(code, setcode, period="4", wantNum=250, tqFlag="0")`
   取日线，`period="5"`、`wantNum=170` 取周线；深市 `setcode="0"`、沪市 `"1"`。
   工具结果若被存成文件，复制到工作目录 `data/daily_raw.json`、`data/weekly_raw.json`。
2. **先扫信号再选案例**：把方法写成规则文件（样例 `assets/template/rules.example.json`），运行
   ```bash
   python3 scripts/find_cases.py --daily data/daily_raw.json --weekly data/weekly_raw.json \
     --rules rules.json --horizon 20
   ```
   它会列出该股历史上所有信号，**包括止损失败的**，并给出入场价、止损价、风险%、结果与统计。
   把统计如实告诉用户（成功几次、止损几次、样本多小），再让用户定案例。
   规则字段：`screen1`（周线条件）、`screen2`（日线条件）、`trigger{window,buffer}`、`stop{buffer}`；
   条件 `{tf, series, op, value|other}`，op 支持 `> >= < <= rising falling cross_above cross_below`。
3. 逐根核对指标：`python3 scripts/analyze_indicators.py --daily ... --weekly ... --weekly-from ... --daily-from ...`，
   先用用户截图最新一根验算。口径与图形有差距时明说，让用户选口径，再定稿脚本。

### 3. 配音
先问用户选哪种（见 `references/lessons.md` 配音一节）：
```bash
python3 scripts/tts.py --engine say  --spec video.json   # 本地，机械感明显，文本不出本机
python3 scripts/tts.py --engine edge --spec video.json   # 微软神经语音，更自然；先征得同意；需 pip install edge-tts
```
`--spec` 读 `video.json` 的 `segments[].key/text`；也可用 `--narration narration.json`。输出
`audio/<key>.aiff`，打印每段时长。

### 4. 画面渲染（配置驱动，不改代码）
1. 复制模板和指标库到工作目录：
   `cp -R assets/template/. <工作目录>/ && cp scripts/indicators.py <工作目录>/`，
   再 `cp video.example.json video.json`。
2. 在工作目录建虚拟环境并装 Pillow：`python3 -m venv .venv && .venv/bin/pip install Pillow`（走本机代理）。
3. 按新主题改 `video.json`：股票、数据路径、分镜与旁白、每个 `chart` 场景的窗口/面板/叠加线/标注。
   字段说明见 `references/spec-format.md`。时间线自动按旁白时长排。
4. **先出静帧看图**，改到没有遮挡再整片渲染：
   ```bash
   .venv/bin/python render.py still 5 25 44 60 74 85
   .venv/bin/python render.py video      # 输出 out/<output 字段>
   ```
   画面共性：红涨绿跌、右侧价格轴、日期轴、下方指标面板（macd/kdj/rsi/volume）、底部字幕条、
   右上角周期标签、左上角标的与"仅供教学"声明；周线与日线同一套版面。

### 5. 成片体检
先做合规扫描（禁用词、涨幅数字、案例日期是否过新，有问题退出码非 0）：
```bash
python3 scripts/lint_spec.py video.json --min-age-days 90
```
再检查成片：
```bash
python3 scripts/qc_video.py out/<成片>.mp4 --stills 20 50 85
```
检查编码（h264/yuv420p）、音视频时长差、文件大小，并抽帧。用 Read 看抽帧图，确认标注不遮挡、
风险提示页停留足够。**没听过配音就如实说没听过**，不要声称"音画已对齐"。

### 6. 封面
`cover.py`（模板内）读 `video.json` 的 `covers` 段，生成 4:3 横封面、3:4 竖封面
（`.venv/bin/python cover.py`，输出到 `out/`）。看图确认没有标注重叠，再交付。合集封面固定，
直接用 `assets/collection_cover_1080x1080.png`，不重新生成，需要时复制到 `out/`。规格与要求见
`references/compliance-and-publish.md`。

### 7. 发布文案
给标题三选一、简介、话题和自主声明建议，细则见 `references/compliance-and-publish.md`。
文案先存成文本文件，交付前跑 `python3 scripts/lint_spec.py video.json --text publish.txt`，检查禁用词（如"必看"）和涨幅数字。
**只给可复制文案，不替用户操作发布页**；用户明确要求代填时，也不点"发布"。

### 8. 归档
按用户指定目录新建一个以主题命名的文件夹，复制成片、旧版备份、封面，以及 `源文件/`
（`render.py`、`cover.py`、`indicators.py`、`video.json`、`data/`）。不复制配音音频和虚拟环境。
目录里已有的别人建的文件夹不要动。

## 交付时要说清楚

- 成片路径、时长、分辨率、配音引擎；
- 哪些做过验证（指标与截图一致、静帧看过），哪些没有（配音没听、音画没逐秒核对）；
- 案例的取舍代价（如不放失败案例）和用户已选的口径；
- 素材的归档位置。
