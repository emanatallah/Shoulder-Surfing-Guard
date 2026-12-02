# Shoulder Surfing Guard — Reviewer Report
Date: 2026-12-02 — Reviewer: fresh reviewer, no prior context
Files reviewed (as uploaded): main.py, ui_log.py, stubs.py, requirements.txt, README.md
Files NOT uploaded, so NOT reviewed / NOT fixed: face_detect.py, phone_detect.py,
risk.py, yolov8n.pt, test_risk.py, test_blur.py

## How it was tested (not just read)
- venv Python 3.12.3, installed opencv-python-headless 4.11.0, numpy 1.26.4,
  streamlit 1.68.0. mediapipe / ultralytics were NOT installed (see § Windows/install).
- Harness: tests/test_review.py (original files) and tests/test_fixed.py
  (fixed files). No camera on this VM: VideoCapture(0) and (99) both
  isOpened() == False, so camera paths were tested by code + that check,
  not with a live camera.
- Fixed Streamlit app smoke test: `streamlit run fixed/main.py` → HTTP 200,
  server started, no import crash.

## What PASSED in the original (verified, not assumed)
| Check | Result |
|---|---|
| 4 stub scenarios → levels | Low / Medium / High(phone) / High(close) all correct via process() |
| Threshold 0.03 | 0.03 exactly → Medium, 0.0300001 → High (rule is `> 0.03`, correct) |
| Blur 360×480 | Low diff 0.00, Medium 3.45, High 9.54 (mean abs diff) — blur works |
| Blur small frames 10×10–100×100 | No crash with 151 kernel (OpenCV tolerates it); diff 26–36 on a frame with an edge inside |
| log_incident cooldown | 1st True, immediate 2nd False, after 5.2 s True |
| DB + images | 2 rows in incidents.db, both image files exist on disk |
| Camera not opened | main.py checks isOpened() → error + running=False (code path, correct) |
| No face | stub_risk returns Low (but UI had no scenario to demo it) |

## Bugs found — original code, with evidence
### CRITICAL 1 — Stop button is dead (main.py, `while st.session_state.running`)
Streamlit only re-runs the script — and only then reads button clicks —
after the script finishes. The original loop never finishes, so a Stop
click can never be processed. Start freezes the UI; Start/Stop back-to-back
cannot work. FIXED in fixed/main.py: one frame per script run + st.rerun().

### CRITICAL 2 — Risk crashes on inconsistent detector output (main.py stub_risk)
- people_count=2 but faces has 1 item → `IndexError: list index out of range`
- people_count=2 but faces=[] → IndexError
- face_result without "faces" key → `KeyError: 'faces'`
All three reproduced in the harness. One bad frame kills the whole loop.
FIXED: normalise first (sort largest-first, count = min(count, len(faces))),
safe .get() everywhere, real-risk crash falls back to the local rule.

### CRITICAL 3 — Ordering contract is fragile (main.py process + risk.py)
risk.py reads faces[1] as "the extra person". That is only right if faces
are sorted largest-first. main.py sorts, but anyone calling risk.get_risk()
directly (e.g. test_risk.py) without sorting gets the wrong answer.
Reproduced: faces [0.10, 0.01, 0.08] unsorted → Medium, sorted → High.
FIXED: sorting/normalisation now lives in _normalise_face_result() and is
applied inside safe_get_risk() too, not only in process().

### CRITICAL 4 — Import-time crash if a real module exists but misses an attribute
`get_risk = _risk.get_risk`, `apply_blur = _risk.apply_blur`,
`_fd.mp_face.FaceDetection(...)` — none of these are in a try/except.
If risk.py has get_risk but no apply_blur, or face_detect.py exposes
mediapipe differently, the app dies at import, before any fallback runs.
FIXED: getattr() + safe fallbacks; _make_detector() raises a clear error.

### HIGH 5 — log_incident() loses incidents and can write orphan DB rows (ui_log.py)
- _last_log_time was set BEFORE cv2.imwrite / DB insert, so a failed save
  consumed the 5 s cooldown AND lost the incident.
- cv2.imwrite() return value was ignored: a failed write still inserted a
  DB row pointing at a missing file.
- frame=None raised `cv2.error: (-215) !_img.empty() in imwrite` and
  crashed the loop. Reproduced in the harness.
FIXED: validate frame first, check imwrite, insert DB only after the
image exists, advance cooldown only on success, remove orphan image if
the DB insert fails.

### HIGH 6 — stubs.py returns shared mutable objects
stub_detect_faces() returned the same dict / faces list every call
(`a is b` == True). Mutating one call's result changed the next call:
after setting faces[1].area_ratio = 0.999, a fresh call returned 0.999
instead of 0.08. FIXED: deepcopy on every call.

### MEDIUM 7 — Real mode with a partially missing module (main.py process)
REAL_AVAILABLE requires all 3 modules, but the user can still pick
"Real modules" manually; process() then called _fd.detect_faces on
_fd=None → AttributeError. FIXED: process() raises a clear RuntimeError.

### MEDIUM 8 — No stub scenarios for the edge cases (stubs.py / UI)
No "No face" and no "3+ faces" scenario, so those cases could not be
demoed/tested from the UI at all. FIXED: added "No face",
"Many faces (3, second far)" → Medium, "Many faces (3, second close)" → High.

### MEDIUM 9 — Detector failure leaks the camera (main.py)
Detector was created outside the try/finally that releases the camera;
if _make_detector() raised, cap was never released. FIXED: release on
that path, and _release_resources() is safe to call twice.

### LOW 10 — Blur aliases the frame; unknown level; unknown scenario
- Low blur returned the same array object (`out is frame` == True):
  mutating the displayed frame mutated the evidence frame.
  FIXED: Low now returns frame.copy(); kernel clamped to frame size.
- show_badge() did COLORS[level] → KeyError on an unexpected level.
  FIXED: .get(level, "#888888").
- Unknown stub scenario raised bare KeyError. FIXED: ValueError listing
  the valid scenarios.
- Two separate datetime.now() calls in log_incident() could straddle a
  second. FIXED: one call for stamp + filename.
- File source was re-read (imread) on every frame/run in the original
  structure. FIXED: read once on Start, kept in session_state.

## What was FIXED (files in fixed/)
- fixed/main.py — full file (Stop fix, safe risk/blur, normalisation,
  getattr fallbacks, Windows CAP_DSHOW camera, one-frame-per-rerun,
  mid-run settings-change guard, 10-consecutive-errors stop)
- fixed/ui_log.py — full file (cooldown only on success, imwrite checked,
  None/empty frame → False, orphan-image cleanup, always-close connections)
- fixed/stubs.py — full file (deepcopy, ValueError, 3 new scenarios)
- fixed/requirements.txt — pinned streamlit==1.68.0, ultralytics==8.4.225
  (both verified to exist), header warning: use Python 3.10/3.11 only.
- Re-tested after the fix: tests/test_fixed.py — all edge cases return
  Low/Medium/High instead of crashing, stubs no longer share state,
  None-frame log returns False without consuming cooldown, cooldown/DB/
  images still correct (2 rows, images exist), Real-mode guard raises
  RuntimeError with a clear message, fixed app serves HTTP 200.

## What I could NOT verify (needs the missing files / a real machine)
1. face_detect.py, phone_detect.py, risk.py were not uploaded. I cannot
   verify: their real function signatures (does detect_faces take a
   detector? does detect_phone take a model? does risk.apply_blur take
   (frame, level)?), their return shapes (is the key really "area_ratio"
   and "phone_detected"? — if the real phone module returns e.g.
   {"detected": True}, the phone→High rule silently never fires), the
   MediaPipe `mp_face` attribute, or YOLOv8n loading. The fixed main.py
   defends against these mismatches, but it cannot prove the real
   modules match. Upload those 3 files + test_risk.py + test_blur.py.
2. Real camera / real faces / real phone detection. No camera on this VM,
   no people in front of it. Live levels, MediaPipe accuracy and YOLO
   phone detection were NOT tested live — only via stubs.
3. README vs. code mismatch on risk debounce: README says "risk.py needs
   5 identical readings in a row before the level changes, and 2 s before
   lowering it" — that logic is in NEITHER the stub nor main.py. If the
   real risk.py implements it, live levels will lag the stub demo; if it
   doesn't, the README is wrong. Needs risk.py to settle.
4. Windows run. No Windows machine here. Fixes applied from code:
   CAP_DSHOW first, os.path.join everywhere (already), Python 3.10/3.11
   note. Still untested on Windows: camera open, venv activation,
   ultralytics/torch install size and time.
5. Full `pip install -r requirements.txt` on Python 3.12. The resolver
   backtracked for >2 minutes between mediapipe 0.10.14 (jax) and the
   numpy<2 pin; a dry-run of mediapipe alone resolved to numpy 2.5.5,
   which would break the numpy<2 pin. I did NOT complete a full install
   on 3.12 — use 3.10/3.11 as the README says.
6. Start/Stop in a real browser. The Stop fix follows the standard
   Streamlit one-frame-per-rerun pattern and the fixed app serves
   HTTP 200, but I did not click Start/Stop in a browser here. Test it
   on your machine: Start (Demo frames, Stubs, High scenario) → badge
   turns red → Stop → badge returns to "Stopped", video stops.
