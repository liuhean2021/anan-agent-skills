# video.json 配置说明

整支视频由工作目录里的 `video.json` 描述；`render.py` 与 `cover.py` 都读它。完整可运行样例见
`assets/template/video.example.json`（复现三重滤网视频）。换主题时复制样例后改 JSON，不改代码。
`VIDEO_SPEC=其他.json` 可指定别的配置文件。

## 顶层字段

| 字段 | 说明 |
|---|---|
| `stock` | `{name, code}`，画面左上角标的 |
| `disclaimer` | 左上角声明，如"仅供教学，不构成投资建议" |
| `data` | `{daily, weekly}`，原始 K 线 JSON 路径（`tdx_kline` 返回的数据） |
| `gap` | 段间停顿秒数，默认 0.5 |
| `output` | 成片文件名，写入 `out/` |
| `fps` / `font` | 帧率（默认 30）/ 字体路径（默认 macOS Hiragino Sans GB） |
| `segments` | 分镜列表，见下 |
| `covers` | 封面配置，见下 |

## segments[]

`{key, text, extra, fade, scene}`：`key` 对应 `audio/<key>.aiff`；`text` 是旁白也是字幕；
`extra` 为该段收尾多停的秒数；`fade` 为淡入秒数。每段时长 = 旁白音频时长 + gap + extra，
时间线自动排。`scene` 可以是：对象；列表（每项带 `until` 秒，按时间切换）；
带 `"extends": "<更早的 key>"` 的对象（继承其配置）。以 `+` 结尾的键（如 `"annotations+"`）
表示往继承来的列表里追加；`"settle_inherited": true` 让继承来的标注一开场就已显示。

## scene.type

- `schematic`：示意图（标"示意图"）。`candles` 为 `[开,收,高,低]` 列表，`ylim`，`reveal_sec`，
  `hlines`、`callouts`（`bar/price/dx/dy/text/appear/color/fg/size/arrow`）、`side`（侧边文字）、`stamp`。
- `cards`：卡片。`cards[]` 含 `num/title/desc/color/icon(up|pullback|breakout)`，`show` 指定高亮哪张。
- `page`：文字页，用于风险提示和留言引导。`box`、`icon`、`items[]`（`text/y/size/color/bold`）、
  `chip`、`bg: "candles"`。
- `chart`：真实 K 线。
  - `tf`: `daily` | `weekly`；`tag` 右上角周期标签。
  - `window`: `{from, to, pad_right, ymin, ymax, y_margin}`，日期格式 `YYYYMMDD`；右侧空位放标注。
  - `reveal`: `{start_date, end_date, delay, span | span_sec | end_before}` 逐根出现的动画。
  - `zoom`: `{span, to_date, pad_right, ymax, ymin, delay}`，镜头拉远；`compact: true` 时
    带 `compact_hide` 的标注隐藏、带 `only_compact` 的显示。
  - `overlays`: `ma5 ma10 ma20 ma60 boll_mid boll_up boll_low dc_hi20 dc_lo20 dc_hi55 dc_lo55`。
  - `panel`: `macd | kdj | rsi | volume | none`，或 `{type, guides, zones, n}`。
  - `annotations[]`：`band`（区间着色）、`callout`、`hline`、`zone`、`arrow`、`badge`、`text`；
    `at` 可写秒数或 `done+X`（动画结束后 X 秒），`settled` 表示一开始就显示。

## covers

`title{main,sub}`、`tags[]`、`chart{from,to,entry_date,entry_price,stop_price}`、
`disclaimer_h/_v`、`collection{line1,line2,subtitle,tags,chart,disclaimer}`。
`cover.py` 输出 4:3 横封面、3:4 竖封面、1080×1080 合集封面到 `out/`。

## 可用指标序列（`scripts/indicators.py`，已和通达信核对）

`open high low close volume vol_ma5 ma5/10/20/60 ema12 ema26 macd_dif/dea/hist kdj_k/d/j
rsi6/12/14/24 boll_mid/up/low dc_hi20/lo20/dc_hi55/lo55 atr14`。
新增指标：在 `indicators.py` 写函数并加进 `series()`，再用工具核对一遍数值。
