"""risk_core.py — The ONE place where the risk rule and blur live.

The external review was right: normalise + blur were written 2-3 times
(main.py and risk.py). Now they live here only. risk.py is a thin
wrapper around this module, and main.py imports this module directly
for its fallback when risk.py is missing — so the rule cannot drift
between the two files.

Public API:
  normalize_face_result(face_result) -> {"people_count", "faces"}
  get_risk_rule(face_result, phone_result, close_threshold=0.03)
  apply_blur_rule(frame, level)
  LevelSmoother  (opt-in debounce, see below)
  CLOSE_AREA_THRESHOLD = 0.03  (uncalibrated default — see below)

Rule: phone -> High; 2nd-largest face area_ratio > threshold -> High;
2+ people -> Medium; else Low. Faces are sorted largest-first HERE.
"""
import cv2

LEVELS = ("Low", "Medium", "High")
# Uncalibrated default. Calibrate on real video: sit alone, have a
# second person stand where a shoulder-surfer would stand, read the
# 2nd face's area_ratio from the debug output, and set the threshold
# between the "far" and "close" values. main.py exposes this as a
# sidebar slider so it can be tuned without editing code.
CLOSE_AREA_THRESHOLD = 0.03


def normalize_face_result(face_result):
    """Clean copy: faces sorted largest-first, count consistent."""
    if not isinstance(face_result, dict):
        face_result = {}
    faces = []
    for f in (face_result.get("faces") or []):
        if isinstance(f, dict):
            faces.append(dict(f))

    def _area(f):
        try:
            return float(f.get("area_ratio", 0) or 0)
        except (TypeError, ValueError):
            return 0.0

    faces.sort(key=_area, reverse=True)
    try:
        count = int(face_result.get("people_count", len(faces)))
    except (TypeError, ValueError):
        count = len(faces)
    count = min(count, len(faces)) if faces else 0
    return {"people_count": count, "faces": faces}


def get_risk_rule(face_result, phone_result, close_threshold=CLOSE_AREA_THRESHOLD):
    """Pure risk rule. Never raises on missing / inconsistent input."""
    phone_result = phone_result or {}
    if phone_result.get("phone_detected"):
        return {"level": "High", "reason": "Mobile phone detected."}
    norm = normalize_face_result(face_result)
    faces = norm["faces"]
    if norm["people_count"] >= 2 and len(faces) >= 2:
        if faces[1].get("area_ratio", 0) > close_threshold:
            return {"level": "High", "reason": "Additional person is close."}
        return {"level": "Medium", "reason": "Two or more people detected."}
    return {"level": "Low", "reason": "No risk detected."}


def apply_blur_rule(frame, level):
    """Blur the whole frame. Low = unchanged (but a copy)."""
    if frame is None:
        return None
    if level == "Low":
        return frame.copy()
    h, w = frame.shape[:2]
    max_k = min(h, w)
    if max_k % 2 == 0:
        max_k -= 1
    if max_k < 3:
        return frame.copy()
    want = 51 if level == "Medium" else 151
    k = min(want, max_k)
    return cv2.GaussianBlur(frame, (k, k), 0)


class LevelSmoother:
    """Asymmetric debounce (external review, point 4).

    Raising the level is FAST — only `raise_count` (default 2)
    identical readings — because a 0.5 s delay before the alarm /
    overlay is a safety delay. Lowering is SLOW — `stable_count`
    (default 5) identical readings AND `lower_delay_s` (default 2 s)
    since the last Medium/High reading — so the badge does not
    flicker off on a single good frame.
    """

    def __init__(self, stable_count=5, lower_delay_s=2.0, raise_count=2):
        import time
        self._time = time
        self.stable_count = stable_count
        self.lower_delay_s = lower_delay_s
        self.raise_count = raise_count
        self.current = "Low"
        self._pending = None
        self._pending_n = 0
        self._last_high_time = 0.0

    def update(self, level):
        if level not in LEVELS:
            level = "Low"
        if level in ("Medium", "High"):
            self._last_high_time = self._time.time()
        if level == self.current:
            self._pending = None
            self._pending_n = 0
            return self.current
        if level == self._pending:
            self._pending_n += 1
        else:
            self._pending, self._pending_n = level, 1
        order = {"Low": 0, "Medium": 1, "High": 2}
        needed = self.raise_count if order[level] > order[self.current] else self.stable_count
        if self._pending_n < needed:
            return self.current
        if order[level] < order[self.current]:
            if self._time.time() - self._last_high_time < self.lower_delay_s:
                return self.current
        self.current, self._pending, self._pending_n = level, None, 0
        return self.current
