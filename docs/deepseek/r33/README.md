# R3.3 独立复测交接

同时发送[完整外部任务书](../../PowerTrace-RevF-R3.3-DeepSeek-TASK.txt)和[唯一附件](../../PowerTrace-RevF-R3.3-DeepSeek.zip)。任务书开头有 ZIP 字节数、摘要和关键文件摘要。ZIP 含 122 个校验条目及总清单。以 R3.3 为对象，R3.2 仅作基准，R3 同步固件仅作主机回归。包内为所需文件子集，历史文档的跨目录链接请在公开仓库查阅。

```text
SHA-256  e58c4eaa3d353ba65051f6b85d02e273c54793c745c7fae8e073bebc50d2b215
```

在仓库根用 Python 3.10+ 执行 `python -B docs/deepseek/r33/pack.py` 可重建并覆盖本版 ZIP 和外部任务书。压缩库版本和换行差异可能改变 ZIP 摘要。传递时使用同一次生成的两份文件。首次打包时压缩 PDF 图像的随机短字节串匹配邮件格式，已人工核对页面并改为检查 PDF 可打印文本段，报告原件未修改。

[开发侧逐步回放](developer-smoke.json)在新解压目录执行全部 11 条，退出码均为 0。见[原生副本记录](developer-run.json)、[原生检查](developer-native-raw.json)。本次独立客户端 DFM 在打包前执行，见[工艺记录](../../../RevF-R3.3/preflight/README.md)。没有使用 DeepSeek 身份，也没有实板测量。后续应另存真实回传及失败记录，保留历史快照。
