---
title: "在 Hugo 中实现 Callout 功能的指南"
description: "介绍在 Hugo 博客文章中使用 OINK 主题支持的 GitHub 风格引用块 Callout，包括提示、警告等类型及常见写法示例。"
date: 2025-01-07T16:50:45+08:00
categories: ["Hugo"]
tags: ["Hugo", "Markdown", "Callout"]
images:
  - /images/covers/callouts-in-hugo.webp
---

在撰写技术文档或个人博客时，常常需要强调某些重要的内容或提示。为了提高内容的可读性和吸引力，我们可以使用 Callout 功能。本文将介绍在 Hugo 的 OINK 主题中，如何用标准的 Markdown 引用块来编写 Callout。

## 什么是 Callout？

Callout 是一种用于突出显示重要信息的设计元素，通常以框的形式呈现，并可以用不同的颜色和样式来区分内容的类型，例如信息、警告和危险等。通过使用 Callout，读者可以更容易地注意到关键信息。

## OINK 中的 Callout 语法

OINK 主题直接支持 GitHub 风格的引用块 Callout 语法，不需要额外安装或编写 shortcode。你只需要在普通的 Markdown 引用块第一行写上类型标记，例如 `[!NOTE]`，主题就会自动渲染出对应的 Callout 样式。

常用的类型有：

- `[!NOTE]`：普通提示或补充说明
- `[!TIP]`：实用技巧或建议
- `[!IMPORTANT]`：需要特别注意的重要信息
- `[!WARNING]`：警告与风险提示
- `[!CAUTION]`：需要谨慎对待的操作
- `[!QUESTION]`：问题或待确认事项

此外还支持 `[!SUCCESS]`、`[!DANGER]`、`[!EXAMPLE]`、`[!QUOTE]` 和 `[!DETAILS]`。

### 基本写法

在引用块的每一行前加上 `>`，并在第一行写入类型标记：

```markdown
> [!NOTE]
> 这是一个信息提示的内容。
```

渲染后，这段内容会显示为一条普通的提示 Callout。

### 带标题的写法

类型标记后面可以在同一行补充一个可选标题：

```markdown
> [!TIP] 写作建议
> 把最关键的结论放在段首，方便读者快速浏览。
```

### 多段内容

如果 Callout 中包含多个段落，每个段落前都要加 `>`，段落之间用单独的 `>` 空行分隔：

```markdown
> [!WARNING]
> 修改配置文件前请先备份原文件。
>
> 如果配置有误，应用可能无法正常启动。
```

### 更多类型示例

```markdown
> [!IMPORTANT]
> 升级依赖前请先阅读变更说明。

> [!CAUTION]
> 以下命令会删除目标目录中的全部文件，请确认路径无误后再执行。

> [!QUESTION]
> 这个参数在新版本中是否已经被废弃？
```

### 注意事项

- 类型标记必须放在引用块的第一行，并且使用大写英文，例如 `[!NOTE]`。
- 每一行正文前都需要保留 `>`，否则该行会脱离 Callout。
- Callout 与上下文之间建议空一行，避免和普通段落粘连。
- 标题是可选项，不写标题时只显示类型对应的样式与正文。

## 结论

OINK 主题通过 Markdown 引用块原生支持 Callout 功能。相比维护自定义 shortcode 和 SCSS 样式，直接使用 `> [!NOTE]` 等语法更加简洁，也方便在任意 Markdown 编辑器中编写和预览。无论是在撰写技术文档、教程还是博客文章，Callout 都是一个非常实用的工具。
