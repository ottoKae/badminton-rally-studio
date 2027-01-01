"""Build one reviewed score history per match. The opening only references it."""
import csv

NO_POINT = {"let": "重发", "trial": "试发", "interrupted": "中断"}
DECISIONS = {"for": "本方", "against": "对方", **NO_POINT, "unknown": "待核", "off": "未记录"}
DISPLAY = ("score_before", "score_after", "score_at", "decision", "resumed")


def pair(value):
    return (isinstance(value, list) and len(value) == 2
            and all(type(n) is int and n >= 0 for n in value))


def review(game, number, rows, fps):
    """Only advance on a reviewed decision. Never distribute a final total over clips."""
    points = game.get("points", game["rallies"])
    if (not isinstance(points, list) or len(points) != len(rows)
            or not all(isinstance(r, dict) for r in points)):
        raise ValueError(f"Match {number}: supply one point review per source rally")
    active = "points" in game or any("decision" in r for r in points)
    mode = game.get("score_mode", "live" if active else "off")
    if mode not in ("live", "off"):
        raise ValueError("score_mode must be live or off")
    if mode == "off" and active:
        raise ValueError(f"Match {number}: remove point data before using score_mode off")
    final = game.get("score")
    # Old plans can still be inspected. Require review or explicit opt-out before publishing scores.
    missing = final is not None and not active and "score_mode" not in game
    score = [0, 0]
    known = score
    next_server = None
    for row, source, point in zip(rows, game["rallies"], points, strict=True):
        i = row["rally"]
        where = f"Match {number}, rally {i} ({source['start']} s)"
        if point.get("id", i) != i:
            raise ValueError(f"{where}: review is out of order")
        decision = point.get("decision") if mode == "live" else "off"
        replay = any(str(source.get(k, "")).lower() == "let" for k in ("status", "winner"))
        if not isinstance(decision, str) or decision not in DECISIONS or (mode == "live" and decision == "off"):
            raise ValueError(f"{where}: review the point outcome")
        if replay and mode == "live" and decision not in NO_POINT:
            raise ValueError(f"{where}: a let cannot score")
        gap = point.get("gap_before", source.get("gap_before", False))
        server = point.get("server_team")
        if type(gap) is not bool or server not in (None, "for", "against"):
            raise ValueError(f"{where}: check gap_before and server_team")
        evidence = point.get("evidence", "")
        if not isinstance(evidence, str):
            raise ValueError(f"{where}: record evidence as text")
        evidence = evidence.strip()
        if mode == "live" and (gap or decision == "unknown"):
            if game.get("on_dispute") != "hide" or not evidence:
                raise ValueError(f"{where}: confirm disputed play first, or authorize hiding and record evidence")
            if gap:
                score = next_server = None
        if decision in NO_POINT and not evidence:
            raise ValueError(f"{where}: document why the segment does not score")
        if server and next_server and server != next_server:
            raise ValueError(f"{where}: server conflicts with preceding play. Check for a gap or replay")
        resumed = "resume_score" in point
        if resumed:
            reported = point["resume_score"]
            if (score is not None or not pair(reported) or not evidence
                    or any(x < y for x, y in zip(reported, known))):
                raise ValueError(f"{where}: resume only at a verified score after a gap")
            score = known = reported
        before = score if mode == "live" else None
        if decision in ("for", "against"):
            if score is not None:
                score = [score[0] + int(decision == "for"), score[1] + int(decision == "against")]
            next_server = decision
        elif decision == "unknown":
            score = next_server = None
        else:
            next_server = server or next_server
        if score is not None:
            known = score
        if final is not None and any(x > y for x, y in zip(known, final)):
            raise ValueError(f"{where}: reviewed score exceeds the confirmed final")
        after = score if mode == "live" else None
        change = None
        if before != after:
            # Frame relative to the clip. Start after the dead shuttle, leaving time for the roll.
            length = row["b"] - row["a"]
            dead = round(float(source["end"]) * fps) - row["a"]
            default = max(dead, min(dead + 20, length - 30))
            change = point.get("score_at", default)
            if (type(change) is not int or not dead <= change <= length - 2):
                raise ValueError(f"{where}: review dead time and leave room for the score before cutting")
        elif "score_at" in point:
            raise ValueError(f"{where}: no score animation for an unchanged score")
        if (decision in NO_POINT or decision == "unknown" or
                (mode == "live" and before is None)):
            row["eligible"] = row["star"] = False
        row.update(decision=decision, score_before=before, score_after=after, score_at=change,
                   resumed=resumed, evidence=evidence, server_team=server, gap_before=gap)
    if mode == "live" and final is not None and score is not None and score != final:
        raise ValueError(f"Match {number}: last rally gives {score}, not confirmed final {final}. Review before export")
    return missing


def text(score):
    return "∶".join(map(str, score)) if score is not None else ""


def write_ledger(plan, path, fps):
    """Keep notes private and give one row per original segment, including no-point footage."""
    picks = {(r["no"], r["rally"]): r for r in plan["rows"][:plan["picks"]]}
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["场次", "回合", "原片切入秒", "正片秒", "发球方", "球前比分", "判定", "球后比分",
                    "断档", "按报分恢复", "终场", "高光序号", "高光秒", "核对依据"])
        for r in plan["rows"][plan["picks"]:]:
            no, i = r["no"], r["rally"]
            h = picks.get((no, i))
            note = r["evidence"]
            if note.startswith(("=", "+", "-", "@")):
                note = "'" + note
            w.writerow([no, i, round(r["a"]/fps, 3), round(r["begin"]/fps, 3),
                        DECISIONS.get(r["server_team"], ""), text(r["score_before"]),
                        DECISIONS[r["decision"]], text(r["score_after"]),
                        int(r["gap_before"]), int(r["resumed"]), text(plan["games"][no-1]["score"]),
                        h["ix"] if h else "", round(h["begin"]/fps, 3) if h else "", note])
