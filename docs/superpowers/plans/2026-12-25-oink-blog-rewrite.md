# Tech In Sight 迁移到 OINK 并补全文章配图 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把现有 Hugo Stack 博客完整迁移到 OINK v1.9.1，整理全部 90 篇文章并用多个并行子 agent 为每篇生成暖纸色 SVG→WebP 配图，保持现有文章 URL。

**Architecture:** 根目录单一 `hugo.yaml` 通过 Go module 引入 OINK，删除 Stack 的配置、模板、SCSS 和迁移脚本。共享的 Python/Pillow 工具在并行工作开始前固定内容规范、分类映射、批次清单、图片渲染和校验接口；8 个互斥文章批次的子 agent 只改自己的文章和图片目录。主 agent 负责首页、品牌 CSS、跳转、CI/README 和最终验收。

**Tech Stack:** Hugo（最新稳定版，OINK 要求 0.170+ 但不写入站点最低版本声明）、Go modules、Python 3 + PyYAML + Pillow、librsvg (`rsvg-convert`)、原生 CSS、Hugo unittest 测试脚本。

**Spec:** `docs/superpowers/specs/2026-12-25-oink-blog-rewrite-design.md`

## Global Constraints

- 主题固定为 `github.com/pgsty/oink v1.9.1`；最终 `go.mod` 不保留 Stack 或其他主题依赖。CI 用 `Hugo latest`、`go-version-file: go.mod`；不在 README/CI 声明最低 Hugo 版本，只记录本次实际验证版本。
- 站点值：`baseURL: https://techinsight.pages.dev/`、`title: Tech In Sight`、`defaultContentLanguage: zh-cn`、描述/首页 lead 使用“聊聊技术，聊聊人生”。
- OINK Goldmark 必须配置：`renderer.unsafe: true`、`parser.attribute.block: true`、`parser.wrapStandAloneImageWithinParagraph: false`、`highlight.noClasses: false`。
- 启用 `params.offline_search: true`、`params.ui.preset: paper`、`params.ui.preset_menu: [paper, slate, github, ink, news, terminal]`、`params.ui.dark_mode: true`、`params.ui.featured_image: banner`、`params.ui.blog_section: post`、`enableRobotsTXT: true`。
- 不启用 Disqus；不加 About 页面；不启用 `$...$` 数学分隔符；品牌区不显示默认 OINK logo 或 wordmark 图片，只留站名文字；favicon/Apple touch icon 保留。
- `content/post/` 目录不改名，文章 URL 保持现有 `/p/<Hugo slug>/`；不随意改 `title`（改标题会改 URL；必要时用 `slug` 固定旧 URL）。`post_key` 统一指源文件名 stem（page bundle 用目录名，如 `learn-cmake-in-30-min`），封面 `static/images/covers/<post_key>.webp`，正文图 `static/images/posts/<post_key>/<topic>.webp`，front matter 第一张 `images` 必须是 `/images/covers/<post_key>.webp`。
- 全部 90 篇文章（含 2 篇草稿：`content/post/llm/001-wsl-env-startup.md`、`content/post/rust/rust_async_details/index.md`）都有 description、至少 1 个规范分类、2–5 个相关标签、唯一 1600×900 WebP 封面（≤150 KB）；封面 `tools/illustrations/svg/covers/` 与正文 SVG 源保留在 `tools/illustrations/svg/posts/`。配图全部本地 SVG→WebP，不调用付费/外部图片 API。
- Front matter 只保留 OINK 所需字段：`title`、`date`、`description`、`categories`、`tags`、`images`、`draft`（仅原为 true 时保留）、`lastmod`（若有）、`slug`（仅固定 URL 需要时）；删除 `image`、`hidden`、`comments`、`license`、`math`。
- 不推送/合并 `master`，不触发部署，不改 Cloudflare 控制台；预留 `.omc/` 等已有未跟踪文件，不提交它们。
- 子 agent 不得运行 git 命令、不得修改共享工具/配置/测试或其他批次文件；主 agent 统一检查后提交。

## Review Focus

- 文章标题被改动或误加 `slug` 导致旧 `/p/.../` URL 丢失：`tests/test_urls.py` 对照固定基线 sitemap 检查 88 个旧文章 URL 全在。
- 合并分类/标签或移除演示页面后旧 taxonomy/页面 URL 404：`tests/test_urls.py` 检查基线中非文章 URL 要么存在，要么有非链式跳转并同步写入 `static/_redirects`。
- logo 只在桌面 navbar 被隐藏，侧栏/子导航/页脚/移动菜单仍显示：`tests/test_brand_home.py` 检查最终 CSS bundle 中所有品牌图片选择器均 `display: none`。
- 配图文字重叠、缺字、事实错误或只是装饰堆砌：批次 contact sheet 由生成者自查，再由独立 reviewer 子 agent 对照文章核对；`tests/test_content.py` 检查尺寸、路径、WebP 和引用。
- 旧链接、`/static/...` 路径、相对路径或 `$...$` 公式残留造成线上 404/渲染异常：`tools/content_lint.py` 在每批和全量测试中拒绝它们。

---

### Task 1: OINK 可构建骨架与测试支撑

**Files:**
- Create: `hugo.yaml`, `tests/support.py`, `tests/test_site_build.py`
- Modify: `go.mod`, `go.sum`, `.gitignore`
- Delete: `config/`, `layouts/_default/`, `layouts/partials/`, `assets/scss/`, `assets/img/`, `image.py`, `content/cleaner.py`, `.github/workflows/update-theme.yml`
- Temporarily keep: `layouts/shortcodes/callout.html`（旧内容仍有 callout 调用，Task 7 删除）

**Interfaces:**
- `tests/support.py` 导出 `ROOT: Path`、`build_site(drafts: bool = False, minify: bool = False) -> Path`（缓存构建，Hugo 返回非 0 或输出含 `WARN`/`ERROR` 时抛 `AssertionError`，构建目录在 `/tmp/opencode/techinsight-build-{prod|drafts}`）。
- `tests/support.py` 导出 `run_hugo(destination: Path, *, drafts=False, minify=False) -> subprocess.CompletedProcess[str]`，统一带 `--cleanDestinationDir --gc --environment production --printPathWarnings`。

- [ ] **Step 1: 确认工具链**
  在仓库根执行 `command -v hugo || true`、`go version || ~/.local/share/mise/installs/go/*/bin/go version`、`rsvg-convert --version`、`python3 -c 'import yaml,PIL'`。若 Hugo 不在 PATH，把官方 latest Linux amd64 解压到 `/tmp/opencode/bin/hugo` 并仅在命令中把它放 PATH 前面；Go 纳入 PATH。记录实际 `hugo version` 供 README/汇报使用，不写进仓库最低版本约束。

- [ ] **Step 2: 写失败测试**

```python
# tests/test_site_build.py 核心断言
def test_oink_only_module():
    gomod = (ROOT / "go.mod").read_text()
    assert "github.com/pgsty/oink v1.9.1" in gomod
    assert "hugo-theme-stack" not in gomod
    cfg = yaml.safe_load((ROOT / "hugo.yaml").read_text())
    assert cfg["module"]["imports"] == [{"path": "github.com/pgsty/oink"}]
    assert cfg["baseURL"].rstrip("/") == "https://techinsight.pages.dev"
    assert cfg["title"] == "Tech In Sight"
    assert cfg["defaultContentLanguage"] == "zh-cn"
    assert cfg["markup"]["goldmark"]["renderer"]["unsafe"] is True
    assert cfg["markup"]["goldmark"]["parser"]["attribute"]["block"] is True
    assert cfg["markup"]["goldmark"]["parser"]["wrapStandAloneImageWithinParagraph"] is False
    assert cfg["markup"]["highlight"]["noClasses"] is False
```

另断言 `config/`、`layouts/_default/`、`layouts/partials/`、`assets/scss/`、`image.py`、`content/cleaner.py`、`.github/workflows/update-theme.yml` 不存在，且 `build_site()` 成功并生成 `index.html`、`post/index.html`。

- [ ] **Step 3: 运行并确认失败**：`python3 -m unittest tests.test_site_build -v`，应为缺配置/Stack 依赖的失败。

- [ ] **Step 4: 实现骨架**
  - 按 Global Constraints 写根 `hugo.yaml`（`languages.zh-cn` 暂用最小 label/locale/weight；`module.imports` 指向 OINK；`outputs` 用 OINK 推荐 `home: [HTML, markdown, LLMS]`、`page: [HTML, markdown]`、`section: [HTML, RSS, print, markdown]`；`params.ui` 值齐全；暂不写首页数据，Task 4 补齐）。
  - `go.mod` 改成 `module github.com/lovelock/techinsight`、`go 1.27.4`、require `github.com/pgsty/oink v1.9.1`，运行 `go mod tidy` 生成 `go.sum`；不保留 Stack。
  - `.gitignore` 增加 `/public/`、`/resources/`、`/.hugo_build.lock`、`/.hugo_cache/`、`go.work`、`go.work.sum`。
  - 删除堆栈主题文件和脚本；保留 favicon 与 `static/googlef90cf55587a49c13.html`。
  - 写 `tests/support.py` 和被缓存构建测试；`hugo` 二进制由 `HUGO_BIN` 环境变量覆盖，默认 `hugo`。

- [ ] **Step 5: 验证通过并提交**：`python3 -m unittest tests.test_site_build -v` 通过；`git add -A`（不加入 `.omc/`）并 `git commit -m "chore: bootstrap OINK Hugo site"`。

---

### Task 2: 共享内容规范、批次清单与 linter

**Files:**
- Create: `tools/batch_manifest.py`, `tools/content_batches.json`, `tools/taxonomy.yaml`, `tools/content_lint.py`, `tests/test_batch_manifest.py`, `tests/test_content_lint.py`

**Interfaces:**
- `batch_manifest.py --write` 生成 `tools/content_batches.json`；`--check` 在文件过期时退出 1。JSON：`{"batches": [{"id": 0, "posts": ["content/post/...md", ...]}, ...]}`，8 个互斥批次，按 `sorted(post_files)` 连续切分（前 2 批 12 篇、后 6 批 11 篇，共 90）。
- `tools/taxonomy.yaml` 顶层 `categories: {aliases: {...}, allowed: [...]}`、`tags: {aliases: {...}}`；`categories.allowed` 固定为 `in-action, theory, records, tech, research, 后端开发, 系统设计, 技术文章, 软件开发, 人工智能, 工程效率, 数学, Java, Python, Rust, Go, macOS, Linux, Windows, Hugo, CMake, Git, LLM, DevOps, Flink, Code, VS Code, PHP, Spring Boot`。`categories.aliases` 至少把 `java→Java, rust→Rust, macos→macOS, python→Python, springboot→Spring Boot, go→Go, flink→Flink, git→Git, ryzentosh→macOS`；`tags.aliases` 至少把现有大小写重复/同义词规范为 `Java, Python, macOS, Rust, Go, Linux, Flink, Spring Boot, CMake, Hugo, Git, VS Code, Windows`，条目从当前 tag 聚合确定（大小写不敏感匹配，唯一出现形态保留；有冲突选专有名词形态）。
- `content_lint.py` 导出 `post_key(path: Path) -> str`、`lint_post(path: Path, root: Path = ROOT) -> list[str]`、`main(argv: list[str] | None = None) -> int`。CLI：`python3 tools/content_lint.py [--batch N | PATH ...]`，无参数校验全部 90 篇；有消息退出 1。
- `post_key`: `index.md` 取父目录名，否则取 `stem`。`lint_post` 必须检查：front matter 第一行是 `---`；仅允许 OINK 字段；title/date 非空；description 为 30–120 字符；categories 均为 allowed 且非空；tags 为 2–5 个、无 alias 原始键、不重复；draft 若为真必须是 bool；`images[0] == /images/covers/<post_key>.webp`；封面存在且为 1600×900 WebP、≤150×1024 bytes；正文 `<!--more-->`、`{{<`/`{{%` 为 0；H1 标题为 0 且代码围栏成对并全部带语言；站内链接/图片只允许绝对 `/...` 或 `https://`/`#`（相对 `.md`/`../`/`./` 报错），`/p/<slug>/` 存在且不是草稿（源文章自身为草稿时允许指向草稿），所有 `/images/...` 必须存在于 `static`。

- [ ] **Step 1: 写失败测试**
  - `tests/test_batch_manifest.py`：`--write` 产生 8 批、每篇恰一次、每篇路径存在、总数 90、`--check` 成功；重复运行 JSON 字节不变。
  - `tests/test_content_lint.py`：用 `tempfile.TemporaryDirectory` 建假 `content/post/demo/demo.md` + `static/images/covers/demo.webp`（Pillow 生成 1600×900 WebP）和 `tools/taxonomy.yaml` 可注入 root；合法样例 `lint_post` 为空。分别改出缺 description、`math: true`、分类大小写 `rust`、只有 1 个 tag、H1、裸 ``` 围栏、`<!--more-->`、`/post/java/foo/` 链接、缺失图片、相对链接，断言对应错误关键字。

- [ ] **Step 2: 运行并确认失败**：`python3 -m unittest tests.test_batch_manifest tests.test_content_lint -v`。

- [ ] **Step 3: 实现**
  - 按 Interfaces 写三个 Python 文件；`batch_manifest.py` 以 `git ls-files` 或目录扫描获取 `content/post/**/*.md` 并排序（不依赖已提交清单）；`content_lint.py` 用 PyYAML safe_load、Pillow 读 WebP size、标准库 `re` 扫描 Markdown（先剥离 fenced code 与行内 code，再抽 links/images/image tags；锚点忽略）。
  - 分类映射/标签 alias 先按现有 90 篇统计写入 `tools/taxonomy.yaml`；`categories.allowed` 必须包含上面固定列表；后续 batch agent 只读此文件，不修改。

- [ ] **Step 4: 验证并提交**
  - `python3 tools/batch_manifest.py --write && python3 tools/batch_manifest.py --check`
  - `python3 -m unittest tests.test_batch_manifest tests.test_content_lint -v`
  - `git add tools tests && git commit -m "feat: add content batches, taxonomy, and linter"`

---

### Task 3: 共享 SVG→WebP 配图工具

**Files:**
- Create: `tools/illustrations/__init__.py`, `tools/illustrations/palette.py`, `tools/illustrations/render.py`, `tools/illustrations/contact_sheet.py`, `tests/test_illustrations.py`

**Interfaces:**
- `palette.py` 常量：`INK="#22201B"`, `PAPER="#FBF8F1"`, `BG="#F3EEE4"`, `COPPER="#C36D3F"`, `COPPER_DEEP="#9C5530"`, `COPPER_SOFT="#F2D9C8"`, `BLUE="#3E6F91"`, `BLUE_SOFT="#D9E5ED"`, `SAGE="#7D8C6F"`, `SAGE_SOFT="#E1E7D8"`, `MUSTARD="#DDAA4A"`, `SANS_FONT`, `MONO_FONT`（DejaVu/Liberation 回退栈），以及 `background_defs() -> str`（`dots`/`hatch`/`grain` 三个 defs，供 SVG 嵌进 `<defs>`）。
- `render.py` 导出 `svg_to_webp(svg_path: Path, webp_path: Path, *, width: int = 1600, height: int = 900, max_kb: int = 150) -> int`，用 `rsvg-convert -w -h` + Pillow 保存 WebP，从 quality 90 逐级降到 40 直到 ≤`max_kb*1024`；仍超限抛 `RuntimeError`。CLI：`python3 tools/illustrations/render.py IN.svg OUT.webp [--width 1600 --height 900 --max-kb 150]`。
- `contact_sheet.py` 导出 `make_contact_sheet(images: list[Path], out: Path, *, columns: int = 4) -> None`（缩略图 360×240、标签文件名，缺失项画红底占位）；CLI：`python3 tools/illustrations/contact_sheet.py --batch N --out /tmp/oink-batch-N.jpg`，从批次清单收集该批每篇的封面+`static/images/posts/<post_key>/*.webp`。

- [ ] **Step 1: 写失败测试**
  - `tests/test_illustrations.py`：调色板常量精确匹配；用临时简单 SVG 调 `svg_to_webp(... max_kb=500)` 输出存在、Pillow 识别 format WEBP 且 size==(1600,900)、bytes==返回值；把 `max_kb` 设 1 断言 `RuntimeError`；用两张 Pillow 生成的 PNG 调 `make_contact_sheet` 断言 JPG 存在并可打开。

- [ ] **Step 2: 运行并确认失败**。

- [ ] **Step 3: 实现三个模块**；不要依赖网络、浏览器或 Chromium；渲染临时 PNG 放 `/tmp/opencode/` 并在调用后清理。

- [ ] **Step 4: 验证并提交**：`python3 -m unittest tests.test_illustrations -v`，`git add tools/illustrations tests/test_illustrations.py && git commit -m "feat: add reproducible SVG illustration toolkit"`。

---

### Task 4: 首页、导航、品牌样式、静态页面路由

**Files:**
- Create: `data/home/zh-cn.yaml`, `assets/css/project.css`, `content/post/_index.md`, `tests/test_brand_home.py`, `tests/test_routes.py`
- Modify: `hugo.yaml`, `content/_index.md`, `archetypes/default.md`, `static/_redirects`
- Delete: `content/page/`（archives/links/search 占位）、`content/categories/example-category/`

**Interfaces:**
- `hugo.yaml` 补齐 `languages.zh-cn` 的 label/locale/weight/title/params.description/`menus.main`（文章 `/post/`、分类 `/categories/`、标签 `/tags/`），`params.copyright`（from_year 2014、CC BY-NC-SA 4.0 与作者/GitHub 说明按 OINK schema），`params.github_repo` 指向 `https://github.com/lovelock`，不设置 `params.logo`/`params.wordmark`；`permalinks.post: /p/:slug/`。
- 首页 `/`：`data/home/zh-cn.yaml` 的 `sections` 只选 `hero`、`cards`、`cta`（不堆产品区块）。`hero` 写站名、lead“聊聊技术，聊聊人生”、主按钮“阅读文章”→ `/post/`、次按钮 GitHub→`https://github.com/lovelock`（external）；`cards` 3–4 张指向现有规范分类（`/categories/in-action/`、`/categories/java/`、`/categories/python/`、`/categories/rust/` 或 `/categories/macos/`）；`cta` 指向 `/post/`。
- `assets/css/project.css` 用 OINK 提供的 plain CSS 覆盖：对 `img.td-nav-logo`、`img.td-nav-wordmark`、`img.td-shell-brand-logo`、`img.td-shell-brand-logo--wordmark` 及页脚 `.td-site-footer__logo img` 设 `display: none !important`；按主题实际类名补全侧栏与移动导航中的品牌图片选择器。项目 `assets/icons/logo.svg` 不创建。
- `content/post/_index.md`：`title: 文章`、`type: blog`、`cascade: [{type: blog}]`、`aliases: ["/archives/"]`。
- `content/_index.md`：补 `aliases: ["/links/", "/page/", "/search/"]`（首页本身可声明 aliases；若 OINK 原生搜索占用 `/search/`，保留原生搜索页并只跳其他三个）。`static/_redirects` 写 `/archives/ /post/ 301`、`/links/ / 301`、`/page/ / 301`、`/search/ / 301`（按实际保留）、`/categories/example-category/ /categories/ 301`。删除的演示分类另加 `content/categories/_index.md` 声明 `aliases: ["/categories/example-category/"]` 指向 `/categories/`。
- `archetypes/default.md`：OINK YAML front matter（title/date/description/categories/tags/images；不放 Stack 字段）。

- [ ] **Step 1: 写失败测试**
  - `tests/test_brand_home.py`：构建后读取 `public/index.html`：含 `Tech In Sight`、“聊聊技术，聊聊人生”、`href="/post/"`、GitHub 链接、至少 3 个 `/categories/.../` 卡片链接、菜单链接 `/post/`、`/categories/`、`/tags/`；含 OINK 搜索标记（主题搜索 input/`data-search`/`td-search` 任一）；页脚含 2014 与 CC BY-NC-SA 4.0；无 About。检查 `hugo.yaml` 无 logo/wordmark 键。
  - 同文件检查 CSS：从 `public/index.html` 的 stylesheet link 找到实际 CSS 文件，读内容断言 `td-nav-logo`、`td-shell-brand-logo`、`td-site-footer__logo` 选择器都在带 `display:none` 的规则中（压缩/未压缩均容忍 `display:none`/`display: none`）。
  - `tests/test_routes.py`：`/archives/` 输出为指向 `/post/` 的跳转；`/links/`、`/page/` 指向 `/`；`/categories/example-category/` 指向 `/categories/`；`/search/` 是跳转或 OINK 原生搜索页；无 `content/page`、无 example-category；`static/_redirects` 每条路径都有 301 目标；菜单无 Archives/Links/About。

- [ ] **Step 2: 运行并确认失败**：`python3 -m unittest tests.test_brand_home tests.test_routes -v`。

- [ ] **Step 3: 实现上述文件**；OINK 首页/菜单/copyright 字段按 `/tmp/doc_customize_home.md`、`/tmp/doc_customize_config.md` 或当前主题源码为准，不自造未支持字段；运行 `hugo` 调通，若 `/search/` 与原生搜索冲突则调整 alias 与 `_redirects` 一致。

- [ ] **Step 4: 验证并提交**：`python3 -m unittest tests.test_brand_home tests.test_routes -v` 通过；`git add data assets content/_index.md content/post/_index.md content/categories archetypes static/_redirects hugo.yaml tests && git commit -m "feat: add OINK home, navigation, branding, and redirects"`。

---

### Task 5: 8 个并行子 agent 整理文章并生成配图

**Files:**
- Create: `tools/batch_prompt.md`, `tests/test_content_acceptance.py`
- Modify: 全部 `content/post/**/*.md`
- Create by batch agents: `static/images/covers/<post_key>.webp`（90 张）、`tools/illustrations/svg/covers/<post_key>.svg`（90 个）、按需 `static/images/posts/<post_key>/*.webp` 与对应 `tools/illustrations/svg/posts/<post_key>/*.svg`

**Interfaces:**
- `tools/batch_prompt.md` 是每个 batch agent 的完整 brief：先读 `docs/superpowers/specs/2026-12-25-oink-blog-rewrite-design.md`、`tools/taxonomy.yaml`、`tools/content_batches.json`；只处理分配批次列出的文章、它们的新封面/正文图/SVG 目录；不运行 git，不改 `tools/` 共享代码/配置/测试/其他文章；按设计文档第二节逐篇完成 frontmatter 规范化、40–80 字中文 description、分类/标签规范化、去 `<!--more-->`、修复重复 H1/代码围栏/代码块语言/站内链接/失效图片/相对链接、OINK 数学语法、callout→`> [!NOTE]`（含 `hugo/callouts-in-hugo.md` 解释更新）、旧短代码/视频嵌入替换为 OINK 兼容 Markdown/HTML。
- 配图 brief：每篇 1 张 1600×900 封面，按文章主题画 3–6 个技术概念元素（复用已验收的暖纸色扁平技术插画、几何图形、细墨线、少量中英文标签，布局必须互不重叠、文字不出画布）；0–2 张正文图只在确有流程/架构/对比/步骤时画；用 `tools.illustrations.palette` 与 `render.py` 渲染，写 SVG 源；调用 `python3 tools/content_lint.py --batch N` 必须 0 输出；生成并查看 contact sheet。
- 内容修复明确清单（写进 `tools/batch_prompt.md`）：3 处重复 H1 只保留 front matter title；`content/post/windows/windows-sucks.md` 头部空行；`content/post/java/dynamic-proxy-vs-cglib.md` 代码围栏成对；3 篇 callout 改 `> [!NOTE]` 并更新 `content/post/hugo/callouts-in-hugo.md` 的示例与讲解；`content/post/php/curl-with-large-response-oom-fix.md` 的 `{{< bilibili ...>}}` 及 `content/post/hugo/embed-video-in-hugo.md` 中的嵌入示例改成标准 HTML iframe/OINK 兼容写法；`content/post/cmake/learn-cmake-in-30-min/index.md` 缺失的构建耗时图按正文实际内容重绘，不编造数据或删除引用；Ryzentosh 文章缺失图片同样处理；所有失效站内 `/post/...` 链接改到 `/p/.../`，所有相对图片改 `/images/...`。
- batch agent 完成返回：批次 N、修改/新增文件清单、每篇正文图数量、检查命令结果、未能确定的问题；不提交。

- [ ] **Step 1: 写全局验收测试（先红）**
  `tests/test_content_acceptance.py`：
  - 遍历 `content/post/**/*.md` 断言 `lint_post(p) == []` 且总数 90；
  - 断言每篇 `images[0]` 路径唯一、文件存在、Pillow 确认为 1600×900 WebP；
  - 断言 `static/images/covers/` 与 `tools/illustrations/svg/covers/` 恰好包含 90 个 `post_key` 对应文件；
  - 断言正文至少 6 篇含 `static/images/posts/` 引用？不强制数量，只要求任何引用已在 lint 验证存在；正文不含 `$...$` 公式（用正则排除代码/货币需谨慎，可检查 front matter 无 `math` 且正文无 `\(` 外的 `$[^$\n]+$` 公式，若误报改成人工 reviewer 检查并在测试只查无 `math:`）。

- [ ] **Step 2: 运行并确认失败**：`python3 -m unittest tests.test_content_acceptance -v`（应因 Stack 字段/缺 description/缺封面失败）。

- [ ] **Step 3: 写 `tools/batch_prompt.md`**，内容覆盖上述 Interfaces；运行 `python3 tools/batch_manifest.py --check` 确认批次可用。

- [ ] **Step 4: 分两波并行派发 8 个 subagent**
  - 用 OpenCode `subagent` 工具、`agent: "general"`、不使用特殊 model；第一批并行 4 个（batch 0–3），每个 prompt 为：`Read tools/batch_prompt.md and execute batch N exactly. Do not run git. Report changed files and check results.` 等 4 个返回并收集结果。
  - 对失败/不完整的批次用同一 session 追问修复；每批运行 `python3 tools/content_lint.py --batch N` 和 `python3 tools/illustrations/contact_sheet.py --batch N --out /tmp/opencode/oink-batch-N.jpg`，主 agent 查看关键异常后进入下一波。
  - 第二批并行 4 个（batch 4–7），同样等待/检查/追问。子 agent 之间批次互斥，均不提交，主 agent 不并发运行 Hugo 写入同一 `resources/`。

- [ ] **Step 5: 全量验收**
  - `python3 tools/content_lint.py` 为 0 输出；
  - `python3 -m unittest tests.test_content_acceptance -v` 通过；
  - 重新生成 8 张 contact sheet 到 `/tmp/opencode/oink-batch-{0..7}.jpg`，读取抽检确认无红底占位、无缺失。
  - 若文章改动触发旧 `layouts/` 中 callout 不再需要，先不删（Task 7 统一清理）。

- [ ] **Step 6: 提交**：`git add content/post static/images tools/illustrations/svg tests/test_content_acceptance.py tools/batch_prompt.md`（不要 add 临时 contact sheet）并 `git commit -m "feat: rewrite posts for OINK and add article illustrations"`。

---

### Task 6: 独立 batch review 与修正

**Files:**
- 仅按 findings 修改：`content/post/**`、`static/images/**`、`tools/illustrations/svg/**`（必要时修正测试/工具）

**Interfaces:**
- 无新公开接口；复用 `content_lint.py`、contact sheet、`tests/test_content_acceptance.py`。

- [ ] **Step 1: 派发 4 个并行 reviewer 子 agent**
  每个负责 2 个 batch（0+1、2+3、4+5、6+7）。Prompt 要求：读取 spec、`git diff HEAD~1 -- <本批文章>`、每篇正文与 `tools/illustrations/svg/...` 和 `/tmp/opencode/oink-batch-N.jpg`；逐批报告：1) 配图是否贴合主题、是否有文字重叠/缺字/溢出/事实错误/风格与暖纸色不一致；2) front matter/description/categories/tags/links/code fences 是否规范；3) 是否删改正文技术结论或大段丢失；按严重程度列 `file:line` 与建议；只读不改不 git。

- [ ] **Step 2: 主 agent 修复**
  - 小问题直接修正文章/SVG 并重新 `render.py`、`contact_sheet.py`；系统性问题通过该 reviewer 的 session 追问或回到对应 batch agent session。
  - 每处修复后运行 `python3 tools/content_lint.py`、`python3 -m unittest tests.test_content_acceptance tests.test_brand_home tests.test_routes -v`，重新生成受影响 contact sheet。

- [ ] **Step 3: 提交**：`git add content/post static/images tools/illustrations/svg tests tools && git commit -m "fix: address batch review findings"`（无变更则跳过）。

---

### Task 7: URL/静态资源清理、CI 与 README

**Files:**
- Create: `tests/fixtures/live-sitemap-2026-12-25.xml`, `tests/test_urls.py`, `tests/test_ci_docs.py`
- Modify: `hugo.yaml`（如需补 aliases 配置）、`.github/workflows/deploy.yml`、`README.md`、按需 `content/**/_index.md`
- Delete: `layouts/shortcodes/callout.html` 及空 `layouts/`、`static/images/covers/` 中不属 90 个 `post_key` 的旧文件、`static/images/**` 中确认零引用的死文件

**Interfaces:**
- 基线 fixture：把本次审核抓取的 `https://techinsight.pages.dev/sitemap.xml` 快照保存为 `tests/fixtures/live-sitemap-2026-12-25.xml`（250 条 URL，含 88 个 `/p/`、26 分类、130 标签及 `/`、`/post/`、`/categories/`、`/tags/`、`/archives/`、`/page/`、`/links/`、`/search/`）。
- `tests/test_urls.py`：
  - 将基线 URL 解码为 path 集合；所有 88 个 `/p/.../` 必须在 `public` 有 `index.html`；当前构建的 `/p/*/` 集合与基线 `/p/` 集合相等（不增不减，标题保持）；2 篇草稿不在 `public`；
  - `/`、`/post/`、`/categories/`、`/tags/`、`/index.xml`、`/sitemap.xml`、`/robots.txt` 存在；
  - `/archives/`→`/post/`，`/links/`、`/page/`→`/`，`/search/` 为跳转或 OINK 搜索页，`/categories/example-category/`→`/categories/`，所有跳转目标在 `public` 存在且不是另一个跳转（无链式）；`static/_redirects` 含所有对应 301；
  - 基线中的所有 taxonomy（`/categories/<x>/`、`/tags/<x>/`）路径若不存在，必须有跳转或记录在 `tests/fixtures/removed_taxonomy_redirects.txt` 并经 `static/_redirects` 301 覆盖；不得有未处理丢链。
  - 遍历 `public/**/*.html` 的内链/图：站内链接指向文件存在；所有图片 `src` 指向 `public` 存在文件；无 `/static/`、无 `src="/post/`（除合法 `/post/`）。
  - `static/images/**` 下每个文件至少在任一 `content/post/**` 或 `public/**/*.html` 中被 `/images/...` 引用（favicon 等根级 static 除外），且 `static/images/covers/*.webp` 文件名集合恰好等于 90 个 `post_key`。
- `tests/test_ci_docs.py`：
  - `yaml.safe_load(.github/workflows/deploy.yml)`；build step 的 `run` 含 `--cleanDestinationDir --gc --minify --environment production --printPathWarnings`；Go 用 `go-version-file: go.mod`；Hugo action `hugo-version: latest`；部署 step 仅在 `github.event_name == 'push' && github.ref == 'refs/heads/master'`；`.github/workflows/update-theme.yml` 不存在；不使用 `--panicOnWarning`。
  - README 含实际验证的 `hugo version`、本地构建与测试命令（`python3 -m unittest discover -s tests -v`）、OINK 写作 front matter 与配图流程、Cloudflare Pages 可能需要用户调整构建命令/Hugo 版本的说明；不包含旧 Stack 教程或 `image.py` 指令。
- `static/_redirects` 同时包含任何被合并/消失旧 taxonomy URL 的 301（`/old/ /new/ 301`）。

- [ ] **Step 1: 写失败测试**：`tests/test_urls.py`、`tests/test_ci_docs.py`。

- [ ] **Step 2: 运行确认失败**：`python3 -m unittest tests.test_urls tests.test_ci_docs -v`。

- [ ] **Step 3: 实现**
  - 删除 `layouts/shortcodes/callout.html` 和空目录，确保无 `layouts/`；
  - 生成/保存基线 sitemap fixture；跑一次 `build_site()` 对照基线，为所有缺失旧路径补 Hugo alias 与 `static/_redirects`；合并 taxonomy 的旧路径按 `tests/fixtures/removed_taxonomy_redirects.txt` 记录并添加 301；确保不链式；
  - 写临时 Python 扫描静态引用，删除 `static/images/covers` 旧 non-post_key 文件与完全未引用旧图（被正文引用的历史截图保留），重新跑测试；
  - 更新 `.github/workflows/deploy.yml` 按 Interfaces（保留 push/PR 触发、缓存可简化、权限初始化配置正确；PR 仅 build，push master 才 deploy）；删除 `update-theme.yml` 若 Task 1 已删则确认；
  - 更新 `README.md`，采用 OINK 主题说明、写作规范、构建/测试/配图命令与部署注意。

- [ ] **Step 4: 验证并提交**：`python3 -m unittest tests.test_urls tests.test_ci_docs -v` 通过；`git add -A`（排除 `.omc/`）并 `git commit -m "chore: complete OINK routes, static cleanup, CI, and docs"`。

---

### Task 8: 全量验收与交付记录

**Files:**
- 不改代码，除非发现缺陷则按 TDD 修复；不写 `public/`/临时文件进 Git。

- [ ] **Step 1: 全量自动化**
  - `go mod tidy` 后 `git diff --exit-code go.mod go.sum`（若变化提交）。
  - `python3 tools/batch_manifest.py --check && python3 tools/content_lint.py`
  - `python3 -m unittest discover -s tests -v`
  - `hugo --cleanDestinationDir --gc --minify --environment production --printPathWarnings` 零 WARN/ERROR；检查 `public/p/` 88 篇、草稿缺席；
  - `hugo --buildDrafts --cleanDestinationDir --gc --destination /tmp/opencode/techinsight-drafts --printPathWarnings`，确认 2 篇草稿输出存在、封面有效。

- [ ] **Step 2: 人工/视觉检查**
  - 用实际浏览器打开本地 `hugo server` 或构建结果抽查桌面/移动、浅色/深色：首页、文章带 banner、分类/标签、搜索弹窗、归档跳转、404；确认导航栏/侧栏/页脚只显示文字站名，无默认 logo。
  - 查看 8 张最终 contact sheets 并抽读至少 10 篇正文（含 2 篇草稿）确认内容未大段丢失、新正文图与文字衔接。
  - 核对 `git status` 只剩预期文件且 `.omc/` 未跟踪；检查 `.omc/` 未被改动。

- [ ] **Step 3: 记录结果并提交**
  - 若上两步有修复，重复相关验证后 `git commit -m "fix: final OINK verification findings"`；否则无需空提交。
  - 汇报：分支与最新 commit、测试/构建输出摘要、实际 Hugo/Go/rsvg/Pillow 版本、封面/正文图数量、内容修复统计、基线 URL 与变化/跳转清单、未完成/需用户操作项（Cloudflare Pages 构建设置、合并/部署确认、未纳入的 SEO 独立调研）。

---

## Self-Review（写计划时已自查）

- **Spec coverage:** 主题/配置/语言/品牌/去 logo/无 About、内容 6 类修复、配图 90 封面+按需正文图、旧 URL 与跳转、CI/README、构建/内容/图片/品牌/CI 验收均映射到 Task 1–8；设计中的 SEO 不纳入范围，仅在交付提醒独立事项。
- **接口一致性:** `build_site`、`lint_post`、`post_key`、`svg_to_webp`、`make_contact_sheet` 的名称/参数在测试、工具和任务间一致；图片 slug 明确为源 `post_key`，不改变 Hugo URL slug。
- **批次互斥:** batch manifest 覆盖 90 篇且无重叠；子 agent 不写共享文件/不 git；contact sheet 和 lint CLI 可按批次调用。
- **Review Focus 对应测试:** 旧 URL→`tests/test_urls.py`；taxonomy/跳转→`tests/test_urls.py`；logo→`tests/test_brand_home.py`；配图人工 review+尺寸/内容测试；链接/语法→`content_lint.py` + URL/HTML 检查。
