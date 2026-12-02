"""test_blur.py — run:  python test_blur.py
Tests risk.apply_blur() only (needs opencv + numpy, no camera).
Exit code 0 = all pass.
"""
import sys

import cv2
import numpy as np

import risk


def frame(h=360, w=480):
    f = np.full((h, w, 3), 40, np.uint8)
    f[100:200, 100:300] = 200
    return f


fails = 0


def check(name, cond, detail=""):
    global fails
    print(f"{'PASS' if cond else 'FAIL'} {name}  {detail}")
    fails += 0 if cond else 1


f0 = frame()
low = risk.apply_blur(f0, "Low")
check("Low: unchanged pixels", float(np.mean(cv2.absdiff(f0, low))) == 0.0)
check("Low: a copy, not the same object", low is not f0)
low[0, 0] = 255
check("Low: mutating output does not mutate input", f0[0, 0, 0] == 40)
for lvl, min_diff in (("Medium", 0.5), ("High", 0.5)):
    out = risk.apply_blur(f0, lvl)
    diff = float(np.mean(cv2.absdiff(f0, out)))
    check(f"{lvl}: actually blurs", diff > min_diff, f"mean_diff={diff:.2f}")
    check(f"{lvl}: same shape/dtype", out.shape == f0.shape and out.dtype == f0.dtype)
hi = risk.apply_blur(f0, "High")
med = risk.apply_blur(f0, "Medium")
check("High blurs more than Medium",
      float(np.mean(cv2.absdiff(f0, hi))) > float(np.mean(cv2.absdiff(f0, med))))
# Small frame with an edge inside: kernel must not crash.
for h, w in [(100, 100), (40, 40), (20, 20)]:
    small = np.full((h, w, 3), 40, np.uint8)
    small[h // 3:2 * h // 3, w // 3:2 * w // 3] = 200
    try:
        out = risk.apply_blur(small, "High")
        check(f"High blur {h}x{w}: no crash", out.shape == small.shape)
    except Exception as e:
        check(f"High blur {h}x{w}: no crash", False, str(e))

print(f"\n{fails} failed")
sys.exit(1 if fails else 0)
