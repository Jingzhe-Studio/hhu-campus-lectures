---
name: hhu-campus-lectures
description: 下载河海大学教学中心本人有权保存的课程录播，按课程、学期和课次筛选，默认课件优先，缺课件时选教师。可独立将本地课程视频或音频转成中文文字稿、SRT 字幕和离线检索回放页，支持断点恢复。
---

# 河海大学课程录播与本地转写

先确定用户需要下载、转写，还是两者。只转写已有文件时跳过平台。只下载时止于结果核验。不要向第三方服务上传课程内容，不要代收账号密码、导出 Cookie 或记录播放链接。

## 脚本位置与安装

令 `$s` 为当前 SKILL.md 所在目录，`$py = Join-Path $s '.venv/Scripts/python.exe'`。以下为 PowerShell 示例。输出到用户工作区的独立课程目录，不要把数据存进技能仓库。

缺依赖时先读 [README.md](README.md)。以系统 Python 运行 `python "$s/install.py" --source cn`。仅下载可加 `--mode download`，只转写用 `--mode local`。已有环境用 `& $py "$s/scripts/doctor.py"` 自检，模式与安装一致。初次配置需联网取得公开依赖和模型。可使用已有可信本地模型。

## 课程下载

核实完整课名与学期。同名班级无法区分时请用户确认。先列出课次可加 `--list-only`。根据任务替换示例参数。

```powershell
& $py "$s/scripts/fetch.py" --course "课程全名" --term "2026-2027第一学期" --out "./课程/录播"
```

- 让用户在新开的临时 Edge 窗口自行完成登录并进入录播列表。默认等待 420 秒，不用回车。不要关闭用户的代理或更改系统网络设置。
- `--view auto` 优先课件，课件缺失才用教师。严格指定机位用 `slides` 或 `teacher`。超时、权限问题或无音轨要单列报告。
- 可重复使用 `--week`、`--period`、`--only`、`--skip`。同类取并集，异类取交集，排除优先。按平台节次使用 period。遇到“第几讲”先按日期和时段排序核对。不要沿用其他课程的停课日。
- 确认课次.json 和下载结果.json 属于本次任务。区分课次和视频分段，核对读取失败、未完成、未尝试、无音轨和已排除项。遇到限流或登录权限问题停止并说明。
- 同一任务可按原参数重跑。不要删除 .lectures 或替换已有同名视频。若只取过列表，本次并没有下载清单可供转录。

### Windows 校园网连接超时

首次运行按默认方式直连。访问学校站点或下载媒体时，若连接超时或 DNS 解析失败，按以下步骤排查。登录等待超时、页面元素未出现或模型下载失败不走此流程。遇到证书错误、登录失效、权限不足或限流，停止并说明原因。

1. 由 Agent 在本机执行下列只读命令。每次排查都重新查询，按 `InterfaceIndex` 匹配同一接口的网络名称和 IPv4 DNS，勿保存或沿用上次的值。

   ```powershell
   Get-NetConnectionProfile | Select-Object Name, InterfaceAlias, InterfaceIndex, IPv4Connectivity
   Get-DnsClientServerAddress -AddressFamily IPv4 | Select-Object InterfaceIndex, InterfaceAlias, ServerAddresses
   ```

2. 结合已连接的网络名称、网卡类型和用户提供的校园网信息确认接口。不要按列表顺序猜测，也不要把 Clash TUN 的 DNS 当作校园网 DNS。无法确定时只问用户当前连接的校园网名称。未连接校园网或没有可用的对应 DNS 时，停止并说明原因。
3. 保留原命令的筛选条件和输出目录，添加或更新 `--campus-index 接口号 --dns 校园网DNS地址`。使用当前接口号和该接口 `ServerAddresses` 中的一个校园网 DNS 地址。只重试一次。若再次打开 Edge，请用户自行登录。重试仍失败时报告失败阶段和原因。

全程保持 Clash、VPN 和系统网络配置不变，不关闭证书校验。

## 转录和交付

中文课默认用 SenseVoiceSmall。紧接下载时用本次成功清单。独立处理本地单个文件或媒体目录时去掉 `--from-report`。目录只扫描顶层。用户要求 Whisper、其他语言或另存音频时，参考 README 的可选方案。

```powershell
& $py "$s/scripts/sense.py" "./课程/录播" --from-report --out "./课程/文字稿" --jobs 4
```

- 依据内存和 CPU 核数调整并发。中断后用相同输入、清单、模型和输出目录恢复。换模型或换清单时使用新输出目录。
- 核对转录结果.json、字幕时间、首尾内容及异常长的空白。无语音或文件不完整时说明原因，勿补写不存在的课堂内容。
- 提供录播、完整文字稿、分节文字稿、字幕和检索回放 HTML 的路径。告知用户自动转写可能误识别术语。网页通过相对路径播放原片，移动时保留目录结构。续跑数据和含课程内容的文件不得混入公开仓库。
