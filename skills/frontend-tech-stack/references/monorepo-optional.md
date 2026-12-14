# 多应用 / monorepo（可选）

**只有用户明确答「需要多应用 / monorepo 方案」才读本文件。** 默认的单仓库单应用不用看这里。

## 什么时候值得用

- 同一仓库里有两个以上前端应用（例如 PC 和 H5）。
- 多个应用共用一批代码（请求封装、鉴权、工具函数、类型定义）。
- 想让所有应用共用同一套工程化配置和提交检查。

只有一个应用时，不要为了「以后可能扩展」提前上 monorepo。

## 目录形态

```
repo/
├─ apps/
│  ├─ app-pc/
│  └─ app-h5/
├─ packages/
│  └─ shared/          # 共用代码，只发源码，由应用直接引用
├─ package.json        # 根：工具依赖、统一脚本
├─ pnpm-workspace.yaml
└─ pnpm-lock.yaml      # 整个仓库一份锁文件
```

## pnpm workspace

```yaml
# pnpm-workspace.yaml
packages:
  - "apps/*"
  - "packages/*"
```

- 应用引用共用包：`"@scope/shared": "workspace:*"`。
- 过滤执行：`pnpm --filter app-pc dev`、`pnpm -r test`（递归全部）。
- 递归运行时首个包失败就会中止其余包，任一失败后要逐包单独运行确认。

## 统一版本管理（catalog）

pnpm ≥ 9.5 支持 catalog，把版本集中写在 `pnpm-workspace.yaml`，各应用的 `package.json` 写 `catalog:<名字>`：

```yaml
catalogs:
  pc:
    vue: 3.5.47
    element-plus: 2.14.9
  h5:
    vue: 3.5.47
    vant: 4.10.2
```

```json
{ "dependencies": { "vue": "catalog:pc" } }
```

- 升级某个依赖只改 catalog，同组所有应用一起生效。
- PC 和 H5 的工具版本可以不同，所以分成两个 catalog；**同一个 catalog 内每个依赖只有一个版本**。
- catalog 里的版本同样写**精确稳定版 `x.y.z`**，不用 `~` 或 `^`。
- 版本检查脚本要改成：先读 catalog，再检查各应用写的是 `catalog:*` 或精确版本。

## 共用包的分层

- 共用包只放**与框架无关或只依赖 Vue** 的内容：请求封装、鉴权、启动流程、工具函数、类型。
- 依赖具体 UI 组件库的代码，**留在各应用里**，不放进共用包，否则 PC 和 H5 的组件库会互相污染。
- 共用包可以只发源码（不单独构建），由应用的 Vite 直接编译，调试方便。
- 共用包的 `peerDependencies` 也写精确版本或引用 catalog。

## 根目录工具

- husky、lint-staged、commitlint、gitleaks 只在**根目录**装一份，所有应用共用。
- 根 `package.json` 的 `prepare` 脚本写 `husky`。
- 根脚本统一入口，例如：`dev:pc`、`dev:h5`、`build:pc`、`build:h5`、`typecheck`（`pnpm -r typecheck`）、`test`（`pnpm -r test`）、`lint`。

## 两处配置要同步

pnpm 9 / 10 与 pnpm 11+ 读取设置的位置不同：pnpm 11+ 的 `saveExact`、`engineStrict`、`allowBuilds` 等都写在 `pnpm-workspace.yaml`，不再读 `.npmrc` 里的非鉴权设置（见 `engineering.md` 第 2、3 节）。要同时支持多个 pnpm 大版本，两处都写并保持一致；只用单一 pnpm 版本时只写对应那一处，避免维护两份。

## 新应用模板（可选）

应用数量多时，可以放一个 `templates/` 目录存放应用骨架，再用一个脚本复制出新应用并替换应用名。应用少时，复制现有应用目录改名即可，不必先建模板。

## 与单仓库默认的差异

| 项 | 单仓库 | monorepo |
|---|---|---|
| 依赖版本位置 | 应用的 `package.json` | 根的 catalog |
| 锁文件 | 一份 | 一份（整个仓库） |
| 提交钩子 | 项目根 | 仓库根，所有应用共用 |
| 测试 / 检查命令 | `pnpm test` | `pnpm -r test` 或 `--filter` |
| 共用代码 | 直接放 `src` | 抽到 `packages/*` |
