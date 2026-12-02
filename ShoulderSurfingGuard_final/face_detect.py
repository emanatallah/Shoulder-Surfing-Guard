"""face_detect.py — Face detection with MediaPipe.

Contract (the one main.py relies on):
  mp_face = mp.solutions.face_detection
      main.py does: _fd.mp_face.FaceDetection(min_detection_confidence=0.6)
  detect_faces(frame, detector=None) -> {
      "people_count": int,                      # == len(faces), always
      "faces": [{"box": (x, y, w, h),           # pixels, in the frame
                 "area_ratio": float}, ...]     # w*h / (W*H), 0..1
  }
  Faces are returned sorted largest-first, so risk.py reading
  faces[1] as "the extra person" is correct.

Notes:
  * MediaPipe needs an RGB image; OpenCV frames are BGR, so we convert.
  * If detector is None, a temporary detector is created for this one
    call and closed afterwards, so detect_faces(frame) also works
    standalone (e.g. in tests). main.py passes its long-lived detector.
  * mediapipe 0.10.14 is required (newer versions removed mp.solutions),
    with Python 3.10/3.11 and numpy<2 — see requirements.txt.
    If mediapipe is not installed, importing this module fails on
    purpose: main.py catches that and falls back to Stubs mode.
"""
import cv2
import mediapipe as mp

mp_face = mp.solutions.face_detection


def create_detector(min_detection_confidence=0.6, model_selection=1):
    """Create a MediaPipe FaceDetection object (what main.py stores).

    model_selection=1 is the full-range model (up to ~5 m) — the right
    default here, because a shoulder-surfer stands behind you, not
    next to the camera. model_selection=0 is the short-range model
    (<2 m) and misses far faces. If close faces are missed instead,
    try 0.
    """
    try:
        return mp_face.FaceDetection(
            min_detection_confidence=min_detection_confidence,
            model_selection=model_selection)
    except TypeError:  # very old MediaPipe without model_selection
        return mp_face.FaceDetection(
            min_detection_confidence=min_detection_confidence)


def detect_faces(frame, detector=None):
    """Detect faces in a BGR frame. Never crashes on an empty frame."""
    if frame is None or getattr(frame, "size", 0) == 0:
        return {"people_count": 0, "faces": []}
    h, w = frame.shape[:2]
    own_detector = False
    if detector is None:
        detector = create_detector()
        own_detector = True
    try:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = detector.process(rgb)
    finally:
        if own_detector:
            try:
                detector.close()
            except Exception:
                pass
    faces = []
    detections = getattr(result, "detections", None) or []
    for det in detections:
        bbox = det.location_data.relative_bounding_box
        # MediaPipe gives relative coords (0..1); convert to pixels and
        # clamp, so a box can never run off the frame.
        x = max(0, int(bbox.xmin * w))
        y = max(0, int(bbox.ymin * h))
        bw = max(0, int(bbox.width * w))
        bh = max(0, int(bbox.height * h))
        bw = min(bw, w - x)
        bh = min(bh, h - y)
        area_ratio = (bbox.width * bbox.height) if bbox.width and bbox.height else 0.0
        area_ratio = max(0.0, min(1.0, float(area_ratio)))
        faces.append({"box": (x, y, bw, bh), "area_ratio": area_ratio})
    faces.sort(key=lambda f: f["area_ratio"], reverse=True)
    return {"people_count": len(faces), "faces": faces}
