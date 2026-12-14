# 共用工程化（单仓库默认）

## 1. 包管理与运行环境

- 包管理器：pnpm。`package.json` 写：

```json
{
  "private": true,
  "type": "module",
  "packageManager": "pnpm@12.29.0",
  "engines": { "node": "^22.22.1 || ^24 || ^26", "pnpm": ">=10" }
}
```

- Node 范围：最低 22 线的稳定版，最高到 26。下限 `22.22.1` 由 `lint-staged` 17 的 engines（`>=22.22.1`）决定，`^24`、`^26` 跳过奇数版本，因为 Vitest 5 只支持 `^22.12 || ^24 || >=26`。已在 Node 22.23.5 与 26.14.0 上验证通过。团队再放一个 `.nvmrc`，写具体版本（建议取 22 线，与 `@types/node` 的 22 线一致）。
- `engines.pnpm` 写 `>=10` 表示最低兼容 pnpm 10；`packageManager` 固定为 12.29.0，团队统一用这一版。pnpm 10 用户需自行对照下方第 2、3 节的 v10 写法。
- `packageManager` 固定后，用 Corepack 启用：`corepack enable`。CI 的构建机预装 pnpm 版本可能不一致，**在安装依赖前单独加一步固定 pnpm 版本**。

## 2. `pnpm-workspace.yaml`（pnpm 11+ 的设置位置）

pnpm 11 起**只从 `.npmrc` 读取鉴权和 registry**，其他设置（`save-exact`、`engine-strict` 等）必须写进 `pnpm-workspace.yaml`，用驼峰命名。单仓库也要建这个文件：

```yaml
saveExact: true
engineStrict: true
allowBuilds:
  core-js: false
  "@parcel/watcher": false
```

- `saveExact: true`：`pnpm add` 写精确版本，不加 `^`。
- `engineStrict: true`：Node 或 pnpm 版本不符就拒绝安装。
- 国内网络或代理等环境配置属于个人 / 团队环境，**不要提交进仓库**；放全局 `~/.config/pnpm/config.yaml`。
- pnpm 11+ 默认 `minimumReleaseAge` 为 1 天：发布不满 1 天的版本不会被解析；若固定的精确版本太新，pnpm 会把它自动写入 `minimumReleaseAgeExclude`（实测 prettier 3.10.3 就出现过），这个改动要一并提交。
- pnpm 10 及更早版本仍读取 `.npmrc` 的 `save-exact=true`、`engine-strict=true`；只用单一 pnpm 版本时只写对应那一处。

## 3. 依赖构建脚本

pnpm 11+ 的 `strictDepBuilds` 默认为 `true`：依赖带有构建脚本且没在 `allowBuilds` 里表态，`pnpm install` 会直接报 `ERR_PNPM_IGNORED_BUILDS` 失败。用 `allowBuilds` 逐个声明：`false` 不跑，`true` 放行。本栈实测只有两个包需要表态：

- `core-js`（`@vitejs/plugin-legacy` 引入）：`false`。
- `@parcel/watcher`（Sass 引入）：`false`。

不确定就先装一次，看报错里列出的包名再决定，不要一律放行。`allowBuilds` 取代了旧的 `onlyBuiltDependencies`、`ignoredBuiltDependencies`，pnpm 11+ 也不再读 `package.json` 里的 `pnpm` 字段。

## 4. 版本固定与审计

- 依赖一律精确版本 `x.y.z`，稳定版，参见 `SKILL.md` 的版本铁律。
- 提交 `pnpm-lock.yaml`；CI 用 `pnpm install --frozen-lockfile`。
- 定期 `pnpm audit`、`pnpm outdated`。
- 可加一个小脚本做检查，扫描 `package.json` 是否出现 `^`、`~`、`latest`、预发布标签，并接入 `lint`：

```js
// scripts/check-dep-ranges.mjs
import { readFileSync } from 'node:fs'

const pkg = JSON.parse(readFileSync('package.json', 'utf8'))
const bad = []
for (const field of ['dependencies', 'devDependencies', 'peerDependencies']) {
  for (const [name, range] of Object.entries(pkg[field] ?? {})) {
    if (!/^\d+\.\d+\.\d+$/.test(range)) bad.push(`${field}.${name}: ${range}`)
  }
}
if (bad.length) {
  console.error('依赖版本必须是精确稳定版 x.y.z：\n' + bad.join('\n'))
  process.exit(1)
}
```

正则只接受 `x.y.z`，所以 `^`、`~`、`latest` 和带 `-beta.1` 之类后缀的版本都会被拦下。

## 5. 提交检查

| 工具 | 作用 |
|---|---|
| husky | 管理 git 钩子 |
| lint-staged | 只对暂存文件跑检查，速度快 |
| commitlint + `@commitlint/config-conventional` | 校验提交信息格式 |
| gitleaks | 扫描密钥泄露 |

钩子分工：

- `pre-commit`：`lint-staged`，再跑类型检查，并运行 gitleaks。
- `commit-msg`：`commitlint --edit "$1"`。
- 不使用 `--no-verify` 绕过钩子。

实测通过的精确版本：husky 9.1.7、lint-staged 17.7.0、@commitlint/cli 21.3.0、@commitlint/config-conventional 21.3.0。gitleaks 是独立二进制（不是 npm 包），用系统包管理器安装，在 `pre-commit` 里调用。

## 6. 单元测试

- Vitest + `@vue/test-utils` + happy-dom，`vitest.config.ts` 里 `environment: 'happy-dom'`。
- 测试先行：先写会失败的测试，再写实现。
- 命令：`pnpm test`（一次性运行），`pnpm test:watch`（监听）。

## 7. 代码检查

- ESLint 使用 flat config（`eslint.config.ts`，需要 `jiti` 才能读 `.ts` 配置）。
- 规则：`eslint-plugin-vue`、`@vue/eslint-config-typescript`、`@vue/eslint-config-prettier`。
- `--max-warnings 0`，警告也算失败。
- Prettier 只管格式，不和 ESLint 规则打架。

## 8. 安全

- 前端产物里**不放密钥**；只有 `VITE_` 前缀的变量会进产物。
- 展示用户输入或接口返回的富文本时，要么转义，要么用白名单净化，不直接 `v-html`。
- 环境配置用 `.env.example` 提交模板，真实值不入库。

## 9. 配置文件基线（直接可用）

**`tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "strict": true,
    "jsx": "preserve",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "forceConsistentCasingInFileNames": true,
    "noEmit": true,
    "types": ["vite/client", "node"],
    "paths": { "@/*": ["./src/*"] }
  },
  "include": ["src/**/*.ts", "src/**/*.vue", "tests/**/*.ts", "vite.config.ts", "vitest.config.ts", "eslint.config.ts"]
}
```

`include` 带上 `tests/`：`vue-tsc` 会检查测试文件，`vitest` 不会，类型检查要对齐构建脚本里的 `vue-tsc --noEmit`，别拖到流水线才报错。

**`.prettierrc.json`**

```json
{ "semi": false, "singleQuote": true, "printWidth": 100, "trailingComma": "none" }
```

**`vitest.config.ts`**（继承 Vite 配置，避免重复声明别名和插件）

```ts
import { defineConfig, mergeConfig } from 'vitest/config'
import viteConfig from './vite.config'

export default defineConfig((configEnv) =>
  mergeConfig(viteConfig(configEnv), defineConfig({
    resolve: { dedupe: ['vue', '@vue/runtime-core', '@vue/runtime-dom', '@vue/reactivity', '@vue/shared'] },
    test: {
      environment: 'happy-dom',
      globals: true,
      include: ['tests/**/*.spec.ts'],
      setupFiles: ['./tests/vitest.setup.ts'],
      pool: 'forks'
    }
  }))
)
```

**`eslint.config.ts`**

```ts
import { defineConfigWithVueTs, vueTsConfigs } from '@vue/eslint-config-typescript'
import pluginVue from 'eslint-plugin-vue'
import skipFormatting from '@vue/eslint-config-prettier/skip-formatting'

export default defineConfigWithVueTs(
  { name: 'app/files-to-lint', files: ['src/**/*.{ts,mts,tsx,vue}', 'tests/**/*.{ts,mts,tsx}'] },
  { name: 'app/files-to-ignore', ignores: ['**/dist/**', '**/node_modules/**'] },
  pluginVue.configs['flat/essential'],
  vueTsConfigs.recommended,
  skipFormatting
)
```

**`.lintstagedrc.json`**（单应用）

```json
{
  "**/*.{ts,vue}": ["eslint --fix", "prettier --write"],
  "**/*.{json,md,css,scss}": ["prettier --write"],
  "package.json": ["node scripts/check-dep-ranges.mjs"]
}
```

**`.husky/pre-commit`**

```sh
pnpm exec lint-staged
pnpm typecheck
gitleaks git --pre-commit --staged --redact
```

**`commitlint.config.js`**

```js
export default {
  extends: ['@commitlint/config-conventional'],
  rules: {
    // 提交信息正文不留空行或超长行限制时，按团队约定关闭这几条
    'body-leading-blank': [0],
    'footer-leading-blank': [0],
    'body-max-line-length': [0]
  }
}
```

## 10. 环境变量与多环境

- 文件：`.env.example`（提交，只放变量名和说明）、`.env.test`、`.env.production`（按团队约定决定是否提交，只放非密钥的地址）、`.env.*.local`（本地私有，加进 `.gitignore`）。
- 用 Vite 的 `--mode` 区分环境：`dev` 默认 `--mode test`，另给 `dev:prod`；`build:test` / `build:prod` 分别对应。
- 只有 `VITE_` 前缀的变量会进前端产物，**密钥和个人调试 token 只能写进 `.env.*.local`**。
- 本地接口代理的目标域名和路径都来自 `VITE_` 变量，写法见 `app-architecture.md`。

## 11. CI 与环境踩坑

| 坑 | 做法 |
|---|---|
| `pnpm install --ignore-scripts`（安全敏感的 CI 常用）会让 `postinstall` **静默不执行**，没有任何报错 | CI 关键步骤（如拉子模块、生成文件）写成构建序列里的**显式命令**，不要只靠生命周期钩子 |
| `pnpm --dir <路径> install` 在路径下没有 `package.json` 时**不报错**，而是向上找到最近的祖先 `package.json`（如仓库根）去安装，exit 0 却做了错事 | 调用前先检查目标 `package.json` 存在，不存在就明确失败 |
| pnpm 10 默认禁止依赖的构建脚本，提示 `Ignored build scripts` 在有的环境只是警告，在有的环境是**硬错误**（`ERR_PNPM_IGNORED_BUILDS`），本地不一定复现 | pnpm 10 用 `ignoredBuiltDependencies`、pnpm 11+（本技能固定的 12.29.0）用 `allowBuilds` 把被提示的包设为 `false`，写法见第 3 节（先验证跳过它们的脚本不影响类型检查、lint、测试、构建）；无法修改的外部 `package.json`，安装命令加 `--ignore-scripts` |
| `engines.pnpm` 下限设成开发机的版本，线上构建机版本更低时报 `ERR_PNPM_UNSUPPORTED_ENGINE`，本地完全看不出 | 下限取**线上实际观察到的最低版本**，并用 `npx pnpm@<下限>` 完整跑一遍安装和构建后再提交；构建机预装版本不统一时，在安装前单独加一步固定 pnpm 版本 |
| 钩子报 `ERR_REQUIRE_ESM`，即使 `engines` 和 `engine-strict` 都满足 | 全局 husky 配置（`~/.config/husky/init.sh`）可能把旧版系统 Node 放在了前面。直接运行 `sh .husky/_/pre-commit`，在同一 `PATH` 下用 `which -a node` 排查，不要只看交互 shell 的 `node -v` |
| CI 上 `vue-tsc` 或构建 OOM（V8 默认堆约 2GB） | 在构建和类型检查脚本里注入 `NODE_OPTIONS=--max-old-space-size=4096`；并行构建多个应用时被系统杀掉（exit 137）与代码无关，重跑或错开 |
| 本地生成的 `tsconfig.tsbuildinfo` 被 `git add -A` 带进暂存区 | `.gitignore` 加 `*.tsbuildinfo` |
| 提交前单独验证暂存区 | 用 `git write-tree` + `git worktree add`，不要 `stash --keep-index` 再 `pop`（见 `vue-pitfalls.md` 第 6 节） |

