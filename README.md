# Badminton Rally Studio 2.0

**简体中文** · [English](README.en.md)　｜　[手机效果](#手机竖屏小视频效果) · [安装](#安装) · [开始复盘](#开始复盘)

把羽毛球录像或比赛目录发给 Codex。它会剪掉等待和捡球，保留从发球到回合结束的完整过程。单场可以看球路和动作，多场可以剪成一期 **Kae 羽球日记**。

## 手机竖屏小视频效果

### 多场合辑 · Kae 羽球日记

[![网点封面、高光和正片，同一回合的当前比分一致，终场比分另列](docs/diary.webp)](docs/diary.webp)

- **微信长屏**　默认导出 9:19.5 竖版。比分牌与球场下方的进度条相隔 88 像素，时间轴下方为微信文案预留 420 像素。
- **2 秒封面**　米白纸底、松绿羽毛球、砖红标题。署名、赛事和期号可以换，另存一张 3:4 分享封面。
- **片头十佳球**　优先挑选标星多拍，拍数不全时按相持时长选。最多 10 球，按实拍顺序播放，每球配一行短解说。
- **动态比分**　Codex 默认按录像逐球核对。换边后，Kae 一方仍在左侧。比分牌随得分更新，终场比分另列在回合号旁。片头高光显示当时的比分，不重复计分。
- **争议球**　试发、重发和发球中断保留画面，不加分。判分不清时，Codex 先向你确认。仍无法确定时，隐藏当前比分，等下一次明确报分后恢复。
- **逐场快剪**　正片保留所有回合。搭档和对手用大写首字母。底部时间轴按实际时长分段。
- **固定画幅**　高光和正片共用 1080 × 608 的全宽球场画面。换场时比分牌和时间轴保持原位。整期按回合最多的一场统一格网，短场多出的格子留空。

[合辑用法、选球与计分规则](skills/badminton-rally-review/references/compilation.md)

### 单场复盘

<p align="center">
  <a href="docs/portrait.gif"><img src="docs/portrait.gif" width="300" alt="黄色球路、半速慢放和上滑的片尾小结"></a>
</p>

| [纯净快剪](docs/clean.webp) | [球路追踪](docs/trail.webp) |
|:--:|:--:|
| [![纯净快剪](docs/clean.webp)](docs/clean.webp) | [![同一回合叠加球路](docs/trail.webp)](docs/trail.webp) |

[逐分解说](docs/rally.webp) · [半速慢放](docs/replay.webp) · [片尾小结](docs/summary.webp) · [单场封面](docs/cover.webp) · [轮转赛计分](docs/rotation.webp)

只有 README 的示范图和动图模糊了球员及场边人员的脸。示范数据为虚构。日常导出保留清晰画面，比赛视频和个人复盘数据留在本地。

## 安装

推荐 Windows、PowerShell、Codex、Git、Python 3.12、FFmpeg 和中文字体。支持 NVIDIA 加速，也可以用 CPU。

把这段话发给 Codex 即可安装。

```text
请从 https://github.com/ottoKae/badminton-rally-studio 为当前用户安装 badminton-rally-review。
安装 Python 依赖，运行 tools/prepare.py --fetch，再复制完整 Skill 并验证 match.py --help。
```

<details>
<summary>首次手动安装 · 在空目录打开 PowerShell</summary>

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $name = 'badminton-rally-review'
    $target = Join-Path $HOME ".agents\skills\$name"
    $venv = Join-Path $HOME ".venvs\$name"
    git clone https://github.com/ottoKae/badminton-rally-studio.git
    if ($LASTEXITCODE) { throw 'Clone failed' }
    Set-Location badminton-rally-studio
    python -m venv $venv
    if ($LASTEXITCODE) { throw 'Could not create the virtual environment' }
    $py = Join-Path $venv 'Scripts\python.exe'
    & $py -m pip install -r requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed' }
    & $py -B tools/prepare.py --fetch
    if ($LASTEXITCODE) { throw 'Component check failed' }
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    Copy-Item -LiteralPath ".\skills\$name" -Destination $target -Recurse
    & $py -I -B -X utf8 "$target\scripts\match.py" --help
}
```

看到 6 行 `OK` 和命令帮助后，在 Codex 输入 `$` 查找 `badminton-rally-review`。

</details>

## 开始复盘

安装后，直接发送文件或目录路径。也可以加一句要求。

**多场合辑**

```text
$badminton-rally-review "D:\Badminton\周末交流赛"
按羽球日记剪成一期，署名 Kae，第二期。
```

**单场复盘**

```text
$badminton-rally-review "D:\Badminton\match.mp4"
开场近场穿蓝衣的是我。请分析接发和回位。
```

- [动作复盘](skills/badminton-rally-review/references/motion.md)可以对照准备、触拍和回位，给出练习建议。
- [多人轮转赛](skills/badminton-rally-review/references/rotation.md)支持多段续拍、正字计分和逐轮小结。把录像路径和换人规则一起发给 Codex。

固定机位拍摄时，尽量拍全两侧边线和底线。推荐有原声的 1920 × 1080 横版视频。

## 导出文件

在 `outputs/` 打开本次交付目录。合辑包含 **`matches.mp4`**（1080 × 2340，60 帧/秒）、分享封面 **`cover.jpg`**、逐球核对表 **`scores.csv`** 和离线回放页 **`review.html`**。用浏览器打开回放页，可以按高光、场次或回合跳转。

单场视频号成片为 `trail-channels.mp4`，默认另存纯净快剪。可以要求精简保存或额外保留横版球路。

[完整工作流](skills/badminton-rally-review/SKILL.md) · [第三方组件](THIRD_PARTY.md) · [MIT 许可](LICENSE)
