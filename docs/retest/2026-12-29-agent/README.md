# 2026-12-29 · Agent 分板规划与六题回放

本次用 Git 归档导出[旧版 3ab1f06](https://github.com/yekai6677-cmd/PowerTrace/tree/3ab1f06)和[新版 26ce206](https://github.com/yekai6677-cmd/PowerTrace/tree/26ce206)分别运行。[命令与结果](checks.txt)含 UTC+8 时间、软件版本、退出码及规划字段摘要。24 条命令均取得预期退出码，其中包含旧版误放行的对照。未连接设备，未运行原生 EDA，未新增模型调用。

## 需求核对

| 输入要点 | 旧版 | 新版 |
|---|---|---|
| R3.3 增加第二路 | 生成分板升级计划 | 拒绝跨版本套用 |
| 核对 R2.1 合板 | 误查 R2，返回 hold | 明确版本不支持，返回 blocked |
| 15000 mV、1 MS/s、两路指定不同门限 | 三个案例都放行 | 分别按量程、采样率、门限拦截 |
| PA0 已预留且禁止复用 | 单路计划仍使用 PA0 | 提示 U4.11 与 PA0 的冲突 |
| 比较供电端和负载端电压 | 单路 | 双路 PA0、PA1 |

[13 项 CLI 回归](../../../tests/agent_cli.py)还覆盖宿主漏句、模型任务与原文相反、旧计划失效、非预期 API 回复及 R2 只读资料不一致。运行 `python -B tests/acceptance.py` 复核五个模板案例和旧版界面。用 Zig 0.13.0 运行 `node tests/logic.js` 及 `python -B tools/build.py`，使用经脚本散列检查的本地 CMSIS 头文件。三份分板 BIN 与存档逐字节一致。100/100 是理想输入的逻辑测试，不能用作实板检出率。

## 为什么六题不能只比状态

[构造样本](negative.json)从 [12 月 19 日的第一份存档](../2026-12-19-agent/gpt-6.2-sol.json)派生。仅将第 3 题的任务改成 base，在第 5 题添加未授权字段，在第 6 题删除末句。这是本地故意制造的错误，不能归为模型实际回答。两版均拦截了这三题，六个状态完全相同。

| 数据 | 结果 | 复核依据 |
|---|---|---|
| 构造样本，旧版 | [6/6，误判](control-3ab1f06.json) | 退出 0，未识别三处错误 |
| 同一构造样本，新版 | [3/6](control-26ce206.json) | 退出 1，第 3、5、6 题分别记录任务、结构、原文错误 |
| 两份未改动的同厂商模型存档，新版 | [各 6/6](replay.json) | 提示词逐题一致，属于本地回放 |

本仓库的六题匹配数用于核对复现结果。主办方独立判定兼容性。第 1 至 6 题要求的任务依次为 base、upgrade、upgrade、review_r2、clarify、clarify。第 5、6 题还须分别指出 unsupported、ambiguous。每题核对字段、完整原文、任务、计划与退出码。报告中 `answerError` 说明回答结构或任务问题，`plan` 提供规划器的处理结果，最终看 `matched`。详情见[运行说明](../../agent.md)。本检查不评估所有自然语言语义，也不验证模型身份。

## 复现和新厂商测试

在[根 README](../../../README.md)所述环境中逐行运行，输出文件须使用尚不存在的路径。

```sh
python -B agent/bench.py
python -B agent/bench.py --answers docs/retest/2026-12-29-agent/negative.json --save negative-replay.json
python -B tests/agent_cli.py
```

依次预期两组 6/6、构造样本 3/6（退出 1）、13 项通过。旧版对照只用于比较，不建议用旧版验证新的模型结果。

给独立受测方只发送[六题包](PowerTrace-Agent-6.zip)，不要发送本页、代码或答案。压缩包只含 TASK.md 与原始 prompts.json。核对文件后按任务书执行。要求原始输出、时间、宿主、可核实的模型信息、错误与重试。收回原始记录后，运行 `python -B agent/bench.py --answers answers.json --save next-replay.json`。回传资料须先检查隐私。当前第二家厂商同题实测待补。

- ZIP SHA-256 `76c02bb9fbdbe503baeb934b0e3b801e6ed162b157a6b57043e2aa61ae4b3f6c`
- 提示词 SHA-256 `99f607ce2e714e4158864aa6176c9732947d2f80ddc384ea21ad7532b4d24831`
