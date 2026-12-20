# Rev F R3 开发与复测记录

[验收表](../CHECKLIST.md) · [复跑入口](../README.md) · [提交记录](https://github.com/yekai6677-cmd/PowerTrace/commits/main/RevF-R3)

## 2026-12-19　从原理图到 PCB

[开发步骤](development.json)保留 18 条 CLI 阶段摘要和实际完成时间，时间为 UTC+8。`process_exit` 只说明进程是否成功结束。`place` 仍有 20 个错误、9 条飞线，`move` 和 `trim` 各有 25 个错误、11 条飞线。到 `wire3` 和保存重开后的 `final` 才均为 0。摘要省略本机路径和会话信息。

独立布局审查发现同网的 C16.1、R12.2 发生重叠。[被否决的预排摘录](../verification/PowerTrace-F-R3/layout-first.json)用于重现故障，最终数据来自[整板读回](../verification/PowerTrace-F-R3/pcb-readback.json)。两者应分别跑出 −1.55 mil 和 29.10 mil 的全局最小值。最终 C16.1 和 R12.2 这对焊盘本身相隔 33.25 mil。

分工按任务复杂度安排。gpt-6.2-sol 协助核算物料，gpt-6.1-terra 复核装配间距，gpt-6.3-astra 复核电路、布线和最终证据。中断的审查恢复后重新核对。独立终审读的是原生结果，终审人员没有另开 EDA。上述分工不计入跨厂商同题得分。本目录没有 R3 的 DeepSeek 实跑记录。

## 独立原生复查

嘉立创 EDA 专业版 4.1.128.eafc08c8，HALF_OFFLINE。独立临时副本检查从 23:57:51 至 23:58:09。[run.json](run.json)记录会话关闭、清单摘要和 6 个工程文件前后哈希。[native-raw.json](native-raw.json)记录 ERC、逐脚核对、DRC 和飞线。原理图两页检查覆盖 35 和 26 件，PCB 61 件，246 脚一致，42 个有连接网络。

[SHA256SUMS](../SHA256SUMS)冻结 40 个工程、导出、核对脚本和证据文件。Markdown、`runs/` 与 Git 属性由版本库管理。复核预算时须同时保留同一提交的 [COST.md](../COST.md)，其中有备料数量。引用历史结果请同时记录提交号。

## 2026-12-20　从干净副本复跑

[12 条命令记录](regression.json)列出源提交、工具版本、起止时间和实际退出码。使用本地 Git 独立克隆，10 个厂商头文件取自缓存，由构建脚本核对。两条反例预期退出 2，其他 10 条退出 0。执行后没有已跟踪文件变化。

前 6 条为本版离线检查。其余覆盖历史案例、C 状态机、固件构建、Agent 回放与 CLI、R2.1.1 镜像一致性。`agent/bench.py` 回放已有模型输出，没有新调用。旧固件构建成功不代表 R3 已烧录，仿真中的理想事件计数也不能作为实板检出率。

## 可选的 Gerber 丝印检查

在仓库根目录执行以下两条命令。建议使用独立 Python 环境。

```sh
python -m pip install "shapely>=2,<3"
python -B RevF-R3/runs/mask_audit.py
```

[本次输出](mask.txt)顶面与底面的 `intersections` 均为 0。脚本仅处理本次导出所用的图元，单位为 mil。D5、D6 的局部间距约 0.55 mil，仍须由板厂复核裁切。实物装配、SW1 实际导通、时序、动态精度与采购实付额均待验证。
