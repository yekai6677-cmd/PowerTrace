# 用一句话生成可检查的 PowerTrace 方案

从[根 README](../README.md)安装 Python 和 Node.js，在仓库根目录运行。以下演示无需联网、付费或打开 EDA。**分板生成**只对应单通道主机、增量双通道和独立故障源三个模板。**R2 合板**只允许审查。每次规划都会替换本地 `build/plan.json`，请先另存要保留的结果。

## 让宿主大模型解释需求

```sh
python -B agent/wish.py "我想把供电端和舵机那端的波形放在一起看，原接口保留" --prompt
python -B agent/wish.py "我想把供电端和舵机那端的波形放在一起看，原接口保留" --intent examples/intent-upgrade.json
```

第一步输出 `awaiting_model` 和 `messages`。将 messages 的 system 和 user 分别交给宿主模型，要求仅输出 JSON。第二步使用仓库内[已保存的回答](../examples/intent-upgrade.json)演示回放。换成自己的 UTF-8 JSON 文件或用 `--intent -` 从标准输入读取即可复测。预期得到 `ready`、`extend`、双路 PA0/PA1 和保留原板框、原布局、原走线、CH1 的锁定项。

模型负责识别用途和给原句分类。宿主须保留所有分句及顺序，不能添加命令。任务限定为 base、upgrade、source、review_r2、clarify。脚本核对分句、限定字段、已知冲突和模板能力，遇到 unsupported 或 ambiguous 即停止。文本核对能发现漏句，仍可能漏掉同一句里的隐含要求。生成前须逐条核对原话、引脚和规格。

| 状态 | 退出码 | 含义 |
|---|---|---|
| awaiting_model | 0 | 只有提示词，未生成计划 |
| ready | 0 | 已形成分板计划，未批准投板 |
| blocked | 2 | 需求冲突、输入异常或证据不一致 |
| hold | 3 | R2 记录可核对，仍不允许投板 |

新调用先使旧计划失效。执行入口再次核对原始输入散列、状态与重新计算的完整方案。散列用于一致性检查，不提供身份认证。只有对已授权的分板任务才考虑显式加 `--eda`，联网规划及生成提示词均不能与它同时使用。审查合板不会进入生成流程。

## 固定模板边界

- 比较供电端或电源端与负载端电压时选择双通道。单通道与双路要求同时出现时停止。固定引脚为 U4.11 / PA0 和 U4.12 / PA1，检测到预留冲突时提示确认。
- 支持按 V、mV、伏、毫伏核对 0–12 V 范围。采样率请明确写成 10 kS/s 或 10000 Hz。每次出现门限或阈值都需与 4500 mV 一致。未识别的采样率表述需要澄清。
- 只读投板检查只核对 R2 原版。明确指定 R2.1、R3.3、Rev G 等其他工程时停止，不代用分板。识别基于有限的中文表达和编号模式，电阻位号与板号相似时可能保守拦截。生成前请核对具体版本、通道和引脚。

## 同题比较

运行 `python -B agent/bench.py` 回放[两份宿主回答](retest/2026-12-19-agent/README.md)。换厂商时，按[固定提示](retest/2026-12-19-agent/prompts.json)顺序给出六次独立请求，在不展示参考答案的条件下保存六个提案组成的数组，再执行以下命令。输出文件必须是新路径。

```sh
python -B agent/bench.py --answers my-answers.json --save my-replay.json
```

[固定判据与复测包](retest/2026-12-29-agent/)给出逐题判据和错误对照。六份结果应组成 UTF-8 JSON 数组，整个文件不超过 32000 个字符。退出 0 表示六题匹配，1 表示存在不匹配，输入文件不可解析或提示词不一致时退出 2。先看每题 `answerError`，再核对 `plan` 和 `matched`。请保留首次失败记录。

[WorkBuddy 六题核验](deepseek/2026-12-29-agent/)中，`proposedTask` 保留合法的模型任务名。`stateMatched` 仅比较状态和退出码，不可用于代替严格判定 `matched`。第 5 题虽被正确拦截，模型任务仍不匹配。规划器列出不支持或有歧义的原句，并补充已识别的模板限制。

另存模型选择记录、宿主版本、实际起止时间、错误和重试。发布前剔除令牌、会话及私人路径。回放记录只包含本地核验，不能单独证明厂商调用。比赛说明见[活动页](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)及[官方问答](https://oshwhub.com/article/article_lmhssouw)。

## 可选的在线接口

仅在同意发送分句且接受可能产生的费用时使用。先在本机环境中配置对应的 OPENAI_API_KEY 或 DEEPSEEK_API_KEY，模型 ID 换成账户实际支持的 JSON 输出模型。不要把密钥写入命令、聊天或仓库。

```sh
python -B agent/wish.py "舵机起转时板子重启，帮我记录5V跌落" --provider openai --model MODEL_ID
python -B agent/wish.py "舵机起转时板子重启，帮我记录5V跌落" --provider deepseek --model MODEL_ID
```

适配器依照 [OpenAI](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) 和 [DeepSeek](https://api-docs.deepseek.com/api/create-chat-completion/) 的 Chat Completions 格式，只发送系统提示、分句和请求参数，不上传工程。失败时停止，不自动改用本地模板。此轮只用模拟 HTTP 响应测接口处理，尚未对两家 API 实呼验收。

## 从一次拦截理解嵌入式限制

运行 `python -B agent/wish.py "增加第二路电压，记录窗口改成1秒"`，打开 `build/plan.json` 查看 reasons。每路每秒 10000 点，两路、每点 2 字节，保留整秒原始样本就需要 40000 字节。仅 MCU 的 8 KiB RAM 无法容纳，还要留出栈空间。当前窗口 100 ms 有效数据 4000 字节，1024 帧环形缓存占 4096 字节。若想延长窗口，需先评估降采样或外存写入时序。这项演算无需示波器。
