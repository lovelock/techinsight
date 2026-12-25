# Tech In Sight

个人技术博客，基于 [OINK](https://github.com/pgsty/oink) 主题与 Hugo 构建，站点地址为 <https://techinsight.pages.dev/>。内容以 Java、Linux、Rust、Go、AI 和工程实践为主，同时保留迁移前文章的历史 URL。

## 本地环境

已在本仓库验证的工具链：

- **Hugo**：`hugo v0.173.1`（`linux/amd64`；CI 通过 `peaceiris/actions-hugo` 安装最新版并启用 `extended: true`）
- **Go**：`go1.27.4 linux/amd64`（版本由 `go.mod` 约束）
- **Python**：Python 3.14（仅用于内容检查与插图脚本，依赖 Pillow、PyYAML）
- **SVG 渲染**：`rsvg-convert`（`librsvg`）

主题通过 Hugo Module 引入，`go.mod` / `go.sum` 固定了 `github.com/pgsty/oink` 版本。首次构建前确认 Go 与 Hugo 均在 `PATH` 中，Hugo 会自动下载模块依赖。

## 构建、预览与检查

生产构建（与 CI 相同，输出到 `public/`）：

```bash
hugo --cleanDestinationDir --gc --minify --environment production --printPathWarnings
```

说明：

- `--cleanDestinationDir` 清理旧产物，避免历史页面残留；
- `--gc` 清理 Hugo 未使用的缓存资源；
- `--minify` 压缩 HTML / XML / CSS / JS；
- `--environment production` 使用生产环境配置；
- `--printPathWarnings` 发现重复或异常路径时给出提示，但不会把警告升级为构建失败（没有使用 `--panicOnWarning`）。
- 预览草稿可追加 `--buildDrafts`；本地开发使用 `hugo server`（可加 `-D` 预览 `draft: true` 内容）。

完整验证命令：

```bash
python3 -m unittest discover -s tests -v
```

测试会分别执行生产构建与草稿构建，检查历史 URL、内部链接与图片引用、分类/标签重定向、CI 配置以及 README 约定。仅检查路由与文档时可运行：

```bash
python3 -m unittest tests.test_urls tests.test_ci_docs -v
```

## 文章与 Front Matter

文章放在 `content/post/` 下，可以是单个 Markdown 文件，也可以是包含 `index.md` 的目录（leaf bundle）。生产环境只输出非草稿文章。

常用 front matter 字段（`tools/content_lint.py` 允许的字段）：

```yaml
---
title: "文章标题"
slug: "自定义-url-slug"
description: "文章摘要"
date: 2024-08-16T16:37:37+08:00
lastmod: 2024-08-20T10:00:00+08:00
categories: ["Java"]
tags: ["Java", "并发"]
images:
  - /images/covers/your-post-key.webp
draft: false
---
```

- `title`、`date`、`description` 为推荐字段；
- `categories` 与 `tags` 的首字母/大小写别名由 `tools/taxonomy.yaml` 统一，最终生成 `/categories/.../` 与 `/tags/.../`；
- `images` 用于封面和分享图，封面固定输出为 `static/images/covers/<post-key>.webp`（1600×900、不超过 150 KB）；
- `draft: true` 的文章只会在草稿构建中出现，不会进入生产站点、RSS 或 sitemap；
- 默认文章 URL 由文件名/标题生成；需要保留历史链接时使用 `slug`（例如标题中的 `/` 会变成 `-`，可通过 `slug: "forkjoinpool-recursiveaction/recursivetask实例解析"` 固定为旧路径）；
- 正文内图片放在 `static/images/posts/<post-key>/`，使用 `/images/posts/...` 绝对路径引用；站内链接使用 `/p/<slug>/` 形式。

内容检查：

```bash
python3 tools/content_lint.py
python3 tools/content_lint.py --batch 1
python3 tools/batch_manifest.py --check
```

`tools/content_lint.py` 会校验 front matter、分类与标签、正文结构、草稿状态、封面尺寸/大小以及图片和站内链接是否存在引用。`tools/batch_manifest.py --check` 校验 `tools/content_batches.json` 是否与文章集合一致。

## 插图工作流

每篇文章的封面与正文插图采用同一套 SVG 源文件，放在 `tools/illustrations/svg/` 下：封面源文件位于 `tools/illustrations/svg/covers/<post-key>.svg`，正文插图源文件位于 `tools/illustrations/svg/posts/<post-key>/<name>.svg`。修改或新增 SVG 后按以下步骤生成图片：

1. 渲染 SVG 为符合尺寸和体积限制的 WebP：

```bash
# 封面：tools/illustrations/svg/covers/<post-key>.svg -> static/images/covers/<post-key>.webp
python3 tools/illustrations/render.py \
  tools/illustrations/svg/covers/<post-key>.svg \
  static/images/covers/<post-key>.webp

# 正文插图：tools/illustrations/svg/posts/<post-key>/<name>.svg -> static/images/posts/<post-key>/<name>.webp
python3 tools/illustrations/render.py \
  tools/illustrations/svg/posts/<post-key>/<name>.svg \
  static/images/posts/<post-key>/<name>.webp
```

`tools/illustrations/render.py` 默认渲染为 1600×900、WebP 体积不超过 150 KB，并自动在质量档位间选择能通过限制的最高质量；可用 `--width`、`--height`、`--max-kb` 覆盖。

2. 使用接触表检查同一批图片的视觉效果与占位状态（脚本固定输出 JPEG，请使用 `.jpg` 后缀）：

```bash
python3 tools/illustrations/contact_sheet.py --batch 1 --out /tmp/opencode/batch-01.jpg
```

3. 校验并运行全量测试：

```bash
python3 tools/content_lint.py
python3 -m unittest discover -s tests -v
```

`static/images/covers/` 中每个文件必须与一篇文章的 `post-key` 对应；历史正文图片保留在 `static/images/posts/` 下，删除或重命名前先确认没有文章仍引用它。

## 路由与重定向

- 旧分类/标签合并到当前 canonical 路径。Hugo 生成的 HTML 别名（例如 `/archives/index.html`）通过 meta refresh 与 canonical 链接做客户端跳转，并非 HTTP 301；只有 `static/_redirects` 声明 301 重定向。GitHub Pages 直接提供别名 HTML，因此这些旧 URL 是客户端跳转；支持 `_redirects` 的主机（如 Cloudflare Pages）会返回真正的 301。
- 缺失的旧分类/标签映射记录在 `tests/fixtures/removed_taxonomy_redirects.txt`，基线 URL 来自 `tests/fixtures/live-sitemap-2026-12-25.xml`。
- `/archives/`、`/links/`、`/page/`、`/search/` 等旧入口保留重定向；`/post/`、`/categories/`、`/tags/`、`/index.xml`、`/sitemap.xml` 为站点基础路由。

## CI 与部署

`.github/workflows/deploy.yml` 会在 `push` 到 `master` 与指向 `master` 的 `pull_request` 上运行：使用 `go.mod` 安装 Go、安装最新 Hugo（extended），执行上面的生产构建命令。只有 `push` 且分支为 `master` 时才会发布 `public/` 到 `gh-pages`；Pull Request 只构建验证，不部署。工作流不会对路径警告启用失败策略。

### Cloudflare Pages 运维提示

仓库内没有保存 Cloudflare Pages 控制台的构建配置。若由 Cloudflare Pages 直接连接 Git 构建，请在控制台确认以下设置：

- **构建命令**：`hugo --cleanDestinationDir --gc --minify --environment production --printPathWarnings`（不要添加 `--buildDrafts` 或 `--panicOnWarning`）
- **输出目录**：`public`
- **Hugo 版本**：设置 `HUGO_VERSION=0.173.1` 或与 CI 一致的最新版本；确保构建环境使用与 `go.mod` 一致的 Go 版本以解析 Hugo Modules
- 项目设置中的 `_redirects` 会随静态产物一起生效；上线前请在 Pages 部署日志中确认旧 URL 返回 301，且新文章可从 `/p/<slug>/` 访问

如果站点仍由 GitHub Actions 发布到 `gh-pages`，则只需要在 Cloudflare Pages 中保持对应的托管配置；调整控制台设置属于运维操作，不在代码仓库中自动完成。
