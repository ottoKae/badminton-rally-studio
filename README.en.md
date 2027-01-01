# Badminton Rally Studio 2.0

[简体中文](README.md) · **English**　|　[Mobile preview](#mobile-preview) · [Install](#install) · [Get started](#get-started)

Give Codex a badminton recording or a folder of matches. It trims the wait between points and keeps each rally from serve to finish. Review one match with shuttle trails and slow motion, or turn a tournament into a **Kae Badminton Diary** episode.

## Mobile preview

### Multi-match edition · Kae Badminton Diary

[![Cover, opening highlight and main cut showing the same rally score, with the final score beside the rally number](docs/diary.webp)](docs/diary.webp)

- **WeChat Channels.** Episodes default to a 9:19.5 portrait layout. The scoreboard sits 88 px below the rally progress bar. The timeline leaves 420 px at the bottom for WeChat captions.
- **Two-second cover.** A green halftone shuttle and brick-red lettering on warm white paper. Customize the byline, event and episode. A matching 3:4 cover is included.
- **Top ten.** The opener favors long, starred rallies and uses duration when shot counts are incomplete. Up to ten picks play in recording order, each with a one-line note.
- **Live score.** By default, Codex checks each rally against the footage. Kae’s team stays on the left even after changing ends. The score updates after each rally, with the final score beside the rally number. Opening highlights replay the original score changes without counting points twice.
- **Disputed points.** Practice serves, lets and interrupted serves stay in the cut without adding points. If the call is unclear, Codex asks you first. If it remains unresolved, the current score stays hidden until the next clear score announcement.
- **Full matches.** The main cut keeps every rally. Partners and opponents use uppercase initials. The timeline reflects actual playing time.
- **Fixed layout.** Highlights and matches share a full-width 1080 × 608 court view. The scoreboard and timeline stay in place between matches. The match with the most rallies sets the grid for the whole episode. Shorter matches leave unused cells blank.

[Compilation guide, highlight selection and scoring](skills/badminton-rally-review/references/compilation.md)

### Single-match review

<p align="center">
  <a href="docs/portrait.gif"><img src="docs/portrait.gif" width="300" alt="Shuttle tracking, half-speed replay and a slide-up match summary"></a>
</p>

| [Clean cut](docs/clean.webp) | [Shuttle trail](docs/trail.webp) |
|:--:|:--:|
| [![Clean rally frame](docs/clean.webp)](docs/clean.webp) | [![Same point with a shuttle trail](docs/trail.webp)](docs/trail.webp) |

[Commentary](docs/rally.webp) · [Slow motion](docs/replay.webp) · [Summary](docs/summary.webp) · [Single-match cover](docs/cover.webp) · [Team rotation](docs/rotation.webp)

Only README examples blur the faces of players and bystanders. Demo scores and notes are fictional. Local exports keep faces clear. Recordings and personal reviews stay on your computer.

## Install

We recommend Windows, PowerShell, Codex, Git, Python 3.12, FFmpeg and Chinese fonts. Both NVIDIA and CPU encoding are supported. On-screen labels are in Chinese.

Paste this into Codex.

```text
Install badminton-rally-review for my user from https://github.com/ottoKae/badminton-rally-studio.
Install the Python dependencies, run tools/prepare.py --fetch, copy the complete Skill and check match.py --help.
```

<details>
<summary>First-time manual install in an empty PowerShell directory</summary>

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

Look for six `OK` lines followed by the command help. Type `$` in Codex to find `badminton-rally-review`.

</details>

## Get started

Send a file or folder path. Add a request if you want to customize the edit.

**Multi-match episode**

```text
$badminton-rally-review "D:\Badminton\Weekend"
Make a Badminton Diary episode. Use Kae as the byline and mark it as episode two.
```

**Single match**

```text
$badminton-rally-review "D:\Badminton\match.mp4"
I start on the near side in blue. Review my returns of serve and recovery steps.
```

- [Movement review](skills/badminton-rally-review/references/motion.md) compares preparation, contact and recovery and suggests drills.
- [Team rotation](skills/badminton-rally-review/references/rotation.md) supports multiple recordings, cumulative tally marks and round summaries. Include your substitution rule with the file paths.

For best results, record both sidelines and baselines with a fixed camera. Use 1920 × 1080 landscape footage with sound.

## Outputs

Open the new folder under `outputs/`. A compilation includes **`matches.mp4`** (1080 × 2340 at 60 fps), a cover image **`cover.jpg`**, a rally-by-rally score log **`scores.csv`** and an offline player **`review.html`**. Open the player in a browser to jump to a highlight, match or rally.

Single-match exports include `trail-channels.mp4` and a clean landscape cut by default. You can request compact storage or keep the landscape trail video too.

[Full workflow](skills/badminton-rally-review/SKILL.md) · [Third-party components](THIRD_PARTY.md) · [MIT license](LICENSE)
