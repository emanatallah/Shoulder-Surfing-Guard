"""verify_real.py — تحقّق من الحاجات اللي المراجع مقدرش يتأكد منها.

شغّليه من نفس فولدر المشروع (جنب main.py) على جهازك اللي فيه كاميرا:
    python verify_real.py            (من غير كاميرا)
    python verify_real.py --camera   (يجرّب يفتح الكاميرا ويقرا فريم)

مش بيفتح Streamlit ولا بيحتاج نت. بيطبع PASS / FAIL / SKIP لكل فحص
وبيطلع exit code != 0 لو فيه FAIL، عشان تعرفي إن فيه حاجة لسه بايظة.
ابعتّي ناتج التشغيل ده للمُراجع (أو ارفعي الملفات) وهيكمّل المراجعة.
"""
import importlib.util
import inspect
import os
import sys

import cv2
import numpy as np

RESULTS = []


def check(name, ok, detail=""):
    status = "PASS" if ok else "FAIL"
    RESULTS.append((name, ok))
    print(f"[{status}] {name}  {detail}")


def skip(name, detail=""):
    print(f"[SKIP] {name}  {detail}")


def load(name):
    spec = importlib.util.find_spec(name)
    if spec is None:
        return None
    try:
        return importlib.import_module(name)
    except Exception as e:
        check(f"import {name}", False, f"{type(e).__name__}: {e}")
        return False  # imported-but-broken marker


def frame():
    f = np.full((360, 480, 3), 40, np.uint8)
    f[100:200, 100:300] = 200
    return f


def main():
    print(f"Python {sys.version.split()[0]} (المطلوب 3.10 أو 3.11)")
    check("Python version 3.10/3.11", sys.version_info[:2] in [(3, 10), (3, 11)],
          f"got {sys.version_info[0]}.{sys.version_info[1]}")

    for fname in ("face_detect.py", "phone_detect.py", "risk.py", "yolov8n.pt"):
        check(f"file exists: {fname}", os.path.exists(fname))

    fd, pd_, risk = load("face_detect"), load("phone_detect"), load("risk")
    if fd is False or pd_ is False or risk is False:
        print("\nA module exists but failed to import — fix the import error above first.")
    if fd is None:
        skip("face_detect checks", "file/module missing")
    if pd_ is None:
        skip("phone_detect checks", "file/module missing")
    if risk is None:
        skip("risk checks", "file/module missing")

    f0 = frame()

    # --- face_detect ---
    if fd not in (None, False):
        sig = inspect.signature(fd.detect_faces) if hasattr(fd, "detect_faces") else None
        print(f"  detect_faces signature: {sig}")
        print(f"  face_detect exposes mp_face: {hasattr(fd, 'mp_face')}")
        # Try 1-arg call first, then (frame, detector) like main.py does.
        face_result = None
        for args in [(f0,), (f0, None)]:
            try:
                face_result = fd.detect_faces(*args)
                print(f"  detect_faces{args[1:] and '(frame, detector)' or '(frame)'}: OK")
                break
            except Exception as e:
                print(f"  detect_faces with {len(args)} arg(s): {type(e).__name__}: {e}")
        if isinstance(face_result, dict):
            faces = face_result.get("faces")
            check("face result has 'faces' list", isinstance(faces, list), f"keys={list(face_result)}")
            if isinstance(faces, list):
                check("people_count == len(faces)",
                      face_result.get("people_count") == len(faces),
                      f"count={face_result.get('people_count')} len={len(faces)}")
                areas = [x.get("area_ratio") for x in faces if isinstance(x, dict)]
                check("every face has area_ratio 0..1",
                      all(isinstance(a, (int, float)) and 0 <= a <= 1 for a in areas),
                      f"areas={areas}")
        else:
            check("face result is a dict", False, f"got {type(face_result)}")

    # --- phone_detect ---
    if pd_ not in (None, False):
        sig = inspect.signature(pd_.detect_phone) if hasattr(pd_, "detect_phone") else None
        print(f"  detect_phone signature: {sig}")
        try:
            pr = pd_.detect_phone(f0)
            check("phone result has 'phone_detected' bool",
                  isinstance(pr, dict) and isinstance(pr.get("phone_detected"), bool),
                  f"got {pr}")
        except Exception as e:
            check("detect_phone(frame) works", False, f"{type(e).__name__}: {e}")

    # --- risk ---
    if risk not in (None, False):
        print(f"  risk exposes get_risk: {hasattr(risk, 'get_risk')}, "
              f"apply_blur: {hasattr(risk, 'apply_blur')}")
        cases = [
            ("no face", {"people_count": 0, "faces": []}, {"phone_detected": False}, "Low"),
            ("alone", {"people_count": 1, "faces": [{"area_ratio": 0.10}]}, {"phone_detected": False}, "Low"),
            ("2nd far", {"people_count": 2, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.01}]}, {"phone_detected": False}, "Medium"),
            ("2nd close", {"people_count": 2, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.08}]}, {"phone_detected": False}, "High"),
            ("phone", {"people_count": 1, "faces": [{"area_ratio": 0.10}]}, {"phone_detected": True}, "High"),
            ("unsorted 3 [0.10,0.01,0.08] -> must be High",
             {"people_count": 3, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.01}, {"area_ratio": 0.08}]},
             {"phone_detected": False}, "High"),
            ("count=2 but 1 face -> must NOT crash",
             {"people_count": 2, "faces": [{"area_ratio": 0.10}]}, {"phone_detected": False}, None),
        ]
        for name, fr, pr, want in cases:
            try:
                r = risk.get_risk(fr, pr)
                lvl = r.get("level") if isinstance(r, dict) else None
                if want is None:
                    check(f"risk: {name}", lvl in ("Low", "Medium", "High"), f"level={lvl}")
                else:
                    check(f"risk: {name}", lvl == want, f"level={lvl} want={want}")
            except Exception as e:
                check(f"risk: {name}", False, f"CRASH {type(e).__name__}: {e}")
        # Debounce (README claim): 5 identical readings before change?
        try:
            hi = {"people_count": 2, "faces": [{"area_ratio": 0.10}, {"area_ratio": 0.08}]}
            lo = {"people_count": 1, "faces": [{"area_ratio": 0.10}]}
            first = risk.get_risk(hi, {"phone_detected": False}).get("level")
            second = risk.get_risk(lo, {"phone_detected": False}).get("level")
            print(f"  debounce probe: High then 1x Low -> first={first} second={second}")
            print("    (لو second لسه High يبقى فيه debounce فعلًا، ولو Low على طول يبقى مفيش — "
                  "قارني ده بالـ README)")
        except Exception as e:
            print(f"  debounce probe: {type(e).__name__}: {e}")
        # apply_blur
        try:
            out = risk.apply_blur(f0, "Low")
            check("apply_blur Low: copy, not same object", out is not f0 and out.shape == f0.shape)
            for lvl in ("Medium", "High"):
                out = risk.apply_blur(f0, lvl)
                diff = float(np.mean(cv2.absdiff(f0, out))) if out is not None else -1
                check(f"apply_blur {lvl}: actually blurs", diff > 0.5, f"mean_diff={diff:.2f}")
        except Exception as e:
            check("risk.apply_blur works", False, f"{type(e).__name__}: {e}")

    # --- camera (only with --camera) ---
    if "--camera" in sys.argv:
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(0)
        check("camera opens (index 0)", cap.isOpened())
        if cap.isOpened():
            ok, fr = cap.read()
            check("camera returns a frame", ok and fr is not None and fr.size > 0,
                  f"shape={None if fr is None else fr.shape}")
            cap.release()
    else:
        skip("camera check", "run with --camera on a machine with a camera")

    n_fail = sum(1 for _, ok in RESULTS if not ok)
    print(f"\nSummary: {len(RESULTS) - n_fail} PASS, {n_fail} FAIL")
    sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
