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
    from portrait import check, layout, render_edit, render_pair
    from report import make
    plan = read(m / "portrait/plan.json")
    if a.action == "channels":
        # Use the verified, already tracked landscape cut. Keep the archived plan intact.
        plan.update(layout="phone", cover_frame=a.cover_frame)
        with TemporaryDirectory(prefix="rally-", dir=out) as tmp:
            job = Path(tmp)
            render_pair(plan, job, out, a.software, source=m / "final/trail.mp4")
            for sub in (Path("."), Path("channels")):
                (out / sub).mkdir(exist_ok=True)
                for name in ("verification.json", "shortened.json", "plan.json", "layout.json"):
                    (out / sub / name).write_bytes((job / sub / name).read_bytes())
                if read(job / sub / "shortened.json"):
                    raise ValueError("Shortened captions. Check the font and text length")
        return
    original = read(m / "video/timeline.json")
    rows, count = render.timeline(m / "plan")
    if count != plan["main"] or any((r["begin"], r["end"], r["offset"]) !=
            (v["begin"], v["end"], v["offset"]) for r, v in zip(rows, original, strict=True)):
        raise ValueError("The edit and source timelines no longer match")
    with TemporaryDirectory(prefix="rally-", dir=out) as tmp:
        temp = Path(tmp)
        final = m / "final"
        track = m / "track"
        if a.action == "render":
            render.render(source, m / "plan", track, temp, out, a.software)
            final = out
            make(source, m / "session", temp, final)
            render_edit(plan, temp / "phone", final, a.software, filename=spec["portrait"])
            (out / "mobile-review.html").rename(out / spec["player"])
            html = out / "review.html"
            html.write_text(html.read_text(encoding="utf8").replace("<!--MOBILE-->",
                            f'<a href="{spec["player"]}">手机复盘与跳转 ↗</a>'), encoding="utf8")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-ss",
                            f"{plan['sections'][-1]['frame']/60:.6f}", "-i", final / spec["portrait"],
                            "-map", "0:v:0", "-map", "0:a:0", "-c", "copy", "-map_chapters", "-1",
                            "-movflags", "+faststart", out / spec["preview"]], check=True)
        else:
            # Regenerate the full overlay and the complete set of reference slides.
            render.trails(temp, rows, [track / "candidates.csv", track / "secondary.csv"], track / "pts_map.csv")
            for name in ("positions.csv", "trail.ass"):
                if digest(temp / name) != digest(m / "video" / name):
                    raise ValueError(f"Overlay mismatch: {name}")
            layout.render(plan, temp)
            check.verify(final / "trail.mp4", final / spec["portrait"], plan, temp)
        mobile = (temp / "phone" if a.action == "render" else temp)
        (out / "portrait-check.json").write_bytes((mobile / "verification.json").read_bytes())
        if read(mobile / "shortened.json"):
            raise ValueError("Shortened captions. Check the local font and text length")
        subprocess.run([sys.executable, "-B", SCRIPTS / "verify.py", source,
                        m / "video", final, out / "horizontal-check"], check=True)
        if spec["portrait"] not in (final / spec["player"]).read_text(encoding="utf8"):
            raise ValueError("The portrait player does not refer to the final movie")
        print("Verified", final, flush=True)


if __name__ == "__main__":
    main()
