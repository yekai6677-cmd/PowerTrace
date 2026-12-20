# R3 双 MCU 同步固件独立复测

#嘉立创EDA AI生态热身赛

**2026-12-20 开发侧已验包，待 DeepSeek 独立回传。** 固件取自 [db6478a](https://github.com/yekai6677-cmd/PowerTrace/commit/db6478a42badf1bc13669c747f83500ec8d235ea)。本次不更改任何硬件工程、固件或已有测试。R3 硬件评审单独进行。

## 交给复测方

1. 发送[固件复测 ZIP](../../docs/PowerTrace-RevF-R3-Sync-DeepSeek.zip)，同时粘贴[包外任务书](../../docs/PowerTrace-RevF-R3-Sync-DeepSeek-TASK.txt)全文。若只附 ZIP，接收方缺少独立的预期散列。
2. 按任务书先核对字节数与 SHA-256，再解压到全新目录。包内 `TASK.txt` 不含外部摘要。`check_inputs.py` 检查完整文件集及每个文件的内容。清单不包含自身。
3. 收到回传后，另行核验 ZIP、报告、模型来源、失败与重试记录、逐步日志和未执行项。保留原始材料，在公开前脱敏。不要把申请的模型名或下方开发侧执行结果算作厂商实测。

| 交付项 | 值 |
|---|---|
| ZIP | 1,858,158 字节，238 个清单条目，含清单共 239 个文件 |
| ZIP SHA-256 | `6484cb82d4a8dc36be1bfc6c5db8196adc26b1ed7ee6ac24c9fb36d36d45a178` |
| SHA256SUMS 的 SHA-256 | `c5a6af370102dc72ed797fab402185e42b9c7da6b26bd30e4a7fdf74003f468e` |

## 开发侧复核

[验包记录](author-check.json)保存最终包的七步命令、时间、退出码、输出、Keil 编译摘要与镜像散列。`<WORK>` 代替本机临时目录。首版打包第 06 步因缺少 RevF-R2/App/app.c 失败。旧生成器先复制该文件和 journal.h，再覆盖为 R3 文件。补入两个依赖后换目录从头复跑，保留首次失败摘要。

七步均退出 0。两套生成工程共 197 个文件，应用源与送测文件相符。Arm Compiler 6.24 对两个目标分别重编，均为 0 错误、0 警告。生成的两组 BIN、HEX 与送测镜像逐字节相同。首尾清单相同。另从干净 Git 克隆重新打包，ZIP 和包外任务书哈希一致，独立解压后七步通过。仓库的 acceptance、logic 和 build 另行通过。

这些结果覆盖电脑端模拟、离线编译和文件一致性。没有向第三方模型发起调用，没有实物、烧录或动态时序数据。

## 从源码重建复测包

需要有历史提交 db6478a 的 Git 仓库和 Python 3.10 或更高版本。打包入口来自本目录，固件、基础工程、旧版写入器及板级对照文件从固定 Git 对象提取。ZIP 项的时间使用统一的容器默认值，实际开发时间以 Git 和执行日志为准。

```sh
python -B RevF-R3-Sync/retest/package.py build/review/PowerTrace-RevF-R3-Sync-DeepSeek.zip
```

输出 ZIP 及同名 `-TASK.txt`，两条路径均须尚不存在。压缩库差异可能影响重新生成的 ZIP 摘要。正式同题复测请使用上方已发布的原包与任务书。