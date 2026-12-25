---
title: "在Hugo中嵌入视频"
description: "介绍如何在 Hugo 文章中通过标准 HTML iframe 嵌入 B 站视频，并利用外层容器样式实现移动端自适应显示。"
date: 2024-04-16T21:50:49+08:00
categories: ["Hugo"]
tags: ["Hugo", "HTML", "iframe"]
images:
  - /images/covers/embed-video-in-hugo.webp
---

仅半年在B站也发了不少视频，想着在博客上也能引用一下，但国内的视频网站嘛，海外的产品支持可能没有那么好。本文将记录如何在 Hugo 文章中用标准的 HTML `iframe` 嵌入并自适应显示 B 站视频。

## 找到要引用的视频地址

这并不是直接点开视频的播放地址，而是要使用嵌入地址，俗称落地页。在B站是这样的

![B站嵌入代码](/images/B站嵌入代码.png)

具体的内容是这样

```html
<iframe src="https://player.bilibili.com/player.html?aid=1302993488&bvid=BV1DM4m1Q71a&cid=1499653065&p=1" scrolling="no" border="0" frameborder="no" framespacing="0" allowfullscreen="true"> </iframe>
```

就是一段HTML片段。

## 优化引用地址

无意间搜到这篇文章[Embed Bilibili Video To HTML](https://leimao.github.io/blog/Embed-Bilibili-Video/)，博主指出B站的这个片段不是响应式的，对移动端的支持不好，提供了一种新的方式

```html
<div style="position: relative; padding: 30% 45%;">
<iframe style="position: absolute; width: 100%; height: 100%; left: 0; top: 0;" src="https://player.bilibili.com/player.html?aid=1302993488&bvid=BV1DM4m1Q71a&cid=1499653065&p=1" frameborder="no" scrolling="no" allowfullscreen="true"></iframe>
</div>
```

简单对比一下就能发现其实是在外层嵌套了一些支持Responsive的样式，妙！

## 在 Hugo 文章中使用

OINK 主题的 Hugo 配置启用了 Goldmark 的 `unsafe` 渲染选项，因此文章中的标准 HTML 片段会被原样保留。直接把上面优化后的 `iframe` 片段粘贴到 Markdown 正文中即可，不需要再依赖旧主题的 shortcode。

为了让嵌入视频在文章排版中更整齐，可以给外层容器加上一个 CSS 类，并在样式表中设置响应式宽高比：

```html
<div class="video-container">
  <iframe
    src="https://player.bilibili.com/player.html?aid=1302993488&bvid=BV1DM4m1Q71a&cid=1499653065&p=1"
    frameborder="no"
    scrolling="no"
    allowfullscreen="true">
  </iframe>
</div>
```

对应的样式可以写成：

```css
.video-container {
  position: relative;
  width: 100%;
  padding-bottom: 56.25%;
  margin: 1.5rem 0;
  overflow: hidden;
}

.video-container iframe {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  border: 0;
}
```

其中 `padding-bottom: 56.25%` 对应 16:9 的宽高比。如果是其他比例的视频，调整这个百分比即可。

搞定收工！如果要引用别的视频网站，同样可以获取其 iframe 嵌入代码，再套用相同的响应式容器样式。
