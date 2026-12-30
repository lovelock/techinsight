---
title: "RX 570 上 Electron 原生 Wayland GPU 崩溃排查与修复"
slug: "electron-wayland-polaris-mesa-regression"
date: 2026-12-29T22:15:00+08:00
lastmod: 2026-12-29T22:15:00+08:00
description: "排查 RX 570 上 Chromium/Electron 的 Wayland SIGILL 与 Qwen3-4B 推理时 AMDGPU reset 黑屏，记录 Mesa 26.2.4 回退后的六应用测试和大模型恢复情况。"
categories: ["Linux"]
tags: ["Linux", "Electron", "Wayland", "Mesa", "AMD"]
images:
  - /images/covers/electron-wayland-polaris-mesa-regression.webp
draft: false
---

## 症状

WinBoat 在 KDE Wayland 桌面上操作卡顿。此时 Windows 虚拟机尚未启动，WinBoat 的 GPU 进程已经反复异常退出。系统日志记录了三次 `exit_code=132`，对应 Linux 的 `SIGILL`（非法指令）。进程退出后，Chromium 关闭硬件加速，WinBoat 界面负载明显升高。

同一台电脑上的其他 Chromium 和 Electron 应用也会遇到 GPU 进程崩溃。单独给应用添加 `--ozone-platform=x11`，让它们通过 XWayland 运行，可以避开故障，但要逐个维护启动参数。

## 环境与根因

故障机器使用 AMD Radeon RX 570（Polaris，PCI ID `1002:67df`）、Mesa 26.3.3、KDE Wayland 和内核驱动 `amdgpu`。GPU 通过 `radeonsi` 使用 OpenGL。

Chromium 在原生 Wayland 下导入 Mesa 提供的 DMA-BUF 时，会把 DRM format modifier 的两个 32 位部分转换为 EGL 整数。Polaris 的新 modifier 在低 32 位中带有最高位。旧版 Chromium/Electron 将它当作超出有符号整数范围的值并触发检查，GPU 子进程随后执行 `ud2`，以 `SIGILL` 退出。

Chromium 在 2026 年 11 月 23 日合并了上游修复，将 modifier 部分按位重新解释，避免对位模式做有符号范围检查。这个修复在 Chromium 160 源码中可见，但当时稳定版 Electron 43、44 和 45 仍使用较旧的 Chromium。WinBoat 0.9.2 内置 Electron 44，因此也受影响。

- [Chromium 修复提交](https://chromium.googlesource.com/chromium/src/+/7396c0484dac0f42d01b69fba700d9e66f4137ff)
- [Electron 上游跟踪工单](https://github.com/electron/electron/issues/56129)

## 如何确认

查看 Chromium 日志中的 `GPU process exited unexpectedly: exit_code=132`，并检查内核是否记录了 `SIGILL`。在 coredump 中，崩溃指令是 `ud2`。这说明 GPU 子进程是主动触发断言后结束，不是显卡掉线或内核 GPU reset。

再用 Electron 43 和 44 的最小窗口复现。在 Mesa 26.3.3、原生 Wayland 下，两个版本都会发生多次 GPU 子进程崩溃，随后软件合成接管，WebGL 被禁用。切换 XWayland 后，Electron GPU 进程可以保持运行。

## Qwen 推理时的黑屏

这张显卡还出现过另一种故障。2026 年 12 月 27 日运行 Qwen3-4B 时，`llama-server` 走 llama.cpp 的 Vulkan 后端，内核记录了 AMDGPU VM protection fault、计算队列和图形队列超时、GPU reset 失败以及 `device lost from bus!`。随后 KWin 报告 page flip 超时，桌面黑屏。相同系统上，GPU 图像生成也曾触发类似的 reset 失败。

这与前面的 Chromium `SIGILL` 是不同故障路径。Chromium 的崩溃发生在 GPU 进程导入 Wayland DMA-BUF 时。Qwen 黑屏则发生在 Vulkan 推理期间，并由内核记录为 GPU 虚拟内存故障和复位失败。两者都涉及 RX 570 与 Mesa 图形栈，但不能仅凭相同的 Mesa 版本认定它们具有同一个根因。

回退 Mesa 后，Qwen3-4B 对话恢复正常。此前记录的 CPU 推理验证约为 14 token/s，而当前服务进程参数明确使用 `--device Vulkan0 -ngl 99`。这次观察支持 Mesa 回退与 Vulkan 推理恢复有关，但仍缺少严格 A/B 证据来证明它单独修复了 GPU reset。当前 Vulkan Radeon ICD 为 Mesa 26.3.3，Mesa OpenGL/EGL 栈为 26.2.4，实际图形组件并非全套同版本。

## 回退 Mesa 的验证

由于 Electron 稳定分支尚未包含 Chromium 修复，将 OpenGL/EGL 栈回退到 Mesa 26.2.4 可暂时绕开触发条件。此次在 Arch 系发行版上，将 `mesa` 和 `lib32-mesa` 从 26.3.3 回退至 26.2.4，并锁定这两个包，避免常规升级重新引入回归。

旧版 `vulkan-radeon` 26.2.4 依赖系统中没有的 `libdisplay-info.so.3`，会导致 Vulkan ICD 无法加载。因此 Vulkan 驱动及其 32 位组件恢复为 26.3.3。最终保留 Mesa OpenGL/EGL 26.2.4，同时让 Vulkan 驱动正常工作。

回退后分别用原生 Wayland 启动以下应用，并检查 Wayland 窗口、GPU 进程、实际加载的 Mesa 库和 Chromium GPU 状态：

| 应用 | 窗口系统 | GPU 合成 | WebGL | GPU 进程崩溃 |
| --- | --- | --- | --- | --- |
| Chromium | Wayland | 开启 | 开启 | 未发生 |
| Chrome | Wayland | 开启 | 开启 | 未发生 |
| Brave | Wayland | 开启 | 开启 | 未发生 |
| Orca IDE | Wayland | 开启 | 开启 | 未发生 |
| T3 Code | Wayland | 开启 | 开启 | 未发生 |
| WinBoat | Wayland | 窗口和 GPU 进程保持运行 | — | 未发生 |

六个应用都加载了 Mesa 26.2.4。WinBoat 运行观察期间 GPU 进程没有重启。此前在 Mesa 26.3.3 上的 Electron 43、44 最小复现都能稳定出现 GPU 崩溃，回退后两者的 GPU 合成和 WebGL 均保持开启。

## 保持回退版本

在 pacman 的 `/etc/pacman.conf` `[options]` 段添加：

```ini
IgnorePkg = mesa lib32-mesa
```

这会让 pacman 跳过这两个包。Vulkan 驱动继续按常规升级。未来 Electron 或 Chromium 包含上游修复并经过 Wayland 验证后，可以移除忽略规则，再更新 Mesa。

## 结论

WinBoat 卡顿的直接原因是 Chromium/Electron 与 Mesa 新 DRM modifier 之间的 Wayland 互操作回归，短期可以用 XWayland 规避。Mesa OpenGL/EGL 回退到 26.2.4 后，WinBoat、三个 Chromium 浏览器和两个 Electron 应用的原生 Wayland GPU 路径都通过了验证。Qwen3-4B 的 Vulkan 推理也恢复了对话，但 GPU reset 故障仍需在受控条件下继续验证。
