"""phone_detect.py — Mobile-phone detection with YOLOv8n (ultralytics).

Contract (the one main.py relies on):
  detect_phone(frame) -> {
      "phone_detected": bool,
      "confidence": float,              # 0.0 when nothing found
      "box": (x, y, w, h) | None,       # pixels, best detection only
  }

Notes:
  * YOLOv8n COCO class 67 is "cell phone". Only that class counts;
    a person, laptop or book must never trigger High.
  * The model is loaded lazily, once, on the first call — importing
    this module must not download anything or take seconds.
  * yolov8n.pt must sit next to main.py. If it is missing, ultralytics
    will try to download it (needs internet); if that fails, detection
    returns phone_detected=False and prints ONE warning, instead of
    crashing the Streamlit loop on every frame. The error is kept in
    MODEL_ERROR so the UI / a test can report it.
  * detect_phone(frame, model=None) also accepts an injected model,
    so tests can pass a fake model without a .pt file or a GPU.
"""
import os
import sys

_MODEL = None
_MODEL_ERROR = None
_WARNED = False

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yolov8n.pt")
PHONE_CLASS_ID = 67  # COCO "cell phone"
CONF_THRESHOLD = 0.5


def _load_model():
    global _MODEL, _MODEL_ERROR
    if _MODEL is not None or _MODEL_ERROR is not None:
        return _MODEL
    try:
        from ultralytics import YOLO
        _MODEL = YOLO(MODEL_PATH)
    except Exception as e:  # missing file / no internet / no torch
        _MODEL_ERROR = e
        _MODEL = None
    return _MODEL


def detect_phone(frame, model=None):
    """Detect a mobile phone in a BGR frame. Never raises."""
    global _WARNED
    if frame is None or getattr(frame, "size", 0) == 0:
        return {"phone_detected": False, "confidence": 0.0, "box": None}
    m = model if model is not None else _load_model()
    if m is None:
        if not _WARNED:
            _WARNED = True
            print(f"[phone_detect] model unavailable ({_MODEL_ERROR}); "
                  "phone detection disabled.", file=sys.stderr)
        return {"phone_detected": False, "confidence": 0.0, "box": None}
    try:
        results = m(frame, verbose=False)
    except Exception as e:
        if not _WARNED:
            _WARNED = True
            print(f"[phone_detect] inference failed: {e}", file=sys.stderr)
        return {"phone_detected": False, "confidence": 0.0, "box": None}
    best = None  # (confidence, box)
    for r in results or []:
        boxes = getattr(r, "boxes", None)
        if boxes is None:
            continue
        for b in boxes:
            try:
                cls = int(b.cls[0])
                conf = float(b.conf[0])
                x1, y1, x2, y2 = [float(v) for v in b.xyxy[0]]
            except Exception:
                continue
            if cls != PHONE_CLASS_ID or conf < CONF_THRESHOLD:
                continue
            box = (int(x1), int(y1), int(max(0, x2 - x1)), int(max(0, y2 - y1)))
            if best is None or conf > best[0]:
                best = (conf, box)
    if best is None:
        return {"phone_detected": False, "confidence": 0.0, "box": None}
    return {"phone_detected": True, "confidence": best[0], "box": best[1]}


def get_model_error():
    """Current model error, or None. Use this — not a module constant.

    FIX (external review): `MODEL_ERROR = _MODEL_ERROR` was evaluated
    once at import time, when _MODEL_ERROR was still None, so it stayed
    None forever even after a load failure. get_model_error() reads the
    live value; __getattr__ below keeps `phone_detect.MODEL_ERROR`
    working the same way for old callers.
    """
    return _MODEL_ERROR


def __getattr__(name):
    if name == "MODEL_ERROR":
        return _MODEL_ERROR
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
