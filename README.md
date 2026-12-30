# hhu-campus-lectures

河海大学（HHU）课堂录播下载与本地转写工具。可通过 AI Agent 或命令行使用。

- **获取录播**　本人在临时 Edge 窗口登录。按学期、课程、周次、日期或节次筛选，默认优先课件，缺少课件时选教师。
- **本地转写**　使用 SenseVoiceSmall 和 Silero VAD 在 CPU 上转写中文。已有本地视频、录音时无需学校账号。
- **检索回放**　生成每节 TXT、SRT 字幕、合并全文和离线网页。跨课次搜索，点击一句话跳回视频，还可以调速、跟随播放。
- **中断恢复**　已完成的视频和语音分段可以复用。安装程序单独下载模型并核对 SHA-256，录播和转写内容留在本机。

这是非官方工具。请只处理自己有权访问和保存的课程。仓库不包含账号、课程内容和模型权重。

## 安装

### 让 Agent 安装（推荐）

把下面这句话发给你的 AI Agent。它需要支持 Agent Skills 标准，并能在本机执行命令。

```text
请按 https://github.com/Jingzhe-Studio/hhu-campus-lectures 的 README 安装这个 Skill，配好录播下载和本地转写并完成自检。
```

安装完成后，在新会话中试试这条请求。

> 下载本学期《软件需求工程》第 3 周的录播。优先选课件视角，缺课件就用教师视角，再生成文字稿、字幕和能点击回听的网页。

推荐 Windows 10/11 和 [Python 3.12 x64](https://www.python.org/downloads/)。首次安装会下载 Python 依赖和约 240 MB 的模型，无需显卡。下载录播需要 Microsoft Edge，到时由你在浏览器里登录。安装和自检无需学校账号。

### Agent 安装步骤

1. 查阅当前 Agent 的技能目录规则，将整个仓库安装到它的用户级技能目录下，文件夹命名为 `hhu-campus-lectures`。确保 `SKILL.md`、`install.py` 和 `scripts/` 直接位于该文件夹内。已有安装时先检查本地改动，避免覆盖。
2. 在技能目录运行 `python install.py --source cn`（Python 3.10 及以上）。安装器会创建虚拟环境、安装依赖、下载模型并自动自检。
3. 确认安装器输出“安装完成”，再告知用户安装路径和调用方法。若自检失败，报告出错的步骤。安装期间无需打开课程或下载录播。

### 手动安装 Skill

下表以几款常见工具为例。使用其他 Agent 时，按其文档选择技能目录。

| 工具 | 用户级安装目录 | 新会话中的调用示例 |
| --- | --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | `~/.agents/skills/hhu-campus-lectures` | `$hhu-campus-lectures 列出本学期《软件需求工程》的录播` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/hhu-campus-lectures` | `/hhu-campus-lectures 把当前目录的讲座.mp4 转成文字和字幕` |
| [OpenCode](https://opencode.ai/docs/skills/) | `~/.agents/skills/hhu-campus-lectures` 或 `~/.config/opencode/skills/hhu-campus-lectures` | `使用 hhu-campus-lectures 下载第 3 周《软件需求工程》的课件视角` |

在 PowerShell 中运行以下命令。将第一行的 `$dir` 设为当前工具的技能目录，不要在末尾加上 `hhu-campus-lectures`。支持 `~/.agents/skills/` 的工具可以共用下面这份安装。

```powershell
$dir = "$HOME/.agents/skills"
$skill = Join-Path $dir 'hhu-campus-lectures'
git clone https://github.com/Jingzhe-Studio/hhu-campus-lectures.git "$skill"
if ($LASTEXITCODE -eq 0) { python "$skill/install.py" --source cn }
```

没有 Git 时，可[下载 ZIP](https://github.com/Jingzhe-Studio/hhu-campus-lectures/archive/refs/heads/main.zip)。将解压后含 `SKILL.md` 的文件夹改名为 `hhu-campus-lectures`，放入对应工具的技能目录，进入该文件夹运行 `python install.py --source cn`，确认自检通过。

### 独立使用命令行

无需安装 AI 助手或配置 API 密钥。[下载 ZIP](https://github.com/Jingzhe-Studio/hhu-campus-lectures/archive/refs/heads/main.zip)，解压后进入能看到 `install.py` 的目录，打开 PowerShell 执行

```powershell
python install.py --source cn
$py = ".\.venv\Scripts\python.exe"
```

安装器会创建独立的 `.venv` 环境并完成自检。每次新开 PowerShell 窗口时，在仓库目录重新设置一次 `$py`。

## 命令行用法

### 手头已有视频

把下方示例文件名改为自己的视频或录音路径。也可以传入一个只含目标媒体的文件夹，程序只扫描顶层。

```powershell
& $py scripts/sense.py "$HOME/Videos/讲座.mp4" --out "$HOME/课堂资料/讲座文字稿" --jobs 1
```

### 从学校下载并转写

请先连接能够访问学校平台的网络。使用平台显示的完整名称，示例中的课名和学期需要替换。

```powershell
$course = "课程全名"
$term = "2026-2027第一学期"
$work = "$HOME/课堂资料/$term/$course"

# 可选。只列出课次，不下载。
& $py scripts/fetch.py --course $course --term $term --out "$work/录播" --list-only

# 下载第 3 周。要下载全学期时去掉 --week 3。
& $py scripts/fetch.py --course $course --term $term --out "$work/录播" --week 3

# 核对本次下载结果后，转写清单中成功的文件。
& $py scripts/sense.py "$work/录播" --from-report --out "$work/第3周文字稿" --jobs 4
```

每次运行下载命令会打开临时 Edge 窗口。自行登录并进入录播列表，程序自动继续。不要在核对课次时手动翻页。每次运行都需要新的登录会话。

| 下载参数 | 用法 |
| --- | --- |
| `--view auto` | 默认课件优先。严格只要课件用 `slides`，只要教师用 `teacher`。 |
| `--week 3 --week 4` | 选中第 3、4 周。 |
| `--period 2` | 按平台的第 2 节次筛选，与全学期的第 2 讲含义不同。 |
| `--only 2026-09-17` | 只下载指定日期。 |
| `--skip 2026-10-01` | 排除指定日期，适合确认停课时使用。 |
| `--login-timeout 900` | 登录等待时间改为 900 秒，默认 420 秒。 |

周次、节次和日期可以重复传入。同类选项取并集，不同类取交集，排除日期优先。一次课含多段时会保留每一段。

## 查看结果

```text
课堂资料/
  录播/
    *.mp4
    课次.json
    下载结果.json
  第3周文字稿/
    检索回放.html
    完整文字稿.txt
    分节文字稿/*.txt
    字幕/*.srt
    转录结果.json
```

用浏览器打开 **检索回放.html**。若需移动文件，把录播与文字稿两个目录一起搬走并保持相对位置。跨盘符生成的链接可能使用绝对路径。网页本身内嵌全部转写文本，请按课程资料保管。

检查下载结果和转录结果里的失败项。自动识别可能漏听，术语、公式和数字请回听原声。中断后原样重跑即可。换学期或课程时新建工作目录，换模型或更换输入清单时新建文字稿目录。

<details>
<summary><strong>可选配置与排错</strong></summary>

### 安装选项

| 想做什么 | 安装命令 |
| --- | --- |
| 下载和转写 | `python install.py --source cn` |
| 仅从平台下载，跳过语音模型 | `python install.py --mode download` |
| 仅转写本地文件，跳过浏览器 | `python install.py --mode local --source cn` |
| 自备 SenseVoice 和 VAD 模型 | `python install.py --mode local --no-models` |

`--source cn` 通过 ModelScope 获取 SenseVoice，省略时使用 Hugging Face。模型缓存目录为 `~/.cache/campus-lectures/models/`。两种来源使用相同的模型文件校验值。

### 环境与下载

- **找不到 Python**　运行 `python --version` 检查。安装 Python 时勾选 **Add Python to PATH**。如果装了 Python Launcher，也可以把上面安装命令中的 `python` 换成 `py -3.12`。
- **依赖下载慢**　可在当前 PowerShell 中设置 `$env:PIP_INDEX_URL = "https://mirrors.huaweicloud.com/repository/pypi/simple/"` 后重试。这个选项只影响 Python 包。模型下载可换 `--source hf` 或 `--source cn`。
- **手动提供模型**　在 `sense.py` 后增加 `--model 路径/model.int8.onnx --tokens 路径/tokens.txt --vad 路径/silero_vad.onnx`。默认使用 [sherpa-onnx 的 SenseVoice 导出](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17)、[ModelScope 镜像](https://modelscope.cn/models/WEAAEW/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17) 和 [Silero VAD](https://github.com/snakers4/silero-vad)。请遵守各项目和模型自己的许可条款。
- **CPU 或内存紧张**　将 `--jobs` 降为 1 或 2。每个进程一次处理一个视频，默认每 300 秒保存进度。
- **环境检查**　运行 `& $py scripts/doctor.py`，只装了部分组件时加上与安装一致的 `--mode` 和 `--no-models`。可通过 `LECTURE_FFMPEG` 指定已有 FFmpeg 的可执行文件路径。
- **学校平台连接超时**　请先确认已连接校园网。使用 Skill 时，Agent 会在 Windows 上检查当前网卡和 DNS，确认校园网线路后自动重试一次。无需关闭 Clash 或修改系统代理。直接运行命令行时，可按下方说明手动指定。
- **已有同名文件或地址失效**　仅复用已登记且文件信息匹配的录播。服务器支持 Range 且提供可用文件标识时才续传。用原目录重跑获取新的播放地址。保留本机的 `.lectures` 和 `.sense` 用于恢复。
- **平台页面变化**　下载功能适配河海大学教学中心的网页版录播列表。若平台改版，请先核对课程和机位，报错时只提供脱敏后的错误类型与操作步骤。

### 命令行手动指定校园网网卡和 DNS（Windows）

在 PowerShell 中运行以下命令。先根据校园网名称找到 `InterfaceIndex`，再按同一个编号查找 `ServerAddresses` 中的 IPv4 DNS 地址。

```powershell
Get-NetConnectionProfile | Select-Object Name, InterfaceAlias, InterfaceIndex
Get-DnsClientServerAddress -AddressFamily IPv4 | Select-Object InterfaceIndex, ServerAddresses
```

在原下载命令末尾加上 `--campus-index 接口号 --dns 校园网DNS地址`，将两处占位值换成刚查到的值。网络切换后请重新查询。参数仅对本次运行生效。遇到证书错误、登录失效、权限不足或限流时，请停止重试并按平台提示处理。

</details>

## 维护

在仓库根目录运行 `python -m unittest discover -s tests -v`。测试使用模拟数据，无需校园账号或联网。提交问题或改动前请检查暂存区，避免包含登录凭据、临时播放地址、课件、字幕或个人信息。
