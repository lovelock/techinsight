# TechInsight 文章写作指引

本文档适用于在本仓库新增或修改文章的工作。站点的结构性要求以 `README.md`、`tools/taxonomy.yaml` 和 `tools/content_lint.py` 为准。发现文档示例与校验器不一致时，先遵循实际校验规则，并同步修正文档。

## 文章位置和文件名

- 文章放在 `content/post/<分类>/` 下。优先使用已有分类目录，避免为单篇文章随意新增目录。
- 普通文章使用 Markdown 文件，例如 `content/post/linux/electron-wayland-polaris-mesa-regression.md`。需要随文章保存图片等资源时，使用包含 `index.md` 的 leaf bundle。
- 文件名使用简短、稳定的小写英文 kebab-case。文件名 stem 是 `post-key`，决定封面文件名。
- 文章发布前确认它不是草稿。未准备公开的内容明确设置 `draft: true`。

## Front matter

新增文章使用以下字段。所有字段均在 `tools/content_lint.py` 的允许列表内。

```yaml
---
title: "文章标题"
date: 2026-12-29T22:15:00+08:00
lastmod: 2026-12-29T22:15:00+08:00
description: "用一两句话说明文章讨论的问题、处理方式和结果。"
categories: ["Linux"]
tags: ["Linux", "Electron", "Wayland"]
images:
  - /images/covers/post-key.webp
draft: false
---
```

- `title` 使用清楚、具体的中文标题。正文不重复添加一级标题，页面模板会展示 front matter 标题。
- `date` 使用带时区的 ISO 时间戳，按 `Asia/Shanghai` 记录。只有内容实质更新时才改 `lastmod`。
- `description` 概括读者问题和文章结论，不写空泛宣传语。
- 每篇文章设置一个规范分类和 2–5 个相关标签。只使用 `tools/taxonomy.yaml` 中列出的分类和标签，分类名与标签别名按该文件统一。
- `images[0]` 必须是 `/images/covers/<post-key>.webp`。
- 不添加 lint 未允许的 front matter 字段。确有新需求时，先调整内容 schema、校验器及其测试。

## 正文组织

根据主题选用必要的小节，不为凑结构增加空泛段落。故障排查文章可依次说明症状、环境、证据、根因、处理过程、验证结果和限制。教程文章应给出适用条件、操作步骤、预期结果，以及失败时如何判断。概念文章先给结论，再解释背景和细节。

写作时遵循以下要求：

- 把亲自观察、命令输出支持的事实，与推断和上游资料分开说明。注明适用的硬件、软件版本和测试条件。
- 命令和配置使用带语言标记的代码围栏。确保围栏成对，不省略运行所需的上下文。
- 外部事实或上游问题使用直接来源链接。引用只摘录理解结论所需的短句，其余内容用自己的话归纳。
- 站内文章链接使用 `/p/<slug>/`。站内图片使用以 `/images/` 开头的绝对路径。
- 不在正文使用一级标题，不添加 `<!--more-->`、Hugo shortcode 或相对路径链接。内容校验器会拒绝这些形式。
- 结论与实际验证相符。单机测试说明本机测试结果，不扩写成所有硬件或版本均已解决。

## 封面与插图

每篇正式文章需要一张主题明确的封面。项目采用暖纸色、扁平技术插画风格，优先使用清晰的技术对象、流程或状态变化，不把大量小字塞进封面。

1. 创建封面 SVG 源文件 `tools/illustrations/svg/covers/<post-key>.svg`。画布为 1600×900，并复用现有封面的调色板和排版方式。
2. 渲染封面：

   ```bash
   python3 tools/illustrations/render.py \
     tools/illustrations/svg/covers/<post-key>.svg \
     static/images/covers/<post-key>.webp
   ```

3. 将 `images` 指向对应的 `/images/covers/<post-key>.webp`。渲染工具会检查 WebP 尺寸与体积。
4. 只在图片能说明结构、流程、对比或界面状态时添加正文插图。SVG 源放在 `tools/illustrations/svg/posts/<post-key>/`，生成 WebP 放在 `static/images/posts/<post-key>/`。
5. 检查 SVG 和生成图片的可读性、文字换行、元素对齐和移动端缩放效果。每个源图和生成图只保留真实需要的文件。

## 完成前检查

在仓库根目录运行：

```bash
python3 tools/content_lint.py
python3 tools/batch_manifest.py --check
hugo --cleanDestinationDir --gc --minify --environment production --printPathWarnings
```

提交前运行完整测试：

```bash
python3 -m unittest discover -s tests -v
```

确认新文章出现在生成结果中。生产构建不会发布 `draft: true` 的文章。检查 `git status --short`，只保留本次文章所需的 Markdown、SVG 和图片文件。不要在未获明确授权时推送或部署站点。
