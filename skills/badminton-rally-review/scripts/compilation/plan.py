"""Normalize independent matches, then select one chronological opening reel."""
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import subprocess as sp

from .scoring import pair, review

FPS = 60
COVER_FRAMES = 2 * FPS
OPENING = 10


def read(path):
    return path.read_text(encoding="utf-8-sig")


def csv_rows(path):
    return {int(r["id"]): r for r in csv.DictReader(read(path).splitlines())} if path.is_file() else {}


def previous_job(job):
    """Reuse a normal Studio run. Keep personal shot samples separate from full rally counts."""
    if (job / "recordings.json").exists():
        raise ValueError("Use an ordinary match job, not a cumulative rotation session")
    timeline = json.loads(read(job / "video/timeline.json"))
    session = job / "session"
    info = json.loads(read(session / "summary.json")) if (session / "summary.json").exists() else {}
    mobile = info.get("mobile", {})
    stars = {int(x["id"]): x.get("title", "") for x in mobile.get("highlights", []) + mobile.get("stars", [])}
    notes = csv_rows(session / "review.csv")
    original = csv_rows(session / "rallies.csv")
    side = None if info.get("neutral") else info.get("player_side")
    rows = []
    for r in timeline:
        i = r["number"]
        if side and i in info.get("side_changes", []):
            side = "near" if side == "far" else "far"
        raw = original.get(i, {})
        if raw and (float(raw["start"]) != r["serve"] or float(raw["end"]) != r["landing"]):
            raise ValueError(f"Rebuild job after changing rally {i}")
        rows.append(dict(id=i, start=r["serve"], end=r["landing"], a=r["begin"], b=r["end"],
                         note=stars.get(i) or notes.get(i, {}).get("note", ""), star=i in stars,
                         side={"near": "近场", "far": "远场"}.get(side, ""),
                         winner=raw.get("winner", "").strip(), status=raw.get("status", ""),
                         gap_before=raw.get("gap_before", "").lower() in ("1", "true", "yes", "y"),
                         exclude=(raw.get("winner", "").strip().upper() == "LET"
                                  or raw.get("status", "").lower() == "let"
                                  or raw.get("boundary_uncertain", "").lower() in ("1", "true", "yes", "y"))))
    if original and len(original) != len(rows):
        raise ValueError("Rebuild job after changing the rally list")
    return {"source": read(job / "source.txt").strip(), "rallies": rows}


def previous_edit(path):
    """Import the reviewed wide-edit timeline without trailers or repeated previews."""
    data = json.loads(read(path))
    fps = data["fps"]
    if fps not in (30, 60):
        raise ValueError("A reviewed edit must use a 30 or 60 fps time base")
    rows = [dict(id=r["id"], start=r["start"], end=r["end"],
                 a=r["in"] * (FPS // fps), b=r["out"] * (FPS // fps),
                 side=r.get("side", ""), note=r.get("note", ""), star=r.get("star", False),
                 **{k: r[k] for k in ("hits", "exclude", "winner", "status", "boundary_uncertain", "gap_before") if k in r})
            for r in data["seq"] if r["part"] == "全场"]
    if len(rows) != data["count"]:
        raise ValueError("Incomplete wide-edit timeline")
    return {**data.get("fixture", {}), "source": str(path.parent / data["src"]),
            "rallies": rows, "mode": data.get("mode", ""), "fps": fps}


def recording(path):
    data = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_format",
                                       "-show_streams", "-of", "json", str(path)]))
    streams = data["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    rotation = sum(t.get("rotation", 0) for t in v.get("side_data_list", []))
    transfer = v.get("color_transfer", "unknown")
    if ((v["width"], v["height"]) != (1920, 1080) or rotation % 180
            or abs(float(v.get("start_time", 0))) > 0.001
            or transfer not in ("bt709", "unknown", "arib-std-b67")
            or not any(s["codec_type"] == "audio" for s in streams)):
        raise ValueError(f"Use 1920x1080 SDR or HLG with audio, starting at zero: {path.name}")
    tags = data["format"].get("tags", {})
    return dict(duration=float(v.get("duration") or data["format"]["duration"]),
                created=tags.get("creation_time"), hlg=transfer == "arib-std-b67", codec=v["codec_name"])


def prepare(spec, base):
    if sum(k in spec for k in ("job", "timeline", "source")) != 1:
        raise ValueError("Supply exactly one of job, timeline, source per match")
    if "job" in spec:
        spec = {**previous_job((base / spec["job"]).resolve(strict=True)), **spec}
    elif "timeline" in spec:
        spec = {**previous_edit((base / spec["timeline"]).resolve(strict=True)), **spec}
    src = (base / spec["source"]).resolve(strict=True)
    if not src.is_file():
        raise ValueError("Expected a local recording")
    info = recording(src)
    if not spec.get("rallies"):
        raise ValueError("No reviewed rallies in " + src.name)
    score = spec.get("score")
    if score is not None and not pair(score):
        raise ValueError("Supply the confirmed score [for, against] or omit it")
    opponents = spec.get("opponents", [])
    if (not isinstance(opponents, list) or len(opponents) > 2
            or any(not isinstance(name, str) for name in opponents)):
        raise ValueError("Supply up to two opponent names in an array")
    if spec.get("fps", FPS) not in (30, 60):
        raise ValueError("Expected a 30 or 60 fps edit clock")
    return {**spec, **info, "source": str(src)}


def ordered(games):
    if all("order" in g for g in games):
        keys = [g["order"] for g in games]
        if any(type(k) is not int or k < 1 for k in keys):
            raise ValueError("Match order must use positive integers")
        basis = "order"
    else:
        if any("order" in g for g in games):
            raise ValueError("Give every match an order, or use recording times")
        try:
            keys = [datetime.fromisoformat(g.get("recorded_at") or g["created"]) for g in games]
            if len({k.tzinfo is None for k in keys}) > 1:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError("Check camera times or provide reviewed order for all matches") from None
        basis = "recorded_at"
    if len(set(keys)) != len(games):
        raise ValueError("Ambiguous recording order. Check the lineups and set unique order values")
    return basis, [g for _, g in sorted(zip(keys, games), key=lambda x: x[0])]


def segments(g, number):
    raw = g["rallies"]
    last = 0
    limit = math.floor(g["duration"] * FPS + .5)
    for i, r in enumerate(raw, 1):
        start, stop = float(r["start"]), float(r["end"])
        if r.get("id", i) != i or not 0 <= start < stop <= g["duration"] + .001:
            raise ValueError(f"Check match {number}, rally {i} and its source times")
        # Already edited inputs retain their frame bounds. Fresh rows split short gaps at the midpoint.
        left = (float(raw[i-2]["end"]) + start) / 2 if i > 1 else 0
        right = (stop + float(raw[i]["start"])) / 2 if i < len(raw) else g["duration"]
        a = r.get("a", max(round(left * FPS), math.floor((start - 1.05) * FPS)))
        b = r.get("b", min(round(right * FPS), math.ceil((stop + 1.15) * FPS)))
        if not (type(a) is type(b) is int and last <= a <= round(start*FPS)
                and round(stop*FPS) <= b <= limit and b-a >= 3 and left <= start and stop <= right):
            raise ValueError(f"Overlapping or truncated cut in match {number}, rally {i}")
        last = b
        hits = g.get("hits", {}).get(str(i), r.get("hits"))
        if hits is not None and (type(hits) is not int or hits <= 0):
            raise ValueError("hits must count both teams, including the serve")
        eligible = not (r.get("exclude") or i in g.get("exclude", [])
                        or any(str(r.get(k, "")).strip().lower() == "let" for k in ("winner", "status"))
                        or r.get("boundary_uncertain"))
        yield dict(no=number, rally=i, a=a, b=b, seconds=round(stop-start, 4), hits=hits,
                   eligible=eligible and (hits >= 3 if hits is not None else stop-start >= 3),
                   note=g.get("notes", {}).get(str(i)) or r.get("note") or "",
                   side=r.get("side") or "", star=bool(r.get("star")), lead=False)


def display_names(spec, inputs):
    """Codex supplies reviewed initials for ambiguous names in the local manifest."""
    aliases = spec.get("aliases", {})
    names = {name for g in inputs for name in [g.get("partner"), *g.get("opponents", [])] if name}
    result = {}
    for name in names:
        label = aliases.get(name, name).strip()
        if not (label.isascii() and label.isalpha() and len(label) <= 5):
            raise ValueError(f"Use initials or add a reviewed entry to aliases for {name}")
        result[name] = label.upper()
    return result


def make_plan(manifest):
    spec = json.loads(read(manifest))
    if len(spec.get("matches", [])) < 2:
        raise ValueError("A compilation needs at least two independent matches")
    basis, inputs = ordered([prepare(g, manifest.parent) for g in spec["matches"]])
    names = display_names(spec, inputs)
    substitutions = sorted((n for n in names if not n.isascii() or n in spec.get("aliases", {})),
                           key=len, reverse=True)
    matches, body, seen, pending = [], [], {}, []
    for no, g in enumerate(inputs, 1):
        series = list(segments(g, no))
        if review(g, no, series, FPS):
            pending.append(no)
        if seen.get(g["source"], 0) > series[0]["a"]:
            raise ValueError("Repeated or overlapping source. Review the match list")
        seen[g["source"]] = series[-1]["b"]
        valid = set(range(1, len(series)+1))
        for field in ("hits", "exclude", "notes"):
            if not set(map(int, g.get(field, []))) <= valid:
                raise ValueError(f"Unknown rally in {field} for match {no}")
        for row in series:
            for name in substitutions:
                row["note"] = row["note"].replace(name, names[name])
        matches.append(dict(no=no, source=g["source"], fps=g.get("fps", FPS), hlg=g["hlg"],
                            wide=True,  # Shared full-width court in the opening and every match.
                            codec=g["codec"], mode=g.get("mode") or "比赛", round=g.get("round"),
                            partner=names.get(g.get("partner"), ""),
                            opponents=[names[n] for n in g.get("opponents", []) if n],
                            score=g.get("score"), count=len(series)))
        body.extend(series)
    pool = [r for r in body if r["eligible"]]
    if not pool:
        raise ValueError("No complete multi-shot rally found. Review the boundaries and shot counts")
    metric = "hits" if all(r["hits"] is not None for r in pool) else "seconds"
    # Prefer reviewed highlights, then fill empty slots from the remaining complete rallies.
    # Python's stable sort keeps recording order when both the evidence and duration tie.
    ranked = sorted(pool, key=lambda r: (r["star"], r[metric], r["seconds"]), reverse=True)
    for r in ranked[:OPENING]:
        r["selected"] = r["star"] = True
    opening = [dict(r, lead=True) for r in body if r.get("selected")]
    rows = opening + body
    t = COVER_FRAMES
    for i, r in enumerate(rows, 1):
        r.update(ix=i, begin=t, end=t+r["b"]-r["a"])
        t = r["end"]
    for g in matches:
        sub = [r for r in body if r["no"] == g["no"]]
        g.update(offset=sub[0]["begin"], limit=sub[-1]["end"], recap=[r["rally"] for r in sub if r["star"]])
    return dict(title=spec.get("title") or "羽毛球交流赛", player=spec.get("player") or "Kae",
                issue=spec.get("issue") or "第一期", cover_frames=COVER_FRAMES,
                games=matches, rows=rows, picks=len(opening), header=body[0]["begin"], total=t,
                metric=metric, order_by=basis, pending_scores=pending)
