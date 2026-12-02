# External review #3 — response, 2026-12-02
All five points were real. All five are fixed and tested below.

## 1. Overlay could be closed but instantly relaunched — FIXED
The bug was real: click/Esc closed the cover, main.py relaunched it
on the next frame, so the user could never reach Stop.
Fix: overlay.py now writes a flag file on manual dismiss
(overlay_flag.json, cooldown 30 s) and a stop flag on "Stop Guard".
main.py will not relaunch the cover during the cooldown, and checks
the stop flag every rerun: if set, it releases resources, resets the
holding-phone checkbox, and stops the run. The overlay now also has
a visible "Stop Guard" button, not just click/Esc.
Tested: tests/test_overlay.py — dismiss -> cooldown active, expiry
after 0.2 s, stop flag -> stop requested, clear flag. 0 failed.
Not tested live: the tkinter window on a real Windows display
(no display on this VM).

## 2. REVIEW2 claimed tests that were not in the zip — FIXED
Correct: REVIEW2 named tests/test_fixed.py and test_new_modules.py
but tests/ was not in the zip. Now tests/ IS in the zip, with
test_fixed.py, test_new_modules.py and the new test_overlay.py,
adapted to the project-root layout (they import from "..", the
project root). All three were run from the complete/ folder and pass.
REVIEW2.md is kept as history; this file records the correction.

## 3. Log recorded the wrong reason — FIXED
The smoothed level was logged with the instant reason, so during
the 2 s lowering delay it could log "High" + "No risk detected".
Fix: main.py keeps last_nonlow_reason (updated only when the instant
level is not Low) and logs the smoothed level with that reason.
Tested in test_overlay.py by simulating the sequence
High, High, Low, Low through the smoother: every logged non-Low
row carries "Additional person is close.", never "No risk detected.".

## 4. Debounce delayed the alarm — FIXED (asymmetric)
LevelSmoother is now asymmetric: raising needs only 2 identical
readings (~0.2-0.4 s at 5-10 fps), lowering needs 5 readings + 2 s.
Updated test_risk.py asserts exactly that (raise in 2, still High
on 1st Low). The old symmetric 5-reading delay is gone.

## 5. "I am holding a phone" checkbox stayed checked — FIXED
The checkbox now has key="holding_phone" and is reset to False on
Stop (both the sidebar Stop button and the overlay's "Stop Guard").
A forgotten tick can no longer silently disable phone detection
for every future run.

## 6. Still untested / known limitations (not fixed, stated plainly)
- Threshold 0.03 is still uncalibrated — no real video was available.
  It is a named constant + sidebar slider; calibrate it on real video.
- Largest face = the user is an assumption. If the stranger is
  closer/larger than the user, the roles swap: the user becomes
  faces[1]. That still usually triggers High (the user's face is
  normally >0.03), but it can downgrade to Medium if the user's
  face is small in frame. No fix in this prototype — it needs a
  second signal (e.g. face position / who is centred).
- No gaze / head-pose detection. Anyone behind the shoulder counts
  even if they are not looking at the screen. MediaPipe
  FaceDetection gives boxes only, no landmarks; gaze would need
  FaceMesh + a gaze model and is out of scope here.
- Live camera, MediaPipe, YOLO and the overlay on a real Windows
  display are still untested (no camera / display on this VM).

## Re-test results after these fixes
- python test_risk.py: 12 passed, 0 failed
- python test_blur.py: 0 failed
- tests/test_fixed.py (from complete/): pass
- tests/test_new_modules.py (from complete/): pass
- tests/test_overlay.py (from complete/): 0 failed
- Streamlit smoke test: HTTP 200, no errors in log
