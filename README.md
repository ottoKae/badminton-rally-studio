# Badminton Rally Studio

用 Codex 复盘固定机位的羽毛球比赛。保留发球到死球的完整回合，导出横版快剪、横版轨迹、手机竖版和两个本地复盘页。

手机竖版为 1080 × 1920、60 帧/秒。画面上方保留完整球场，下方显示逐分解说、回合编号和四个精彩看点。时间轴按实际时长划分球路、分析、慢放、总结。网页可拖动定位。半速回放保留原速击球声，片尾小结上滑覆盖球场。

## 在本机使用

已安装技能时，在 Codex 发送比赛视频的完整路径即可。若需要分析个人表现，可再写开场站位与衣着。身份不明时按队伍分析。Codex 负责查阅录像并标注回合和击球。单独执行扫描命令只会生成待复核的画面。

用文件管理器打开 `matches`，以原片文件名区分比赛。每场的 `final` 内有成片和可离线使用的网页。比赛目录只在本地存在。原片留在仓库上一级，相同原片只保存一份。

| 目录 | 内容 | Git |
|---|---|---|
| `skills/badminton-rally-review/` | [Codex 主技能](skills/badminton-rally-review/SKILL.md)、剪辑、跟踪、[手机排版](skills/badminton-rally-review/references/portrait.md)、播放器及校验脚本 | 仅源码、模板和许可 |
| `tools/` | 检查与恢复依赖、校验归档、按定稿重新渲染 | 跟踪 |
| `matches/<比赛名>/` | 逐拍表、轨迹、剪辑点、定稿和检验记录 | 仅本地 |
| `local/skills/` | 辅助技能和本机工具说明 | 仅本地 |
| `work/`、`outputs/` | 每次处理新视频产生的工作文件及输出 | 仅本地 |

## 在新电脑准备环境

建议使用 Windows、Python 3.12、FFmpeg 和 ffprobe。FFmpeg 需支持 libass、zscale 和 H.264。默认使用 NVIDIA 显卡。无可用显卡时给 build、publish 或 render 加 `--software`。中文排版使用 Noto Sans SC 可变字体或微软雅黑。参考环境见 [requirements.txt](requirements.txt)。如需 CUDA，请为本机显卡安装对应的 PyTorch 构建。

在仓库根目录运行以下 PowerShell 命令。若本机有完整的同版技能，可以直接从它恢复忽略的组件。

```powershell
python -m pip install -r requirements.txt
$installed = Join-Path $HOME '.codex\skills\badminton-rally-review'
python -B tools/prepare.py --from-skill $installed
python -B tools/prepare.py
```

没有本地副本时，可用 `python -B tools/prepare.py --fetch` 按固定版本取回缺失组件。工具逐项校验 SHA-256。详见 [第三方组件与来源](THIRD_PARTY.md)。如果要全局安装，将准备完整的技能目录放入 Codex 的 skills 目录。已有安装时先比较差异，保留自己的修改。

本机已有 distmetrics_gpu 环境时启动器优先使用它。也可设置环境变量 `RALLY_PYTHON` 指向 Python 可执行文件。按技能内的 [操作步骤](skills/badminton-rally-review/SKILL.md) 依次执行 scan、build 和 publish。每次扫描分配新的运行编号。新场次需独立核对切点、人员和胜负。

## 校验与复现

使用已安装 NumPy 和 Pillow 的 Python。从本地比赛目录读取 `archive.json`。以下命令中的 MATCH 代表实际目录名。输出位置需使用新目录，避免改动定稿。

```powershell
python -B tools/archive.py check matches/MATCH
python -B tools/archive.py verify matches/MATCH --out work/check-01
python -B tools/archive.py render matches/MATCH --out outputs/render-01
```

- `check` 只需 Python 标准库，核对原片和归档文件的内容摘要。
- `verify` 从两路跟踪数据重新生成轨迹，并对照原片、两份横版与竖版，核对画面、解说、章节及转场。
- `render` 按归档的回合切点和竖版定稿方案重做成片。它复用跟踪结果。原片若改了位置，增加 `--source '完整视频路径'`。

只凭单机位画面不能判定所有压线球和遮挡下的落点。记录对手接球区时与实际落地区分开。依据下一分发球方判断的胜负属于推断。

## 版本管理

Git 只管理可复用的工程文件。提交前用 `git status --short` 和 `git diff --cached --name-only` 检查范围。请单独备份原片、比赛目录和本机依赖。克隆源码无法恢复这些私有文件。
