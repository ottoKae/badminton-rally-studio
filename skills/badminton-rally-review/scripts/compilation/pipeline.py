"""Build a private compilation in a fresh run and publish only verified media."""
import json
from pathlib import Path
import platform
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from PIL import Image

import delivery
from .movie import FF, chapters, render
from .plan import COVER_FRAMES, FPS, OPENING, make_plan
from .scoring import DISPLAY, NO_POINT, write_ledger


def check(plan, out):
    path = out / "matches.mp4"
    data = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams",
                                      "-show_chapters", "-of", "json", path]))
    v, a = data["streams"][:2]
    count = plan["total"]
    rows = plan["rows"]
    lead, body = rows[:plan["picks"]], rows[plan["picks"]:]
    selected = [r for r in body if r.get("selected")]
    delivery.require(rows[0]["begin"] == plan["cover_frames"] == COVER_FRAMES
                     and all(x["end"] == y["begin"] for x, y in zip(rows, rows[1:]))
                     and all(r["end"]-r["begin"] == r["b"]-r["a"] for r in rows)
                     and rows[-1]["end"] == count and body[0]["begin"] == plan["header"],
                     "Cover or timeline gap")

    def source_cuts(group):
        return [[r[k] for k in ("no", "rally", "a", "b", *DISPLAY)] for r in group]

    delivery.require(0 < len(lead) <= OPENING and source_cuts(lead) == source_cuts(selected)
                     and all(r["eligible"] and r["lead"] for r in lead),
                     "Opening does not match the selected rallies in the body")
    delivery.require((v["codec_name"], v["width"], v["height"], v["avg_frame_rate"],
                      v["display_aspect_ratio"], v["sample_aspect_ratio"], int(v["nb_frames"])) ==
                     ("h264", 1080, 2340, "60/1", "6:13", "1:1", count), "Wrong video format, frame count or rate")
    delivery.require(a["codec_name"] == "aac" and a["sample_rate"] == "48000"
                     and a["channels"] == 2, "Wrong audio format")
    for s in (v, a):
        delivery.require(abs(float(s["start_time"])) < .001 and
                         abs(float(s["duration"])-count/60) < 1/60, "Unexpected A/V timing")
    for (start, end, title), c in zip(chapters(plan), data["chapters"], strict=True):
        delivery.require(abs(float(c["start_time"])-start/60) < .00001 and
                         abs(float(c["end_time"])-end/60) < .00001 and
                         c["tags"]["title"] == title, "Chapter does not match timeline")
    with Image.open(out / "cover.jpg") as cover:
        cover.load()
        delivery.require(cover.format == "JPEG" and cover.size == (1080, 1440), "Invalid cover")
    # Decode both tracks all the way through the last rally.
    sp.run(FF + ["-i", path, "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-"], check=True)
    return dict(frames=count, seconds=count/60, chapters=len(data["chapters"]),
                cover_frames=plan["cover_frames"], rallies=len(body), body_at=plan["header"]/60,
                audio_seconds=float(a["duration"]), decoded=True,
                scores_synced=sum(r["decision"] != "off" for r in lead),
                unscored=sum(r["decision"] in NO_POINT for r in body),
                disputed=sum(r["decision"] == "unknown" for r in body),
                resumed=sum(r["resumed"] for r in body))


def run(spec, job, out, software, plan_only):
    plan = make_plan(spec)
    delivery.write(job/"compilation.json", plan)
    print("Opening:", plan["picks"], "after", plan["cover_frames"], "cover frames", flush=True)
    print("Selection:", plan["metric"], " / order:", plan["order_by"], flush=True)
    for r in plan["rows"][:plan["picks"]]:
        print(f"Match {r['no']} rally {r['rally']} · {r['seconds']} s · {r['note']}")
    print(f"Body at {plan['header']/60:.3f} s | {len(plan['rows'])-plan['picks']} rallies; "
          f"total {plan['total']/60:.3f} s", flush=True)
    if plan["pending_scores"]:
        warning = f"Review each point in matches {plan['pending_scores']} or explicitly set score_mode off"
        if not plan_only:
            raise ValueError(warning)
        print(warning)
    if plan_only:
        print("Plan only:", job/"compilation.json")
        return
    out.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=job) as scratch, TemporaryDirectory(dir=out.parent) as stage:
        folder = Path(stage) / "delivery"
        folder.mkdir()
        write_ledger(plan, folder/"scores.csv", FPS)
        render(plan, Path(scratch), folder, software)
        info = check(plan, folder)
        files = {n:delivery.digest(folder/n) for n in ("matches.mp4", "review.html", "cover.jpg", "scores.csv")}
        delivery.write(folder/"delivery.json",
                       dict(version="2.0", storage="compilation", rotation=False, files=files,
                            metric=plan["metric"], picks=plan["picks"], checks=info, score_ledger=True))
        delivery.verify(folder)
        delivery.write(job/"verification.json", dict(
            command=sys.argv, python=sys.version, platform=platform.platform(), seed=None,
            ffmpeg=sp.check_output(["ffmpeg", "-version"], encoding="utf8").splitlines()[0],
            input=delivery.digest(spec), timeline=delivery.digest(job/"compilation.json"),
            criteria="1080x2340/60 H.264, square pixels, exact frame count and chapters, stereo AAC within one frame, "
                     "complete decode, matching opening scores, 1080x1440 JPEG and verified file hashes.", result=info, files=files))
        if out.exists():
            raise FileExistsError(out)
        folder.rename(out)
    print("Final:", out)
