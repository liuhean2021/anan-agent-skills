---
name: frontend-tech-stack
description: 企业级 Vue 技术栈选型与依赖版本参考，默认前端框架是 Vue 3，覆盖 PC 端（Vue 3 + TypeScript + Vite + Element Plus）和 H5 端（Vue 3 + TypeScript + Vite + Vant 4），默认单仓库单应用，所有依赖固定精确稳定版本。仅当用户明确问「前端技术栈」「前端选型」「用什么栈搭 PC / H5 项目」「Vue3 项目依赖和版本怎么定」「新建前端项目的技术栈清单」时使用。不用于：修改某个页面、修 bug、写业务代码、样式调整、与技术栈选型无关的前端任务。
metadata:
  author: liuhean
---
# 前端技术栈（PC / H5，单仓库默认）

## 触发边界

- 只在用户**明确谈到前端技术栈、选型、依赖与版本、新项目用什么栈**时使用。
- 用户只是改页面、修 bug、写业务逻辑、调样式，**不要**使用本技能。
- 例外：本技能已在使用中（新建项目、搭初版页面）时，可顺带参考 `references/vue-pitfalls.md`；之后单独改页面、修 bug 不再触发本技能。

## 先问清（一次只问一个问题）

1. 端：PC 还是 H5？（两端都要则分别给出两份清单）
2. 是否需要「多应用 / monorepo」方案？默认不需要。用户答「需要」才读 `references/monorepo-optional.md`，否则整份跳过。
3. 应用是否会被主应用以 iframe 方式嵌入？默认不会。用户答「会」才读 `references/iframe-microapp-optional.md`，否则整份跳过。
4. 是新建项目，还是给已有项目补齐技术栈？

## 适用范围

这是一套**企业级 Vue 技术栈**：面向长期维护的业务系统（管理后台、内部平台、移动业务页等），强调版本可复现、可审计、可协作。

- 适用：多人协作、需要长期维护和安全审计、对稳定性要求高的 Vue 3 项目。
- 不适用：一次性 demo、营销落地页、纯静态展示页、追求最新特性的实验项目。这类项目不必套用全部约束（精确锁版本、提交钩子、测试先行等）。

## 默认视角

**默认前端框架：Vue 3**（Composition API，`<script setup>`）。用户没有另外指定框架时，一律按 Vue 3 给出清单；用户要求 React 等其他框架时，说明本技能只覆盖 Vue 3，不要硬套。

**单仓库、单应用**：一个仓库只有一个前端应用，依赖直接写在该应用的 `package.json`，没有 workspace 和共用包（根目录的 `pnpm-workspace.yaml` 只用来放 pnpm 设置）。

## 技术栈总览

| 层 | PC 端 | H5 端 |
|---|---|---|
| 框架 | Vue 3（Composition API） | Vue 3（Composition API） |
| 语言 | TypeScript | TypeScript |
| 构建 | Vite | Vite |
| 组件库 | Element Plus | Vant 4 |
| 路由 / 状态 | Vue Router + Pinia | Vue Router + Pinia |
| 请求 | Axios | Axios |
| 样式 | Sass | 按需（Vant 自带样式，可不装 Sass） |
| 单测 | Vitest + `@vue/test-utils` + happy-dom | 同左 |
| 代码检查 | ESLint（flat config）+ Prettier | 同左 |
| 类型检查 | `vue-tsc --noEmit` | 同左 |

详细清单与精确版本：

- PC：`references/pc-stack.md`
- H5：`references/h5-stack.md`
- 两端共用的工程化（包管理、配置文件基线、提交检查、环境变量、版本固定）：`references/engineering.md`
- 应用目录结构与基础能力（请求层、鉴权、启动流程、防重复提交、依赖方向守卫、单测约定）：`references/app-architecture.md`
- Vue 3 开发 / 测试 / 样式 / 提交审查的踩坑清单：`references/vue-pitfalls.md`
- 可选：多应用 / monorepo：`references/monorepo-optional.md`
- 可选：被主应用以 iframe 嵌入：`references/iframe-microapp-optional.md`
- 哪些依赖可能过时、何时复审（TypeScript、Node 22 下限、Vant、`@file-viewer/*`）：`references/lifecycle.md`

## 版本铁律（MUST）

1. 所有依赖（含 devDependencies、peerDependencies）写**精确版本 `x.y.z`**，不带 `^`、`~`、`>=`、`latest`。
2. 只用**稳定版**，版本号里不得出现 `alpha`、`beta`、`rc`、`next`、`canary`。
3. `pnpm-workspace.yaml` 设 `saveExact: true`（pnpm 10 及更早用 `.npmrc` 的 `save-exact=true`），避免以后 `pnpm add` 又写出 `^`。
4. 锁文件（`pnpm-lock.yaml`）**必须提交**；CI 用 `pnpm install --frozen-lockfile`。
5. pnpm 版本固定、Node 给出允许范围：`package.json` 的 `packageManager` 写精确版本，`engines` 写允许的 Node / pnpm 范围。
6. 固定版本意味着没有自动补丁升级，需**定期审计依赖**（`pnpm audit`、`pnpm outdated`），升级前跑完整测试。
7. 升级主版本或次版本，先在分支上跑 类型检查 + 单测 + 构建，通过再合入。

## 使用方式

1. 按「先问清」确定端与形态。
2. 读对应端的 reference，取其中的精确版本写入新项目的 `package.json`。
3. 版本表于 2026-12-14 取 npm 最新稳定版，并在 pnpm 12.29.0 下于 Node 22 与 26 上做过冒烟验证。过一段时间后可能不再是最新，升级时按铁律第 7 条自行回归，不要只改数字。TypeScript 例外：npm 最新是 7.x，但 `typescript-eslint` 的 peer 限制 `<6.1.0`，所以固定 6.0.3，等生态跟上再升。
4. 读 `references/engineering.md` 配好 `pnpm-workspace.yaml`、`engines`、`packageManager`、配置文件基线、提交钩子。
5. 读 `references/app-architecture.md` 搭好目录结构和请求、鉴权、启动流程这些基础能力；搭骨架、写初版页面和测试前扫一遍 `vue-pitfalls.md`。
6. 给用户的回复里列出：选了哪些库、版本、哪些是可选项、哪些版本偏旧及原因。

## 注意

- 版本号来源是锁文件实际解析结果，不是范围写法。
- 两端同名依赖版本可能不同（构建和测试工具），同一个应用内只保留一个版本，不要混用。
- 不要擅自加清单之外的库；用户要求时再加，并同样固定精确稳定版本。
