# H5 端技术栈清单

Vue 3 + TypeScript + Vite + Vant 4。版本均为精确稳定版，已于 2026-12-14 用 pnpm 12.29.0 在 Node 22.23.5 下做冒烟验证（安装、类型检查、lint、单测、构建通过；Node 26 的完整验证在 PC 清单上做过，H5 工具链相同）。

## dependencies

| 包 | 版本 | 说明 |
|---|---|---|
| vue | 3.5.47 | 框架 |
| vue-router | 5.7.1 | 路由 |
| pinia | 4.1.0 | 状态管理 |
| vant | 4.10.2 | 移动端组件库 |
| axios | 1.22.0 | 请求 |
| @file-viewer/vue3 | 3.4.0 | 附件在线预览，**按需** |
| @file-viewer/preset-standard | 3.4.0 | 同上，预览格式预设 |

## devDependencies

| 包 | 版本 | 说明 |
|---|---|---|
| typescript | 6.0.3 | |
| vite | 8.4.2 | |
| @vitejs/plugin-vue | 6.1.1 | |
| @vitejs/plugin-legacy | 8.2.5 | 老内核 WebView 兼容，**按需** |
| terser | 5.51.4 | 用到 legacy 才装 |
| vue-tsc | 3.4.1 | 类型检查 |
| @types/node | 22.20.8 | |
| @vue/devtools-api | 8.2.1 | pinia 4 的 peer 依赖 |
| @file-viewer/vite-plugin | 3.4.0 | 附件预览的 Vite 插件，**按需** |
| vitest | 5.1.2 | |
| @vue/test-utils | 2.6.0 | |
| happy-dom | 21.0.4 | |
| eslint | 10.17.0 | |
| eslint-plugin-vue | 10.13.0 | |
| @vue/eslint-config-typescript | 14.9.0 | |
| @vue/eslint-config-prettier | 10.2.0 | |
| prettier | 3.10.3 | |

H5 不装 Element Plus，也不装 `sass`（Vant 自带样式；业务需要预处理器再单独加并固定版本）。

## 与 PC 的差异

- 版本不同：vite、vitest、vue-tsc、eslint、prettier、happy-dom 在两端是不同的稳定版本。**同一个应用内只保留一个版本**，不要从另一端抄版本混用。
- 组件库：只用 Vant 4，不引入 Element Plus 或其他 UI 库。
- 屏幕适配：需要处理视口、安全区（刘海 / 底部横条）、键盘弹出遮挡。实际适配方案用 `browser-compatibility` 技能审查，本技能不展开。
- 兼容范围：内置 WebView（微信等）内核较老，要覆盖时用 `@vitejs/plugin-legacy` 并设 `modernTargets`，再在真机上验证。

## 推荐脚本

与 PC 相同：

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

## 按需引入

Vant 4 推荐按需引入（官方的 Vite 自动导入插件或手动 `import`），避免整库打进产物。新增引入插件时，同样固定精确稳定版本。

## Vite 配置（H5 完整要点）

```ts
legacy({
  targets: ['chrome >= 51', 'ios >= 10'],               // 技术栈硬下限（Vue 3.5 + Vant 4）
  modernTargets: ['chrome >= 64', 'safari >= 11.3', 'ios >= 11.3'],
  modernPolyfills: true                                  // 按实际用法注入 core-js
})
```

- 下限低于 Vite 原生 ESM 的下限（Chrome 64 / iOS 11.3），所以用 legacy **默认模式**：产出 SystemJS 回退包 + `nomodule`；支持 ESM 的浏览器走现代包，其余走 legacy 包。
- 代价：产物体积和构建时间约翻倍。不需要这么老的内核时，改成只设 `modernTargets`、`renderLegacyChunks: false`。
- polyfill 只覆盖 ES 特性，**不含 DOM API 和 CSS 特性**（如 flex gap 需要 iOS 14.1 / Chrome 84），要另外审查。
- `server.host: '::'`，手机经局域网 IP 访问本地 dev。
- 附件预览插件 `fileViewerRenderers({ inject: false, copyAssets: true, chunkStrategy: 'none' })`：
  - `inject: false`：不把渲染器注册表注入每个页面入口，否则首屏要预加载约 2MB 的引擎分块；改成首次打开预览时按需 `import('virtual:file-viewer-renderers')`。
  - `chunkStrategy: 'none'`：避免入口多预加载一个分块。
  - 不写 `formats`，由已安装的 preset 自动装配全部格式；设备不支持时回退为下载。

## 微信内置浏览器识别

H5 常跑在微信里，用 `navigator.userAgent`（先转小写）判断：

| 环境 | 判断 |
|---|---|
| 微信（含企业微信、鸿蒙微信） | 含 `micromessenger` |
| 鸿蒙微信 | 同时含 `openharmony` 与 `micromessenger` |
| 企业微信 | 是微信且含 `wxwork` |
| 普通微信 | 是微信且不是企业微信 |

不要用 UA 推断内核版本：Android 微信看 UA 里的 `Chrome/xx`，iOS 恒为 WebKit。

## `index.html` 基线

```html
<!doctype html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport"
      content="width=device-width, initial-scale=1, minimum-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover" />
    <meta name="format-detection" content="telephone=no, email=no" />
    <title>应用名</title>
  </head>
  <body>
    <div id="app"></div>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
```

- `viewport-fit=cover`：让页面铺到刘海和底部横条下，配合下面的安全区变量才生效。
- `format-detection`：关闭 iOS 把数字自动识别成电话、邮箱。
- **禁用缩放是有意的取舍**：`maximum-scale=1, user-scalable=no` 保证 H5 页面布局固定、不被误触缩放，代价是视力不佳的用户无法放大页面（iOS 10 起 Safari 会忽略 `user-scalable=no`，仍可双指缩放）。面向公众或有无障碍要求的页面，应去掉这两个参数。

## 全局样式基线（`global.css`）

```css
*, *::before, *::after { box-sizing: border-box; }

html, body {
  margin: 0; padding: 0; width: 100%;
  background: var(--van-background);
  color: var(--van-text-color);
  font-family: var(--van-base-font);
  /* 抑制双击缩放的 300ms 延迟与误触；页面缩放已由 viewport 有意禁用（见下方说明） */
  touch-action: manipulation;
  /* 横屏时 iOS 会自动放大文字；系统 / 微信「字体大小」由 WebView 统一缩放，
     布局要用 min-height 容忍文字变大，不固定文本容器高度 */
  -webkit-text-size-adjust: 100%;
  text-size-adjust: 100%;
  /* 避免下拉出现原生刷新 / 橡皮筋效果与页面滚动打架；
     必须写在根滚动元素 html / body 上，写在只设 min-height 的 #app 上不生效 */
  overscroll-behavior: contain;
}

#app {
  min-height: 100vh;   /* 先 vh 做回退 */
  min-height: 100dvh;  /* 后 dvh，顺序写反会被 vh 覆盖 */
}
```

- 流式宽度铺满真实视口，**不复刻手机外壳的固定画布**。
- 页面里的 `min-height` 同样遵守「先 `vh` 后 `dvh`」。
- 手机横屏且高度很小（如 ≤ 480px）时，可在根组件显示「请转回竖屏」的半透明提示，允许用户点「继续横屏使用」关闭；平板横屏不提示。

## 主题与安全区变量

Vant 4 主题用普通 CSS 覆盖 `:root` 即可，**不需要 `<van-config-provider>`**（那是运行时动态换主题才用的）。

```css
:root {
  /* 覆盖 Vant 内置变量 */
  --van-primary-color: #1a7cf4;
  --van-success-color: #10b981;
  --van-danger-color: #ef4444;
  --van-warning-color: #f59e0b;
  --van-text-color: #0f1a2e;
  --van-background: #f5f7fb;
  --van-base-font: -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Noto Sans SC', sans-serif;

  /* Vant 没有的才新增 --app-*：内置圆角变量只到 --van-radius-lg(8px) */
  --app-radius-lg: 16px;
  --app-radius-xl: 24px;

  /* 安全区，配合 viewport-fit=cover */
  --app-safe-top: env(safe-area-inset-top, 0px);
  --app-safe-bottom: env(safe-area-inset-bottom, 0px);
}
```

- 色值示例仅供参考，换成你项目的品牌色。
- 页面顶部留 `var(--app-safe-top)`，底部操作区留 `var(--app-safe-bottom)`。
- Vant 已有变量的场景，**不要另造变量**。
- 页面骨架：渐变头图 + 返回 + 标题（顶部留安全区）→ 内容卡片（圆角取变量）→ 底部操作区（留安全区）。

## 入口的存储保护

入口路径上所有 `localStorage` / `sessionStorage` 访问统一 `try/catch`（封装成 `readStorage / writeStorage / removeStorage`）。读失败视为无 token，走登录跳转。被禁用 Cookie、沙箱 iframe、WebView 关闭 DOM storage 时，`localStorage` 可能是 `null`，入口守卫处会直接白屏。

## 已知兼容限制（声明时一并写明）

- iOS 10–14.0、Android Chromium 51–83：flex `gap` 消失或有偏差，功能正常。
- iOS 10–15.3、Android Chromium 51–107：页面最小高度按 `vh` 计算，带可收缩工具栏的浏览器里可能多出一小段纵向滚动。
- 微信、企业微信、鸿蒙微信、UC、QQ 内核心路径与软键盘表现，没有真机实测前不要写「已兼容」。
- 没有接入错误与兼容数据上报（`window.onerror`、`unhandledrejection`、资源加载失败，UA / 内核版本统计）时，线上白屏只能靠用户反馈发现，兼容基线只能按公开统计估算。这是需要在兼容声明里写出的已知缺口。
- 完整的兼容与适配审查流程见 `browser-compatibility` 技能。

