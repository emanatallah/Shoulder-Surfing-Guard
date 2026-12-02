"""test_risk.py — run:  python test_risk.py
Tests risk.get_risk() only (no camera, no MediaPipe, no YOLO).
Exit code 0 = all pass.
"""
import sys

import risk

CASES = [
    ("no face", {"people_count": 0, "faces": []}, {"phone_detected": False}, "Low"),
    ("alone", {"people_count": 1, "faces": [{"area_ratio": 0.10}]}, {"phone_detected": False}, "Low"),
    ("2nd far (0.01)", {"people_count": 2, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.01}]}, {"phone_detected": False}, "Medium"),
    ("2nd at threshold (0.03)", {"people_count": 2, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.03}]}, {"phone_detected": False}, "Medium"),
    ("2nd close (0.08)", {"people_count": 2, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.08}]}, {"phone_detected": False}, "High"),
    ("phone", {"people_count": 1, "faces": [{"area_ratio": 0.10}]}, {"phone_detected": True}, "High"),
    ("phone, no face", {"people_count": 0, "faces": []}, {"phone_detected": True}, "High"),
    ("unsorted 3 faces [0.10,0.01,0.08]", {"people_count": 3, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.01}, {"area_ratio": 0.08}]}, {"phone_detected": False}, "High"),
    ("count=2 but 1 face (must not crash)", {"people_count": 2, "faces": [{"area_ratio": 0.10}]}, {"phone_detected": False}, "Low"),
    ("missing faces key (must not crash)", {"people_count": 1}, {"phone_detected": False}, "Low"),
    ("None inputs (must not crash)", None, None, "Low"),
]

fails = 0
for name, fr, pr, want in CASES:
    try:
        got = risk.get_risk(fr, pr)["level"]
    except Exception as e:
        print(f"FAIL {name}: CRASH {type(e).__name__}: {e}")
        fails += 1
        continue
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'} {name}: got {got}, want {want}")
    fails += 0 if ok else 1

# Smoother is ASYMMETRIC: raising is fast (2 readings), lowering is
# slow (5 readings + 2 s). A single bad frame must not raise the alarm,
# but a real threat must not wait half a second.
s = risk.LevelSmoother(stable_count=5, lower_delay_s=2.0, raise_count=2)
assert s.update("High") == "Low", "smoother changed on 1st High"
assert s.update("High") == "High", "smoother did not engage after 2 Highs"
assert s.update("Low") == "High", "smoother lowered on 1st Low"
print("PASS smoother: raise in 2 readings, lower stays High on 1st Low")
print(f"\n{len(CASES) + 1 - fails} passed, {fails} failed")
sys.exit(1 if fails else 0)
