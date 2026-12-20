# PowerTrace · Rev F R3 实用增强版

#嘉立创EDA AI生态热身赛

**双通道低压跌落记录仪与板载测试源，当前为待试装的硬件候选版。** 在 R2 副本上完成两页原理图和双层 PCB。外测时两路分别观察电源端、负载端，自测时两路接同一 OUT。仅适用于共地、正向 0–12 V 直流。未下单、未烧录、未做硬件测量。

[导入 EPRO](hardware/PowerTrace-F-R3.epro) · [原生工程目录](hardware/PowerTrace-F-R3/) · [制造资料](fabrication/PowerTrace-F-R3/) · [元件清单](BOM.csv) · [预算](COST.md) · [验收表](CHECKLIST.md) · [万用表操作](BENCH.md) · [开发和复测记录](runs/README.md)

## 看板与审图

| 项目 | 实际工程内容 |
|---|---|
| 主机与测试源 | [P1 主机原理图](docs/P1.png) · [P2 测试源原理图](docs/P2.png) |
| 50 × 49 mm，双层 | [顶层铜](docs/PowerTrace-F-R3-top-copper.png) · [底层铜](docs/PowerTrace-F-R3-bottom-copper.png) · [顶层丝印](docs/PowerTrace-F-R3-top-silk.png) · [底层丝印](docs/PowerTrace-F-R3-bottom-silk.png) |
| 自焊 | 61 件均在顶面。先焊贴片，再装开关和排针等通孔件，通孔脚需要从背面焊接。9 个测试点均无锡膏开窗。 |
| 相对 R2 | 增加 MCU 去耦 C15、C16，输入静电防护 D5、D6，单向同步 R19、R20 和 TP8、TP9。更换 D1、D4，核对新灯珠 1 脚为阴极。原有元件仅移动 C5、R12。详见[设计记录](DESIGN.md)。 |
| 原生复查 | 两页 ERC 无诊断，61 件、246 脚一致，42 个有连接网络，DRC 错误和飞线均为 0。保留 R2 的 364 段走线和全部 86 个过孔。 |
| 预算 | 28 种物料，单板用量参考价 23.42 元。计划备料按公开参考价两倍加 5 元跳帽预留，共 108.24 元。实际购物车含备料与跳帽不得超过 150 元，板费、运费和已有工具另计。 |

使用嘉立创 EDA 专业版导入 `.epro`，或保留原生目录结构后打开 [PowerTrace.eprj3](hardware/PowerTrace-F-R3/PowerTrace.eprj3)。请在副本中编辑，保持验证输入不变。[Gerber](fabrication/PowerTrace-F-R3/Gerber.zip)、[BOM](fabrication/PowerTrace-F-R3/BOM.csv)、[CPL](fabrication/PowerTrace-F-R3/CPL.csv) 供工艺核对。投板前先看 D5、D6 丝印裁切预览，核对 USB-C 槽、SW1 实物、插头和螺钉空间。

## 六个离线案例

安装 Git 与 Python 3.10 或以上版本，确认 `python --version` 可用。以下命令只用标准库，不需要 API 密钥、EDA 或开发板。请逐条运行，两个退出码为 2 的反例应被拦截。

```sh
git clone https://github.com/yekai6677-cmd/PowerTrace.git
cd PowerTrace
```

| 案例 | 在仓库根目录运行 | 预期输出要点 | 退出码 |
|---|---|---|---:|
| 输入完整性 | `python -B RevF-R3/retest/check_inputs.py` | `SHA256 OK`，40 个文件，epro 哈希以 `4e667cf6` 开头 | 0 |
| 工程与制造文件 | `python -B RevF-R3/tools/verify.py` | 61 components，246 pads，`hashes and saved PCB OK` | 0 |
| 复现首次布局冲突 | `python -B RevF-R3/tools/spacing.py --first` | C16.1 到 R12.2 为 −1.55 mil，同网重叠 | 2 |
| 验证修正版布局 | `python -B RevF-R3/tools/spacing.py` | 检查 27,563 对焊盘，最小间距 29.10 mil | 0 |
| 首套备料 | `python -B RevF-R3/tools/cost.py` | 单板 23.42 元，含备料与跳帽估算 108.24 元 | 0 |
| 超支拦截 | `python -B RevF-R3/tools/cost.py --factor 3` | 159.86 元，`HOLD: over budget` | 2 |

间距脚本只比较不同元件的矩形焊盘包络，略过 J1 的 4 个异形焊盘。离线检查读取已保存的数据。在完整仓库运行时，验证脚本还会用同级 R2 工程重算保留的布线、过孔、焊盘映射和规则数。

## 用原生 EDA 独立复测

本轮使用 Windows、嘉立创 EDA 专业版 4.1.128.eafc08c8。启动专业版，确认 `lceda-pro` 已在 PATH 中且 `doctor` 报告连接正常、版本匹配。输出目录须尚不存在，每次复跑换用新目录名。

```sh
lceda-pro doctor
python -B RevF-R3/retest/run_native.py ../PowerTrace-R3-check01
```

预期末行为 `PASS: native check, independent copy unchanged, session closed`。脚本会先验输入，再打开临时副本，只关闭自建会话。核对输出的 `run.json` 中 `passed`、`closed`、`copyUnchanged` 均为 true，并查看 `native-raw.json`。本地输出可能含个人路径及会话标识，公开前需检查。

## 只有手持万用表时

先按[断电检查与稳态验收](BENCH.md)核对开关触点、两路 3.3 V 和自测三档。SW1 的 TEST 对应 SELF。测 TP8 时先断电固定绝缘细探针，旁边 J2.4 为地。断开外部输入、USB 和下载器后再切开关或更换跳帽。

SYNC 仅完成硬件连接。R2.1.1 固件保留原样，未在此板验证。万用表可核对稳态电压，采样率、脉宽、真实停采和注入同步仍需独立时序参考。校正和验收时填写表的实际读数，不把理论电压写入实测栏。
