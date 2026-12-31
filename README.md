# Badminton Rally Studio 2.0

**简体中文** · [English](README.en.md)　｜　[手机竖屏小视频效果](#手机竖屏小视频效果) · [多场合并快剪](#多场合并快剪) · [多人轮转赛](#多人轮转赛) · [安装](#安装) · [开始复盘](#开始复盘) · [导出文件](#导出文件)

把一段固定机位的羽毛球录像交给 Codex。它会剪掉捡球和等待，保留从发球到死球的完整回合，再生成球路视频、逐分解说和慢放复盘。多人轮转赛支持多段续拍、正字计分和逐轮小结。

| 纯净快剪 · 看站位 | 球路叠加 · 看这一拍的飞行路线 |
|:---:|:---:|
| [![纯净版中球员在后场准备回球](docs/clean.webp)](docs/clean.webp) | [![同一帧叠加黄色球路和回合编号](docs/trail.webp)](docs/trail.webp) |

两图来自同一回合的同一帧。点击可查看大图。实拍示例已模糊球员和旁观者的面部、球衣文字。**平时导出的视频不会自动打码。**

## 2.0 如何复盘

1. **查漏球**　程序根据发球位置和可见场线估算本场侧界。证据不足时保留全宽。Codex 回看切点、边缘轨迹、球位跳变和空档中的连续飞行。发现串球时，可只排除指定时段内的小块区域，保留同一位置的其他击球。疑点只提示复核，不自动补分。
2. **看战术**　打开 `review.html`，点九宫格回看本人击球区和对手接球区。对照发接发、对手上手或低手回击，以及双打阵型。实际落地区单列。没有看清的区域留空。
3. **看动作**　按近场、远场和击球类型查看已核对的样本。用准备、架拍、触拍、收拍、回位五个时点对照动作。手动核对站稳时刻后才计算回位用时。跨场比较须先确认同一人。
4. **选看点**　未指定精彩回合时，程序按球路覆盖、击球变化和回合间隔等条件选出最多四个标记和两段慢放。可指定其他回合。

只想看剪辑和动作时，可以说「不写终场胜负」。普通单双打将关闭比分和胜负推断。**标准保存**默认保留原片、纯净快剪、视频号成片和本地复盘资料。详见[导出文件](#导出文件)。

## 手机竖屏小视频效果

**视频号版**保留完整球场。跟着黄色轨迹看球，再用 **0.5 倍慢放**看击球动作。片尾画面定格后，**本场小结**上滑覆盖球场。

<p align="center">
  <a href="docs/portrait.gif"><img src="docs/portrait.gif" width="360" alt="视频号版循环演示球路追踪、精彩回合慢放和片尾小结上滑"></a>
</p>

动图和静帧中的实拍画面已打码。解说、比分和统计均为演示数据。

| 逐分解说 | 0.5 倍慢放 | 片尾小结 |
|:---:|:---:|:---:|
| [![当前回合、精彩回合和时间轴](docs/rally.webp)](docs/rally.webp) | [![分步观察准备、击球和回位](docs/replay.webp)](docs/replay.webp) | [![分数、接球区域和下场练习](docs/summary.webp)](docs/summary.webp) |

默认只生成一份竖屏视频，采用 **9:16，1080 × 1920，60 帧/秒**。视频和复盘页的固定标签为中文。下方功能以普通双打为例，轮转赛使用[专用计分牌和小结](#多人轮转赛)。

- **找回合**　数字格高亮当前回合。每页 10 列，最多 4 行，共 40 个位置。最多 4 个精彩回合标有金色星号和开始时间。
- **跳转复盘**　打开 `channels-review.html`。播放球路段时，点画面里的数字即可回到对应回合的发球前。点页面下方的星标或章节按钮可直接跳转。
- **看进度**　底部时间轴按球路、分析、慢放和总结的实际时长分段。在复盘页上可拖动定位。直接播放 MP4 时，画面内的编号、星标和时间轴只作提示。
- **看动作**　选 1 至 2 个回合半速回放。正片保留现场原声。慢放只铺轻微的场馆环境声。
- **定练习**　片尾定格球场，小结上滑至全屏，列出接球分布、待核实回合和下场练习。

### 视频号发布

上传 `trail-channels.mp4`，再选择 `cover.jpg` 作为个人主页和分享卡片的封面。视频号版将回合数字格和精彩回合的开始时间上移，减少平台文案和控件的遮挡。发布前请用手机预览，检查底部时间轴是否清晰可见。

<p align="center">
  <a href="docs/cover.webp"><img src="docs/cover.webp" width="360" alt="3:4 双打复盘封面示例，使用打码实拍和演示数据"></a>
</p>

封面从精彩回合取景。想换画面时，可以告诉 Codex「封面请用第 5 回合击球的一瞬间」。这不会改变视频时长或回合编号。

## 多场合并快剪

把多场独立比赛的录像目录或已有剪辑交给 Codex。整条视频只放一组片头精选，然后按实际比赛顺序播放每场的全部回合。

> 用 $badminton-rally-review 把这个目录里的比赛合成一条视频号竖版快剪。开头放 5 个精彩多拍，正片保留每场所有回合。标明搭档、对手和已确认的终场比分。

- **先排场次。** Codex 核对开机时间、场上阵容和换边。赛程轮次可以和实际顺序不同。已有横版剪辑表中的旧片头与赛果页不会重复插入。
- **全场选一次。** 候选均有双方完整击球记录时优先选拍数最多的回合。记录不全时按发球至死球的时长排序，排序并列时优先选已标星回合。重发、边界存疑或明确排除的回合不进片头。候选不足 5 个时只用合格片段。
- **保留比赛过程。** 精选按实战顺序播放，在正片原位置也会出现。保留全宽球场和现场原声，只在剪接处淡入淡出。每个精选和每场比赛都有章节。离线回放页支持按场次或回合跳转。

安装后，Codex 会在本地整理[比赛清单](skills/badminton-rally-review/references/compilation.md)。每场需要可读取的原片，以及已复核的回合切点或原有工程。手动运行时，在仓库根目录先预览选球，再导出视频。

```powershell
$entry = 'skills/badminton-rally-review/scripts/match.py'
python -I -B -X utf8 $entry work/matches.json compile --plan-only
python -I -B -X utf8 $entry work/matches.json compile
```

没有可用的 NVIDIA 硬件加速时，给导出命令加 `--software`。在 `outputs` 下查看竖版视频 `matches.mp4`、封面 `cover.jpg` 和回放页 `review.html`。清单、录像和输出只保存在本地。

## 多人轮转赛

默认先到 **100 分** 获胜。任一队累计先到 **10、20、30……** 时换人。两队都保留原分数。例如第一轮结束时 B 队 6 分、A 队 10 分，下一轮就从 **6∶10** 接着打。B 队如果反超并先到 20 分，这一轮可以拿到 14 分。

**左边固定为 B 队**（青色，开场远场），**右边固定为 A 队**（浅黄绿，开场近场）。换边后只更新近场和远场标签。每得 1 分写一笔「正」，5 分写满一个字，100 分写满 20 个。

[![轮转赛计分牌左 B 右 A，片尾小结仅显示轮次与累计 B∶A](docs/rotation.webp)](docs/rotation.webp)

左图中，B 队以 20∶18 反超，写满第 4 个「正」。右图第 2 轮记录了这次换人时的累计比分。球场画面沿用已模糊人脸的 README 示例，比分和解说均为虚构。

### 给 Codex 两段录像

```text
$badminton-rally-review "D:\Badminton\part-1.mp4" "D:\Badminton\part-2.mp4"
这是同一场多人轮转赛，请按实际换人分轮。
```

一段录像也能使用。如果赛制不同，或开拍时比赛已开始，可以补充换人规则和开场报分。Codex 按球衣、下装、护具和鞋色核对阵容。单纯换边、换球场或暂停续拍都沿用原轮次。

- **核分**　先看末拍、落点和现场反应。只有在同段、同轮、同阵容、同站边且录像连续时，才可用下一球发球方推断胜方。待核球和重发球都不加分。缺录不补分。
- **校准**　用可信的现场报分校准累计分，单独记录差额。若两轮之间录像连续，换人后首球前的报分也用作上一轮的结束比分。若有缺录，只校准新一轮的起分。遇到比分与换人节点不符时回看录像，不为凑整十补分。
- **核对终场**　Codex 分别核对末球归属和终场比分。证据充分时，Codex 自行核实，你无需填表。它从末球前的比分重算，只给赢下这一球的队加 1 分，再核对双方的终场分数。此前的待核球仍单独标记。
- **有疑问先问你**　如果末拍被挡、报分互相矛盾，或比分没有注明队名，Codex 会暂停导出。它会列出原片编号、时间和球前比分，再请你确认两件事。最后一球归哪队？左侧 B 队（开场远场）和右侧 A 队（开场近场）各得多少分？如果仍对不上，Codex 会继续核对，不会改判其他球来凑分。
- **声音**　每个回合用固定幅度调低现场原声，轻减低频轰鸣。保留说话声、脚步声和击球声，不分离人声。近处聊天盖过击球声时，再调低整个回合的音量。慢放隐藏比分。慢放和片尾只留本场实录的轻微场馆声。
- **片尾**　「本场小结」上滑至全屏。表格只留「轮次」和「累计 B∶A」两列。10 轮以内用一页，超过 10 轮时尽量均分到多页。每页 10 秒，含转场。视频在小结页结束。只有你明确要求保留待核结果时，Codex 才会导出标有「终场待核」的版本。
- **回看**　在本地复盘页点轮次、回合、球衣照片或精彩慢放。页面和逐分表保留每轮得分、校准差额和疑点。可试算任一待核球结束时的比分。试算不影响已确认的终场、视频或逐分表。

[查看轮转赛标注和命令](skills/badminton-rally-review/references/rotation.md) · 换人和裁判判罚需要结合画面复核。计分牌显示录像记录，终场结果以现场确认为准。

## 个人动作复盘

确认本场球员后，Codex 可以从原片逐拍核对衣着与动作，在视频号正片之外制作一份私人复盘。也可以只做动作分析，复用这场比赛已有的逐拍表。

> 分析这场羽毛球比赛。开场近场穿蓝衣的是我。请比较我的接发和收步，给出三项以内的练习。

- **先看动作**　用半速慢放和定格看准备、触拍与回位。肩臂和髋腿使用两种颜色。同类动作按触拍时刻上下同步对照。
- **再看结果**　离线报告含每拍五帧连拍。若已逐拍核对对手回击，对照区还显示对手触拍时的全场画面。两次触拍之间的时间不能直接当作回位用时。
- **安排训练**　报告说明本场依据、具体练法和下次如何复测。首次保留基线。确认是同一位球员后，才可合并往期记录。

这个流程需要 Codex 审片并标注本人位置。遮挡时会跳过不可靠的片段。远场单机位通常无法可靠判断手腕发力、前臂旋转、脚尖角度和真实转髋角度。多人轮转赛仍以队伍为单位计分。

完成下方常规安装后，首次使用时让 Codex 按[动作复盘说明](skills/badminton-rally-review/references/motion.md)在项目根目录创建独立的 Python 3.12 环境，安装[动作依赖](skills/badminton-rally-review/scripts/motion/requirements.txt)，下载并校验 MediaPipe 模型。常规剪辑可跳过这一步。姿态识别在本机运行。

打开个人交付目录的 `index.html`。把 `motion.mp4`、`shots-motion.csv`、`训练计划.md` 和 `history.csv` 留在同一目录。所有个人输出只保存在本机。

## 安装

这是一个 [Codex Skill](https://developers.openai.com/codex/skills/)。它给 Codex 提供看球、标注和剪辑的步骤及本地工具。安装一次后，在不同工作区都能调用 `$badminton-rally-review`。

**推荐环境**　Windows、PowerShell、Codex、Git、Python 3.12 和 FFmpeg。请确认终端能运行 `git`、`python`、`ffmpeg` 和 `ffprobe`。FFmpeg 需要支持 `ass`、`zscale`、`libx264`、`ffv1` 和 `aac`。没有 NVIDIA 显卡也能运行。

**竖版字体**　程序优先读取 `C:\Windows\Fonts\NotoSansSC-VF.ttf`。没有该文件时，请确保系统有微软雅黑常规和粗体（`msyh.ttc`、`msyhbd.ttc`）。

**让 Codex 安装**　把下面这段话发给 Codex 即可。也可以展开手动安装步骤。

```text
请按 https://github.com/ottoKae/badminton-rally-studio 的 README，在 Windows 上为当前用户安装 badminton-rally-review。
先检查环境。安装 Python 依赖，运行 tools/prepare.py --fetch，确认 6 项校验都通过。
复制完整 Skill 后验证 match.py --help。保留已有安装和本地修改。
```

<details>
<summary><strong>手动安装 · 在空目录打开 PowerShell，复制整段运行</strong></summary>

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $name = 'badminton-rally-review'
    $target = Join-Path $HOME ".agents\skills\$name"
    $venv = Join-Path $HOME ".venvs\$name"
    if ((Test-Path $target) -or (Test-Path "$HOME\.codex\skills\$name")) {
        throw 'Skill already installed. Compare your local changes first.'
    }
    git clone https://github.com/ottoKae/badminton-rally-studio.git
    if ($LASTEXITCODE) { throw 'Clone failed' }
    Set-Location badminton-rally-studio
    python -m venv $venv
    if ($LASTEXITCODE) { throw 'Could not create the virtual environment' }
    $py = Join-Path $venv 'Scripts\python.exe'
    & $py -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw 'Python dependencies failed' }
    & $py -B tools/prepare.py --fetch
    if ($LASTEXITCODE) { throw 'Component check failed' }
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    Copy-Item -LiteralPath ".\skills\$name" -Destination $target -Recurse
    & $py -I -B -X utf8 "$target\scripts\match.py" --help
    if ($LASTEXITCODE) { throw 'Skill entry point failed' }
}
```

看到 6 行 `OK` 和包含 `scan`、`build`、`publish`、`verify` 的帮助信息，说明组件已就绪。安装过程会从 GitHub 下载缺少的脚本、配置和模型权重，按固定版本校验文件内容。只复制仓库里的 Skill 子目录会缺少这些文件。

</details>

安装后，在 Codex 中输入 `$` 查找 `badminton-rally-review`。若未显示，重启 Codex。已有安装的用户应先比较两个版本的修改。

## 开始复盘

在可写工作区给 Codex 发送视频的完整路径。也可以明确指定 Skill。把下面的路径换成自己的文件。

```text
$badminton-rally-review "D:\Badminton\match.mp4"
```

想分析个人表现，可以补一句「开场近场左侧穿蓝衣的是我，请区分我和搭档的失误」。没有身份信息时，按队伍复盘。只想要横版，可以说「只导出纯净快剪和横版球路」。

- **拍摄条件**　尽量把全场、球网和双方底线都拍进画面。直接支持画面方向正确、从 0 秒开始、有音轨的 1920 × 1080 横版录像，色彩为 BT.709 或 HLG。其他规格先让 Codex 检查，必要时转成兼容副本。
- **如何判断**　Codex 逐分查看发球、末拍和中间空档。模型跟踪画面中的羽毛球。遮挡时轨迹可能中断。对手接球区与球实际落地区分开统计。根据下一分发球方判断的胜负会标明为推断。

## 导出文件

多场合辑独立导出 `matches.mp4`（1080 × 1920，60 帧/秒）、`cover.jpg`（3:4）、`review.html` 和 `delivery.json`。播放时请把四个文件放在同一目录。

每次运行在当前工作区生成 `outputs/<视频名>-<运行编号>/`。先打开 `review.html`。移动文件时请保留整个交付目录。三种模式都保留原片。已有归档不受影响。

| 保存模式 | 普通单双打保留的比赛视频 | 复盘页默认播放 |
|---|---|---|
| 标准 `standard`（默认） | 视频号版、横版纯净快剪 | 纯净快剪 |
| 精简 `compact` | 视频号版 | 视频号版的比赛段 |
| 完整 `full` | 视频号版、横版纯净快剪、横版球路 | 横版球路 |

可以说「用精简模式」。命令行可在 `scan` 或 `publish` 加 `--storage compact` 或 `--storage full`。每种模式都保留封面、复盘页和已生成的个人动作复盘。**多人轮转赛**保留视频号成片、封面、离线复盘页和逐分计分表。仅要求横版时保留两份横版。

通过成片校验后，程序写入本地文件清单 `delivery.json`。程序只清理本次运行中可重新生成的缓存和所选模式不保留的横版。原片、标注与跟踪数据用于日后重新剪辑。即使原片不在手边，也可在仓库根目录运行 `python -B skills/badminton-rally-review/scripts/delivery.py "交付目录"`，检查成品是否缺失或有变化。这项检查不能判断球员身份或比分。

| 文件 | 用途 |
|---|---|
| `trail-channels.mp4` · `channels-review.html` | 视频号竖屏成片和离线复盘页，可按编号、星标和章节跳转 |
| `cover.jpg` | 视频号 3:4 封面，1080 × 1440 |
| `scorecard.csv` | 轮转赛逐分表，含原片序号、时码、判分依据、本轮得分、累计分与校准差额 |
| `clean.mp4` · `trail.mp4` | 横版纯净快剪和横版球路。按保存模式保留 |
| `review.html` | 查看逐分记录、战术和分区，点选回放 |
| `个人动作复盘/index.html` | 确认本人并完成动作复核后，查看慢放、分组统计和练习计划 |
| `shots.csv` | 有逐拍记录时导出击球明细 |

<details>
<summary><strong>处理步骤、依赖排查与归档复现</strong></summary>

[Skill 操作步骤](skills/badminton-rally-review/SKILL.md) · [竖版排版](skills/badminton-rally-review/references/portrait.md) · [Python 依赖](requirements.txt)

1. `scan` 生成抽帧图表和运行编号。单独扫描只得到待复核的画面。Codex 查看原片，在 `work/badminton/<视频名>-<运行编号>/session/` 填写 `rallies.csv`。
2. `build --wide` 核对切点、跟踪球路、生成两份横版供核查。Codex 查看 `video/court.jpg` 和 `video/quality.json`，核对疑点，补齐逐分与逐拍记录。需要个人动作复盘时，在发布前完成。
3. `publish` 生成视频号竖屏视频、封面和复盘页。`verify` 复查结果。后续命令沿用同一工作区、原片和 `--run` 编号。只改解说或慢放时可以沿用本次跟踪结果。

若 PyTorch 无法使用 CUDA，或 FFmpeg 缺少 CUDA 解码或 `h264_nvenc` 编码，在 `build` 和 `publish` 都加 `--software`。只做横版时，两步都加 `--no-mobile`。自备 Python 环境时，将 `RALLY_PYTHON` 设为其解释器完整路径。

下载中断后，在仓库根目录设置 `$py = Join-Path $HOME '.venvs\badminton-rally-review\Scripts\python.exe'`，再运行 `& $py -B tools/prepare.py --fetch`。若有同版完整安装，可改用 `& $py -B tools/prepare.py --from-skill '完整技能目录'`。工具只补齐缺失的文件。若校验失败，先核对文件来源。通过校验后，将完整的 `skills\badminton-rally-review` 文件夹复制到 `$HOME\.agents\skills\`。

**重做已归档的比赛**　以下命令要求本地已有 `archive.json`、原片、剪辑方案和跟踪记录。普通导出目录不含这套归档。把 `MATCH` 换成归档目录名，在仓库根目录运行，指定未使用过的输出目录。

```powershell
$py = Join-Path $HOME '.venvs\badminton-rally-review\Scripts\python.exe'
& $py -B tools/archive.py check matches/MATCH
& $py -B tools/archive.py verify matches/MATCH --out work/check-01
& $py -B tools/archive.py render matches/MATCH --out outputs/render-01 --software
& $py -B tools/archive.py channels matches/MATCH --out outputs/channels-01 --software
```

`check` 核对归档文件。`verify` 复验轨迹与成片。`render` 按归档方案重新渲染。要直接从归档的横版球路生成视频号版，运行 `channels`。它会导出一份竖屏视频、配套复盘页和封面。可在 `channels` 命令末尾加 `--cover-frame N` 指定封面帧。帧号按横版球路的 60 帧/秒时间轴从 0 开始计数。原片移动后加 `--source '新路径'`。

</details>

## 隐私与许可

只在 README 的公开示例副本中模糊所有人脸，包括场边人员。示例比分、解说和统计使用虚构数据。日常导出的视频、封面和复盘页保留清晰人脸。复盘页内嵌球衣照片。比赛视频、录音、照片、比分表和个人分析均留在本地，不要提交到公开仓库。请另行备份原片和 `matches/`、`local/`、`work/`、`outputs/` 中的本地文件。分享成片前请检查人脸、球衣、声音和个人分析。

[MIT 许可](LICENSE) · [第三方组件与模型来源](THIRD_PARTY.md) · [English](README.en.md)
