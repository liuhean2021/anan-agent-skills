# 应用结构与基础能力（PC / H5 通用）

技术栈之外，企业级 Vue 应用还需要一套固定的目录结构和一批基础能力。新项目按本文搭好骨架，业务代码就不会各写各的。

## 1. `src` 目录结构

```
src/
├─ main.ts            # 入口：创建应用、装 pinia / router / 组件库
├─ App.vue
├─ pages/             # 路由页面，一个页面一个目录
├─ components/        # 可复用组件；多页面共用的放 _shared/
├─ business/          # 业务规则与纯函数（与 UI 无关，便于单测）
├─ services/          # 接口封装：http 实例、各业务 API
├─ stores/            # Pinia
├─ router/            # 路由表、守卫；meta.d.ts 声明 meta 类型
├─ styles/            # 全局样式、主题变量
├─ utils/             # 通用工具（仅 PC 常见）
├─ config/            # 静态配置（仅 PC 常见）
├─ vite-env.d.ts      # 声明 VITE_ 环境变量类型
└─ assets/
tests/                # *.spec.ts，与 src 同名对应；vitest.setup.ts
public/
.env.example  .env.test  .env.production
```

- 页面只做编排：取数交给 `services`，规则交给 `business`，状态放 `stores`。
- 页面、组件、接口封装的文件名保持稳定，术语统一，别在同一个概念上换名字。

## 2. 请求层（Axios 二次封装）

所有后端接口**必须**通过统一创建的实例发请求，不要在页面里直接 `axios.get`。

- 工厂函数 `createHttp({ baseURL, timeout, clientType, authExpiredCode })`：
  - `baseURL` 默认取 `VITE_API_BASE_PATH`，单次请求可覆盖；`timeout` 默认 10 秒。
  - 请求头统一带 `Authorization`（token 原样放入，是否加 `Bearer ` 以后端约定为准）和端标识（自定义请求头，名称以后端约定为准）。
- **响应拦截器**：
  - 成功响应直接解包为响应体，请求方法返回 `Promise<T>`（T 是响应体类型），不是 `AxiosResponse<T>`；为此要在 TypeScript 里重声明实例的 `get/post/...` 签名。
  - 未登录统一处理：HTTP 401，或 HTTP 200 但响应体业务码表示登录失效，一律触发「清 token → 跳登录页」。各端后端约定的失效码可能不同，做成参数，**不要照搬**。
  - 非鉴权错误统一提示（PC 用 Element Plus 的消息，H5 用 Vant 的 `showToast`）。
- **上传**单独一个实例（网关和超时都可能不同，超时可适当放长），走对象存储之类的直传凭证；上传业务错误定义自己的 `Error` 子类，与网络超时等异常区分，页面不展示后者的原始信息。
- 本地联调的接口代理放 `vite.config.ts`，规则：
  - 域名和 path **分开配置**：`VITE_API_BASE_URL`（域名）+ `VITE_API_PROXY_PATH` 等（path）。
  - 代理 `target = 域名 + path`，本地前缀只在 `rewrite` 里剥离一次；按字面量 `startsWith` + `slice`，不用 `RegExp`，避免 path 里的 `.`、`+` 被当成正则。
  - 域名没配就整表不注册；某个 path 没配只跳过那个后端。
  - 把 `buildDevProxy(env)` 导出，写单测守护。

## 3. 鉴权

- token 存 `localStorage`，请求只读存储，不直接读环境变量。
- 提供 `getAuthToken / setAuthToken / clearAuthToken / hasValidToken`。
- 路由守卫（或启动前守卫）：没有有效 token 就跳登录页并**中止挂载**（`location.href` 赋值不会同步中断脚本，要用返回值跳过 `app.mount`）。
- H5 在微信里还要处理 bfcache：点返回回到本页时整页从缓存恢复，不会重跑入口脚本，所以监听 `pageshow` 且 `event.persisted` 时重新校验登录态。
- 本地调试 token 只能写在不提交的 `.env.*.local` 里，启动时写入 `localStorage`。

## 4. 启动流程

把「创建应用 → 装 pinia / router / 组件库 → 守卫 → 标题同步 → 挂载」收成一个 `bootstrapApp({ App, router, mountTo, beforeMount })`：

- `beforeMount` 是扩展点，用于注册其他插件、全局指令、错误处理。扩展点出错时页面会空白，所以先 `console.error` 再原样抛出。
- 浏览器标题取自路由 `meta.title`，未配置时保留 `index.html` 的默认标题。
- 组件库样式、全局样式由 `main.ts` 自己引入。

## 5. 通用小能力

| 能力 | 做法 |
|---|---|
| 防重复提交 | `useSubmitGuard()`：返回 `{ submitting, run }`；`run` 执行期间再次调用被忽略；`submitting` 绑按钮 `:disabled` 和 loading。弱网下用户连点只发一次请求 |
| 页面标题（H5） | iOS 微信（WKWebView）里页面加载后再改 `document.title` 不刷新导航栏。绕法：插一个隐藏空 `iframe`（`src="about:blank"`）再移除。iPadOS 13+ 的 UA 伪装成 Mac，要再按「`navigator.platform === 'MacIntel'` 且 `maxTouchPoints > 1`」识别 |
| 环境识别（H5） | 微信、鸿蒙微信、企业微信的 UA 判断，见 `h5-stack.md` |
| 附件预览 | `@file-viewer/*`，见 `pc-stack.md` / `h5-stack.md` |

## 6. 依赖方向守卫（两端共仓时必备）

PC 和 H5 的组件库不能互相污染。用 ESLint 的 `no-restricted-imports` 写死：

```ts
{
  name: 'app/dependency-direction',
  rules: {
    'no-restricted-imports': ['error', {
      paths: [{ name: 'vant', message: 'PC 应用使用 Element Plus，不得使用 Vant' }]
    }]
  }
}
```

H5 的配置反过来禁 `element-plus`。只有单端的单仓库，这条可以省略。

## 7. 单测约定

- 文件放 `tests/*.spec.ts`，与被测对象同名。
- 每个页面至少一个用例，覆盖「渲染、关键交互、接口失败」三类。
- 守护性单测（必写）：`buildDevProxy`、依赖版本一致性（如 `vue` 与其 `@vue/*` 子包版本一致）、依赖版本范围检查脚本。
- 全局 stub 放 `tests/vitest.setup.ts`，不要在每个用例里重复。

## 8. 接口契约与联调

- **成功码按网关逐个核对**：同一仓库里不同网关前缀的业务信封成功码可能不同（有的是 `200`，有的是另一个业务码），请求层的 `authExpiredCode`、成功判断做成可配置，不要写死 `status === 200`。
- **新增网关前缀前先验证**：用 `curl` 直连各环境网关确认 path 真实存在，再 `grep` 全部 `baseURL` 字面量，不要信任代码里沿用的前缀。
- **请求体格式以服务端为准**：有的上传凭证接口只接受 `application/json`，`URLSearchParams` 和 `multipart` 都会返回 415；从旧项目抄请求写法前先核对。
- **验证新筛选字段要做反例**：传一个不存在的值，确认返回 0 条，才算后端支持，见 `vue-pitfalls.md`。

## 9. 其他可选模块

- Vue 3 开发、测试、样式的踩坑清单：`vue-pitfalls.md`。
- 被主应用以 iframe 嵌入时的路径、代理、鉴权对接：`iframe-microapp-optional.md`（可选）。

