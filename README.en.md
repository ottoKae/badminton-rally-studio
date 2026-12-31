# Badminton Rally Studio 2.0

[简体中文](README.md) · **English**　｜　[Portrait video preview](#portrait-video-preview) · [Multi-match compilation](#multi-match-compilation) · [Team rotation matches](#team-rotation-matches) · [Install](#install) · [Review a match](#review-a-match) · [Exports](#exports)

Give Codex a fixed-camera badminton recording. It cuts the waits between points, keeps each rally from the serve to the end of play, and creates a shuttle trail, rally notes and slow-motion replays. Team rotation mode links recordings, keeps a running tally and reports points by lineup.

| Clean cut · Watch the players | Shuttle trail · Follow the shot |
|:---:|:---:|
| [![A player prepares to return the shuttle in the backcourt](docs/clean.webp)](docs/clean.webp) | [![The same frame with a yellow shuttle trail and a rally number](docs/trail.webp)](docs/trail.webp) |

Both images show the same frame. Select an image to enlarge it. We blurred faces and jersey lettering in the examples, including bystanders’ faces. **Regular exports do not apply this blur.**

## How to review a match in 2.0

1. **Check for missed rallies.** Serve locations and visible court lines guide a side-boundary estimate. Weak evidence keeps the full width. Codex reviews edge tracks, abrupt position changes, cuts and possible flights between rallies. A reviewed exclusion can remove a stray detection in a specific area for a few frames while retaining other shots there. These flags never award points.
2. **Inspect tactics.** In `review.html`, select a grid cell to replay shots from that area or see where opponents received them. Review serves, returns, high or low contacts and doubles formations. Actual landings are recorded separately. Unknown locations stay blank.
3. **Compare movement.** Group the evidence by court end and shot type. Review five moments from preparation and racket setup through contact, follow-through and recovery. Recovery time requires an observed ready position. Combine histories only after confirming the same player.
4. **Find highlights.** Unless you specify rallies, the editor considers trail coverage, shot variety and spacing to select up to four shortcuts and two slow-motion replays.

For singles or doubles, ask for “movement review without a score or winner” to disable scoring and outcome inference. **Standard storage** keeps the original recording, clean cut, Channels video and local reports. See [Exports](#exports).

## Portrait video preview

The **WeChat Channels video** keeps the full court in view. Follow the yellow shuttle trail, then study a stroke at **0.5× speed**. As the court freezes, the **match recap** slides up to fill the screen.

<p align="center">
  <a href="docs/portrait.gif"><img src="docs/portrait.gif" width="360" alt="WeChat Channels preview with shuttle tracking, a slow-motion highlight and a recap that slides up"></a>
</p>

The footage in the GIF and stills is blurred for privacy. The captions, scores and statistics are illustrative.

| Rally notes | 0.5× replay | Closing recap |
|:---:|:---:|:---:|
| [![Current rally, highlights and chapter timeline](docs/rally.webp)](docs/rally.webp) | [![Preparation, contact and recovery shown step by step](docs/replay.webp)](docs/replay.webp) | [![Points, receiving zones and a practice suggestion](docs/summary.webp)](docs/summary.webp) |

Each run exports one **9:16 portrait video at 1080 × 1920, 60 fps** by default. Built-in video and player labels are in Chinese. The features below show standard doubles. [Team rotation matches](#team-rotation-matches) use a dedicated scoreboard and recap.

- **Find a rally.** The numbered grid highlights the current rally. Each page holds up to 40 rallies in 10 columns and 4 rows. Gold stars and start times mark up to four highlights.
- **Jump to a serve.** Open `channels-review.html`. During the rally section, tap a number in the video to jump to the start of that rally. Use the star and chapter buttons below the video to skip to a highlight or section.
- **Follow the timeline.** The bar along the bottom shows the actual duration of each section, from rallies through analysis, replays and recap. Drag it in the offline player to seek. In the MP4 alone, the numbers, stars and timeline are visual guides.
- **Study a stroke.** One or two rallies play at half speed. Normal play keeps the original audio. Replays use only soft court ambience.
- **Plan the next session.** The court freezes as the recap slides up to fill the screen. It shows receiving zones, uncertain calls and a practice suggestion.

### WeChat Channels

Upload `trail-channels.mp4` and select `cover.jpg` for your profile and sharing cards. The Channels edition moves the rally grid and highlight times higher to reduce overlap with captions and controls. Preview it on your phone before posting to check that you can read the timeline at the bottom.

<p align="center">
  <a href="docs/cover.webp"><img src="docs/cover.webp" width="360" alt="3:4 cover with blurred faces and jersey lettering, using illustrative match data"></a>
</p>

The cover uses a frame from a highlight. To change it, ask Codex to use a specific moment, such as contact in rally 5. The video duration and rally numbers stay the same.

## Multi-match compilation

Give Codex a folder of recordings or existing match projects. It builds one portrait video with a single opening reel, followed by every rally in actual match order.

> Use $badminton-rally-review to combine these matches for WeChat Channels. Open with five exciting long rallies, then show every match in full with the waits removed. Label partners, opponents and confirmed final scores.

- **Check the order.** Codex checks camera times, lineups and changes of ends. Scheduled round numbers may differ from the order of play. Imported wide-edit timelines contribute only the match rallies, so old intros and result cards do not repeat.
- **Pick up to five across all matches.** When all candidates have complete shot counts for both teams, the longest exchanges by shot count come first in the ranking. Otherwise the ranking uses elapsed time from serve to dead shuttle. Starred rallies win ties. Lets, uncertain boundaries and excluded rallies stay out of the opener. If fewer than five qualify, the reel uses only those available.
- **Keep the match intact.** The opener follows play order. The same rallies remain in their original positions in the main cut. The video preserves the full court and original sound with short fades at cuts. Each highlight and match gets a chapter. Use the offline player to jump to any match or rally.

Codex prepares the [match list](skills/badminton-rally-review/references/compilation.md) locally. Each entry needs the original recording and either a reviewed project (`job` or `timeline`) or a `source` with `rallies` timed in seconds. From the repository root, preview the picks before rendering.

```powershell
$entry = 'skills/badminton-rally-review/scripts/match.py'
python -I -B -X utf8 $entry work/matches.json compile --plan-only
python -I -B -X utf8 $entry work/matches.json compile
```

For CPU rendering, add `--software` to the last command. Find the portrait video (`matches.mp4`), cover (`cover.jpg`) and offline player (`review.html`) under `outputs`. Keep manifests, recordings and outputs local.

## Team rotation matches

The default is **first to 100 points**. Rotate players when either team first reaches the next milestone of **10, 20, 30** and so on. Both teams carry their scores forward. If the first round ends with Team B on 6 and Team A on 10, the next round starts at **6–10**. Team B can win 14 points in that round if it overtakes Team A and reaches 20 first.

**Team B stays on the left** (teal, initially at the far end). **Team A stays on the right** (lime, initially at the near end). When teams switch ends, only the court labels change. Each point adds one stroke to the tally character 正. Five strokes complete a character. A score of 100 fills 20 characters.

[![Rotation scoreboard with B on the left and A on the right, followed by a two-column recap of rounds and running scores in B–A order](docs/rotation.webp)](docs/rotation.webp)

On the left, Team B completes its fourth 正 at 20–18. On the right, the second row shows the same score at the rotation. The court image comes from a README example with blurred faces. Scores and captions are fictional.

### Give Codex two recordings

```text
$badminton-rally-review "D:\Badminton\part-1.mp4" "D:\Badminton\part-2.mp4"
These clips cover one team rotation match. Mark rounds by actual substitutions.
```

A single recording works too. Mention any different rules or a score already on the board when recording began. Codex checks shirts, shorts, knee supports and shoes across cuts. If the lineup stays the same, the round continues across changes of ends, court moves and recording breaks.

- **Score a rally.** Codex reviews the last shot, landing and reactions. The next server can indicate the winner only within a continuous stretch of the same recording, lineup, round and court orientation. Unresolved rallies and lets earn no points. Gaps stay unscored.
- **Check score calls.** A reliable call can correct the running score. The scorecard records the difference separately. If the recording is continuous, a score called before the first serve after a substitution also sets the closing score for the previous round. After a gap, the call applies only from the restart. A mismatch at a substitution prompts a review. Codex never adds points just to reach a milestone.
- **Check the finish.** Codex checks the last rally and the final score separately. When the evidence is clear, Codex handles both checks without asking you to fill in a form. It starts from the score before the last rally, adds one point to the winning team and checks both totals. Earlier disputed rallies stay flagged.
- **Resolve uncertainty before export.** If the last shot is obscured, score calls conflict or scores lack team labels, Codex pauses the export. It shows the clip number, timestamp and score before the rally, then asks two questions. Who won the last rally? What were the final scores for Team B on the left (initially at the far end) and Team A on the right (initially at the near end)? If the totals still disagree, Codex checks again without changing earlier calls to force a match.
- **Listen to the court.** Each rally uses a fixed, modest volume reduction and a gentle low-frequency cut. Voices, footsteps and racket hits stay together in the original recording. If nearby chatter masks a hit, Codex lowers the whole rally a little more. Slow motion hides the scoreboard. Replays and the recap use only quiet ambience from the same recording.
- **Read the recap.** The recap slides up to fill the screen. The table shows only the round and running score in B–A order. One page covers up to 10 rounds. Longer matches split the rounds as evenly as possible across pages. Each page lasts 10 seconds including the transition. The video ends on the recap. Codex exports a version with the final result marked as unresolved only if you explicitly request one.
- **Review the detail.** Select a round, rally, lineup photo or replay in the offline player. The player and the CSV retain round scores, adjustments and disputed points. Try a different outcome for any disputed rally to see the score at that moment. This leaves the confirmed final score, video and CSV unchanged.

[Rotation workflow and annotation guide (Chinese)](skills/badminton-rally-review/references/rotation.md). Review substitutions and close calls against the footage. The reconstructed total can differ from the official result.

## Personal movement review

Once you identify yourself in the current recording, Codex checks your clothing and shot times against the original footage. It can add a private movement review alongside the main edit or reuse an existing session for a movement-only review.

> I am the player in blue on the near court at the start. Compare my returns of serve and recovery steps. Give me up to three drills.

- **Watch the movement.** Half-speed playback pauses near contact. Separate colors show the arms and legs. Comparable shots play in a synchronized vertical split screen.
- **Check the outcome.** The offline report shows five frames per selected shot. For reviewed comparisons, it also shows the full court when the opponent responds. The interval between contacts does not measure recovery time.
- **Plan the next session.** Each drill includes match evidence and a way to check progress. The first session sets a baseline. Confirm the same athlete before combining records.

Codex reviews player positions and exclusions. The tracker skips unreliable frames. A distant single camera rarely supports conclusions about wrist force, forearm rotation, toe angle or true hip rotation. Rotation matches keep their team scores.

After the standard installation below, ask Codex to follow the [movement guide](skills/badminton-rally-review/references/motion.md) to create a separate Python 3.12 environment in the project, install the [movement dependencies](skills/badminton-rally-review/scripts/motion/requirements.txt) and verify the downloaded MediaPipe model. This optional environment keeps the main editor's NumPy version unchanged. Pose estimation runs locally.

Open `index.html` in the private movement folder. Keep `motion.mp4`, `shots-motion.csv`, `训练计划.md` (training plan) and `history.csv` alongside it. Reports and video labels are in Chinese. Keep all personal outputs local.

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

A multi-match compilation produces `matches.mp4` (1080 × 1920 at 60 fps), `cover.jpg` (3:4), `review.html` and `delivery.json`. Keep these files together for offline playback.

Each run creates `outputs/<video-name>-<run-id>/` in the current workspace. Open `review.html` first. Move the complete delivery folder together. All modes keep the original in place and leave older archives untouched.

| Storage | Match videos retained for singles and doubles | Default review playback |
|---|---|---|
| `standard` (default) | Channels and clean landscape cut | Clean cut |
| `compact` | Channels only | Match section of the Channels video |
| `full` | Channels, clean cut and landscape trail | Landscape trail |

Ask for compact storage or add `--storage compact` or `--storage full` to `scan` or `publish`. All modes retain the cover, offline reports and any personal movement package. **Team rotation** keeps the Channels video, cover, offline player and scorecard. Landscape-only requests keep both landscape videos.

After media checks, the workflow saves a local `delivery.json` manifest. It removes only reproducible caches for this run and landscape exports excluded by your selection. Keep the original, annotations and tracks for future edits. From the repository root, run `python -B skills/badminton-rally-review/scripts/delivery.py "OUTPUT_DIRECTORY"` to detect missing or changed files without the original. This cannot verify player identity or scoring.

| File | Use |
|---|---|
| `trail-channels.mp4` · `channels-review.html` | WeChat Channels video and offline player. Jump to a rally, highlight or chapter. |
| `cover.jpg` | 3:4 WeChat Channels cover, 1080 × 1440. |
| `clean.mp4` · `trail.mp4` | Clean and trail landscape cuts, retained according to the selected mode. |
| `review.html` | Explore rally notes, tactics and zones. Select a rally to replay it. |
| `个人动作复盘/index.html` | Review verified movement clips, grouped observations and practice plans for a confirmed player. |
| `scorecard.csv` | Rotation results by rally, with source clip numbers, timestamps, evidence, round and running scores, and corrections. |
| `shots.csv` | Inspect individual shots when the review includes shot records. |

<details>
<summary><strong>Processing steps, troubleshooting and archived matches</strong></summary>

[Skill instructions](skills/badminton-rally-review/SKILL.md) · [Portrait layout](skills/badminton-rally-review/references/portrait.md) · [Python dependencies](requirements.txt)

1. `scan` creates frame sheets and a run ID. Scanning alone stops at the review material. Codex checks the recording and fills in `rallies.csv` under `work/badminton/<video-name>-<run-id>/session/`.
2. `build --wide` checks cuts and tracks the shuttle, producing both landscape cuts for review. Codex checks `video/court.jpg` and `video/quality.json`, reviews flags and completes the annotations. Finish any personal movement review before publication.
3. `publish` creates the WeChat Channels video, cover and review pages. `verify` checks the results. Keep the same workspace, source video and `--run` ID. You can reuse the tracks when editing captions or replay choices.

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

Use `check` to validate file digests and `verify` to check tracks and videos. `render` rebuilds the saved edit. Run `channels` to reuse the archived landscape trail and export one WeChat Channels video, its offline player and a cover. To select the cover frame, append `--cover-frame N` to `channels`. Count frames from zero on the 60 fps landscape timeline. Add `--source 'new-path'` if the recording moved.

</details>

## Privacy and license

Only public README examples use copies with all faces blurred, including bystanders. Their scores, captions and statistics are fictional. Local videos, covers and the offline player retain clear faces. The player embeds lineup photos. Keep match footage, audio, photos, scorecards and personal analysis local and out of public commits. Back up recordings and the local files in `matches/`, `local/`, `work/` and `outputs/` separately. Check faces, shirts, audio and personal feedback before sharing an export.

[MIT license](LICENSE) · [Third-party components and model sources](THIRD_PARTY.md) · [简体中文](README.md)
