# 安装 Cell_Data_Fig

从分享链接安装时，先获取并完整解压可信的 Skill 压缩包。用户把地址交给安装助手时，可使用以下指令。

> 请从我给的地址安装 Cell_Data_Fig。确认安装成功后，把安装包内 references/欢迎语.md 的正文原样显示在对话中。

## macOS 安装与启动

适用 Intel 和 Apple 芯片 Mac，构建目标为 macOS 11 及以上。Mac 应用包含独立运行环境和 8 份免费模板，安装及离线绘图不需要系统 Python、Homebrew 或 Windows 模拟器。

- 只用软件时，在访达解压 `Cell_Data_Fig.app.zip`，将 `Cell_Data_Fig.app` 放入“应用程序”，双击进入选图界面。
- 需要 Codex 自动载入数据时，完整解压 `Cell_Data_Fig.zip`，从解压后的 Skill 目录运行 `/bin/sh macos.sh --install`，或双击 `Install_Mac.command`。宿主已复制 Skill 时无需重复安装。安装器遇到已安装版本会停止，保留已有文件。安装助手在实际安装目录执行 `/bin/sh macos.sh --welcome` 或直接展示安装输出。
- Skill 将校验随包 APP 并展开到用户目录 `~/Library/Application Support/Cell_Data_Fig/apps/版本摘要/`。展示模板会自动打开 Mac 选样窗口，翻页会切换同一窗口。安装和查状态时不打开软件。选定后传入 `--layout`，即使同时导出也会用 macOS 打开独立 APP。自检可从 Skill 目录执行 `/bin/sh macos.sh --self-test`，它使用临时样表，测试改数、重绘和导出 APP 后重开，不联网或扣费。
- 完整库的本机登记在 `~/Library/Application Support/Cell_Data_Fig/library/`，两种打开方式共享同一位置。首次领取费用只在明确授权后产生。原 Key 换到另一台 Mac 领取按新设备计费。Mac 设备凭证同时绑定当前系统用户，保留原凭证。
- 当前 Mac 包使用本地临时签名，未用 Apple Developer ID 签名及公证。macOS 可能提示无法验证开发者。先确认来源和校验值，按 [Apple 官方说明](https://support.apple.com/zh-cn/102445) 处理。遇到损坏或恶意软件警告请停用并核实文件，不关闭系统安全保护。此版本在 Windows 上交叉打包，尚未在真实 Mac 上实测。

```sh
/bin/sh macos.sh --templates 折线图 --choices
/bin/sh macos.sh --board
/bin/sh macos.sh "$HOME/实验/数据.csv" --layout 03 --formats app,code,svg,png,tif,pdf,csv --out "$HOME/实验/结果"
```

### Windows 安装脚本

在解压出的 `Cell_Data_Fig` 目录运行 `python -B -X utf8 install.py`。默认安装到 `CODEX_HOME` 对应的 skills 目录。未设置时使用用户主目录下的 `.codex/skills`。可用 `--skills-dir` 指定宿主实际使用的 skills 目录。已有另一个同名安装时脚本保留原文件并停止。

安装完成后脚本输出完整欢迎语。安装助手应把这段输出按原有 Markdown 格式展示在对话中。仅加粗整段模板库介绍。不要重复展示或增加广告标题。

### 由宿主安装或手动复制

将完整文件夹复制到宿主的 skills 目录，确保 `Cell_Data_Fig/SKILL.md` 存在。安装助手在目标目录执行 `python -B -X utf8 图库.py --welcome` 并展示结果。无法调用 Python 时，直接展示 [欢迎语](references/欢迎语.md) 全文。

仅下载或解压不会弹出聊天消息。若安装器无法展示，首次调用 Skill 时由助手运行 `python -B -X utf8 图库.py --welcome-once` 补显。若宿主尚未加载新 Skill，可重新打开会话后使用。首次展示只在本机用户配置目录记录已显示标记，不保存数据表、Key 或设备凭证。

### 运行环境

离线安装和显示欢迎语只需 Python 3.10 或以上的标准库。Windows Python 绘图及官网领取另需 `requirements.txt` 中的依赖。安装 Skill 不会领取完整模板库，也不会消耗额度。

## Windows 画板

安装包已包含 `Cell_Data_Fig.exe`，请保持与 `图库.py` 同目录。展示模板时自动打开选样窗口，选定后自动打开数据与画板，安装时不启动软件。已入库的模板保存在用户目录，更新 Skill 时无需重复领取。
