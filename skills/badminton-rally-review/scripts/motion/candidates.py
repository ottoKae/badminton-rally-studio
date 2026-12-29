"""Suggest torso centres without assigning a player. IDs live for one shot only."""
from contextlib import contextmanager
import math
import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import vision

MODEL_SHA = '5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1'


def shirt(im, center, torso):
    x, y = map(round, center)
    r = max(2, round(.12 * torso))
    patch = im[max(0,y-r):y+r+1, max(0,x-r):x+r+1]
    return np.median(patch.reshape(-1, 3), axis=0)


def distance(a, b):
    # Compare neighbouring views only. Reject scale or colour discontinuities.
    size = min(a['torso'], b['torso'])
    travel = math.dist(a['center'], b['center']) / size
    colour = np.linalg.norm(a['bgr'] - b['bgr']) / 255
    ratio = max(a['torso'], b['torso']) / size
    if travel > 2.4 or colour > .58 or ratio > 1.75:
        return math.inf
    return travel + 2 * colour + (ratio - 1)


def detect(detector, frame, origin):
    # Overlapping tiles keep far players large enough in the detector input.
    h, w = frame.shape[:2]
    span = min(w, max(round(w*.61), round(h*.85)))
    candidates = []
    for x in sorted({0, w-span}):
        rgb = cv2.cvtColor(frame[:, x:x+span], cv2.COLOR_BGR2RGB)
        result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
        for body in result.pose_landmarks:
            core = [body[i] for i in (11, 12, 23, 24)]
            if any(min(p.presence, p.visibility) < .65 or
                   not (0 < p.x < 1 and 0 < p.y < 1) for p in core):
                continue
            pts = np.array([[x + p.x * span, p.y * h] for p in core])
            torso = round(np.linalg.norm(pts[:2].mean(0) - pts[2:].mean(0)))
            if torso < 15:
                continue
            center = pts.mean(0)
            candidates.append(dict(center=np.rint(center+origin).astype(int).tolist(),
                                   torso=torso, bgr=shirt(frame, center, torso),
                                   quality=min(min(p.presence, p.visibility) for p in core)))
    found = []
    for person in sorted(candidates, key=lambda p: -p['quality']):
        if all(math.dist(person['center'], p['center']) > .5*min(p['torso'], person['torso'])
               for p in found):
            found.append(person)
    return found


def suggest(detector, frames, origin, t):
    last = []
    number = 0
    result = []
    for tm, frame in frames:
        current = detect(detector, frame, origin)
        scores = [[distance(a, b) for b in last] for a in current]
        positions = []
        for i, person in enumerate(current):
            # Accept a match only if unique in both directions.
            row = scores[i]
            best = min(row, default=math.inf)
            if math.isfinite(best):
                k = row.index(best)
                unique = (sum(d < best+.35 for d in row) == 1 and
                          sum(r[k] < best+.35 for r in scores) == 1)
            else:
                unique = False
            if unique:
                person['id'] = last[k]['id']
            else:
                number += 1
                person['id'] = number
            positions.append(dict(id=person['id'], center=person['center'],
                                  torso=person['torso'], continued=bool(unique)))
        last = current
        result.append(dict(dt=round(tm-t, 4), positions=positions))
    return result


@contextmanager
def model_context(path):
    from frames import sha
    if sha(path) != MODEL_SHA:
        raise ValueError('Use the pinned MediaPipe pose model')
    options = vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=path.read_bytes()),
        num_poses=5, min_pose_detection_confidence=.35, min_pose_presence_confidence=.45)
    with vision.PoseLandmarker.create_from_options(options) as detector:
        yield detector
