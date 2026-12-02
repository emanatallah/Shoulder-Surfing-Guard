"""Re-run the same review harness against the FIXED files."""
import os, sys, time, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))
import numpy as np, cv2
import stubs, ui_log
import main as M

print("REAL_AVAILABLE =", M.REAL_AVAILABLE)
def frame(h=360, w=480):
    f = np.full((h, w, 3), 40, np.uint8); f[100:200, 100:300] = 200; return f

print("\n== scenarios (incl. new) ==")
for scen in stubs.SCENARIOS:
    out, risk, fr, pr = M.process(frame(), use_real=False, detector=None, scenario=scen)
    print(f"  {scen!r:32} -> {risk['level']}  faces={fr['faces']}")

print("\n== edge cases (must NOT crash) ==")
for name, fr, pr in [
    ("count=2 but 1 face", {"people_count":2,"faces":[{"area_ratio":0.10}]}, {"phone_detected":False}),
    ("count=2 but 0 faces", {"people_count":2,"faces":[]}, {"phone_detected":False}),
    ("missing faces key", {"people_count":1}, {"phone_detected":False}),
    ("no face", {"people_count":0,"faces":[]}, {"phone_detected":False}),
    ("3 unsorted, 2nd far 3rd close [0.10,0.01,0.08]", {"people_count":3,"faces":[{"area_ratio":0.10},{"area_ratio":0.01},{"area_ratio":0.08}]}, {"phone_detected":False}),
    ("phone, no face", {"people_count":0,"faces":[]}, {"phone_detected":True}),
    ("None inputs", None, None),
]:
    try:
        print(f"  {name:45} -> {M.stub_risk(fr, pr)}")
    except Exception as e:
        print(f"  {name:45} -> STILL CRASHES {type(e).__name__}: {e}")

print("\n== stubs mutability ==")
a = stubs.stub_detect_faces(frame(), scenario="High (person close)")
a["faces"][1]["area_ratio"] = 0.999
c = stubs.stub_detect_faces(frame(), scenario="High (person close)")
print("  fresh call after mutation:", c["faces"][1]["area_ratio"], "(expect 0.08)")
try:
    stubs.stub_detect_faces(frame(), scenario="Nope")
except Exception as e:
    print("  unknown scenario ->", type(e).__name__, e)

print("\n== blur ==")
f0 = frame()
for lvl in ("Low","Medium","High","Weird"):
    out = M.apply_blur(f0, lvl)
    print(f"  {lvl}: diff={float(np.mean(cv2.absdiff(f0,out))):.2f} same_object={out is f0}")
print("  Low copy check: mutate out, original unchanged?",
      (lambda o: (o.__setitem__((0,0), 255), f0[0,0,0]==40)[1])(M.apply_blur(f0,"Low")))

print("\n== ui_log: cooldown only on success, None frame = False ==")
for p in ("incidents.db",):
    try: os.remove(p)
    except FileNotFoundError: pass
shutil.rmtree("incidents", ignore_errors=True)
ui_log.reset_cooldown()
print("  log None frame ->", ui_log.log_incident("High","bad",None), "(expect False, no crash)")
print("  log empty frame ->", ui_log.log_incident("High","bad",np.zeros((0,0,3),np.uint8)), "(expect False)")
print("  log good frame immediately after failures ->", ui_log.log_incident("High","good1",frame()), "(expect True: failures must NOT consume cooldown)")
print("  log immediate 2nd ->", ui_log.log_incident("High","good2",frame()), "(expect False: cooldown)")
time.sleep(5.2)
print("  log after 5.2s ->", ui_log.log_incident("Medium","good3",frame()), "(expect True)")
rows = ui_log.get_recent(20)
print(f"  rows={len(rows)} (expect 2) images exist={[os.path.exists(r['image_path']) for r in rows]}")
for r in rows: print("   ", r)

print("\n== process() Real-mode guard ==")
try:
    M.process(frame(), use_real=True, detector=None, scenario="Low (alone)")
    print("  use_real with missing modules: NO error (bad)")
except Exception as e:
    print("  use_real with missing modules ->", type(e).__name__, e)
print("\nDONE")
