"""Pure event rules. Geometry uses image pixels, time uses source seconds."""
from collections import deque
from dataclasses import dataclass, field
from math import hypot, isfinite
import os

EVENTS = {0: ("Normal", 0, "Normal"), 1: ("Crowd", 60, "Medium"),
          2: ("Restricted zone", 85, "High"), 3: ("Possible fall", 95, "High")}


@dataclass
class Person:
    track: int | None
    box: tuple
    confidence: float
    # Each point is (pixel x, pixel y, confidence), in COCO order.
    points: tuple = ()


def settings(zone, limit):
    if type(limit) is not int or not 1 <= limit <= 200:
        raise ValueError("Crowd limit must be a whole number from 1 to 200.")
    if zone is not None:
        if not isinstance(zone, (list, tuple)) or len(zone) != 4 or not all(
                type(n) in (int, float) and isfinite(n) and 0 <= n <= 1 for n in zone):
            raise ValueError("Select two corners inside the image.")
        x1, y1, x2, y2 = zone
        if x2-x1 < .01 or y2-y1 < .01:
            raise ValueError("Choose a larger rectangle.")
    return {"zone": zone, "limit": limit}


def midpoint(points, indices):
    valid = [points[i] for i in indices if i < len(points) and points[i][2] >= .45]
    if valid:
        return tuple(sum(p[j] for p in valid)/len(valid) for j in (0, 1))


@dataclass
class Posture:
    seen: float
    upright: tuple | None = None
    down_since: float | None = None
    confirmed: bool = False
    upright_samples: deque = field(default_factory=deque)
    rapid_since: float | None = None
    standing: deque = field(default_factory=deque)
    collapse_since: float | None = None
    review_since: float | None = None
    review_last: float | None = None
    low_since: float | None = None
    low_last: float | None = None


class Rules:
    def __init__(self):
        self.postures = {}
        self.last_active = {}
        # Opt-in for authorized prerecorded test clips only.
        self.down_review = os.environ.get("CAMPUS_DOWN_REVIEW") == "1"

    @staticmethod
    def body_collapse(state, t, box, shoulder, hip, ankle):
        """Combine pre-descent scale with a low, sustained whole-body posture."""
        x1, y1, x2, y2 = box
        h = max(1, y2-y1)
        w = x2-x1
        centre = (y1+y2)/2
        while state.standing and t-state.standing[0][0] > 1.8:
            state.standing.popleft()
        if state.collapse_since is None and state.standing and shoulder and hip:
            _, old_height, old_centre, old_shoulder = state.standing[0]
            torso_flat = abs(shoulder[0]-hip[0]) > abs(shoulder[1]-hip[1])
            body_flat = ankle and abs(shoulder[0]-ankle[0]) > abs(shoulder[1]-ankle[1])
            if (h <= .70*old_height and w >= h and centre-old_centre >= .17*old_height
                    and shoulder[1]-old_shoulder >= .30*old_height and (torso_flat or body_flat)):
                state.collapse_since = t
        if state.collapse_since is not None:
            if w >= .95*h:
                # Box persistence can bridge loss of joints after the observed descent.
                return t-state.collapse_since >= .35
            state.collapse_since = None
        if shoulder and hip and h > 1.3*w and hip[1]-shoulder[1] > .15*h:
            state.standing.append((t,h,centre,shoulder[1]))
        return False

    @staticmethod
    def sustained_fall_candidate(state, t, box, shoulder, hip, ankle):
        """Possible fall after an observed upright-to-low posture transition.

        A second, conservative rule for diagonal/foreshortened views. It is
        a review cue, not a medical conclusion or a proof of a fall.
        """
        x1, y1, x2, y2 = box
        h = max(1, y2-y1)
        w = x2-x1
        centre = (y1+y2)/2
        if state.review_last is not None and t-state.review_last > .30:
            state.review_since = None
        state.review_last = t
        horizontal = bool(shoulder and hip and
                          abs(shoulder[0]-hip[0]) > abs(shoulder[1]-hip[1]) and
                          hypot(shoulder[0]-hip[0], shoulder[1]-hip[1]) > 4)
        whole_body = bool(shoulder and ankle and
                          abs(shoulder[0]-ankle[0]) > abs(shoulder[1]-ankle[1]))
        low = horizontal and (w >= 1.05*h or (w >= .85*h and whole_body))
        if not low:
            state.review_since = None
            return False
        if state.review_since is None and state.upright is not None:
            when, old_centre, old_height = state.upright
            if (0 <= t-when <= 2.5 and h <= .90*old_height and
                    centre-old_centre >= .10*old_height):
                state.review_since = t
        return state.review_since is not None and t-state.review_since >= .60-1e-9

    @staticmethod
    def already_low_candidate(state, t, box, shoulder, hip):
        """Review cue for sustained low posture without an observed descent."""
        x1, y1, x2, y2 = box
        h, w = max(1, y2-y1), max(1, x2-x1)
        if state.low_last is not None and not 0 <= t-state.low_last <= .30:
            state.low_since = None
        state.low_last = t
        low = bool(shoulder and hip and
                   abs(hip[0]-shoulder[0]) > abs(hip[1]-shoulder[1]) and
                   w >= .85*h)
        if not low:
            state.low_since = None
            return False
        if state.low_since is None:
            state.low_since = t
        return t-state.low_since >= 2.0-1e-9

    def fall(self, p, t):
        if p.track is None:
            return False
        state = self.postures.setdefault(p.track, Posture(t))
        state.seen = t
        shoulder = midpoint(p.points, (5, 6))
        hip = midpoint(p.points, (11, 12))
        x1, y1, x2, y2 = p.box
        height = max(1, y2-y1)
        ankle = midpoint(p.points, (15, 16))
        low_review = self.down_review and self.already_low_candidate(state,t,p.box,shoulder,hip)
        if low_review:
            return True
        if self.body_collapse(state,t,p.box,shoulder,hip,ankle):
            return True
        if self.sustained_fall_candidate(state,t,p.box,shoulder,hip,ankle):
            return True
        nose = midpoint(p.points, (0,))
        while state.upright_samples and t-state.upright_samples[0][0] > 1.0:
            state.upright_samples.popleft()
        if shoulder and hip:
            dx, dy = hip[0]-shoulder[0], hip[1]-shoulder[1]
            if dy > abs(dx) and dy > .12*height and height > (x2-x1):
                state.upright = (t, (y1+y2)/2, height)
                if nose and nose[1] < shoulder[1]:
                    state.upright_samples.append((t, nose[1], hip[1], height))
                state.rapid_since = None
                state.down_since = None
                state.confirmed = False
                return False
            # A forward fall can leave a tall box until the person leaves the view.
            # Require the head AND pelvis to descend from a recent upright pose.
            rapid = False
            if nose and state.upright_samples:
                _, old_head, old_hip, ref_height = state.upright_samples[0]
                rapid = (nose[1]-old_head >= .55*ref_height and hip[1]-old_hip >= .25*ref_height
                         and nose[1] >= hip[1]-.12*ref_height and abs(dx) > abs(dy))
            if rapid:
                if state.rapid_since is None:
                    state.rapid_since = t
                if t-state.rapid_since >= .15:
                    state.confirmed = True
                    return True
            else:
                state.rapid_since = None
            horizontal = abs(dx) > 1.25*abs(dy) and hypot(dx, dy) > 4 and x2-x1 > 1.05*height
            if horizontal and state.upright:
                when, centre, old_height = state.upright
                if state.down_since is None and t-when <= 1.6 and (y1+y2)/2-centre >= .18*old_height:
                    state.down_since = t
                if state.down_since is not None:
                    state.confirmed |= t-state.down_since >= .5
                    return state.confirmed
        if not (shoulder and hip):
            state.rapid_since = None
        state.down_since = None
        state.confirmed = False
        return False

    def step(self, people, t, width, height, config, crowd_count=None):
        self.postures = {k:v for k,v in self.postures.items() if t-v.seen <= .75}
        active = set()
        labels = []
        count = len(people) if crowd_count is None else crowd_count
        if count >= config["limit"]:
            active.add((1, None))
        for p in people:
            x1, y1, x2, y2 = p.box
            x, y = (x1+x2)/(2*width), (y1+y2)/(2*height)
            z = config["zone"]
            local = 0
            if z and z[0] <= x <= z[2] and z[1] <= y <= z[3]:
                active.add((2, p.track))
                local = 2
            if self.fall(p, t):
                active.add((3, p.track))
                local = 3
            labels.append(local)
        # Re-arm an episode after one full source second without evidence.
        self.last_active = {k:v for k,v in self.last_active.items() if t-v <= 1.0}
        new = sorted(active-self.last_active.keys(), key=lambda k:(k[0], k[1] or -1))
        self.last_active.update(dict.fromkeys(active, t))
        return max((k[0] for k in active), default=0), labels, new
