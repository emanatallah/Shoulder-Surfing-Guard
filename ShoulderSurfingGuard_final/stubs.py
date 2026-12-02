"""Stubs: same function names/outputs as the real modules, fixed values.
Used when a real module is missing, or from the UI's 'Stubs' mode.

FIXES vs. the original stubs.py (see REVIEW.md):
  * Every call returns a *copy* (deepcopy). The original returned the very
    same dict / faces list object every time, so if main.py / risk.py
    mutated a face (e.g. sorting in place, changing area_ratio) the next
    call silently saw the mutated values.
  * Unknown scenario now raises ValueError with the list of valid names
    instead of a bare KeyError.
  * New scenarios cover the edge cases the UI could not test before:
    "No face", "Many faces (3, second far)" and
    "Many faces (3, second close)". people_count always == len(faces).
"""

import copy

SCENARIOS = {
    "Low (alone)": ({"people_count": 1, "faces": [{"box": (0, 0, 10, 10), "area_ratio": 0.10}]}, False),
    "Medium (person far)": ({"people_count": 2, "faces": [
        {"box": (0, 0, 10, 10), "area_ratio": 0.10}, {"box": (50, 0, 10, 10), "area_ratio": 0.01}]}, False),
    "High (person close)": ({"people_count": 2, "faces": [
        {"box": (0, 0, 10, 10), "area_ratio": 0.10}, {"box": (50, 0, 10, 10), "area_ratio": 0.08}]}, False),
    "High (phone)": ({"people_count": 1, "faces": [{"box": (0, 0, 10, 10), "area_ratio": 0.10}]}, True),
    # --- new edge-case scenarios ---
    "No face": ({"people_count": 0, "faces": []}, False),
    "Many faces (3, second far)": ({"people_count": 3, "faces": [
        {"box": (0, 0, 10, 10), "area_ratio": 0.10},
        {"box": (50, 0, 10, 10), "area_ratio": 0.01},
        {"box": (100, 0, 10, 10), "area_ratio": 0.005}]}, False),
    "Many faces (3, second close)": ({"people_count": 3, "faces": [
        {"box": (0, 0, 10, 10), "area_ratio": 0.10},
        {"box": (50, 0, 10, 10), "area_ratio": 0.08},
        {"box": (100, 0, 10, 10), "area_ratio": 0.05}]}, False),
}


def _lookup(scenario):
    if scenario not in SCENARIOS:
        raise ValueError(
            f"Unknown stub scenario {scenario!r}. "
            f"Valid scenarios: {sorted(SCENARIOS)}"
        )
    return SCENARIOS[scenario]


def stub_detect_faces(frame, detector=None, scenario="Low (alone)"):
    # deepcopy: the caller may sort / mutate the result; the template
    # in SCENARIOS must stay untouched for the next call.
    return copy.deepcopy(_lookup(scenario)[0])


def stub_detect_phone(frame, scenario="Low (alone)"):
    det = _lookup(scenario)[1]
    return {"phone_detected": det, "confidence": 0.9 if det else 0.0,
            "box": (10, 10, 60, 60) if det else None}
