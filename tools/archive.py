"""Check or re-render an archived match using its final time codes, without running tracking again."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills/badminton-rally-review/scripts"
sys.path.insert(0, str(SCRIPTS))


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def legacy_overlay(rows):
    # The 2.0 renderer records the observation/interpolation split for every rally.
    formats = {"interpolated_frames" in r for r in rows}
    if len(formats) != 1:
        raise ValueError("Empty or inconsistent archive timeline")
    return False in formats


def verify_overlay(spec, archived, regenerated, out):
    positions = digest(regenerated / "positions.csv")
    if positions != digest(archived / "positions.csv"):
        raise ValueError("Overlay mismatch: positions.csv")
    ass = digest(regenerated / "trail.ass")
    expected = spec.get("overlay_sha256")
    if (archived / "trail.ass").is_file():
        recorded = digest(archived / "trail.ass")
        if ass != recorded:
            raise ValueError("Overlay mismatch: trail.ass")
        expected = expected or recorded
    if expected and ass != expected:
        raise ValueError("Overlay mismatch: overlay_sha256")
    if not expected:
        # Some pre-2.0 packages retained only the signed-off positions and movies.
        if (spec["sha256"].get("video/positions.csv") != positions
                or not legacy_overlay(read(archived / "timeline.json"))):
            raise ValueError("Missing archived trail.ass or overlay_sha256")
        print("Legacy archive has no ASS reference. Verified positions.csv only.", flush=True)
    result = dict(positions_sha256=positions, ass_sha256=ass, ass_reference=expected)
    (out / "overlay-check.json").write_text(json.dumps(result, indent=2), encoding="utf8")


def archived_file(final, name, spec):
    # Older packages sometimes put the mobile movie and player in a subfolder.
    if (final / name).is_file():
        return final / name
    paths = [final.parent / key for key in spec["sha256"]
             if Path(key).name == name and (final.parent / key).is_relative_to(final)]
    if len(paths) != 1:
        raise ValueError(f"Expected one archived file named {name}")
    return paths[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "verify", "render", "channels"))
    parser.add_argument("match", type=Path, help="Local archive folder")
    parser.add_argument("--source", type=Path, help="Source video if it moved")
    parser.add_argument("--out", type=Path, help="New directory for renders or verification records")
    parser.add_argument("--software", action="store_true")
    parser.add_argument("--cover-frame", type=int, help="Zero-based 60 fps frame in the landscape trail")
    a = parser.parse_args()
    if a.cover_frame is not None and a.action != "channels":
        parser.error("--cover-frame is only used by channels")
    m = a.match.resolve(strict=True)
    spec = read(m / "archive.json")
    source = (a.source or (m / spec["source"])).resolve(strict=True)
    if digest(source) != spec["source_sha256"]:
        raise ValueError("The source file differs from the archived original")
    if a.action != "render":
        for rel, expected in spec["sha256"].items():
            if digest(m / rel) != expected:
                raise ValueError(f"File changed: {rel}")
        print("Checked original and", len(spec["sha256"]), "archived files", flush=True)
    if a.action == "check":
        return
    if not a.out:
        parser.error("Specify --out with a new directory, separate from the archive")
    out = a.out.resolve()
    if out.is_relative_to(m):
        parser.error("Choose a directory outside the archive")
    out.mkdir(parents=True, exist_ok=False)
    import render
    from portrait import check, layout, render_edit, render_channels
    from report import make
    plan = read(m / "portrait/plan.json")
    if "observations" in plan and "study_notes" in plan and plan["score"] == {"?": plan["count"]}:
        plan.setdefault("score_off", True)
    if a.action == "channels":
        # Use the verified, already tracked landscape cut. Keep the archived plan intact.
        if a.cover_frame is not None:
            plan["cover_frame"] = a.cover_frame
        with TemporaryDirectory(prefix="rally-", dir=out) as tmp:
            job = Path(tmp)
            render_channels(plan, job, out, a.software, source=m / "final/trail.mp4")
            for name in ("verification.json", "shortened.json", "plan.json", "layout.json"):
                (out / name).write_bytes((job / name).read_bytes())
            if read(job / "shortened.json"):
                raise ValueError("Shortened captions. Check the font and text length")
        return
    original = read(m / "video/timeline.json")
    legacy = legacy_overlay(original)
    rows, count = render.timeline(m / "plan")
    if count != plan["main"] or any((r["begin"], r["end"], r["offset"]) !=
            (v["begin"], v["end"], v["offset"]) for r, v in zip(rows, original, strict=True)):
        raise ValueError("The edit and source timelines no longer match")
    with TemporaryDirectory(prefix="rally-", dir=out) as tmp:
        temp = Path(tmp)
        final = m / "final"
        track = m / "track"
        if a.action == "render":
            render.render(source, m / "plan", track, temp, out, a.software, legacy_overlay=legacy)
            final = out
            session = m / "session"
            if legacy and plan.get("score_off"):
                # Restore the historical score-free report without editing the archive.
                summary = read(session / "summary.json")
                summary["score_mode"] = "off"
                restored = temp / "session"
                restored.mkdir()
                for name in ("review.csv", "shots.csv"):
                    if (session / name).exists():
                        (restored / name).write_bytes((session / name).read_bytes())
                (restored / "summary.json").write_text(json.dumps(summary), encoding="utf8")
                session = restored
            make(source, session, temp, final)
            render_edit(plan, temp / "phone", final, a.software, filename=spec["portrait"], page=spec["player"])
            html = out / "review.html"
            html.write_text(html.read_text(encoding="utf8").replace("<!--MOBILE-->",
                            f'<a href="{spec["player"]}">手机复盘与跳转 ↗</a>'), encoding="utf8")
            if spec.get("preview"):
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-ss",
                                f"{plan['sections'][-1]['frame']/60:.6f}", "-i", final / spec["portrait"],
                                "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-map_chapters", "-1",
                                "-movflags", "+faststart", out / spec["preview"]], check=True)
        else:
            # Regenerate the full overlay and the complete set of reference slides.
            render.overlay(source, m / "plan", track, temp, rows, legacy_overlay=legacy)
            verify_overlay(spec, m / "video", temp, out)
            layout.render(plan, temp)
            check.verify(final / "trail.mp4", archived_file(final, spec["portrait"], spec), plan, temp)
        mobile = (temp / "phone" if a.action == "render" else temp)
        (out / "portrait-check.json").write_bytes((mobile / "verification.json").read_bytes())
        if read(mobile / "shortened.json"):
            raise ValueError("Shortened captions. Check the local font and text length")
        video = temp if a.action == "render" else m / "video"
        subprocess.run([sys.executable, "-B", SCRIPTS / "verify.py", source,
                        video, final, out / "horizontal-check"], check=True)
        player = final / spec["player"] if a.action == "render" else archived_file(final, spec["player"], spec)
        if spec["portrait"] not in player.read_text(encoding="utf8"):
            raise ValueError("The portrait player does not refer to the final movie")
        print("Verified", final, flush=True)


if __name__ == "__main__":
    main()
