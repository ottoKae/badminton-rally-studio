# Badminton Rally Studio

[简体中文](README.md) · **English**　｜　[Portrait video preview](#portrait-video-preview) · [Install](#install) · [Review a match](#review-a-match) · [Exports](#exports)

Give Codex a fixed-camera badminton recording. It cuts the waits between points, keeps each rally from the serve to the end of play, and creates a shuttle trail, rally notes and slow-motion replays.

| Clean cut · Watch the players | Shuttle trail · Follow the shot |
|:---:|:---:|
| [![A player prepares to return the shuttle in the backcourt](docs/clean.webp)](docs/clean.webp) | [![The same frame with a yellow shuttle trail and a rally number](docs/trail.webp)](docs/trail.webp) |

Both images show the same frame. Select an image to enlarge it. We blurred faces and jersey lettering in the examples, including bystanders’ faces. **Regular exports do not apply this blur.**

## Portrait video preview

In the **full-screen edition**, follow the yellow shuttle trail, then study a stroke at **0.5× speed**. As the court freezes, the **match recap** slides up to fill the screen.

<p align="center">
  <a href="docs/portrait.gif"><img src="docs/portrait.gif" width="360" alt="Full-screen preview with shuttle tracking, a slow-motion highlight and a recap that slides up"></a>
</p>

The footage in the GIF and stills is blurred for privacy. The captions, scores and statistics are illustrative.

| Rally notes | 0.5× replay | Closing recap |
|:---:|:---:|:---:|
| [![Current rally, highlights and chapter timeline](docs/rally.webp)](docs/rally.webp) | [![Preparation, contact and recovery shown step by step](docs/replay.webp)](docs/replay.webp) | [![Points, receiving zones and a practice suggestion](docs/summary.webp)](docs/summary.webp) |

By default, each run exports two **9:16 editions** for full-screen viewing and WeChat Channels. Both show the full court at **1080 × 1920, 60 fps**. Built-in video and player labels are in Chinese.

- **Find a rally.** Both editions list every rally in a numbered grid. Each page holds up to 40 rallies in 10 columns and 4 rows. The current rally lights up. During the rally section of the offline player, tap a number in the video to jump to that serve. Stars and start times identify up to four highlights.
- **Skip to a chapter.** The chapter labels and timeline ticks sit along the bottom edge in both editions. The width of each section reflects how long it lasts, from rallies through analysis, replays and recap. Drag the timeline in the web player to seek. In the MP4 it is a visual guide.
- **Study a stroke.** One or two rallies play at half speed. The impact sounds retain their original speed over quieter court ambience.
- **Plan the next session.** The court freezes as the recap slides up to fill the screen. It shows receiving zones, uncertain calls and a practice suggestion.

### WeChat Channels

Upload `trail-channels.mp4` and select `cover.jpg` for your profile and sharing cards. The Channels edition moves the rally grid and highlight times higher to reduce overlap with captions and controls. Preview it on your phone before posting to check that you can read the timeline at the bottom.

<p align="center">
  <a href="docs/channels.webp"><img src="docs/channels.webp" width="36%" alt="9:16 Channels edition with the rally grid and highlight times above the chapter timeline at the bottom edge"></a>
  <a href="docs/cover.webp"><img src="docs/cover.webp" width="48%" alt="3:4 cover with redacted footage and illustrative numbers"></a>
</p>

The cover uses a frame from a highlight. To change it, ask Codex to use a specific moment, such as contact in rally 5. The video duration and rally numbers stay the same.

## Install

This [Codex Skill](https://developers.openai.com/codex/skills/) gives Codex instructions and local tools to review, annotate and edit a match. Install it once to use `$badminton-rally-review` across workspaces.

**Recommended setup**　Windows, PowerShell, Codex, Git, Python 3.12 and FFmpeg. Check that `git`, `python`, `ffmpeg` and `ffprobe` run in your shell. FFmpeg needs `ass`, `zscale`, `libx264`, `ffv1` and `aac`. You can run the workflow on a CPU.

**Portrait fonts**　The renderer looks for `C:\Windows\Fonts\NotoSansSC-VF.ttf`. If that file is missing, install Microsoft YaHei Regular and Bold (`msyh.ttc` and `msyhbd.ttc`).

**Install with Codex**　Paste this request into Codex, or expand the manual instructions below.

```text
Follow the README at https://github.com/ottoKae/badminton-rally-studio to install badminton-rally-review for my Windows user account.
Check the environment, install the Python dependencies and run tools/prepare.py --fetch. Confirm all six checks pass.
Copy the complete Skill and verify match.py --help. Preserve any existing installation and local changes.
```

<details>
<summary><strong>Manual install · Open PowerShell in an empty folder and run the whole block</strong></summary>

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

Look for six `OK` lines and a help message listing `scan`, `build`, `publish` and `verify`. Setup downloads missing scripts, configuration and model weights from GitHub. It checks each file against a fixed SHA-256 digest. Copying the Skill folder alone leaves out required files.

</details>

Type `$` in Codex and look for `badminton-rally-review`. Restart Codex if the Skill does not appear. If you have an older installation, compare your local changes before updating it.

## Review a match

In a writable workspace, send Codex the full path to your recording. You can also name the Skill explicitly. Replace the sample path with your own.

```text
$badminton-rally-review "D:\Badminton\match.mp4"
```

For individual feedback, add “I start on the left of the near court in blue. Separate my errors from my partner’s.” Without that information Codex reviews the teams. For landscape video only, ask for “the clean cut and landscape shuttle trail only.”

- **Recording**　Keep the net and both baselines in view. The workflow accepts upright 1920 × 1080 landscape video with audio, a zero start time and BT.709 or HLG color. For other formats, ask Codex to check the recording and make a compatible copy if needed.
- **Evidence**　Codex reviews each serve, final shot and gap. The model tracks the shuttle in the image. Occlusion can interrupt the trail. The report separates where the opponent took a shot from where the shuttle landed. It labels outcomes inferred from the next server.

## Exports

Each run creates `outputs/<video-name>-<run-id>/` in the current workspace. Keep all three HTML pages and four videos together.

| File | Use |
|---|---|
| `trail-mobile.mp4` · `mobile-review.html` | Full-screen video and player. Jump to a rally, highlight or chapter. |
| `trail-channels.mp4` · `channels-review.html` | WeChat Channels video and player with the rally grid and highlight times higher on screen. |
| `cover.jpg` | Shared 3:4 cover for both editions, 1080 × 1440. |
| `clean.mp4` · `trail.mp4` | Compare the clean landscape cut with the shuttle trail. |
| `review.html` | Read rally notes, switch landscape videos, slow down or replay a point. |
| `shots.csv` | Inspect individual shots when the review includes shot records. |

<details>
<summary><strong>Processing steps, troubleshooting and archived matches</strong></summary>

[Skill instructions](skills/badminton-rally-review/SKILL.md) · [Portrait layout](skills/badminton-rally-review/references/portrait.md) · [Python dependencies](requirements.txt)

1. `scan` creates frame sheets and a run ID. Scanning alone stops at the review material. Codex checks the recording and fills in `rallies.csv` under `work/badminton/<video-name>-<run-id>/session/`.
2. `build --wide` checks the cuts, tracks the shuttle and exports the landscape pair. Codex uses the footage to prepare `review.csv`, `shots.csv` and `summary.json`.
3. `publish` creates both portrait videos, the review pages and one shared cover by default. `verify` checks the results. Keep the same workspace, source video and `--run` ID. You can reuse the tracks when editing captions or replay choices.

If PyTorch cannot use CUDA or FFmpeg lacks CUDA decoding or `h264_nvenc` encoding, use `--software` for both `build` and `publish`. For landscape only, add `--no-mobile` to both. Set `RALLY_PYTHON` to the full path of the interpreter to use a custom environment.

If a download stops, set `$py = Join-Path $HOME '.venvs\badminton-rally-review\Scripts\python.exe'` in the repository root. Retry `& $py -B tools/prepare.py --fetch`. With a complete copy of the same version, use `& $py -B tools/prepare.py --from-skill 'path-to-skill'`. The tool only restores missing files. If a checksum fails, check the source. Once all checks pass, copy the complete `skills\badminton-rally-review` folder into `$HOME\.agents\skills\`.

**Rebuild an archived match**　These commands require a local `archive.json`, the source recording, an edit plan and tracking data. A normal export folder does not contain that archive. Replace `MATCH` with the archive folder name. Run from the repository root and use new output directories.

```powershell
$py = Join-Path $HOME '.venvs\badminton-rally-review\Scripts\python.exe'
& $py -B tools/archive.py check matches/MATCH
& $py -B tools/archive.py verify matches/MATCH --out work/check-01
& $py -B tools/archive.py render matches/MATCH --out outputs/render-01 --software
& $py -B tools/archive.py channels matches/MATCH --out outputs/channels-01 --software
```

Use `check` to validate file digests and `verify` to check tracks and videos. `render` rebuilds the saved edit. To apply the new layout to both portrait editions, run `channels` directly. It reuses the archived landscape trail to create both videos, two players and a shared cover. To select the cover frame, append `--cover-frame N` to `channels`. Count frames from zero on the 60 fps landscape timeline. Add `--source 'new-path'` if the recording moved.

</details>

## Privacy and license

The public repository contains source code, templates and the redacted examples on this page. Back up recordings and the local files in `matches/`, `local/`, `work/` and `outputs/` separately. Check faces, shirts, audio and personal feedback before sharing an export.

[MIT license](LICENSE) · [Third-party components and model sources](THIRD_PARTY.md) · [简体中文](README.md)
