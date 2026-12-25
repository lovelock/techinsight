# Tech In Sight 迁移到 OINK 主题并补全文章配图 — 设计

日期：2026-12-25
状态：等待设计审阅
分支工作区：`/home/frost/orca/workspaces/techinsight/oink`（`lovelock/oink`）

## 目标与原因

把现有基于 Hugo Stack Starter 的个人技术博客 `Tech In Sight` 重写为基于
[OINK](https://github.com/pgsty/oink) 的站点，同时完成两件用户明确要求的事：

1. 用 OINK 主题重写站点（Paper 预设、暖纸色技术插画风）。
2. 整理全部文章并修复已有问题；给每篇文章加上必要配图（每篇 1 张封面 +
   视需要 1–2 张正文示意图），由多个子 agent 并行完成。

Google 搜索收录问题的调查与修复是独立事项，用户已明确本次不等它，因此不
纳入本迁移的前置条件、范围或验收。域名/DNS/Cloudflare/Google Search
Console 账号配置均由用户决定，不擅自改动。

站点是中文技术文章博客，现有 90 篇文章分布在 `content/post/<分类>/`，
内容覆盖 Java、Python、Rust、Go、Hugo、macOS、Linux、CMake、Git、LLM 等。
站点应看起来像个人技术博客，而不是文档站或产品落地页。

## 非目标 / 反目标

- 不改变文章的观点、技术结论或大幅重写正文；只做结构、链接、语法、
  主题适配和必要的事实层机器修复。
- 不删除真实文章；保留 `draft` 状态和草稿内容。
- 不引入 Node/Sass 构建链，不继续维护 Stack 主题、Stack SCSS 或旧 shortcode。
- 不依赖付费/外部图片生成 API（当前环境图片生成凭据不可用）；配图采用本地
  可复现的 SVG → WebP 程序化绘制，沿用已获用户认可的样例风格。
- 不新增 About 页面（仓库里没有个人信息来源，不编造）；不做 SEO 索引问题修复。
- 不在未经用户确认时推送或部署到线上；本轮成果留在 worktree 分支中。

## 已选方案

### 方案 A（已选）：完整迁移到 OINK + 保留内容与旧 URL

以 OINK v1.9.1 的官方结构重写 Hugo 配置、首页数据、内容 front matter、
静态资源和 CI，保留 `content/post` 源文件路径与 `/p/<slug>/` 文章 URL；
同时进行内容清理和程序化配图。

理由：主题变更本身已涉及配置、模板、shortcode、样式和内容语法，半迁移会
同时保留两个主题的兼容层和 Stack 死代码；完整迁移让构建、预览、CI 和内容
规范只有一套。用户已确认此方向，并认可样例封面风格（`/tmp/oink-sample`）。

### 未选方案

- **方案 B：最小化换皮，保留 Stack 配置/shortcode 兼容层。** 改动看似更小，
  但需要长期维护 OINK 与 Stack 两套 front matter、模板、URL 规则，旧
  shortcode 和 SCSS 仍会冲突。
- **方案 C：另建全新内容目录，从零重建站点。** 会丢失大量可复用文章、
  历史链接与静态截图，不符合“重写博客站并整理现有文章”的中国博客场景，
  历史链接上更差。

## 关键约束与事实

- 当前目录是 Stack Starter；主题通过 Go module
  `github.com/CaiJimmy/hugo-theme-stack/v3 v3.30.0` 引入，配置在
  `config/_default/*.toml`，存在 Stack 自定义模板 `layouts/_default/baseof.html`、
  `layouts/_default/rss.xml`、`layouts/partials/helper/external.html`、
  `layouts/shortcodes/callout.html`、`assets/scss/custom.scss`。
- 当前 URL：`baseURL=https://techinsight.pages.dev`，`title=Tech In Sight`，
  文章固定链接 `/p/:slug/`，普通页面 `/:slug/`；中文内容但
  `defaultContentLanguage=en`，`locale=zh-cn`。
- 现有 CI：`.github/workflows/deploy.yml` 在 master/PR 用 Hugo latest +
  Go 1.17 构建并部署 `gh-pages`；`.github/workflows/update-theme.yml` 每天
  自动升级 Stack 主题（迁移后必须删除/替换，否则会破坏构建）。
- 线上 `https://techinsight.pages.dev` 由 Cloudflare 提供响应（`.pages.dev`），
  但仓库只包含部署 `gh-pages` 的 GitHub Actions；Cloudflare Pages 项目是
  监听 `master` 自行构建，还是使用其他来源，仓库内无法确认。因此跳转同时
  用 Hugo `aliases`（任何静态托管都生效的 HTML 跳转）和
  `static/_redirects`（Cloudflare Pages 的 301）实现；不修改 Cloudflare
  控制台，CI 改完仅留在分支，不合并/推送到 `master`。若线上实际由
  Cloudflare Pages 独立构建，需要用户在控制台调整构建命令/Hugo 版本，
  作为交付提醒。
- 现有 90 篇文章中 88 篇为正常发布、2 篇为草稿：
  `content/post/llm/001-wsl-env-startup.md` 与
  `content/post/rust/rust_async_details/index.md`。保留草稿状态；生产构建
  只产生 88 个文章 URL，草稿另用带草稿的校验构建检查元数据与配图。
- 当前内容问题（已审计）：
  - 90 篇文章；55 个有（多数为空或失效的）`image`，36 个无封面；
    现有 front matter 的封面路径均无对应文件（除 3 个 page bundle 的
    `cover.png` / 截图外）；27 篇缺分类、11 篇缺标签，分类/标签存在大小写
    与同义词分裂（如 `Rust`/`rust`、`macOS`/`macos`、
    `Spring Boot`/`springboot`）。
  - `content/post/macos/windows-sucks.md` 的 front matter 前有多余空行。
  - 只有 3 篇正文存在重复标题 H1：
    `content/post/git/git-revert.md:14`、
    `content/post/llm/handwritten-agent-article.md:26`、
    `content/post/llm/llm-based-development.md:19`。
  - `content/post/java/dynamic-proxy-vs-cglib.md` 的代码围栏行数为奇数，
    需要检查闭合；大量代码块缺少语言标注。
  - 失效站内链接：`content/post/java/history-of-log-for-java.md:180` 指向
    `/post/java/set-log-level-of-spymemcached`；`content/post/java/what-is-jar.md:161`
    指向 `/post/springboot-chapter-01`；多篇 Python/Go 文章用 `../中文标题`
    相对链接（目标文章见下）。
  - 失效图片：`content/post/cmake/cmake-with-ninja.md:42-43` 的
    `/images/CMake-with-Ninja-build-time.png` 与
    `/images/CMake-with-Unix-Makefiles-build-time.png`；
    `content/post/macos/ryzentosh.md:98` 的 `image-20200321191930513.png`；
    `content/post/linux/mimic-macos-keybindings-in-linux.md:93` 的
    `/static/images/vscode-vim-clipboard.png`；
    `content/post/rust/criterion-for-benchmarks.md:141,159,165` 的
    `../images/rust/*`；`content/post/python/jupyter-matplotlib-chinese-font.md`
    的 `./images/matplotlib-chinese-font.png`。
  - 33 篇含 `<!--more-->`；50 篇有 `comments`/`license`/`math`/`hidden`
    等 Stack 字段，其中 26 篇 `math: true` 但仅约 4 篇含真实公式；
    `content/post/llm/...` 等文章中的 `$` 多为货币/代码符号。
  - 旧 Stack 专用内容：`content/post/hugo/callouts-in-hugo.md` 演示 Stack
    callout shortcode；`content/post/hugo/embed-video-in-hugo.md` 讲旧嵌入；
    `content/post/php/curl-with-large-response-oom-fix.md:24` 实际使用
    `bilibili` shortcode。
- OINK 事实：v1.9.1；配置为根 `hugo.yaml`/`hugo.yml` + Go module
  `github.com/pgsty/oink`（pin `@v1.9.1`）；主题需要最新 Hugo（0.170+），
  无 Node/Sass；必须配置 Goldmark：
  `renderer.unsafe: true`、`parser.attribute.block: true`、
  `parser.wrapStandAloneImageWithinParagraph: false`、
  `highlight.noClasses: false`；支持 `offline_search`、阅读 shell、
  `type: blog`、`data/home/<lang>.yaml` 首页、`assets/css/project.css` 覆盖。
- OINK 媒体/内容约定：文章封面读取 `images` 列表首项；`params.ui.featured_image:
  banner` 会在文章标题上方显示 16:9 封面；正文用原生 Markdown 图片；
  callout 用 `> [!NOTE]` 等引用块语法；数学用 `\(...\)` 与 `$$...$$`
  （不启用 `$...$`）。
- 宿主没有全局 Hugo；Go 1.27.3 在 mise 中可用，Docker/Podman 可用。
  配图用 Python + SVG + 本机 rsvg-convert/ImageMagick/Chromium/WebP 工具
  渲染；样例字体/绘制文件在 `/tmp/oink-sample/`，已验收配色：
  纸底 `#F3EEE4`/`#f7f6f3`、墨色 `#22201B`、铜色 `#C36D3F`、
  蓝灰 `#3E6F91`、鼠尾草绿 `#7D8C6F`、芥末黄 `#DDAA4A`。

## 一、主题与站点结构

1. 安装/定位最新 Hugo（0.170+，扩展版可选）用于本地构建，不改变宿主机
   全局工具链；将确切版本写入 README 和 CI。
2. 用根 `hugo.yaml` 取代 `config/_default/`；在 `go.mod` 中改为
   `require github.com/pgsty/oink v1.9.1`（不保留 Stack 依赖），保留
   `go mod tidy` 更新后的 `go.sum`。删除 Stack 专属 `layouts/`、
   `assets/scss/`、`config/`、旧 archetype，改用 OINK 默认模板/短代码。
3. 语言与品牌：`defaultContentLanguage: zh-cn`，其他语言不启用；站点标题
   `Tech In Sight`，描述与首页 lead 使用现有定位“聊聊技术，聊聊人生”。
   启用 `params.offline_search: true`、`params.ui.preset: paper`、
   `dark_mode: true`（自动/手动，默认跟随系统）、`params.ui.featured_image:
   banner`、`enableRobotsTXT: true`。页脚保留 since 2014 与
   CC BY-NC-SA 4.0 授权信息；GitHub 指向 `https://github.com/lovelock`。
   不启用 Disqus（当前 shortname 为空）。
4. **去掉站点 logo**：不使用 OINK 默认 `icons/logo.svg`，也不显示
   `params.logo` / `params.wordmark` 图片；通过 `assets/css/project.css`
   隐藏导航栏、侧栏、子导航与页脚品牌区的 logo 图片，只保留站名文字
   “Tech In Sight”。favicon/Apple touch icon 保留，不视为 logo 去除范围。
5. 内容目录：保留 `content/post/` 源目录以降低迁移风险；在
   `content/post/_index.md` 设置 `type: blog` 并 cascade `type: blog` 给
   所有文章，`params.ui.blog_section: post`，`permalinks.post: /p/:slug/`。
   构建前后对照 URL 清单，确保所有现有已发布文章 URL 仍为 `/p/<slug>/`；
   对所有变化的旧 URL 提供跳转（Hugo `aliases`，另写 `static/_redirects`
   供支持 301 的托管使用）。
6. 页面与菜单：
   - 首页 `/`：`data/home/zh-cn.yaml` 使用 Paper 预设：hero（站名/简介/
     “阅读文章” -> `post/`、GitHub 按钮）+ 分类/精选系列 cards（指向现有
     分类或文章，数量克制）+ 一个简单结尾 CTA/说明；不堆砌产品落地页组件。
   - 主导航：文章 `/post/`、分类 `/categories/`、标签 `/tags/`，以及可用时
     OINK 原生搜索入口（`offline_search`）。不新增 About 页。
   - `content/page/archives`、`content/page/links`、`content/page/search`
     中的 Stack 演示内容不保留：`archives` 跳转到 `/post/`；`links` 是模板
     占位内容，移除并跳转到首页 `/`；原生搜索由 OINK 的 `offline_search`
     接管。删除演示分类 `content/categories/example-category`。
   - 更新 `archetypes/` 与 README 为 OINK 写作规范；移除旧 `image.py` /
     `content/cleaner.py`（它们是 Stack/旧站迁移脚本，且 `cleaner.py` 会
     按 `draft: true` 删除内容），不执行它们。
7. CI：更新 `.github/workflows/deploy.yml` 使用最新稳定 Hugo 与匹配
   `go.mod` 的 Go 版本，构建命令加 `--printPathWarnings --cleanDestinationDir
   --gc --environment production`，在 PR 上执行同样的构建校验；
   删除 `.github/workflows/update-theme.yml`（Stack 自动升级）。
8. 旧静态资源：保留被正文引用的历史截图/资源；只清理构建/链接检查确认
   未被引用的死文件，尤其是失效的 `images/covers/*` 引用。新封面统一放
   `static/images/covers/`，正文示意图统一放 `static/images/posts/<slug>/`。

## 二、文章规范与内容整理

每个子 agent 只负责自己分到的文章与图片路径；共享配置、首页数据、分类
映射表由主 agent 先写好，避免并发冲突。所有文章按以下规范处理：

1. Front matter 采用 OINK YAML：`title`、`date`、`description`、
   `categories`、`tags`、`images`、`draft`（若原为 true）、`lastmod`（若有）、
   `slug`（仅当需要固定 URL）。删除无意义的 Stack 字段 `image`、`hidden`、
   `comments`、`license`、`math`；旧 `image` 迁入 `images` 时统一替换为
   新封面路径。保留原 `date` 的具体日期/时间与草稿状态。
2. 为每篇文章从正文提炼 1–2 句中文 `description`（约 40–80 字，具信息量、
   不堆关键词），修复空 description 与缺失摘要；移除正文 `<!--more-->`。
3. 分类/标签规范化：统一大小写和同义词，如 `rust`→`Rust`、
   `macos`→`macOS`、`springboot`→`Spring Boot`；保留有明确含义的系列名
   （如 `in-action`）；所有文章至少 1 个分类、2–5 个相关标签，不凭空添加
   与正文无关的标签。为因规范化消失的旧 taxonomy URL 写 301（若已存在）。
4. 正文修复：删除 3 篇重复标题 H1（保留 front matter 的 title）；修复
   `windows-sucks.md` 头部空行；修复 `dynamic-proxy-vs-cglib.md` 代码围栏；
   统一站内链接为 `/p/<slug>/` 或实际现有页面，修复审计列出的所有失效链接；
   修复失效图片路径指向真实静态文件（`/images/...`），对确实丢失的旧图
   （CMake 构建耗时图、Ryzentosh 图）删除失效引用或替换为本轮新绘制的准确
   示意图，不伪造未经验证的数据；保留仍被引用的历史图片；给无语言标注的
   代码块补充正确语言（由文章上下文判断，不能确定时用 `text`）。
5. 主题语法迁移：真实公式改为 OINK 支持的 `\(...\)` / `$$...$$`，删除
   `math` 字段并不启用 `$...$`；Stack callout 示例改为 OINK `> [!NOTE]`
   语法（`content/post/hugo/callouts-in-hugo.md` 同步更新解释）；`bilibili`
   shortcode 改为标准 HTML iframe/等价嵌入；旧视频嵌入文章改为 OINK
   兼容写法；删除任何依赖已不存在的 Stack shortcode/模板的内容。
6. 首页和文章顶部不需要重复正文标题；确认每篇文章的 front matter 都能被
   OINK 正确解析，页 bundle 与普通 `.md` 都可构建。

## 三、配图（多子 agent 并行）

- 统一风格：已验收的暖纸色扁平技术插画（Paper 调色板、细墨线、几何技术
  图形、少量中文/英文标注；不依赖大段标题文字；留白和颗粒质感）。
- 每篇文章：
  - **1 张封面**：`static/images/covers/<slug>.webp`，1600×900（16:9），
    写入 front matter `images: [/images/covers/<slug>.webp]`，由 OINK
    `featured_image: banner` 展示并在卡片/OG 图复用；内容从文章主题提炼，
    90 篇主题各异，不重复使用同一图。
  - **0–2 张正文示意图**（按需）：`static/images/posts/<slug>/<topic>.webp`
    用于流程图、架构图、对比图、步骤图等；插入在对应小节附近，使用
    Markdown 图片 + 描述性 alt（OINK image 渲染），必要时带图注。纯观点/
    短文可只放封面，不为凑数插图。
- 生成方式：先创建共享 SVG 绘制辅助脚本/调色板/字体常量与校验脚本，再由
  多个子 agent 按互斥的文章批次并行：读文章 → 修复内容 → 编写该批 SVG →
  渲染 WebP → 插入引用 → 生成缩略图拼版（contact sheet）自查无重叠、
  无缺字、无破图、无文字溢出 → 交叉抽查。不调用外部图片模型。
- 文件大小与质量：封面目标 ≤ 150 KB/张（可调），WebP；检查 1600×900 尺寸、
  封面文件存在、无 404；SVG 源不进入成品站（可保留在 `tools/illustrations/`
  供复现）。

## 四、SEO / Google 索引（独立事项，不阻塞）

Google 收录调查由独立子 agent 继续完成，用户已明确本次不等它的结论。其发现
只作为单独报告/后续工作，不改变本设计的范围、URL 清单或验收条件；迁移中
保留原有 `robots`/`sitemap` 等基本输出即可。

## 五、验证与验收标准

1. **构建**：最新 Hugo 生产构建零错误零警告：
   `hugo --cleanDestinationDir --gc --minify --environment production
   --printPathWarnings`；`go mod tidy` 后 `go.mod` 只依赖 OINK。
2. **URL 兼容**：全部 88 篇已发布文章的旧 URL 保留且可访问；草稿不进入
   生产输出；所有变化 URL 有跳转且无链式跳转；`/p/<slug>/` 清单覆盖 88 篇
   已发布文章；首页、`/post/`、taxonomy、RSS、sitemap、robots 可访问。
   旧 `/post/...` 站内链接清零。
3. **内容**：全部 90 篇（88 已发布 + 2 草稿）均有 description、分类、足够
   标签、唯一封面；草稿通过 `--buildDrafts` 校验；3 处重复 H1
   修复；审计中列出的失效链接、缺失图片、front matter/代码围栏问题修复；
   没有残留 Stack shortcode/字段导致构建或渲染异常；每篇文章通过 front
   matter 与链接检查。抽查 10 篇以上正文未丢失内容。
4. **图片**：90 个封面文件（含 2 篇草稿）存在且为 1600×900 WebP；每篇文章 front matter
   指向正确封面；正文示意图无破图、无 404、alt 可读；视觉抽查通过；
   不残留指向不存在旧 covers 的引用。
5. **品牌**：全站导航栏/侧栏/页脚无 OINK 默认 logo 图片，只显示站名文字；
   favicon 正常；离线搜索、深色模式、移动端导航、首页链接工作正常。
6. **CI**：workflow 语法检查通过、构建命令与本地一致；Stack 自动更新
   workflow 已移除；不触发线上部署，等待用户确认合并/部署。交付说明列出
   如果 Cloudflare Pages 独立构建时需要用户在控制台调整的设置。

## 实现顺序（供计划参考）

1. 搭建 OINK 基础配置与可构建骨架（主 agent）。
2. 建立规范映射（分类/标签、slug、redirect 清单）与共享配图工具。
3. 多子 agent 分批整理文章内容、front matter、修复链接并生成配图。
4. 主 agent 完成首页、菜单、CSS（去 logo）、静态清理与 CI。
5. 全站构建、链接/图片检查、URL 清单比对、视觉抽查、修复回归。
6. 汇报差异与待用户操作项；不自动部署。
