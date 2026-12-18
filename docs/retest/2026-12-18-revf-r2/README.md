# Rev F R2 提交前复跑

2026-12-18 · 本轮由 Codex 在 Windows 本地执行，供独立复测对照。本地复跑后收到了 [DeepSeek R2 独立复测](../../deepseek/2026-12-18-revf-r2/README.md)。尚无实板数据。[R1 独立记录](../../deepseek/2026-12-15-revf-r1/README.md) 单独保留。

[公开源码快照](https://github.com/yekai6677-cmd/PowerTrace/tree/362e59c63800b5553324abe6dd48de6b1185d92a) · [测试原包](../../PowerTrace-RevF-R2-DeepSeek.zip) · [任务单](../../../RevF-R2/retest/TASK.txt) · [完整散列](hashes.json)

ZIP SHA-256 为 `6f5aaa41b698208f8c39ad544e2df0174374f444fdc5f84a807a274227072f9a`。在未登录的公开克隆中重新运行打包脚本，两个 ZIP 逐字节一致。包内仅有一份 R2 原生工程与一份对应导入包，附 R1 只读对比文件。包名中的 DeepSeek 表示接收对象。

## 复跑结果

环境为 Python 3.15.0、Tk 9.0、GCC 8.1.0、嘉立创 EDA 专业版 4.1.128、Keil 5 与 Arm Compiler 6.24。[八条命令与起始时间](commands.json) 和 [控制台输出](transcript.txt) 逐项对应。输出使用统一换行，以 `<work>` 替代本机工作路径，未发布用户的其他会话、用户名和绝对路径。

| 项目 | 证据 |
|---|---|
| 输入核验 | 267 个清单条目执行前后逐项匹配。六个工程文件的副本与原始文件相同。[会话结果](run.json) |
| 原生 EDA | 新开独立临时会话，P1 检查 31 件、P2 检查 24 件，ERC 无诊断，重叠为 0。40 个网络、234 个引脚无差异。PCB DRC 通过、飞线 0。关闭后确认副本未改。[原生返回](native-raw.json) |
| 主机测试 | 同一套输入模拟 R1 和 R2，检查独立 CH2 跌落、50 个交替事件、回卷、错误检测与跨版本读取。校准与 Tk 用例通过。公开克隆的四个案例也都通过 |
| 固件 | 用包内 prepare.py 生成主机工程，重新编译 0 错误、0 警告，BIN 31056 字节，链接分配 RAM 6360 字节。重编 BIN 和 HEX 分别与公开镜像完全相同。[编译日志](keil.txt) 中屏蔽了本机安装路径 |
| 历史回归 | 发布前在 Git 树导出的干净目录中复跑 R1 三例、tests/acceptance.py、node tests/logic.js、tools/build.py。Zig 使用 0.13，复用经过构建脚本哈希核对的头文件。五条愿望中前三条退出 0，两条冲突退出 2 |

从根目录执行 `python -B docs/retest/2026-12-18-revf-r2/verify.py`，可比对 ZIP、文件树、原生返回和镜像散列。预期输出 `R2 archive OK: 267 files, 234 pins, zero DRC and ratlines, matching BIN/HEX`。该脚本首次运行在旧本地工作区遇到 28 个 Rev C 与 Studio 文本行尾差异，公开新克隆为 0。仅在对照原有代码和文本时允许 CRLF 与 LF 等价。包内 267 个文件、R2 工程及固件散列均按原始字节检查。这条命令只核对存档。完整执行见[根目录复现说明](../../../README.md#rev-f-r2-复现)。

## 仍待核验

手持表能提供三档稳态参考。精度随仪表与环境变化。5 ms、20 ms 脉宽、实际停采时间、漏记率与 SW1 切换过程需要独立仪器核对。打样、焊接、烧录、校准、DFM 均未完成。
