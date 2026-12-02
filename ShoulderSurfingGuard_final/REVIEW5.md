# Round 5 — final fixes (on top of v5), 2026-12-02
Base: v5 (the AI-edited zip). Nothing was reverted; every change
below is on top of v5, and every test was re-run.

## 1. PIN: 4 digits was too weak — FIXED
A 4-digit PIN is only 10,000 combinations — trivial to brute-force
offline if someone gets overlay_pin.json. Minimum is now 6
characters (1,000,000 combinations, PBKDF2 200k iterations), and
the sidebar says to use longer. The PIN file is now chmod 0o600
(owner-only) on POSIX. Tests updated: a 5-char PIN is rejected,
a 6-char PIN is accepted, and the file mode is asserted 0o600.
Longer passphrases (8+ chars, letters included) are still much
stronger — 6 is a floor, not a recommendation.

## 2. Overlay hardening — FIXED as far as user space allows
- Alt+F4 is now ignored (bind + "break") and the window-close
  request (WM_DELETE_WINDOW) is ignored too.
- The PIN entry re-asserts keyboard focus twice a second, so
  typing the PIN always lands in the entry (the focus issue v5
  flagged as "first thing to check on Windows").
- Honest limit, now written in overlay.py and here: Task Manager,
  Alt-Tab and Win+D can still bypass the cover, and malware as the
  same OS user can read the PIN/flag files and kill the process.
  No user-space app can prevent the OS from killing a process.
- Forgot your PIN? There is deliberately no in-app reset (a
  bystander could use it). Delete overlay_pin.json from the
  project folder yourself, then set a new PIN in the sidebar.
- Overlay exit errors are now specific: code 3 = no PIN (the
  cover refuses to launch), code 2 = no display / no tkinter.
  The old code overwrote the specific "no PIN" error with a
  generic "exited immediately" message.

## 3. Threshold calibration — PARTLY fixed (debug panel)
The 0.03 threshold is still uncalibrated (no real video), but it
is no longer a blind number: main.py now has a "Show detection
debug" checkbox that prints, per frame, each face's area_ratio
and box, phone confidence/box, the threshold, and instant vs
smoothed level. Use it on real video: watch the 2nd face's
area when a person is far vs close, and set the slider between
those two values. The largest-face assumption is also made
visible there (face #0 is treated as "you", #1 as the other
person) — if a stranger is closer/larger, you will SEE the
roles swap in the debug panel instead of guessing.

## 4. Still NOT fixed (out of scope for a prototype, stated plainly)
- No gaze / head-pose detection. Anyone behind the shoulder
  counts even if they are not looking. That needs FaceMesh +
  a gaze model.
- Images are plain JPGs, not encrypted. Retention is 30 days.
- Live camera, MediaPipe, YOLO and the overlay on a real
  Windows display are still untested (no camera / display here).

## Re-test results (v6, run from the v6 folder)
- python test_risk.py: 12 passed, 0 failed
- python test_blur.py: 0 failed
- tests/test_overlay.py: 0 failed (incl. PIN 6, file mode 0o600,
  corrupt PIN file, show() refuses without a PIN)
- tests/test_fixed.py: pass
- tests/test_new_modules.py: pass
- Streamlit smoke test: HTTP 200, no errors in log
