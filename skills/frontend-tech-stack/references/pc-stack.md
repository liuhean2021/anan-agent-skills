# PC 端技术栈清单

Vue 3 + TypeScript + Vite + Element Plus。版本均为精确稳定版，已于 2026-12-14 用 pnpm 12.29.0 在 Node 22.23.5 与 26.14.0 下做冒烟验证（安装、类型检查、lint、单测、构建均通过）。

## dependencies

| 包 | 版本 | 说明 |
|---|---|---|
| vue | 3.5.47 | 框架 |
| vue-router | 5.7.1 | 路由 |
| pinia | 4.1.0 | 状态管理 |
| element-plus | 2.14.9 | 组件库 |
| axios | 1.22.0 | 请求 |
| echarts | 6.1.0 | 图表，**按需**；用 `echarts/core` 按需注册图表和组件，不整包引入 |
| @file-viewer/vue3 | 3.4.0 | 附件在线预览，**按需**，需要 Office / PDF 预览才装 |
| @file-viewer/preset-standard | 3.4.0 | 同上，预览格式预设 |

## devDependencies

| 包 | 版本 | 说明 |
|---|---|---|
| typescript | 6.0.3 | |
| vite | 8.4.2 | |
| @vitejs/plugin-vue | 6.1.1 | |
| @vitejs/plugin-legacy | 8.2.5 | 老浏览器兼容，**按需** |
| terser | 5.51.4 | legacy 插件依赖的压缩器，用到 legacy 才装 |
| sass | 1.109.0 | |
| vue-tsc | 3.4.1 | 类型检查 |
| @types/node | 22.20.8 | 与 Node 22 对应 |
| vitest | 5.1.2 | |
| @vue/test-utils | 2.6.0 | |
| happy-dom | 21.0.4 | 单测 DOM 环境 |
| eslint | 10.17.0 | |
| eslint-plugin-vue | 10.13.0 | |
| @vue/eslint-config-typescript | 14.9.0 | |
| @vue/eslint-config-prettier | 10.2.0 | |
| prettier | 3.10.3 | |
| jiti | 2.7.0 | 让 ESLint 能读 `eslint.config.ts` |
| @vue/devtools-api | 8.2.1 | pinia 4 的 peer 依赖 |
| @file-viewer/vite-plugin | 3.4.0 | 附件预览的 Vite 插件，**按需**，和上面两个包一起装 |

## 选型说明

- **Element Plus 2.14.9**：相对旧版（如 2.4.4）跨了多个次版本，组件样式和行为有变化。从旧版升级的存量项目，先在分支上完整回归（含视觉验证）再固定新版本；需要继续用 2.4.4 时见下方「Element Plus 2.4.4 的已知坑」。peer 依赖要求 `vue ^3.3.7`，本栈满足。
- **Element Plus 兼容基线**：官方支持范围约为 Chrome 64、Edge 79、Firefox 78、Safari 12；Vue 3 依赖 `Proxy`，IE11 不可支持。需要覆盖这些较老浏览器时，用 `@vitejs/plugin-legacy` 的 `modernTargets` 设下限。自动 polyfill 只覆盖 ES 特性，不含 DOM API 和 CSS 特性（如 flex gap 需要 Chrome 84+）。
- **PC 布局**：不做断点重排，设一个最小宽度（如 1280）即可。
- **组件选用**：优先用 Element Plus 现成组件，不再引入第二套 UI 库；色值和间距统一走 CSS 变量（设计令牌），不在业务样式里写死色值。

## 推荐脚本

```json
{
  "scripts": {
    "dev": "vite --mode test",
    "dev:prod": "vite --mode production",
    "build": "vue-tsc --noEmit && vite build",
    "build:test": "vue-tsc --noEmit && vite build --mode test",
    "build:prod": "vue-tsc --noEmit && vite build --mode production",
    "preview": "vite preview",
    "typecheck": "vue-tsc --noEmit",
    "test": "vitest run",
    "test:watch": "vitest",
    "lint": "eslint . --max-warnings 0"
  }
}
```

大项目构建内存不够时，给 `build` 和 `typecheck` 加前缀 `NODE_OPTIONS=--max-old-space-size=4096`。

## Vite 基本配置要点

- 部署在子路径下时设 `base`，如 `'/my-app/'`。
- 路径别名 `@` 指向 `src`，同步写进 `tsconfig.json` 的 `paths`。
- 本地接口代理用 `server.proxy`，目标域名放 `.env.*` 的 `VITE_` 变量里，不写进源码。
- 只有 `VITE_` 前缀的环境变量会进前端产物，密钥一律不放前端。

## pnpm 下 Element Plus 2.4.4 的已知坑（备用，2.14.9 下不需要）

**当前清单用 2.14.9，不需要本节。** 只有因兼容或回归成本必须锁定旧版 **Element Plus 2.4.4** 时才按本节处理（配套 `@vue/reactivity`、`@vue/shared` 为 3.5.43）。

Element Plus 2.4.4 有文件直接 `import '@vue/reactivity'`、`'@vue/shared'`。Vite 8 预构建会把它们留成外部依赖，pnpm 默认不提升这两个包，预构建产物解析会失败。处理办法三件套：

1. 应用 `dependencies` 里**显式声明** `@vue/reactivity`、`@vue/shared`，版本与 `vue` 一致（升级 vue 时同步升级）。
2. `vite.config.ts` 的 `resolve.dedupe` 写 `['vue', '@vue/runtime-core', '@vue/runtime-dom', '@vue/reactivity', '@vue/shared', 'element-plus', '@element-plus/icons-vue']`，强制单实例。
3. 必要时给 `@vue/reactivity`、`@vue/shared` 加 `resolve.alias` 指向应用自己的 `node_modules`。

写一个小单测守护「这两个包版本等于 vue 版本」，升级 vue 时才不会漏。

**2.14.9 的验证结论**：它的依赖里已经没有这两个包。用 pnpm 12.29.0 在最小应用（Element Plus 全量注册 + Vue Router + Pinia）上验证，不声明这两个包、不配 `resolve.dedupe`，安装、类型检查、构建、单测均通过。使用 2.14.9 时，只有业务里出现「同一页面存在两份 Vue 实例」的现象，才需要加 `resolve.dedupe: ['vue', ...]`。

## Vite 配置（PC 完整要点）

```ts
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  return {
    base: '/my-app/',                       // 子路径部署才需要
    plugins: [
      vue(),
      legacy({                              // 按需：覆盖老浏览器
        modernTargets: ['chrome>=64', 'edge>=79', 'firefox>=78', 'safari>=12'],
        modernPolyfills: true,              // 按实际用法注入 core-js
        renderLegacyChunks: false           // 这些浏览器都支持原生 ESM，不再产出 SystemJS 包
      })
    ],
    server: { host: '::', port: 5173, proxy: {/* 来自 env，见 app-architecture.md */} },
    resolve: { alias: [{ find: '@/', replacement: `${src}/` }] }
  }
})
```

- `host: '::'` 监听所有网卡，手机或其他设备能通过局域网 IP 访问本地 dev。
- 附件预览插件 `fileViewerRenderers({ formats: ['pdf','zip','docx','xlsx','pptx'], copyAssets: true, chunkStrategy: 'renderer' })` 会把 Worker / WASM 资产复制到 `<base>/file-viewer/`；引擎不支持的格式回退为下载。旧版二进制 `.ppt` 等需要额外商业资产，不要放进 `formats`。
- 单测配置经 `mergeConfig` 继承 `vite.config.ts`，见 `engineering.md`。

## 全局语言包

Element Plus 默认英文，入口 `main.ts` 注册中文。用 `element-plus/es/locale/lang/zh-cn`（带类型声明）；`element-plus/dist/locale/zh-cn.mjs` 在 TypeScript 6 下会报 TS7016 找不到声明：

```ts
import zhCn from 'element-plus/es/locale/lang/zh-cn'
app.use(ElementPlus, { locale: zhCn })
```

## 单测里对 Element Plus 的处理

单测在 happy-dom 下加载完整 Element Plus 又慢又不稳定（例如 `el-table-column` 的 cell 插槽 scope 为 undefined 会导致依赖它的组件崩溃）。做法：在 `tests/vitest.setup.ts` 用 `config.global.stubs` 给常用组件（`el-form`、`el-form-item`、`el-table`、`el-dialog` 等）注册轻量替身，保留常用 props / emits / methods（如 `validate`、`resetFields`）供断言，并给 `el-table-column` 提供 cell scope 模拟。

## `index.html` 基线

```html
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <!-- 国产双核浏览器（360 / QQ / 搜狗等）强制使用 Chromium 内核，避免落入 IE 兼容模式（Vue 3 在 IE 下白屏） -->
    <meta name="renderer" content="webkit" />
    <meta http-equiv="X-UA-Compatible" content="IE=edge" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>应用名</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

- 上面两个 meta 与前面 `@vitejs/plugin-legacy` 的 `modernTargets` 配套：legacy 配置要求浏览器支持原生 ESM，而 360 / QQ 等双核浏览器可能落入 IE 兼容模式，该模式下 legacy 配置不会生效。`renderer=webkit` 让它们强制用 Chromium 内核，是兼容基线能生效的前提，两者要一起保留。

## 兼容范围声明示例

| 浏览器 | 最低版本 |
|---|---|
| Chrome / 国产双核浏览器（极速模式） | 64 |
| Edge | 79 |
| Firefox | 78 |
| Safari | 12 |

不支持 IE 11。已知限制写进声明：

- Chrome 64–83、Edge 79–83、Safari 12–14.0：flex `gap` 不生效，部分间距有偏差，功能正常；操作列里相邻的文字按钮会连成一个词，仍可分别点击。
- Chrome 64–85、Edge 79–85、Firefox 78–84、Safari 12–15.3：键盘 Tab 聚焦时部分组件无描边，鼠标操作不受影响。
- 附件在线预览引擎的 Worker 需要 module Worker（Chrome / Edge ≥ 80、Safari ≥ 15、Firefox ≥ 114），低于此范围的浏览器回退为下载。

新增任何 JS / CSS 特性、改兼容目标、升级依赖后，重新做一次兼容审查（`browser-compatibility` 技能）。

