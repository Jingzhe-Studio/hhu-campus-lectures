# campus-lectures

河海大学课堂录播下载与本地转写工具。可作为 Codex Skill 使用，也可以直接在 PowerShell 里运行。

- **获取录播**　本人在临时 Edge 窗口登录。按学期、课程、周次、日期或节次筛选，默认优先课件，缺少课件时选教师。
- **本地转写**　中文默认使用 SenseVoiceSmall 和 Silero VAD，在 CPU 上处理。可选 Whisper。已有本地视频、录音时无需学校账号。
- **检索回放**　生成每节 TXT、SRT 字幕、合并全文和离线网页。跨课次搜索，点击一句话跳回视频，还可以调速、跟随播放。
- **中断恢复**　已完成的视频和语音分段可以复用。安装程序单独下载模型并核对 SHA-256，录播和转写内容留在本机。

这是非官方工具。请只处理自己有权访问和保存的课程。仓库不包含账号、课程内容和模型权重。

## 第一次安装

推荐 Windows 10/11、[Python 3.12 x64](https://www.python.org/downloads/) 和 Microsoft Edge。安装 Python 时勾选 **Add Python to PATH**。中文转写无需显卡。只转写本地文件时不用 Edge。

### 方式一　安装为 Codex Skill

在 PowerShell 中执行以下命令。已有同名技能时请先检查本地改动，避免覆盖。

```powershell
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { "$HOME/.codex" }
$skill = Join-Path $homeDir 'skills/campus-lectures'
git clone https://github.com/Jingzhe-Studio/campus-lectures.git "$skill"
python "$skill/install.py" --source cn
```

看到“安装完成”后，打开新的 Codex 对话，例如输入

> 用 $campus-lectures 先列出本学期《课程全名》的录播，下载第 3 周的课件视角，缺课件就用教师视角，然后转成文字和字幕。

> 用 $campus-lectures 把当前目录里的讲座.mp4 转成文字，生成能点击回听的网页。

### 方式二　不用 Codex 或 Git

[下载 ZIP](https://github.com/Jingzhe-Studio/campus-lectures/archive/refs/heads/main.zip)，解压后进入能看到 `install.py` 的目录，右键打开终端，执行

```powershell
python install.py --source cn
$py = ".\.venv\Scripts\python.exe"
```

安装器在仓库内创建独立的 `.venv`，安装所需的 Python 包和 FFmpeg，并自检环境。再次运行可以补齐缺失的组件。每次新开 PowerShell 窗口时，在仓库目录重新设置一次 `$py`。

| 想做什么 | 安装命令 |
| --- | --- |
| 下载和转写 | `python install.py --source cn` |
| 仅从平台下载，跳过语音模型 | `python install.py --mode download` |
| 仅转写本地文件，跳过浏览器 | `python install.py --mode local --source cn` |
| 自备 SenseVoice 和 VAD 模型 | `python install.py --mode local --no-models` |

`--source cn` 通过 ModelScope 获取 SenseVoice，省略时使用 Hugging Face。首次配置转写需下载约 240 MB 的模型文件，另有 Python 依赖。缓存位于 `~/.cache/campus-lectures/models/`。两种来源使用相同的模型文件校验值。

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

### 查看结果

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

## 可选配置与排错

- **找不到 Python**　运行 `python --version` 检查。如果装了 Python Launcher，也可以把上面安装命令中的 `python` 换成 `py -3.12`。
- **依赖下载慢**　可在当前 PowerShell 中设置 `$env:PIP_INDEX_URL = "https://mirrors.huaweicloud.com/repository/pypi/simple/"` 后重试。这个选项只影响 Python 包。模型下载可换 `--source hf` 或 `--source cn`。
- **手动提供模型**　在 `sense.py` 后增加 `--model 路径/model.int8.onnx --tokens 路径/tokens.txt --vad 路径/silero_vad.onnx`。默认使用 [sherpa-onnx 的 SenseVoice 导出](https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17)、[ModelScope 镜像](https://modelscope.cn/models/WEAAEW/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17) 和 [Silero VAD](https://github.com/snakers4/silero-vad)。请遵守各项目和模型自己的许可条款。
- **CPU 或内存紧张**　将 `--jobs` 降为 1 或 2。每个进程一次处理一个视频，默认每 300 秒保存进度。
- **环境检查**　运行 `& $py scripts/doctor.py`，只装了部分组件时加上与安装一致的 `--mode` 和 `--no-models`。可通过 `LECTURE_FFMPEG` 指定已有 FFmpeg 的可执行文件路径。
- **网络超时**　下载脚本使用临时 Edge 并直连学校站点，不改全局代理。确认已连接校园网，在 Windows 用 `Get-NetConnectionProfile` 和 `Get-DnsClientServerAddress -AddressFamily IPv4` 核实校园网卡及其 DNS。需要时同时指定 `--campus-index 接口号 --dns 校园网DNS地址`。证书错误请先检查网络。登录失效、权限不足或限流时应停止，按平台提示处理。
- **已有同名文件或地址失效**　仅复用已登记且文件信息匹配的录播。服务器支持 Range 且提供可用文件标识时才续传。用原目录重跑获取新的播放地址。保留本机的 `.lectures`、`.sense` 和 `.transcript` 用于恢复。
- **平台页面变化**　下载功能适配河海大学教学中心的网页版录播列表。若平台改版，请先核对课程和机位，报错时只提供脱敏后的错误类型与操作步骤。

### Whisper 备选

需要其他语言或同时导出 WAV 时，可在虚拟环境安装 [OpenAI Whisper](https://github.com/openai/whisper) 并提供可信的本地权重。下例要求事先备好 `medium.pt`，请按实际路径调整。

```powershell
& $py -m pip install openai-whisper
& $py scripts/transcribe.py "$HOME/Videos/讲座.mp4" --model "$HOME/.cache/whisper/medium.pt" --lang auto --audio --out "$HOME/课堂资料/Whisper文字稿"
```

### 维护

在仓库根目录运行 `python -m unittest discover -s tests -v`。测试使用模拟数据，无需校园账号或联网。提交问题或改动前请检查暂存区，避免包含登录凭据、临时播放地址、课件、字幕或个人信息。
