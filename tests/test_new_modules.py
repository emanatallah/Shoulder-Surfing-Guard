"""Test the newly created risk.py / face_detect.py / phone_detect.py.
mediapipe + ultralytics are NOT installed here, so fake modules are
injected into sys.modules before importing face/phone detect.
"""
import os, sys, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))
import numpy as np, cv2

# --- fake mediapipe ---
class FakeBox:
    def __init__(s, xmin, ymin, w, h): s.xmin, s.ymin, s.width, s.height = xmin, ymin, w, h
class FakeDet:
    def __init__(s, box): s.location_data = types.SimpleNamespace(relative_bounding_box=box)
class FakeDetector:
    closed=False
    def process(self, rgb):
        # two faces: small first, big second (unsorted input to the module)
        return types.SimpleNamespace(detections=[
            FakeDet(FakeBox(0.1,0.1,0.1,0.1)),
            FakeDet(FakeBox(0.0,0.0,0.5,0.5)),
        ])
    def close(self): FakeDetector.closed=True
mp_fake = types.ModuleType("mediapipe")
mp_fake.solutions = types.SimpleNamespace(face_detection=types.SimpleNamespace(FaceDetection=lambda min_detection_confidence=0.6: FakeDetector()))
sys.modules["mediapipe"] = mp_fake

# --- fake ultralytics ---
class FakeTensor(list):
    pass
class FakeB:
    def __init__(s, cls, conf, xyxy):
        s.cls=[cls]; s.conf=[conf]; s.xyxy=[[xyxy[0],xyxy[1],xyxy[2],xyxy[3]]]
class FakeYOLO:
    def __init__(s, path): s.path=path
    def __call__(s, frame, verbose=False):
        # a phone (67, 0.92) + a person (0, 0.99) — only phone must count
        return [types.SimpleNamespace(boxes=[FakeB(0,0.99,(0,0,50,50)), FakeB(67,0.92,(10,20,70,120))])]
ul_fake = types.ModuleType("ultralytics")
ul_fake.YOLO = FakeYOLO
sys.modules["ultralytics"] = ul_fake

import risk, face_detect, phone_detect
import main as M  # main must now find the real modules

print("REAL_AVAILABLE =", M.REAL_AVAILABLE, "(expect True with fakes)")
print("face_detect.mp_face =", hasattr(face_detect, "mp_face"))

def frame():
    f=np.full((360,480,3),40,np.uint8); f[100:200,100:300]=200; return f

# risk
for name, fr, pr, want in [
    ("no face", {"people_count":0,"faces":[]}, {"phone_detected":False}, "Low"),
    ("alone", {"people_count":1,"faces":[{"area_ratio":0.10}]}, {"phone_detected":False}, "Low"),
    ("2nd far", {"people_count":2,"faces":[{"area_ratio":0.10},{"area_ratio":0.01}]}, {"phone_detected":False}, "Medium"),
    ("2nd close", {"people_count":2,"faces":[{"area_ratio":0.10},{"area_ratio":0.08}]}, {"phone_detected":False}, "High"),
    ("phone", {"people_count":1,"faces":[{"area_ratio":0.10}]}, {"phone_detected":True}, "High"),
    ("unsorted [0.10,0.01,0.08]", {"people_count":3,"faces":[{"area_ratio":0.10},{"area_ratio":0.01},{"area_ratio":0.08}]}, {"phone_detected":False}, "High"),
    ("count=2 1 face", {"people_count":2,"faces":[{"area_ratio":0.10}]}, {"phone_detected":False}, "Low"),
    ("missing faces", {"people_count":1}, {"phone_detected":False}, "Low"),
]:
    r=risk.get_risk(fr,pr); print(f"  risk {name:28} -> {r['level']} (want {want}) {'OK' if r['level']==want else 'FAIL'}")

# blur via risk
f0=frame()
for lvl in ("Low","Medium","High"):
    out=risk.apply_blur(f0,lvl)
    print(f"  blur {lvl}: diff={float(np.mean(cv2.absdiff(f0,out))):.2f} same={out is f0}")

# smoother (README debounce, opt-in)
s=risk.LevelSmoother(stable_count=5, lower_delay_s=2.0)
print("  smoother: High x1 ->", s.update("High"), "(expect Low, needs 5)")
for _ in range(4): print("    High ->", s.update("High"))
print("    Low x1 ->", s.update("Low"), "(expect High, needs 5 + delay)")

# face_detect with fake mediapipe
fr=face_detect.detect_faces(frame())
print("  face_detect:", fr, "(expect 2 faces, largest first area 0.25)")
print("  detector close after own-detector call:", FakeDetector.closed)

# phone_detect with fake YOLO
pr=phone_detect.detect_phone(frame())
print("  phone_detect:", pr, "(expect True, conf 0.92, box (10,20,60,100))")

# main.process with REAL modules (fakes) — stub scenario ignored in real mode
out, r, fr2, pr2 = M.process(frame(), use_real=True, detector=FakeDetector(), scenario="Low (alone)")
print(f"  main.process real mode -> level={r['level']} faces={fr2['faces']} phone={pr2}")
print("DONE")
