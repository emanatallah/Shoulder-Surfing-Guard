# Round 4 — fixes
1. Stale reason under the green Low badge: the last non-Low reason is now
   used only while the SMOOTHED level is still non-Low (main.py).
2. Overlay could be closed by anyone's click (incl. the shoulder surfer):
   click/Esc now do nothing. "Hide 30 s" and "Stop Guard" both need the
   owner's PIN (salted PBKDF2 hash in overlay_pin.json). 3 wrong tries lock
   the keypad for 15 s. The cover refuses to launch if no PIN is set, so
   nobody is locked out of their own screen.
Limits: protects against a bystander, not malware running as the same OS
user (it can read overlay_pin.json / overlay_flag.json). Not run on a real
Windows display; tkinter focus on the PIN field is the first thing to check.
