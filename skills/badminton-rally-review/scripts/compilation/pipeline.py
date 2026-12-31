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
from .plan import make_plan


def check(plan, out):
    path = out / "matches.mp4"
    data = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams",
                                      "-show_chapters", "-of", "json", path]))
    v, a = data["streams"][:2]
    count = plan["total"]
    delivery.require((v["codec_name"], v["width"], v["height"], v["avg_frame_rate"],
                      v["display_aspect_ratio"], int(v["nb_frames"])) ==
                     ("h264", 1080, 1920, "60/1", "9:16", count), "Wrong video format, frame count or rate")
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
                audio_seconds=float(a["duration"]), decoded=True)


def run(spec, job, out, software, plan_only):
    plan = make_plan(spec)
    delivery.write(job/"compilation.json", plan)
    print("Selection:", plan["metric"], " / order:", plan["order_by"], flush=True)
    for r in plan["rows"][:plan["picks"]]:
        print(f"Match {r['no']} rally {r['rally']} · {r['seconds']} s · {r['note']}")
    print(f"Body at {plan['header']/60:.3f} s | {len(plan['rows'])-plan['picks']} rallies; "
          f"total {plan['total']/60:.3f} s", flush=True)
    if plan_only:
        print("Plan only:", job/"compilation.json")
        return
    out.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=job) as scratch, TemporaryDirectory(dir=out.parent) as stage:
        folder = Path(stage) / "delivery"
        folder.mkdir()
        render(plan, Path(scratch), folder, software)
        info = check(plan, folder)
        files = {n:delivery.digest(folder/n) for n in ("matches.mp4", "review.html", "cover.jpg")}
        delivery.write(folder/"delivery.json",
                       dict(version="2.0", storage="compilation", rotation=False, files=files,
                            metric=plan["metric"], picks=plan["picks"], checks=info))
        delivery.verify(folder)
        delivery.write(job/"verification.json", dict(
            command=sys.argv, python=sys.version, platform=platform.platform(), seed=None,
            ffmpeg=sp.check_output(["ffmpeg", "-version"], encoding="utf8").splitlines()[0],
            input=delivery.digest(spec), timeline=delivery.digest(job/"compilation.json"),
            criteria="1080x1920/60 H.264, exact frame count and chapters, stereo AAC within one frame, "
                     "complete decode, 1080x1440 JPEG and verified file hashes.", result=info, files=files))
        if out.exists():
            raise FileExistsError(out)
        folder.rename(out)
    print("Final:", out)
