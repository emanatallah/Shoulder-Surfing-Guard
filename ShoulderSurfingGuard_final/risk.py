"""risk.py — Risk level + screen blur. Thin wrapper around risk_core.py.

The rule, the blur and the smoother live in risk_core.py (the single
source of truth — main.py imports the same module for its fallback).
This file keeps the original public API so main.py, test_risk.py and
test_blur.py keep working unchanged:
  get_risk(face_result, phone_result, close_threshold=0.03)
  apply_blur(frame, level)
  LevelSmoother
"""
from risk_core import (
    CLOSE_AREA_THRESHOLD,
    LEVELS,
    LevelSmoother,
    apply_blur_rule,
    get_risk_rule,
    normalize_face_result,
)

__all__ = ["LEVELS", "CLOSE_AREA_THRESHOLD", "LevelSmoother",
           "get_risk", "apply_blur", "normalize_face_result"]


def get_risk(face_result, phone_result, close_threshold=CLOSE_AREA_THRESHOLD):
    return get_risk_rule(face_result, phone_result, close_threshold)


def apply_blur(frame, level):
    return apply_blur_rule(frame, level)
