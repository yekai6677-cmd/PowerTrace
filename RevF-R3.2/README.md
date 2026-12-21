# PowerTrace Rev F R3.2 · 双通道低压跌落记录仪

**工程送审，暂缓下单。** 目标是对比开发板电源端和负载端的欠压波形，用独立 MCU 输出同步标记。保留 R3.1 双层板框 50 × 49.622 mm，61 件全部顶装，通孔背面焊接。元件起订量合计 97.81 元，详见[报价日期与明细](preflight/purchase.md)。

[两页原理图 P1](docs/P1.png) · [P2](docs/P2.png) · [顶面](docs/PowerTrace-F-R3.2-top-silk.png) · [底面](docs/PowerTrace-F-R3.2-bottom-silk.png) · [设计依据](DESIGN.md) · [验收表](CHECKLIST.md) · [开发记录](runs/README.md)

## 打开与复现

1. 下载或克隆整个仓库。用嘉立创 EDA 专业版打开[原生工程](hardware/PowerTrace-F-R3.2/PowerTrace.eprj3)，保留同目录结构。已验证版本 4.1.128。可另取[兼容 EPRO](hardware/PowerTrace-F-R3.2.epro)。兼容格式有 SMD 孔占位和不同的扩展字段，未回导复查。制造检查只对应[此次原生导出](fabrication/PowerTrace-F-R3.2/Gerber.zip)。任何重新导出都需复查 J1 十二个钢网孔及 DFM。
2. 安装 Python 3.10+ 和 Node.js 18+。从仓库根目录执行下表命令，使用普通解释器，禁用优化参数。前四项仅需 Python 标准库。

| 核查 | 命令 | 预期 |
|---|---|---|
| 文件完整性 | `python -B RevF-R3.2/retest/check_inputs.py` | SHA256 OK，33 项 |
| 两页与 PCB | `python -B RevF-R3.2/tools/verify.py` | 61 件、246 脚，逐项核对通过 |
| 孔环和 SYNC | `python -B RevF-R3.2/preflight/rings.py` | 最小插件环宽 0.2600 mm，水平分支间距 0.23624 mm |
| 元件预算 | `python -B RevF-R3.2/preflight/basket.py` | 29 项，原价合计 97.8095 元 |
| 万用表向导 | `node RevF-R3.2/tools/check_meter.js` | 合成校准、误差区间、异常输入与重置均 PASS |

3. 可选安装 Shapely 2.x，执行 `python -B RevF-R3.2/runs/geometry_audit.py` 和 `python -B RevF-R3.2/runs/mask_audit.py`，预期 407 段、92 过孔、几何错误空，顶底丝印与开窗相交均为 0。报告为导出几何复算。
4. 独立实跑需启动本机 EDA，确认 `lceda-pro doctor` 版本匹配且已连接。运行 `python -B RevF-R3.2/retest/run_native.py ../r32-review-01`，输出目录必须全新。预期 PASS，临时副本未变、临时会话已关闭。脚本不运行 DFM，另见[官方检查与风险处置](preflight/README.md)。

## 只有手持万用表时

先用[试装表](preflight/fit.md)核对 J1、SW1、TP8。板上电源来自 USB-C，ST-Link 不接 3.3 V 或 5 V。只测共地、正极性 0–12 V 低压直流。断开 USB、下载器和外部输入后再换线、切档或改 J9。自测始终断开外部输入，先核对开关实际导通。固件沿用 [Rev F R3 双 MCU 同步版](../RevF-R3-Sync/README.md)，上板前按该版说明核对两颗固件。

稳态时用同一表、同一量程读 TP1 相对 TP2，同时取串口 115200 8N1 的 `v` 回执。双击本地 [meter.html](meter.html)，按页面顺序分别录入 J9 低档、K1 高档和 K4 保持档。前两点逐路拟合，第三点只核验。保存型号、量程、精度说明、原始读数、串口回执和报告。换算在电脑端完成，板上门限及历史记录仍为原始值。手持表能验证稳态，无法独立证明毫秒脉宽、停采或检出率。
