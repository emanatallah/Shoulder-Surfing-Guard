# External review (2nd AI) — response, 2026-12-02
Overall verdict from that review: 7/10 as a prototype. Agreed.
Its points were checked one by one; all were fixed except where noted.

## 1. Blur does not protect the real screen — AGREED, most important
Correct. Streamlit blurs the camera feed inside the browser window,
not the OS screen. Fixed by adding overlay.py (tkinter fullscreen
cover, launched by main.py when smoothed level is Medium/High) AND
by saying so in the app itself (info banner) and in overlay.py.
Honest limit: the cover is opaque, not a live blur of the desktop.
True live blur needs OS screen-capture APIs — out of scope here.

## 2. Fail-open — AGREED, fixed
Frame errors used to show a green Low badge. Now they show an
"Error" badge, and after 10 consecutive errors the run stops.
If the YOLO model cannot load, the UI now shows a warning once per
run ("Phone detection is OFF...") instead of silently returning False.

## 3. Debounce written but not wired — AGREED, fixed
LevelSmoother now lives in risk_core.py and main.py creates one per
run, smooths the instant level (5 identical readings, 2 s before
lowering), and badge / blur / log all use the SMOOTHED level.
process() stays pure/instant so tests stay deterministic.

## 4. Performance — AGREED, fixed
YOLO phone detection now runs every 5th frame in Real mode
(PHONE_EVERY_N = 5) and reuses the last result in between.
MediaPipe still runs every frame.

## 5. Detection accuracy — PARTLY fixed, partly untestable here
- face_detect now uses model_selection=1 (full-range, up to ~5 m)
  instead of 0 (short-range <2 m). Correct for a person behind you.
- Threshold 0.03 is now a named constant CLOSE_AREA_THRESHOLD in
  risk_core.py AND a sidebar slider, so it can be calibrated on
  real video. It is STILL uncalibrated — no real video was available.
- Phone in the user's own hand: added an explicit checkbox
  "I am holding a phone myself" which recomputes risk with the
  phone ignored. The rule itself was NOT silently changed.

## 6. Evidence — PARTLY fixed
- image_path is now stored RELATIVE ("incidents/...jpg"), with
  resolve_image_path() accepting old absolute rows too. Verified:
  stored path is relative and resolves to an existing file.
- Retention: incidents older than 30 days are deleted (row + file).
  Verified with a back-dated row (pruned 1, 0 left).
- Encryption: NOT implemented. Images are plain JPGs; stated in
  ui_log.py and here. Do not leave incidents/ on a shared machine.

## 7. MODEL_ERROR bug — AGREED, fixed and verified
`MODEL_ERROR = _MODEL_ERROR` at import time stayed None forever.
Now get_model_error() reads the live value, and __getattr__ keeps
`phone_detect.MODEL_ERROR` working. Verified: after a failed load,
both return the real error ("no yolov8n.pt").

## 8. Duplication — AGREED, fixed
normalise / risk rule / blur / smoother now live ONLY in risk_core.py.
risk.py is a thin wrapper; main.py imports risk_core for its fallback.

## 9. Missing files / requirements / deprecated API — AGREED, fixed
- test_risk.py and test_blur.py now exist in the zip and pass
  (12/12 risk cases incl. smoother; 0 blur failures).
- REVIEW.md / REVIEW2.md are now included in the zip.
- requirements.txt now pins opencv-python==4.10.0.84,
  pandas==2.2.2, pillow==10.4.0 (all verified to exist on PyPI).
  Note: the reviewer said opencv/pandas were "not in requirements" —
  they were there, just unpinned; now they are pinned.
- table.dataframe(..., use_container_width=True) -> width="stretch"
  (verified: Streamlit 1.68 dataframe signature has width="stretch").
- yolov8n.pt is STILL not in the zip — it is a ~6 MB model file.
  YOLO downloads it on first use (needs internet) or it can be
  placed next to main.py manually. This is documented, not hidden.

## Re-test results after these fixes
- python test_risk.py: 12 passed, 0 failed
- python test_blur.py: 0 failed
- tests/test_fixed.py: all edge cases pass, relative paths work
- tests/test_new_modules.py: all pass (after fixing create_detector
  to fall back when a MediaPipe version lacks model_selection)
- Streamlit smoke test: HTTP 200, no errors in log
- overlay.py on a headless machine: exits gracefully with
  "[overlay] no display" instead of crashing the app
- Still NOT verified live: real camera, real MediaPipe/YOLO on
  Windows, real-video calibration of the 0.03 threshold, the
  fullscreen overlay on a real Windows display.
