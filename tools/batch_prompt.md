# Task 5 批次文章整理与配图执行说明

你是 Task 5 的一个批次执行 subagent。请先读：

- 设计规范：`docs/superpowers/specs/2026-12-25-oink-blog-rewrite-design.md`（重点是「二、内容规则」和「三、配图规则」）
- 分类与标签：`tools/taxonomy.yaml`
- 批次清单：`tools/content_batches.json`
- 本文档：`tools/batch_prompt.md`

批次编号 N 由主 agent 在派发时给出（0–7）。先用下面的命令打印本批文章的相对路径：

```sh
python3 -c 'import json,sys; d=json.load(open("tools/content_batches.json")); b=d["batches"][int(sys.argv[1])]; print("batch", b["id"]); print("\n".join(b["posts"]))' N
```

其中 `posts` 里的路径均为仓库内相对路径。**只处理本批 `posts` 中列出的文章**，不要处理其他批次的文章。

## 一、严格边界

允许创建/修改的文件仅限：

- 本批 `posts` 中的文章 Markdown 文件
- 这些文章对应的 `static/images/covers/<post_key>.webp`
- 这些文章的新正文配图：`static/images/posts/<post_key>/*.webp`；以及为修复相对路径而复制到 `static/images/posts/<post_key>/` 的既有历史截图（保留原格式即可）
- 这些文章对应的 SVG 源文件：`tools/illustrations/svg/covers/<post_key>.svg`，以及 `tools/illustrations/svg/posts/<post_key>/*.svg`
- 仅当本批包含 `content/post/hugo/callouts-in-hugo.md` 时，可修改 `hugo/callouts-in-hugo.md`

禁止：

- 修改其他批次文章、`tools/` 下的共享脚本/清单、`tests/`、站点配置和布局、主题模板
- 运行 Hugo 构建或改动 `resources/`（主 agent 统一处理构建验证）
- 执行任何 `git add` / `git commit` / `git checkout` 等 git 命令；不要 stage 任何文件
- 触碰 `.omc/`、`.superpowers/`
- 删除已有文件（包括旧 page bundle 中的图片；需要时复制到 `static/images/posts/<post_key>/`，原文件保留，后续清理阶段处理）

如果某篇文章的文件名是 `index.md`（page bundle），其 `<post_key>` 是**所在目录名**；否则 `<post_key>` 是文件名去掉 `.md` 后的 stem。

## 二、逐篇整理内容

逐篇通读全文后再编辑，确保描述、分类、标签和配图都基于文章实际内容。**保留原文技术内容、代码、原有 date/title/slug/lastmod 和 draft 状态**，不要借整理之名重写文章或删减正文观点。

### 1. Front matter 规范化

目标只保留 OINK 需要的 YAML 字段：

```yaml
---
title: "<保持原标题不变>"
date: <保持原 date 值/格式不变>
description: "<40–80 个汉字的准确摘要>"
categories: ["<from taxonomy>"]
tags: ["<canonical>", "<canonical>"]
images:
  - /images/covers/<post_key>.webp
draft: true   # 仅在原文 draft: true 时保留；draft: false 请删除该字段
lastmod: ...  # 原文有则保留原值
slug: ...     # 原文有则保留原值
---
```

规则：

- **删除所有 Stack 遗留字段**：`image`、`hidden`、`comments`、`license`、`math`，以及其他不属于上述白名单的字段（如 `toc`、`author` 等由 linter 报出的 forbidden field）。
- Front matter 必须从文件第一行 `---` 开始，不能有前置空行。
- `date`、`lastmod`、`slug` 原样保留；不要改时区或格式。`title` 保持原值（中文、冒号等如需要请正确 YAML 引号转义）。
- 原 `draft: true` 的文章必须保留 `draft: true`；原 `draft: false` 或未写 draft 的，不写 `draft` 字段。
- `description`：**40–80 个汉字**，写 1–2 句事实性摘要，准确概括全文解决的问题/结论；不要空泛营销语、不要关键词堆砌、不要直接复制标题。linter 的硬容差是 30–120 字符，但作者目标以 40–80 汉字为准。原 description 若质量差或为空，请重写。
- `categories`：至少 1 个、最多 3 个相关分类，必须严格使用 `tools/taxonomy.yaml` 中 `categories.allowed` 的规范写法（example：`java` → `Java`、`springboot` → `Spring Boot`、`rust` → `Rust`、`macos`/`ryzentosh` → `macOS` 等，按 taxonomy 的 aliases 归一化）。不要乱加不相关分类。
- `tags`：2–5 个唯一且相关的标签，必须使用规范大小写。常见归一化（以 taxonomy aliases 为准）：`cmake`→`CMake`、`flink`→`Flink`、`git`→`Git`、`go`/`golang`→`Go`、`hugo`→`Hugo`、`java`→`Java`、`linux`→`Linux`、`macos`→`macOS`、`python`→`Python`、`rust`→`Rust`、`ryzentosh`→`macOS`、`springboot`→`Spring Boot`、`vscode`→`VS Code`、`windows`→`Windows`。删除重复标签；不要为了凑数加无关标签。
- `images`：第一个元素**必须**是 `/images/covers/<post_key>.webp`。正文配图通过 Markdown 正文引用，不要塞进 `images` 列表。通常 `images` 只保留封面这一项。
- 删除全部 `<!--more-->` 标记。

### 2. 正文必须修复项

以下是审计中已定位的问题；每篇仍需以实际文件为准核对：

- **删除正文重复 H1**（只保留 front matter 的 `title`，正文任何位置不能有 ATX `# ` H1；代码围栏内的 shell 注释等不算标题，不要动）：
  - `content/post/git/git-revert.md`（约第 14 行）
  - `content/post/llm/handwritten-agent-article.md`（约第 26 行）
  - `content/post/llm/llm-based-development.md`（约第 19 行）
- **删除 front matter 前导空行**：`content/post/macos/windows-sucks.md`。
- **修复代码围栏**：
  - 所有 fenced code block 的开头围栏必须带语言标记（不确定就写 `text`，常见 `bash`、`java`、`go`、`python`、`yaml`、`toml`、`json`、`html`、`sql`、`text`）。
  - `content/post/java/dynamic-proxy-vs-cglib.md` 的围栏配对/语言有误（约第 41/60、64/108、114/145、165/221 行，第 230 行的最后一个围栏未闭合），请实际阅读代码块，正确补齐闭合围栏和语言标记。
  - 修复 linter 报出的所有 fence / heading 空行 / 格式问题；不要误改代码块内部文本。
- **Callout 改为 OINK 语法**：
  - 移除 Stack 的 `{{< callout ... >}}` / `{{< /callout >}}` 形式的短代码，改成 GitHub 风格引用块：
    ```markdown
    > [!NOTE]
    > 正文内容……
    ```
  - 支持类型：`[!NOTE]`、`[!TIP]`、`[!IMPORTANT]`、`[!WARNING]`、`[!CAUTION]`、`[!QUESTION]`；可在类型后同行为可选标题（如 `> [!NOTE] 说明`）。多段内容每行前加 `>`，与上下文空行分隔。
  - 具体位置：
    - `content/post/cmake/learn-cmake-in-30-min/index.md`（约第 67–68、80–81、153–154、215–216 行；保留原 callout 标题和正文，保留已有 `> [!QUESTION]` 风格）。
    - `content/post/rust/rust_async_details/index.md`（约第 29–33 行，draft 文章也要修）。
    - `content/post/hugo/callouts-in-hugo.md`：这是介绍 callout 写法的教程，必须改写正文说明和全部示例，使其讲解/展示 OINK 的 `> [!NOTE]` Markdown 引用块语法，而不是 Stack 的 shortcode 或渲染实现；不能残留任何 `{{<` / `{{%` 示例，也不要声称 OINK 依赖 Stack shortcode。
- **短代码/视频嵌入**：
  - 正文中（包括代码示例）不允许出现任何 `{{<` 或 `{{%`，linter 会拒绝。
  - `content/post/php/curl-with-large-response-oom-fix.md`（约第 24 行）的 `{{< bilibili ... >}}` 改为标准响应式 HTML `<iframe>` 嵌入（例如包在 `<div class="video-container">` 或直接 `<iframe src="https://player.bilibili.com/player.html?aid=1302993488&bvid=BV1DM4m1Q71a&cid=1499653065&p=1" ...></iframe>`，使用 `https://` URL、允许全屏、合理宽高/响应式）。
  - `content/post/hugo/embed-video-in-hugo.md`：把介绍 Stack bilibili shortcode 的示例/讲解改为 OINK 兼容的标准 HTML iframe 嵌入方式与简短样式说明；代码块内也不能出现 `{{<` / `{{%`（可在代码块中说明旧 shortcode 不再使用时避免写出会匹配的字面 `{{<` 字符，或直接删除旧 shortcode 示例）。保留其他有效嵌入教学内容。
- **修复链接**：
  - 站内链接必须使用 `/p/<slug>/`；禁止 `/post/...`，不能有未解析的相对链接（`../xxx`、`./xxx`）。
  - 目标 slug：优先使用目标文章 front matter 的 `slug:`；否则用 Hugo 的 URL 化 title（中文保留、标点去除等）。linter 会校验 `/p/.../` 目标存在且不是草稿（源文章为草稿时目标可为草稿）。
  - 已定位问题：
    - `content/post/java/history-of-log-for-java.md`（约第 180 行）`/post/java/set-log-level-of-spymemcached` → `/p/配置spymemcached的日志级别/`。
    - `content/post/java/what-is-jar.md`（约第 161 行）`/post/springboot-chapter-01`：现有语料中**没有**明确对应的 `springboot-chapter-01` 目标文章；不要保留失效链接。若能在语料中找到真正对应的文章则改为其 `/p/<slug>/`，否则将链接改为纯文本（保留文字和上下文，不编造新 URL）。
    - `content/post/go/vscode-go-part-1.md`（约第 60 行）`../Go语言的类型选择` → `/p/go语言的类型选择/`。
    - `content/post/python/create-a-complete-python-env.md`（约第 117 行）`../可执行文件启动慢的原因分析` → `/p/可执行文件启动慢的原因分析/`。
    - `content/post/python/create-a-simple-package.md`（约第 121 行）`../pip安装的包在哪里` → `/p/pip安装的包在哪里/`。
    - `content/post/python/shiv-cookbook.md`（约第 183 行）`../shiv解决了什么问题` → `/p/shiv解决了什么问题/`。
  - 其他文章请运行 linter 后逐项修复所有报错链接；不要为了过 lint 随意删掉有价值的站内链接（优先修正目标）。
- **修复图片引用**：
  - 所有图片路径必须从 `/images/...` 开始且对应文件存在。禁止 `/static/images/...`、相对路径 `./images/...`、`../images/...`。
  - 已有站内文件，直接改规范路径：
    - `content/post/linux/mimic-macos-keybindings-in-linux.md` `/static/images/vscode-vim-clipboard.png` → `/images/vscode-vim-clipboard.png`
    - `content/post/python/jupyter-matplotlib-chinese-font.md` `./images/matplotlib-chinese-font.png` → `/images/matplotlib-chinese-font.png`
    - `content/post/rust/criterion-for-benchmarks.md` `../images/rust/...` → `/images/rust/...`（对应文件在 `static/images/rust/`）
  - page bundle 相对图：复制已有截图到 `static/images/posts/<post_key>/<原文件名>`（保留原格式，不要改历史截图），正文改为 `/images/posts/<post_key>/<原文件名>`：
    - `content/post/macos/disable-iterm2-new-disgusting-feature/index.md`（`no-click.png`、`on-click.png`、`shit.png`、`the-root-of-the-shit.png` 等被引用图）
    - `content/post/rust/rust_async_details/index.md`（`mutable_and_imutable_borrows.png`）
  - 缺失图需要**新生成准确示意图**（见下文配图规则，生成 SVG + WebP 到 `static/images/posts/<post_key>/` 并引用 `/images/posts/<post_key>/...webp`）：
    - `content/post/cmake/cmake-with-ninja.md`（约第 42–43 行）：缺失 `/images/CMake-with-Ninja-build-time.png` 和 `/images/CMake-with-Unix-Makefiles-build-time.png`。原文结论是简单项目中差异很小、大型 C 项目差异明显；按原文语义画概念对比示意图，**不得编造具体实测数值/图表数据**，用定性概念示意即可；两张图可替换为清晰的概念配图并更新链接/alt。
    - `content/post/macos/ryzentosh.md`（约第 98 行）：缺失相对引用 `image-20200321191930513.png`；按上下文内容生成准确的系统/配置概念示意图（或删除失效图片引用仅当其并非关键内容；优先重绘并放到 `/images/posts/ryzentosh/...webp`）。同样不要虚构截图细节或数据。
- **数学公式**：
  - front matter 不允许 `math` 字段。
  - 正文不要使用 `$...$` 行内数学公式；OINK 的 MathJax 语法是行内 `\(...\)`、块级 `$$...$$`。
  - 原 `math: true` 文章里的大部分 `$` 是货币或代码，不要误改；只有确实是公式的地方才改为 `\(...\)` / `$$...$$`。代码块和行内代码内保持原样。
- 修复 linter 报告的其他所有问题（例如标题前后空行、fenced code 语言等），直到本批 lint 干净。

## 三、配图规则

### 1. 封面（每篇必须有）

- SVG 源文件：`tools/illustrations/svg/covers/<post_key>.svg`
- 输出图：`static/images/covers/<post_key>.webp`
- 规格：**1600×900 WebP，文件 ≤ 150 KiB**。渲染时严格使用 `--max-kb 150`（见下方命令）。如果质量降到底仍超限，请简化 SVG 元素/pattern/噪点，不要放宽预算。
- 视觉风格：暖纸感扁平技术概念插画（warm-paper flat technical concept illustration），与既有设计规范一致：
  - 配色必须取自 `tools/illustrations/palette.py`：
    - 纸面/背景：`PAPER #FBF8F1`、`BG #F3EEE4`
    - 墨线与结构：`INK #22201B`
    - 主强调：`COPPER #C36D3F`、`COPPER_DEEP #9C5530`、`COPPER_SOFT #F2D9C8`
    - 辅色：`BLUE #3E6F91` / `BLUE_SOFT #D9E5ED`、`SAGE #7D8C6F` / `SAGE_SOFT #E1E7D8`、`MUSTARD #DDAA4A`
  - 构图为 3–6 个**互不重叠**的主题技术概念元素（几何形状、流程/结构/隐喻示意），细墨线描边、少量暖色/冷色平涂，可有纸张纹理（可用 `background_defs()` 中的 dots/hatch/grain pattern 思路，直接手写 SVG defs 亦可）；构图均衡、留白充足，一眼能看出文章主题。
  - 可含少量中文/英文短标签（字体使用 `palette.py` 的 `SANS_FONT`/`MONO_FONT` 字体族，包含 DejaVu/Liberation/Noto CJK 回退；不要依赖在线字体）。标签与图形**不得重叠、截断或超出画布**。
  - 所有图形、线条、文字必须完全位于 `0 0 1600 900` 画布内（留安全边距）；不得复制/拼接带版权的截图或外部图片 URL，不得编造具体数据/指标。每篇封面应有针对性，不能多个主题共用同一张模板图。
- 封面不要只是原文标题大字；用概念示意表达主题更佳，可配简短标签。

### 2. 正文配图（保持克制，0–2 张/篇）

- 只为真正需要图示帮助理解的关键内容生成新图；默认 0 张，最多 2 张/篇。除上节明确要求重绘的缺失图外，不要为凑数生成配图。
- SVG 源文件：`tools/illustrations/svg/posts/<post_key>/<descriptive-slug>.svg`
- 输出图：`static/images/posts/<post_key>/<descriptive-slug>.webp`
- 同一风格与规格：**1600×900 WebP ≤ 150 KiB（`max_kb=150`）**，暖纸扁平技术概念插画、3–6 个互不重叠元素、除标题/图注外尽量少文字、无文字/元素越出画布、不编造数据。
- 正文用标准 Markdown 图片引用并写有意义的 alt：`![图示说明](/images/posts/<post_key>/<descriptive-slug>.webp)`。
- 已有历史截图修复/迁移到 `static/images/posts/...` 时不属于新生成配图，保留原文件内容；报告里单独说明。

### 3. 渲染命令

SVG 写好后用项目渲染器输出 WebP（自动按质量阶梯压缩到 `max_kb` 以内）：

```sh
python3 tools/illustrations/render.py <input.svg> <output.webp> --width 1600 --height 900 --max-kb 150
```

每张图都确认：

- SVG 源文件存在且与生成的 WebP 对应
- 输出为 WebP、1600×900、≤ 150 KiB
- 重新检查 SVG 中全部坐标/text 在画布内，无越界/重叠/截断

## 四、验收自检与联系表（必须执行）

在本批所有文章和配图完成后运行：

```sh
# 1) 本批内容 lint，必须无任何输出且退出码为 0
python3 tools/content_lint.py --batch N

# 2) 生成本批视觉联系表
python3 tools/illustrations/contact_sheet.py --batch N --out /tmp/opencode/oink-batch-N.jpg
```

其中 N 替换为实际批次号。然后：

1. **必须用读图工具打开 `/tmp/opencode/oink-batch-N.jpg` 实际目视检查**所有封面与正文配图缩略图。
2. 检查项：无 MISSING 占位；每张封面主题相关、与同批/其他文章不雷同；配色属于规定 palette；构图 3–6 个主题元素不重叠、不空洞；文字清晰、不重叠、不截断、不超出画布；页面缩略图没有错图/模糊/异常黑块；封面与文章主题匹配。
3. 发现问题就修改 SVG 源文件、重新渲染对应 WebP、必要时重新生成 contact sheet 并再次读图确认，直到干净。
4. 不要以全局 `tests/test_content_acceptance.py` 当前失败为准（其他批次可能还在并行处理）；你只负责本批 lint 干净和联系表检查通过。如你修改了 `hugo/callouts-in-hugo.md`，改完请一并检查其 Markdown 仍然正确。

## 五、批次完成报告格式

完成后在最终回复中按以下结构报告（不要写文件到 `.superpowers/`，由主 agent 汇总）：

```markdown
## Batch N Report

- Posts processed: <完成数>/<本批总数>
- Files changed:
  - content: <文章路径>
  - svg: <新增/更新的 SVG 路径>
  - webp: <生成的封面/正文 WebP 路径>
  - other: <仅当修改了 hugo/callouts-in-hugo.md 时列出>
- Generated body illustrations: <每篇 0–2 张的数量与用途；历史截图迁移/重指向单独列出>
- Verification:
  - `python3 tools/content_lint.py --batch N`: exit 0, no output
  - `/tmp/opencode/oink-batch-N.jpg`: inspected with image reader; 无 MISSING，无越界/重叠/截断，发现问题已修复并复核
- Notable editorial decisions / unresolved issues:
  - <例如 what-is-jar 失效链接如何处理；没有则写 None>
- No git commit/stage performed; shared tools/tests untouched.
```
