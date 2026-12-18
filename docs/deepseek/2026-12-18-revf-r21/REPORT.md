# PowerTrace Rev F R2.1 独立工程复测报告

- 复测对象：`PowerTrace-RevF-R2.1-DeepSeek.zip`（唯一输入，5,108,839 字节；未使用 R2 旧工作目录或其他包）
- 复测日期：2026-12-18（UTC+08:00），全部操作在本次新建的包外目录进行
- 性质：只读核对 + 主机 HAL 仿真 + 离线算法用例 + **真实 Keil 重编译**；未启动 EDA、未改工程/测试、未烧录、未下单、未发布、未修改原解压目录内的受控文件

## 0. 结论摘要

1. **四项散列全部一致，输入唯一，300 条路径无异常**：ZIP `72ca958a…7816`、`SHA256SUMS` `7f1ac5d7…4366`（289 条，zip 内 290 个文件 = 289 + SHA256SUMS 自身）、U4 BIN `22752f0e…e92c`（35,720 B）、R2 epro `7a8f2e5a…b01ab`。未触发停止条件。清单 289 个文件在各命令执行前后逐条一致（步骤 1 与 8 均 `SHA256 OK: 289 files`；复测后独立重算 289/289 匹配，磁盘 290 文件仅多出 `SHA256SUMS`；解压根新增的只有测试脚本自动产生的空 `build/` 目录）。
2. **8 步命令：7 步首次退出 0；第 6 步首次退出 1（默认 Python 无 tkinter），换带 Tk 的解释器重试退出 0。** 失败与重试日志原样保留（仅脱敏路径）。R2 基线 267 条清单在本次包内**逐字节一致**（未用到脚本中的换行归一化分支）。
3. **真实编译通过且产物与归档逐字节一致**：在第 7 步生成的包外工程中用 Keil MDK 5.43 + Arm Compiler 6.24 Rebuild：0 错误 0 警告，`Code=35208 RO=480 RW=28 ZI=6484`；`RW_IRAM1=6512 B / 8192 B`，余 1680 B（Z I 内含 1280 B 栈预留，栈峰值未测）。`fromelf --bin` 产物 SHA-256 `22752f0e…e92c`、HEX `85bf3930…473a`，与归档镜像完全一致。
4. **重点 1（q/s 查询）**：`q`/`s` 走独立 `query()` 路径，不调用 `stop_capture/start_capture`、不清 `state`、不改 `pos`；测试用 `stops` 计数器确认 `q/s` 前后停采次数不变。`R21` 19 字段中 `mask`（已选）、`armed`（已布防）、`post`（后窗/候选）三个位图互斥区分；后窗中 `q` 可读到 `post` 位，配置命令与 `!` 帧返回 `BUSY`。发送超时 40 ms 丢弃并计 `txerr`；主机 3 s 超时未确认；`!` 帧 300 ms 未完成→`SETERR`；ORE 中断帧→丢弃至 LF；重启 `PT READY` 使主机清空 K1/K4 会话并要求重读。
5. **重点 2（NOR）**：停采期 NOR 读字节数：`b` 完整预检命中 4060 B、`b` 部分前缀（例 800 B）7356 B、摘要模式或预读失效/回卷脏槽 8156 B；**均只含停采期间的读字节，不含写、擦除、命令/状态轮询与时间**。三者构成与独立重算一致，但**不能换算成停采时间**；与 R2 相比，完整命中与摘要模式反而各多 28 B 读回（新增 28 B 头读回 + 4 B MAGIC 分开写），R2.1 的结构收益在 `b` 模式部分前缀复用、预读单次 8 B（约 24 µs 总线 vs R2 32 B 约 72 µs）及 SAVED 延后到恢复采样后发送；这些收益的毫秒级效果仍未实测。`test.c` 的 47 ms 擦除、+50 ms/+310 ms 超时均为测试宏注入，**不是实测**。
6. **重点 3（手持表/门限）**：两套合成输入分别自洽且**数值不同**：`tests/run.py` 链路（CH1 3261/4959/4072、CH2 3230/4931/4009，表 3300/5000/4100）→ K4 残差 **+11.96 / −21.46 mV**，目标 4500 反算 **4460 / 4431 mV**（帧 `!BBGMBBEPCD`）；`meter_test.py`/`ui.py` 向导（CH1 3260/4960/4070、CH2 3230/4930/4010）→ 残差 **+10 / −20 mV**，反算 **4460 / 4430 mV**（帧 `!BBGMBBEOCC`，与 UI 断言一致）。4449 mV 样本只低于 CH1 门限 4460、不低于 CH2 4431，触发通道为 1。核验失败/目标不在两端之间/反算越界时 `meter.threshold` 抛错，UI 在发送前截断，不发送错误门限；`SET` 成功只写寄存器并清空布防状态，不等于布防。
7. **主要风险均为“缺实物/缺时序证据”和少量未覆盖失效方式**，未发现阻断性的代码缺陷（详见 §9 的 P0/P1）。全部 `OK` 属于主机仿真/离线用例/编译，**没有任何硬件测量**。

## 1. 模型标识、宿主与时区

| 项目 | 值 | 可核验来源 |
|---|---|---|
| 模型 | DeepSeek-V4.1-Flash | 会话记录 `providerData.requestModelName: DeepSeek-V4.1-Flash`；`providerData.requestModelId: deepseek-v4.1-flash`；`providerData.model: deepseek-v4.1-flash`；`providerData.rawUsage.model_calls.model: deepseek-v4.1-flash`（本次会话共 553 条含 deepseek 的记录） |
| 环境变量 | `CODEBUDDY_CURRENT_MODEL_ID=deepseek-v4.1-flash` | 宿主环境变量 |
| 宿主 | WorkBuddy Desktop（`CODEBUDDY_HOST=workbuddy-desktop`） | 宿主环境变量 |
| 厂商证明 | **无**：以上均为请求侧/宿主侧记录，没有厂商回执或签名可作独立 attestation | — |
| 时区 | +08:00（本机时间 2026-12-18 23:46–23:56） | `date` 输出 |
| 费用 | 环境未公开调用费用，未估算 | — |

## 2. 输入校验与目录检查

| 对象 | 要求 | 实测 | 结论 |
|---|---|---|---|
| ZIP 文件 | `72ca958a34d45aa0675e6b60a303db899e0b41e719d06d6b43b45de61b737816`，5,108,839 B | 一致 | 通过 |
| `SHA256SUMS` | `7f1ac5d7d66498e6ad0cb2cf0141719d30e1097198b6392ded62302d89154366` | 一致；289 行 | 通过 |
| U4 BIN `RevF-R2.1/Images/PowerTrace-R2.1.bin` | `22752f0e59af222cd950522b9955f121d5a3cf7211742ff0569983d37aafe92c` | 一致；35,720 B | 通过 |
| R2 epro `RevF-R2/hardware/PowerTrace-F-R2.epro` | `7a8f2e5af12af009d7a01214921931221fa93651a9cf15036a3b77ac61fb01ab` | 一致（步骤 1/8 输出） | 通过 |

- ZIP 290 个条目全为文件、无重复、无绝对路径、无 `..`、无反斜杠/盘符；`testzip()` 无坏条目；解压只写入包外新建目录。
- 内容结构：`TASK.txt`、`SHA256SUMS`、`RevC/`（203 文件，历史参照）、`RevF/`（4）、`RevF-R2/`（56：R2 基线与硬件工程/制造/验证存档）、`RevF-R2.1/`（22：本次固件/上位机/文档/镜像）、`studio/`（3）。**唯一主角是 `RevF-R2.1/`；硬件与工程仍为 R2**（R2.1 目录无 hardware/制作文件，仅替换 U4 固件与电脑端，与声明一致）。
- `RevF-R2/retest/R2.sha256`（清单自身的 SHA-256 为 `dc5a26c0…8ff`，267 行）在本次解压包内**267/267 原始字节一致**；`verify.py` 的换行归一化兼容分支未被触发。
- 根 `TASK.txt` 与 `RevF-R2.1/retest/TASK.txt` 内容一致；`RevF-R2/retest/TASK.txt` 仅作历史基线未被当作任务执行。

## 3. 环境与工具链（实测）

| 项目 | 实际值 |
|---|---|
| 系统 | Windows（win32 + Git Bash） |
| 默认 `python` | 3.13.14（Windows 64 位），`import tkinter` → `ModuleNotFoundError: No module named 'tkinter'` |
| 备用 Python | Python 3.15.0，`tkinter` Tk 9.0（仅用于步骤 6 重试） |
| `gcc` | MinGW-W64 x86_64-posix-seh 8.1.0（`tests/run.py` 以 `-std=c11 -O2 -Wall -Wextra -Werror` 编译通过） |
| `node` | v22.23.4（本次未用） |
| Keil | MDK-Plus 5.43；`UV4.exe`；Arm Compiler for Embedded 6.24（`armclang`）；`fromelf.exe`；均实际调用 |
| 输出目录 | 全部在解压输入目录之外：`logs/`、`out/`、`PowerTrace-R21-check/`（步骤 7 前不存在） |

脱敏占位符：`<WORK>` = 本次复测工作目录；`<HOME>` = 本机用户目录；`<PYHOME>` = 默认 Python 所在用户目录；`<ALT_PY>` = 备用 Python 目录；`<KEIL>` = Keil 安装目录；`<USER>`/`<GROUP>` = `ls` 的属主列。原始日志保留在本次工作目录（不回传）。

## 4. 八步命令、时间、退出码与输出

所有命令均以解压根目录为 cwd；`python` 为默认 3.13.14；时间 +08:00。

| 步 | 命令 | 开始 → 结束 | 退出码 | 标准输出 / 错误摘要 |
|---|---|---|---|---|
| 1 | `python -B RevF-R2/retest/check_inputs.py` | 23:47:13.282 → 23:47:13.669 | 0 | `SHA256 OK: 289 files; epro 7a8f2e5a…fb01ab`；stderr 空 |
| 2 | `python -B RevF-R2.1/retest/verify.py` | 23:47:13.795 → 23:47:14.347 | 0 | `PowerTrace-F-R2 55 components, 234 pads, hashes and saved PCB OK`；`R21: 267 R2 baseline entries verified; BIN and HEX agree, 35720 bytes` |
| 3 | `python -B RevF-R2/tests/run.py` | 23:47:14.466 → 23:47:17.814 | 0 | R2 旧版对照 14 行 `OK`/计数（含 `R1 b: stopped NOR reads 8128 B, background 0 B`、`d: 8128 B`、`b: 4032 B / 4096 B`、`Cold read CH2: 10049 B`） |
| 4 | `python -B RevF-R2.1/tests/run.py` | 23:47:22.166 → 23:47:27.905 | 0 | 27 行，含 `d: 8156 B`、`b: 4060 B / 4096 B`、`TX timeout, incomplete configuration and query during capture`、`pair applied atomically…`、`entire burst summary sent after restart`、`precheck hit/miss and injected 47 ms erase accounting`、`transient/persistent startup read`、`simulated meter to firmware: 4500 -> 4460/4431 mV, 4449 triggers only CH1`、`R2 and R2.1 cross-read both channels and match NOR byte for byte` 等 |
| 5 | `python -B RevF-R2.1/tests/meter_test.py` | 23:47:28.031 → 23:47:28.378 | 0 | stdout 空；stderr 为 unittest 输出：`Ran 2 tests in 0.001s / OK` |
| 6 | `python -B RevF-R2.1/tests/ui.py` | 23:47:28.555 → 23:47:28.826 | **1** | stderr：`Traceback … ui.py line 4: import tkinter as tk / ModuleNotFoundError: No module named 'tkinter'`（原始失败日志保留） |
| 6 重试 | `<ALT_PY>/python.exe -B RevF-R2.1/tests/ui.py`（本机备用 Python 3.15.0 目录，回传包内以占位符表示） | 23:47:35.717 → 23:47:39.611 | 0 | 6 行 `OK`：live query/BUSY/disconnect、J9 reconnect/K1/K4 读数/不稳定拒绝/通过-未通过/过期预览、临时门限与精确帧及 ACK、报告与可选确认/失效、post-trigger/SETERR/查询中编辑/ACK、limits/malformed/timeout/restart |
| 7 | `python -B RevF-R2.1/prepare.py ../PowerTrace-R21-check` | 23:47:39.733 → 23:47:40.607 | 0 | 打印输出工程 `…/PowerTrace-R21-check/MDK-ARM/PowerTraceC.uvprojx`；输出目录此前不存在 |
| 8 | `python -B RevF-R2/retest/check_inputs.py` | 23:47:40.722 → 23:47:41.095 | 0 | `SHA256 OK: 289 files; epro 7a8f…`；stderr 空 |

失败与重试说明：步骤 6 唯一失败原因是默认 Python 未编入 `tkinter`，与工程/测试无关；TASK 允许"Tk 失败时保留首次失败日志，再用可用解释器重试，注明版本"，重试通过且仅替换解释器；其余步骤无失败、无重试、无人工修改测试。`logs/cmd*.meta` 为逐条起止/退出码记录，`logs/cmd*.out/.err` 为原样标准输出/错误（回传包内仅将本机绝对路径前缀脱敏为 `<WORK>`）。

## 5. 文件校验摘要（测试前后）

| 检查点 | 结果 |
|---|---|
| 步骤 1（执行前） | 289/289 通过；epro `7a8f2e5a…` |
| 步骤 8（执行后） | 289/289 通过；epro `7a8f2e5a…` |
| 复测后独立重算（脚本外） | 289 条清单逐条 SHA-256 比对 0 失配；磁盘文件 290 个 = 清单 289 + `SHA256SUMS` 自身，无未列文件、无缺失 |
| 解压目录额外变化 | 仅 `build/r21`、`build/r21/ui`、`build/r2fw` 空目录（测试脚本的临时输出容器，临时文件已被脚本清理）；无受控文件被改写 |
| R2 基线 267 条 | 逐字节一致（含 `TASK.txt` 映射到 `RevF-R2/retest/TASK.txt`），无需换行归一 |
| 步骤 2 存档核验 | R2 epro 与保存板/原理图一致（55 件、234 焊盘）；R2.1 BIN 与 HEX 按地址逐段一致（35,720 B，Intel HEX 校验和与连续基址均通过） |

## 6. 真实编译记录（Keil 5 + AC 6.24）

- 位置：第 7 步生成的包外工程 `PowerTrace-R21-check/`（App 下 4 文件：`app.c` `app.h` `detector.h` `journal.h`；`MDK-ARM/PowerTraceC.uvprojx`、`startup_stm32g030xx.s`；`PowerTraceC.ioc`；`Core/`、`Drivers/`）。工程中无 OLED/I²C 文件项（grep 0 次）。
- 命令：`<KEIL>/UV4/UV4.exe -r PowerTraceC.uvprojx -t PowerTraceC -j0 -o r21build.log`（cwd=`MDK-ARM`），退出码 0，墙钟 23:47:45 → 23:47:49；随后 `<KEIL>/ARM/ARMCLANG/bin/fromelf.exe --bin --output PowerTraceC/PowerTraceC_rel.bin PowerTraceC/PowerTraceC.axf`，退出码 0。
- 编译日志：`*** Using Compiler 'V6.24'`；`"PowerTraceC\PowerTraceC.axf" - 0 Error(s), 0 Warning(s).`；`Build Time Elapsed: 00:00:02`；`Program Size: Code=35208 RO-data=480 RW-data=28 ZI-data=6484`（与归档 `Images/build.txt` 声明数值一致）。
- 链接内存：map `Execution Region RW_IRAM1 … Size: 0x00001970 (6512) Max: 0x00002000 (8192)`；`Total RO 35688 (34.85 kB)`；`Total RW 6512 (6.36 kB)`；`startup_stm32g030xx.s` `Stack_Size EQU 0x500`（1280 B，含在 ZI），`Heap_Size 0x0`。**按 8 KiB SRAM 余 1680 B；运行时栈峰值未测**（README 已注明）。
- 产物对比：

| 产物 | 重编译 | 归档 | 结果 |
|---|---|---|---|
| BIN | 35,720 B，`22752f0e59af222cd950522b9955f121d5a3cf7211742ff0569983d37aafe92c` | 同尺寸同哈希 | **逐字节一致** |
| HEX | 100,520 B，`85bf39307bc9e7714b813e637ebf0c0d8f704d1550a7275ad3d48e3e1371473a` | 同尺寸同哈希 | **逐字节一致** |
| AXF（本次新产物） | 412,204 B，`5faf5aa02faa74bd18c6a330c2b2697ad1bdb4d7afd8737b276aec6f591a10ea` | 归档无 AXF | 记录 |
| `r21build.log` | 1,242 B，SHA-256 `2a89188a558cead7a89a9b89a8f671fd945ac350db0f075ef73362c66d814877` | 归档 `Images/build.txt`（1,206 B，日志文本不同：本机工具路径） | 记录 |

> 结论：不仅"镜像静态验证通过"，而是**同版本工具链重编译可复现归档镜像**（BIN/HEX 哈希相同）。这是实际编译，不是实物验证。

## 7. 重点 1：已选 / 已布防 / 后窗，`q` 与 `s`

**字段与语义（`App/app.c` `query()` 第 189–211 行；`PROTOCOL.md`）**

`R21,mask,armed,post,lim1,lim2,mode,scan,hit,miss,erase,last,max,overruns,seq,storage,txerr,eraseMs,scanErr`（19 字段）。

| 位图 | 计算方式 | 含义 |
|---|---|---|
| `mask` | `trigger_mask`（1/2/3） | 已选参与判定的通道（`1`/`2`/`a` 设定，默认 1） |
| `armed` | `state[ch].armed && !state[ch].post` 的位 | 已完成 200 帧 + 连续 10 帧 ≥ `limit_mv[ch]+60`，等待下降触发 |
| `post` | `state[ch].post != 0` 的位 | 已出现低点进入后窗/候选（第 1–799 个后窗样本；前 2 个样本内回升会撤销并把 `armed` 清 0） |

- `query()` 只写 `out[]` 缓冲区，不调用 `stop_capture/start_capture`、不改 `state/pos/trigger_mask`；`q`/`s` 在 `receive_byte()` 第 284 行直接分派，不走 `command()` 的停采路径。
- `test.c` 的 `stops` 计数器：`send_cmd('q')` 后断言 `stops` 不变；`s` 相同（`query preserves armed channels and DMA`）。`q` 在前 200 帧未满足时读 `armed=0`、满足后 `armed=3`（mask=3，H/L 输入下 200 帧 + 10 帧）；`s` 仍返回 R2 的 8 字段 `STAT`，同样不停采。
- 后窗中 `q` 可读：`stall` 场景低 4 帧后 `R21,1,0,1,…`（armed 位已清、post=CH1）；后窗中发送 `!BBDABBPIMI`（校验正确）→ `BUSY`；普通配置命令同样 `BUSY`；`q`/`s` 仍可回答。后窗结束第 800 个样本才产生 `SAVED`（前 2 帧回升则撤销，见 `OK: CH2 only, glitches, tie, clipping, overlapping CH1 glitch`）。
- **超时/错误行为**：
  - 板端状态行排队后由 `poll_tx()` 按 TXE 逐字节发；`HAL_GetTick()-tx_started ≥ 40 ms` 未发完 → 丢弃剩余字节、`tx_errors++`。`stall`：`busy_uart=1` 发 `q` → 不停采、无输出；注入 `extra_ms += 50` 后再运行 → 行丢弃，下一次 `q` 显示 `txerr=1`、`storage=1`。
  - 主机 3 s 未收到匹配回执：快照显示超时；`verify/ack` 调用 `accept(...,'')` → 显示"门限未确认"并清同板确认；`ui.py` 用 `time.sleep(3.05)` 覆盖。
  - `!` 帧 300 ms 未收集完整 → `SETERR`（`stall`：`!BB` + `extra_ms += 310` → `SETERR`，不停采）；帧内丢字节/多字节/坏字符 → `receiving=12` 丢弃至 LF → 长度≠11 → `SETERR`；ORE 时清标志并置 `receiving=12`；坏校验 `!BBDABBPIMA` → `SETERR` 且门限保持 4400/4600 不变；过短、越界、帧内出现 `q`/`s` 均不会生效。
  - 重启：上电 `PT READY`；`limit_mv` 静态初值 4500/4500；主机 `poll()` 收到 `PT READY` 清 K1/K4 会话并 `invalidate()`，要求重读；`apply()` 要求 `sessions[2]==session` 且 K1 属于当前会话（`read(2)` 校验 `sessions[1]==session`），旧连接读数不能用于下发。
- **回执能证明/不能证明**：
  - 能证明：回执生成时刻的位图/门限/计数快照；`s` 兼容旧 STAT。只能证明"采样到的瞬时状态"，发出后即可能变化（`armed` 在触发/配置/重启后变化）。
  - `SET,a,b` 只证明两路门限寄存器已写入并清空两路布防历史；**不证明已布防**（需再查 `q` 的 `armed` 位；若 `a+60` 高于当前输入原始值，将永不布防）。
  - `txerr` 只统计发送超时/失败次数，不证明主机收到了内容；`r`/`<` 读历史仍停采（`PROTOCOL` 说明）；`q` 响应排队期间不读 RXNE，主机必须等回执再发下一条。

## 8. 重点 2：NOR 预读、回卷、写入中断、启动读取、跨版回读

### 8.1 四种预读情形与停采期读字节（`journal.h` `scan_next_slot()` 89–102、`prepare_slot()` 104–133、`journal_write()` 155–195）

| 情形 | 代码路径 | 停采期 NOR 读字节（测试断言） | 组成（独立重算） | 采样期后台读 |
|---|---|---|---|---|
| `b` 模式完整命中（`scanned==4096`，512 轮×8 B 全部 FF） | `prepare_slot` `mode=='b' && checked==4096` → `pre_hits++` 直接返回 | **4060**（`test.c:245`，`idle_reads==4096`） | 4000 载荷回读 + 28 B 头(4..31)读回 + 32 B 完整头读回 = 4060 | 4096（空闲轮询，采样期间） |
| `b` 模式部分前缀（测试为 800 B，即 100 轮） | 前缀可信、`prefix=checked` 从 800 续扫到 4096 全 FF | **7356**（`test.c:101`，注入 `nor[2*4096+800]=0` 时为 8156→擦除） | (4096−800)=3296 + 4060 = 7356 | 800（至停止时已确认的部分） |
| 摘要 `d` / `b` 未预检（`scanned==0` 或预检失败 `4097`） | 从 0 全扫 4096 B 确认空白 | **8156**（`test.c:229`；无空闲轮询读） | 4096 + 4060 = 8156 | 0 |
| 回卷脏槽 | 预检遇非 FF → `scanned=4097`；`prepare_slot` 从 0 全扫，遇脏页即擦除再写 | 读量=扫到首个含脏字节的 256 B 页 + 擦除 + 写 + 4060；断言 `erases==1/2`（`test.c` `torn slot`、回卷 1025 条用例） | 回卷第 1024→1 槽时 `erases==2`；未整页扫满时读量介于 4060+256 与 8156 间 | 视情况 |

- **读取 vs 编程 vs 擦除必须分开**：上表只计"停采期 SPI 读字节"；**编程**为 4000 B 载荷（16 次页编程）+ 28 B 头（1 次）+ 4 B MAGIC（1 次，共 18 次页编程，R2 为 17 次）；**擦除**仅在脏槽/回卷时 1 次 4 KiB 扇区擦除（`erase_count`/`last_erase_ms` 由 `HAL_GetTick()` 差计，1 ms 粒度）；SPI 命令/状态轮询、UART、DMA 重启均不计入字节数。
- 测试覆盖（仿真）：完整命中、800 B 部分前缀、脏后缀仅在事件时擦除（`erases==1`）、摘要 8156、连发未预检 8156（`test.c:303`）、回卷到扇区 1 且擦除累计 2 次、预检 hit/miss 计数（`q` 断言 `b,0,0,1,0` 等）。
- **重要更正性结论**：与 R2 相比，相同场景停采期读字节 **R2.1 多 28 B**：R2 命中 4032 → R2.1 4060；R2 摘要 8128 → R2.1 8156（因新增 28 B 读回 + 4 B MAGIC 分开写）。R2.1 的改进是：(a) `b` 模式可复用**部分**已验证前缀（R2 只有完整命中否则全扫）；(b) 单次预读 8 B（`SCAN_CHUNK=8`，总线约 24 µs）比 R2 的 32 B（约 72 µs）更短、对 UART 反应更小；(c) `d/b` 的 `SAVED` 摘要改为恢复采样后由 `poll_tx` 发送（`event()` 末尾不 `flush`），`test.c` 断言 `async_tx == strlen("SAVED,2,3327,4990,5000,1\n")`。**这些都不等于整次停采时间更短**；毫秒值只能上板由 `STAT` 的 `last/max` 或逻辑分析仪测得（当前 `R21` 的 `pause_ms` 与 `eraseMs` 在仿真里是 `HAL_GetTick()` 宏注水值，见 §10 "11 条疑似"）。

### 8.2 R2.1 写入序列与失效分析（`journal_write()` 155–195）

新序列：`prepare_slot`（必要时擦除）→ 写 4000 B 载荷（16 页）→ 读回逐字比对并累计 CRC → 组装 `f[8]`（`MAGIC, seq, ~seq, limit, sum, tag, ~CRC, CRC`）→ **写 `f[4..31]` 28 B @+4 → 读回 28 B 比对** → **写 `MAGIC` 4 B @0 → 读 32 B 头 → `valid_header` + 全 32 B 比对**。

| 断电/故障时点 | 扇区可见状态 | 重启后行为 | 证据/覆盖 |
|---|---|---|---|
| 载荷写入中/后，头未写 | MAGIC 未编程（FF 或擦除态） | 头无效 → 忽略；下次事件全扫发现脏→擦除重写 | `cutdata`（截断 28 B 头写为 16 B）→ 无 `SAVED`；`repair` 仅见旧 `TRIG,2,1`，新事件 id 3 触发擦除 `erases==1` |
| 28 B 头半写 | MAGIC 仍未写 | 同上（关键修复：R2 一次写 32 B，若 MAGIC+seq 已写而 tag 未写，R2 的 legacy 分支会把 CH2 记录误认成旧格式 CH1） | `cutdata`、`repair`（断言 CH2 头不会以 `TRIG,3,1` 旧格式出现） |
| 28 B 写完、MAGIC 未写 | 头无效 | 同上；属逻辑安全但**无单独断电用例** | 静态审查 |
| MAGIC 半写（截为 2 B） | MAGIC 字不等于 `0x50543102` | 头无效；下次事件擦除重写 | `cutmagic` → 无 `SAVED`；`repair` 擦除 `erases==1` |
| MAGIC 写完、校验读取失败（如最终 `read_header`/比对失败） | 记录可能实际有效 | `journal_write` 返回 0 → `storage=0`、发 `PT RAM ONLY`；重启后可能恢复该记录 | 逻辑（保守）；**无注入用例** |
| 擦除中断（回卷） | 扇区部分擦除、头无效 | 该槽不可读；下次事件见脏→重擦 | 逻辑；**无注入用例** |
| 头有效但载荷位翻转 | 读回 CRC 不符 | `r`/`<` 返回 `CORRUPT,0` 不输出波形；`journal_open` 仍按有效头取 seq | 测试：改 tag 位、等和载荷交换、改 seq 均 `CORRUPT` |

- **启动扫描（`journal_open()` 61–79）**：每槽头读取失败重试一次；仍失败 → `storage=0, latest=cursor=0` 立即停止扫描并禁用写入，`App_Init` 输出 `PT RAM ONLY`；此后事件只走 RAM 整帧，不擦写。仿真：`transient`（地址 8192 读错 1 次）→ 重试成功、`r` 读到 `TRIG,2,1`；`persistent`（错 2 次）→ `PT RAM ONLY`，事件不发 `SAVED`、不擦除，`protected.bin == nor.bin`（NOR 不变）。
- **未覆盖/残余失效方式**（静态审查）：
  1. 预检期间 `flash_io` 读错 → `scan_errors++`、`scanned=4097`，下次 `prepare_slot` 从 0 全扫（安全但 `scanErr` **只有静态路径、无用例注入**）。
  2. `prepare_slot` 全量/后缀扫描读错直接 `return 0`：不重试、**不计 `scanErr`**；`event()` 把 `storage=0` 直到重启（本次事件及后续均只发 RAM 整帧）。保守不破坏历史，但一次瞬时读错会永久降级存储到重启。
  3. 启动扫描只重试一次；`valid_header` 不校验 CRC（仅 MAGIC/seq/~seq/扇区/limit），若历史头 seq 损坏仍可能使 `latest` 偏移并让下次写入覆盖下一旧槽（环形允许，但会以被破坏头的 seq 为准）；读取"成功但返回坏数据"无检测。
  4. 写 `f[4..31]` 成功而 MAGIC 未写、擦除中断、末次 `read_header` 失败、页编程 `flash_io(2)` 超时（`800 ms` 轮询）后掉电：未做注入用例。
  5. `prepare_slot` 在后缀发现脏字节即擦除，未对整扇区"是否脏"另做记录；若擦除本身失败（`flash_io` 返回 0）→ 本次失败、`storage=0`，未验证后续恢复。
- **R2 ↔ R2.1 互读（仿真）**：`tests/run.py` 59–72 用同参数分别编译 R2 旧 `test.c`（实际 R2 固件源）与 R2.1 `test.c`，在彼此 NOR 镜像上 `reboot` 读取；断言两目录 `nor.bin` 与 `ch2.pt1` **逐字节相等**，且 R2.1 写出的槽仍满足 R2 布局（`CRC3`/`CRC2`、zlib CRC32 校验、原 Studio 解码 1000 对）。结果 `OK`。真实器件/真实 Flash 跨版本未测。
- **47 ms**：`tests/main.h:15` `#define HAL_GetTick() (erases * 47u + extra_ms)` 使每次擦除令时钟前进 47 ms；`STAT,b,6,47,47,…` 与 `R21,…47,0` 中的 47 是注入值，**不是任何测量结果**。同理 `extra_ms=50/310` 模拟超时。

## 9. 重点 3：手持万用表、门限反算与下发

### 9.1 两套合成输入（必须区分，数值不同）

| 来源 | 表值 J9/K1/K4 (mV) | CH1 低/高/中原始均值 | CH2 低/高/中原始均值 | 拟合结果（独立计算） | K4 残差（独立计算） | 目标 4500 反算 | 帧（独立计算） |
|---|---|---|---|---|---|---|---|
| `tests/run.py` "link"（C 端 `dc` 输出） | 3300/5000/4100 | 3261/4959/4072 | 3230/4931/4009 | CH1 g=1.001177856, off=+35.159 mV；CH2 g=0.999412111, off=+71.899 mV | **+11.96 / −21.46 mV** | **4460 / 4431 mV** | `!BBGMBBEPCD` |
| `tests/meter_test.py`（`ROWS`）与 `tests/ui.py` 向导 | 3300/5000/4100 | 3260/4960/4070 | 3230/4930/4010 | CH1 g=1.000000, off=+40.000 mV；CH2 g=1.000000, off=+70.000 mV | **+10.00 / −20.00 mV** | **4460 / 4430 mV** | `!BBGMBBEOCC` |

- `METER.md` 的示例值（3260/4960/4070…）对应第二套；`README.md` 开发记录（3261/4959/4072…→4460/4431）对应第一套。两套均自洽，但混用均值与门限会不一致。
- `4449 mV` 检查（`tests/run.py` 链路）：CH1 门限 4460 → 4449 < 4460（低于，触发）；CH2 门限 4431 → 4449 ≥ 4431（不触发）；`SAVED,1,4449,4449,5000,1`、`TRIG,1,1`、`PT1,1,2,4460,10000,200,1000` 与之吻合（1284 原始码 = 4449 mV 经 `mv()` 独立核算）。
- `tests/run.py` 的 `dc` 三行 `DC,100,3261,0,3230,0` 等由 C 端 `mv()` 直接生成（HAL 注入 1440/1431/1175/1157 等原始码）；`meter.threshold` 对三行做线性拟合（`RevF-R2/calibration.py: fit`，`check=2` 使 K4 不参与拟合）。独立算式与测试输出一致。

### 9.2 失败是否拒绝下发、`SET` 与布防

- `meter.py threshold()`（第 16–28 行）：先 `assess()`（`fit` 校验极差≤80 mV、三档递增、相邻≥100 mV、范围；K4 两路 `|error|≤100 mV` 才 `passed`）；`passed=False` → 抛 `K4 独立核验未通过，禁止下发`；目标非十进制/超 5 位、不严格位于 J9 与 K1 表值之间、反算值不在 100–11900 → 抛错。
- `studio_f.py MeterDialog.apply()`（236–247）：先检查无 pending、`same` 同板确认、`sessions[2]==session`，再调 `meter.threshold()`；抛错只写提示，**不会调用 `send()`**。通过后才 `request('verify','q')` → 收到合法快照且 `post==0` 才发 `!…` 帧 → 收到 `SET,a,b` 与下发值**完全相等**才显示"板端已确认"。任何一步超时/断开/输入改动/ACK 不匹配/`SETERR`/`BUSY` → "门限未确认"；编辑门限/表值/目标会 `invalidate()` 清确认并取消失效的 pending。
- `ui.py` 覆盖：K4 未通过（改 K4 表值 4300）→ 未通过且不下发；`BUSY`（快照 post=1）→ 不发送并显示后窗；`SETERR` → 未确认；ACK 不匹配（`SET,4460,4431` vs 期望 4430）→ 未确认；`LIMIT,4460,4430` 查询更新显示；malformed 状态/超时/重启 `PT READY` 清确认；编辑输入取消 pending。`meter_test.py` 覆盖 K4 边界（4220 通过 / 4221 拒绝 CH2）、非法目标 `3300/5000/5200/NaN/4.5 V/空`、极差 81 拒绝。
- **`SET` ≠ 布防**：固件 `receive_byte()` 成功分支只写 `limit_mv[0..1]`、`memset(state,0)`；`armed` 需重新累计 200 帧 + 连续 10 帧 ≥ 新门限 + 60 mV。测试 `limits` 中 SET 后立刻再发校验帧/读快照只见 `armed=3` 需要 `feed(200,HIGH,HIGH)`（且 HIGH=1440→4990 mV ≥ 4400+60/4600+60）；`stall` 中 SET 后改为 LOW 4 帧即进入 post（因已重新布防）。UI 仅在 SET 回执后显示确认并把再次核对的提示留给"状态快照"（手动 `q`），不会自动证明已布防。
- **目标上限缺口（P1）**：`meter.threshold` 只要求目标严格小于 K1 **表值**（5000 mV），但布防还要求板端高电平 ≥ `原始门限+60 mV`。CH1 K1 原始均值为 4959（第一套）或 4960（第二套），高 CH2 4931/4930。若目标取例如 4990 mV，反算 CH1 ≈ (4990−35.16)/1.001178 ≈ 4950 mV，则需 ≥5010 mV 才布防，而 K1 仅 4959 mV → 即使 `SET` 回执成功也**永不布防**。快照 `armed` 位为 0 可发现，但向导未在计算/下发前阻止或告警。建议在 `threshold()` 增加 `raw+60 ≤ K1 原始均值`（按路）校验或明确警告，并在 METER.md 写明有效目标上限约为高档原始读数 − 60 mV。
- **舍入**：`round((target-offset)/gain)` 使用 Python 银行家舍入；恰为 `.5` 时向偶数取整（与四舍五入差 1 mV）。可忽略但建议注明。

### 9.3 只有万用表时能证明什么

| 能证明 | 不能证明 |
|---|---|
| SW1 静态通断与档位、TP1/TP2 接线极性；三档稳态电压与板端 `DC` 100 对均值一致（表与板同一稳态）；两路分压链在约 3.3–5.0 V 区间的增益/偏置与 K4 中间点残差；串口查询/下发/回执/重启恢复默认/断线重连链路；记录存档与读回（`r`/`<`）内容可读；CSV/JSON 导出与"原始值 vs 校正值/外推"标记 | 5 ms/20 ms 短脉冲幅度与宽度、采样时基与通道时差、真实停采时间与盲区、200 ms 连发检出率/漏报/重复触发/误报、串口丢帧统计、0–3.3 V 与 5–12 V 区间线性/外推误差、温漂与长期稳定性、ADC INL/DNL 与 VREF 精度、运行时栈峰值、Flash 实际的编程/擦除时间与掉电数据完整性 |

- K4 通过门限 ±100 mV 只说明中间点残差在所测点附近；区间外（尤其 12 V 分压高端与 0 V 附近、钳位漏电）无证据。`R2.1` 校准记录仅 PC 端，板上门限为未校正原始 mV（旧版校准页仍提供）。

## 10. P0 / P1 风险（按影响排序）

### P0

| 编号 | 风险 | 位置 / 证据 | 影响 | 复现步骤 | 建议 |
|---|---|---|---|---|---|
| P0-1 | **无实板、无烧录、无外部仪器**：`q/s`、预读、写入中断、启动读取失败、SET/布防、校准全部为主机 HAL 仿真（`tests/test.c` 驱动真实固件 C 源）与离线 Python 用例；仅编译为真实 | `RevF-R2.1/README.md` "硬件尚未打样和烧录"；`tests/run.py:1` "Host HAL simulation, no physical device or time model"；本报告 §4–§6 | 不能支撑检出率、真实停采、动态幅值/脉宽、栈峰值与实物掉电结论；若以 `OK` 作为硬件结论将失真 | 重跑步骤 3–5 可见全部为 `host.exe`/unittest/Tk 假串口 | 首板按 METER.md 采集三档实读；用逻辑分析仪测 PA8(LED)/GA/GB/OUT 与 `STAT` 的 `last/max/eraseMs`；保留原始行；分开列出仿真与实测 |
| P0-2 | **停采时间与新增写入代价无实测**；所选字节数不可当时间，且完整命中/摘要情景比 R2 多 28 B 读回、多 1 次页编程；47 ms 等为注入 | `tests/test.c:245,229,101,303`；`tests/main.h:15`；`PROTOCOL.md:43`；`journal.h:189-193` | 无法宣称 R2.1 的停采更短；若评审把 4060/7356/8156 或 47 ms 当实测会误导 | 运行步骤 4 观察计数；对照 `HAL_GetTick` 宏定义 | 上板用 `STAT` 记录每次 `last/max`、`eraseMs`、`overruns`；与逻辑分析仪脉宽对照；文档统一写"读字节数"，不换算时间 |
| P0-3 | **`SET` 成功≠布防，且目标接近高档时反算门限无法布防；向导不阻止** | `meter.py:16-28`；`studio_f.py:236-263`；`app.c:269-283,307-309`；检测器为 RevC 基线 `RevC/STM32/PowerTraceC/App/detector.h`（`prepare.py` 复制到生成工程，SHA-256 `c21c5732…b5bd`，`advance()` 需 ≥`limit+60 mV` 且 `valid≥200`）；`METER.md` 已提示"需看快照" | 用户看到"板端已确认"却等不到事件；可能被误判为漏检 | 用两套合成值把目标改 4990，计算 raw≈4950，查 `R21` 的 `armed` 恒为 0；或用 `tests/run.py` 的 `limits`/`stall` 场景改 HIGH 前查询 | `threshold()` 校验 `raw+60 ≤ K1 原始均值`（按路）否则拒绝/警告；UI 在"板端已确认"后可选自动发 `q` 显示 `armed`；文档给出有效目标上限公式 |

### P1

| 编号 | 问题 | 位置 | 建议 |
|---|---|---|---|
| P1-1 | 写/读故障覆盖不全：`prepare_slot` 读错不重试不计 `scanErr` 且永久 `storage=0` 至重启；启动扫描只重试 1 次；`valid_header` 不校验 CRC；擦除中断、MAGIC 后回读失败、页编程超时、28 B 写完成但 MAGIC 未写无注入用例 | `journal.h:61-79,104-133,155-195`；`test.c:140-172`；`main.h:17-40` | 增加注入场景与 `STAT` 计数；`scanErr` 纳入 `prepare_slot` 读错；文档列残余失效方式；评估事件期读错小重试 |
| P1-2 | 预读失败路径（`scan_next_slot` 读错→`scanned=4097`）无动态用例，仅静态成立 | `journal.h:89-102`；`test.c` 无对应注入 | 增加预读取错用例并断言 `scanErr` 与后续全扫 |
| P1-3 | 两套合成输入（README vs METER.md / run.py vs meter_test.py）数值不同，易被混引 | `README.md` 开发记录 4；`METER.md` 离线复现；`tests/run.py`；`tests/meter_test.py` | 报告与文档注明各自数据集与对应残差/反算值（本报告 §9.1） |
| P1-4 | 串口主机约定脆弱：发送排队期间不读 RXNE，连续发命令可能 ORE 丢字节；`!` 帧仅 8 位 XOR 校验（双错可漏检）；`q` 状态行 40 ms 超时即丢；`SET` 回执丢失时板端可能已生效而 UI 显示未确认 | `app.c:32-41,250-287,327-345`；`PROTOCOL.md`；`studio_f.py:249-263` | 保持"一发一等"约束并在 UI 强制；超时后自动查询 `q` 核对当前门限；可选给 `SET` 回执重复/序列号；说明 XOR 局限 |
| P1-5 | 配置期间瞬态：`q`/`v`/`1/2/a/?/+/-` 仍停采并重建前窗（`q/s` 除外）；`SET` 不清 DMA 但清 `state`，约 21 ms 重新布防窗口内事件可能漏；`v` 在 <100 帧时 `DCWAIT` | `app.c:213-242,269-283,159-181`；`PROTOCOL.md` | 文档化每次配置后的短暂盲区；首板验收避免在注入窗口内改配置 |
| P1-6 | 运行时栈峰值、Flash 实际擦写耗时、温漂、全量程线性、200 ms 连发真值均未测；链接 RAM 余 1680 B 含 1280 B 栈预留（`RW_IRAM1=6512/8192`） | `README.md` 内存表；map；R2.1 仅改固件，硬件仍 R2 | 上板用调试器测栈水位；逻辑分析仪/`STAT` 测时；按既有 200 ms 空片/回卷各 50 次计划实测 |
| P1-7 | `q` 字段增加后对旧上位机的兼容仅文档声明（`R2.1 Studio` 校验 19 字段；旧 `R2` Studio 收到 `R21` 行会按未知帧丢弃）；旧固件对新 `!` 帧会把字母当未知单字符忽略，静默 | `studio_f.py`；`meter.py:31-49`；`R2` 旧 Studio | 标注"R2.1 功能需 R2.1 上位机"；必要时在协议加版本握手（当前未做） |

### 附加核对（未构成缺陷但需记录）

- 19 字段 `R21` 最长约 141 B（含 LF，独立计算），`out[192]` 足够；`STAT` 8 字段维持原长。
- `q` 位图中 `armed` 与 `post` 互斥（`if post … else if armed`），未选中通道不更新 `state`（`advance` 跳过 `trigger_mask` 外通道），故 `armed` 只反映已选通道。
- `journal_open` 扫描头失败时的 `storage=0` 路径不会改写 NOR（`protected.bin` 与 `nor.bin` 相同）。
- `erase_count` 只在擦除成功时累加；擦除失败本次事件失败并 `storage=0`。

## 11. 类别清单

| 类别 | 内容 |
|---|---|
| 设计目标（文档声明） | R2.1 仅改 U4 固件与电脑端；保留 R2 原理图/PCB/BOM/U7；`q/s` 不停采查询；分级预读与安全写头；手持表三档 + 目标反算 + 临时下发 + 回执；硬件未打样未烧录 |
| 静态审查（本次源码阅读） | `App/app.c`（346 行）、`App/journal.h`（242）、`meter.py`、`studio_f.py` 关键路径、`tests/*`、`retest/verify.py`、`RevF-R2/retest/check_inputs.py`、`PROTOCOL.md`/`METER.md`；发现见 §7–§10 |
| 主机软件仿真（步骤 3–6，实际执行） | 步骤 3：R2 旧版对照 13 项（复用 R2 `tests/run.py` 与 R2 源码）；步骤 4：R2.1 `tests/run.py` 28 项场景（q/s 不停采、后窗 BUSY、超时/坏帧/ORE、SET 原子性、4449 仅 CH1、预读三情形、回卷、写中断/恢复、启动读失败、跨版互读等）；步骤 5：unittest 2 项；步骤 6：Tk 向导 6 组控件/串口分段用例（重试解释器后） |
| 真实编译（本次实际执行） | Keil MDK 5.43 + Arm Compiler 6.24 Rebuild：0 错 0 警；Code 35208/RO 480/RW 28/ZI 6484；BIN 35,720 B、HEX 100,520 B 与归档逐字节一致；RAM 6512/8192，余 1680（栈 1280 在 ZI 内，峰值未测） |
| 独立计算（本次） | 四项散列、ZIP 条目/路径、R2 267 条逐字节对比、R2↔R2.1 目录差异（13 个同名文件变化 + R2.1 新增 9 文件）、两套校准拟合/残差/反算/帧编码、4449 mV 触发通道、读量 4060/7356/8156 分解、R21 行最长 141 B、`mv(1284)=4449`、SPI 4 MHz 下 8 B 块 24 µs 与 4060/7356/8156 B 纯传输 8.12/14.71/16.31 ms（仅总线估计） |
| 未执行的动态/实物项 | 硬件打样、烧录、实板 `q/s` 与暂停毫秒、示波器/逻辑分析仪测量、真实掉电中断、温漂、全量程线性、200 ms 连发实测；未修改任何测试脚本；未操作 EDA、未改工程、未下单 |

## 12. 验收表（预期 / 实际 / 证据 / 下一步）

| # | 项目 | 预期 | 实际 | 证据 | 下一步 |
|---|---|---|---|---|---|
| 1 | ZIP/SHA256SUMS/U4 BIN/R2 epro 哈希 | 4 项一致 | 一致 | §2；`logs/cmd1.out`、`cmd2.out` | 完成 |
| 2 | 8 步退出码 | 均 0；Tk 失败可重试 | 7 步首过；步骤 6 首败(exit1)→重试 0 | `logs/cmd*.meta/.out/.err` | 环境侧补默认 Python 的 Tk |
| 3 | 执行前后 289 项校验 | 两次都 OK | 289/289 两次；磁盘仅多 SHA256SUMS 与空 build 目录 | `logs/cmd1.out`、`cmd8.out`、`out/post-check.txt` | 完成 |
| 4 | R2 基线 267 项 | 逐字节一致 | 267/267 原始字节一致 | `out/post-check.txt` 口径 + 本次脚本检查 | 完成 |
| 5 | 生成工程可重开/编译 | Keil Rebuild 通过且镜像可复现 | 0 错 0 警；BIN/HEX 哈希与归档相同 | `out/compile-summary.txt`、`out/r21build.log` | 实物烧录 |
| 6 | q/s 不停采，位图区分 | mask/armed/post 分开且 q/s 不增 stops | 源码 + `stall`/默认场景断言通过 | `App/app.c:189-211,284`；`tests/test.c:109-125,196-205`；`cmd4.out` | 实板用逻辑分析仪核 PA8 与 STAT |
| 7 | 后窗中查询/配置 | q 可答、配置 BUSY | `R21,1,0,1` 与 `BUSY` 断言通过 | `tests/test.c:125-131`；`cmd4.out` | 实板复核 |
| 8 | 串口超时/坏帧/丢字节/ORE/重启 | SETERR/BUSY/未确认/清确认 | 全部断言通过 | `tests/test.c:109-135,150-160`；`ui.py`；`cmd6-retry.out` | 实板长期老化测试 |
| 9 | NOR 四情形读量 | 4060/7356/8156/回卷擦除 | 与独立分解一致；仅读字节 | `tests/test.c:100-103,229,245,303`；§8.1 | 上板 `STAT` 测停采毫秒 |
| 10 | R2↔R2.1 互读、启动读错、写中断 | 互读字节一致、只读保护、无旧格式误认 | 仿真全通过 | `tests/run.py:59-72`；`test.c:140-172`；`cmd4.out` | 真实 Flash/掉电测试 |
| 11 | 手持表三档与 K4 独立残差 | 两套合成值各自自洽 | 残差 +11.96/−21.46 与 +10/−20（独立计算）；K4 仅核验 | §9.1；`out/indep-calc.txt` | 首板三档实读 |
| 12 | 反算/临时下发/回执/触发通道 | 4460/4431 与 4460/4430；4449 仅 CH1；失败不发 | 与测试断言及独立编码一致 | `tests/run.py:34-46`；`ui.py:92-101`；`out/indep-calc.txt` | 实板 SET/ACK 与 `armed` 复查 |
| 13 | 设置失败不发送错误门限 | 抛错即止 | `threshold` 抛错→`apply` 不 `send` | `meter.py:16-28`；`studio_f.py:236-247`；`meter_test.py` | 完成（静态+单测） |
| 14 | 预算/硬件不变 | 无新增元件 | R2.1 无 hardware/BOM；R2 硬件与 epro 不变 | 目录对比 §2；`RevF-R2.1/README.md` | 打样后按实际报价更新 |

## 13. 手持万用表流程（与 METER.md 对齐的要点，不变更设计）

1. 断电接 TP1(红)/TP2(黑)，确认 SW1 自测档（2–3、5–6）与 J9 断开；接 USB，开 `studio_f.py`「万用表向导」。
2. 断电短接 J9（DB–GND）→ 复电重连 → 点「读取本档」→ 填表值 mV（J9 约 3.32 V）。
3. 主窗口断开串口、拔 USB、取下 J9、复电重连；按 K1 读高档（约 4.98 V）；按住 K4 读中档（约 4.16 V）；每行 100 对、极差 >80 mV 重读并清空后续行。
4. 「核验与预览」：J9<K4<K1，间隔 ≥100 mV，两路 K4 残差 ≤±100 mV 才"通过"；否则禁止下发。
5. 目标 4500 mV 须严格在 J9 与 K1 表值之间且反算在 100–11900；"下发临时门限"前须勾选同板确认、先 `q` 仅当 R2.1 快照且 `post=0` 才发 `!` 帧；只有 `SET,a,b` 与下发值完全相同才显示"板端已确认"。
6. 再点「状态快照」核对新门限与 `armed` 位（`SET` 成功不等于已布防）；重启恢复默认 4500；保存 JSON 包含三档、均值/极差、增益/偏移、K4 残差、目标、反算值、回执（未确认时为空）。
7. 万用表仅证明稳态三档与链路；动态指标与检出率必须另用仪器/实板注入（见 §9.3）。

## 14. 回传 ZIP 内容

`PowerTrace-RevF-R2.1-复测回传包.zip`（见外层说明的 SHA-256）：

- `PowerTrace-RevF-R2.1-独立复测报告.md`（本报告）
- `logs/cmd1..8.{meta,out,err}`、`logs/cmd6-retry.{meta,out,err}`、`logs/env.txt`、`logs/README.txt`（本机路径前缀脱敏为 `<WORK>`/`<PYHOME>`，内容未改）
- `out/indep-calc.txt`、`out/post-check.txt`、`out/compile-summary.txt`、`out/r21build.log`（Keil 重编译日志）
- `checks/pre-check.txt`（步骤 1 输出与清单 SHA-256）、`checks/post-check.txt`（步骤 8 输出与复测后独立重算）

不包含：解压工程、R2/R2.1 源码树、其他项目、会话记录/标识、账号、密钥、个人目录绝对路径、内部推理过程。
