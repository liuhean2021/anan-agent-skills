# Anan-Agent-Skills

遵循 [agentskills.io](https://agentskills.io/specification) 规范的 Agent 技能库，兼容 Claude Code、Cursor、Copilot 等支持该标准的 Agent。

本仓库既面向人工使用，也面向具备文件系统与命令执行能力的 Agent 自动安装。下面的安装与配置步骤，两者都可以直接复用。

## 技能列表

| 技能 | 说明 |
|------|------|
| [baidu-web-search](skills/baidu-web-search/SKILL.md) | 使用百度千帆 API 进行全网实时搜索 |
| [commit-message](skills/commit-message/SKILL.md) | 根据 git diff 生成规范的 commit message |
| [oss-upload-online-access](skills/oss-upload-online-access/SKILL.md) | 上传文件到阿里云 OSS / 腾讯云 COS 并返回公网链接 |
| [restate-before-act](skills/restate-before-act/SKILL.md) | 动手前先用大白话复述目标与要解决的问题，等用户确认后再执行，减少方向跑偏与返工 |
| [pre-commit-review](skills/pre-commit-review/SKILL.md) | 提交前代码审查，每次新建零上下文子 agent 独立审查，输出修改总结与结构化审查结论；审查前先判定仓库公开或内部，公开仓库须通过信息安全、业务安全、合规审查才能通过；结论须有可核对证据，AI 能自动取证的自动取、取不到的列给开发者补，并产出面向甲方验收的需求→证据验收包 |
| [browser-compatibility](skills/browser-compatibility/SKILL.md) | 通用前端浏览器兼容与屏幕适配（PC + H5，重点支持 Vite / webpack × Vue / React）：语法兼容覆盖率最大化、检查构建产物白屏风险、各尺寸含异形屏与折叠屏一致显示、给出兼容与适配架构方案建议与工程骨架、输出修复方案（修复须经用户确认）、产出兼容声明 |
| [excel-to-pdf](skills/excel-to-pdf/SKILL.md) | macOS 用本机 Microsoft Excel 把 xlsx 转成排版正确的 PDF（自动铺满页宽、分页不切断合并单元格） |
| [frontend-dev-workflow](skills/frontend-dev-workflow/SKILL.md) | 前端 AI Coding 工作流：接手项目、修改页面、新增页面、修复缺陷（根因先行），测试先行 + 视觉验证闭环 |
| [frontend-tech-stack](skills/frontend-tech-stack/SKILL.md) | 企业级 Vue 技术栈选型与依赖版本参考（默认框架 Vue 3）：PC（Vue 3 + TS + Vite + Element Plus）与 H5（Vant 4），默认单仓库，依赖固定精确稳定版本；monorepo 为可选模块；仅在明确询问技术栈选型时触发 |
| [design-md-author](skills/design-md-author/SKILL.md) | 从零为新前端项目生成设计系统契约 DESIGN.md（SSOT）+ tokens.css + 防漂移校验脚本 |
| [stock-quote-with-index](skills/stock-quote-with-index/SKILL.md) | 查询 A 股个股最新价并附带大盘指数（上证、深成指、创业板指、沪深300、科创50），含涨跌幅、成交额、涨跌家数与上次对比，可只给代码或什么都不给，默认沿用上次代码（存于技能目录下的 history.json（已 gitignore），各 Agent 共用同一份；首次使用无记录则提示提供个股代码）；依赖通达信 tdx-finance MCP |
| [kline-explainer-video](skills/kline-explainer-video/SKILL.md) | 制作股票/期货技术分析讲解短视频：先审分镜脚本与旁白，再取通达信真实日线周线、自算指标核对案例段，JSON 配置驱动的 Pillow 引擎重绘带标注 K 线（内置 MACD/KDJ/RSI/BOLL 等指标，含历史信号扫描并如实列出失败信号），合成中文旁白与字幕输出 mp4，并产出封面（4:3、3:4，另附固定合集封面）与抖音发布文案；含合规要点（附 lint_spec.py 扫描禁用词、涨幅数字与案例日期）与踩坑记录；仅 macOS，依赖通达信 tdx-finance MCP、ffmpeg、Pillow |
| [ai-coding-workflow](skills/ai-coding-workflow/SKILL.md) | 统一 AI Coding 工作流：Phase 0~10 / 5B / 5C 为主线，集成 spec-kit、gitleaks 等，评审/QA/发布等能力由 agent 原生完成；强制阶段顺序与完成前验证；支持工具与依赖升级（始终升级最新版，并核对官方工作流变化） |

> `ai-coding-workflow` 与 `frontend-dev-workflow` 均为独立技能，可单独安装和使用；二者不互相依赖。若同一项目同时使用，只通过通用产物（如 `spec.md`、`interaction-design.md`、`plan.md`、`tasks.md`）协作。

## 安装说明（适用于人工与 Agent）

### 推荐方式：npx skills

使用 [skills CLI](https://github.com/vercel-labs/skills) 一条命令安装，支持所有 Agent：

```bash
# 安装全部技能到当前项目
npx skills add liuhean2021/Anan-Agent-Skills -y

# 全局安装（所有项目可用）
npx skills add liuhean2021/Anan-Agent-Skills -g -y

# 全局安装指定 Agent（如仅安装到 Claude Code）
npx skills add liuhean2021/Anan-Agent-Skills -a claude -g -y

# 全局安装单个技能
npx skills add liuhean2021/Anan-Agent-Skills -s ai-coding-workflow -g -y

# 全局安装多个指定技能
npx skills add liuhean2021/Anan-Agent-Skills -s browser-compatibility frontend-dev-workflow design-md-author pre-commit-review -g -y
```

> 以上命令默认带 `-y`，跳过全部交互式确认：未用 `-a` 指定 Agent 时，自动链接到本机检测到的所有 Agent。只想装到部分 Agent 时去掉 `-y` 按提示选择，或配合 `-a` 指定。

安装完成后 Agent 自动识别技能；含依赖的技能在首次使用时由 Agent 自行安装。

### 手动安装

如不使用 `npx skills`，也可手动克隆并软链接：

**第一步：克隆仓库**

```bash
git clone https://github.com/liuhean2021/Anan-Agent-Skills ~/anan-agent-skills
```

**第二步：填写配置**（按需，仅部分技能需要）

```bash
cp ~/anan-agent-skills/skills/<技能名>/config.example.json ~/anan-agent-skills/skills/<技能名>/config.json
# 编辑 config.json 填入凭证
```

**第三步：将技能目录软链接到 Agent 的技能路径**

各 Agent 的技能目录：

| Agent | 技能路径 |
|-------|---------|
| 通用（跨客户端） | `~/.agents/skills/` |
| Claude Code | `~/.claude/skills/` |
| Codex CLI | `~/.codex/skills/` |
| Cursor | `~/.cursor/skills/` |

```bash
# 以 Claude Code 为例，其他 Agent 替换路径即可
mkdir -p ~/.claude/skills
for skill in ~/anan-agent-skills/skills/*/; do
  ln -sf "$skill" ~/.claude/skills/"$(basename "$skill")"
done
```

## 可选插件：modern-web-guidance

`browser-compatibility`、`frontend-dev-workflow`、`design-md-author`、`pre-commit-review` 可选接入 Google Chrome 团队开源的 [modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance)，用于查询最新的 HTML / CSS / 客户端 JS 写法与浏览器支持数据。未安装不影响技能使用，技能会提示一次安装方式。

```bash
# 通用安装（交互式向导）
npx modern-web-guidance@latest install
```

Claude Code 插件方式：

```text
/plugin marketplace add GoogleChrome/modern-web-guidance
/plugin install modern-web-guidance@googlechrome
/reload-plugins
```

其他 Agent 的安装方式见其仓库 README。

## 配置说明

- 仅少数技能需要额外配置。
- 需要本地配置时，请从 `config.example.json` 复制为本地 `config.json` 后再填写。
- `config.json` 属于本地私有配置，不应提交到仓库。
- 首次使用依赖脚本型技能时，如宿主未自动安装依赖，请按技能文档中的说明安装。

## 仓库维护与贡献

- 面向 Agent 的仓库工作约束见 [AGENTS.md](AGENTS.md)。
- 新增或修改技能的贡献规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可协议

MIT-0 · MIT 无署名

ClawHub 上发布的所有技能均采用 [MIT-0](LICENSE) 许可协议。您可以免费使用、修改和重新分发，无需署名。
