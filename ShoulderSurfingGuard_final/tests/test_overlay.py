"""test_overlay.py — run:  python tests/test_overlay.py  (from project root)
or: python test_overlay.py from the tests/ folder is NOT supported;
run from the project root so overlay.py is importable.
Tests the overlay flag protocol (dismiss cooldown + stop request)
without a display — no tkinter window is opened.
"""
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))

import overlay
import risk_core

fails = 0


def check(name, cond, detail=""):
    global fails
    print(f"{'PASS' if cond else 'FAIL'} {name}  {detail}")
    fails += 0 if cond else 1


overlay.clear_flag()
check("no flag initially", overlay.read_flag() is None
      and not overlay.is_cooldown_active() and not overlay.is_stop_requested())
overlay.write_flag(stop=False, cooldown_s=30)
check("dismiss -> cooldown active, not a stop",
      overlay.is_cooldown_active() and not overlay.is_stop_requested())
overlay.write_flag(stop=False, cooldown_s=0.2)
time.sleep(0.3)
check("cooldown expires", not overlay.is_cooldown_active())
overlay.write_flag(stop=True)
check("stop flag -> stop requested, not a cooldown",
      overlay.is_stop_requested() and not overlay.is_cooldown_active())
overlay.clear_flag()
check("clear flag", overlay.read_flag() is None)

# Log-reason rule (the logic main.py now uses): the logged reason must
# be the last non-Low reason while the smoothed level is still non-Low.
smoother = risk_core.LevelSmoother()
last_reason = None
sequence = [("High", "Additional person is close."),
            ("High", "Additional person is close."),
            ("Low", "No risk detected."),
            ("Low", "No risk detected.")]
for instant, reason in sequence:
    if instant != "Low":
        last_reason = reason
    level = smoother.update(instant)
    # same rule as main.py: old reason only while smoothed level is non-Low
    if instant != "Low" or level == "Low":
        log_reason = reason
    else:
        log_reason = last_reason or reason
    if level == "Low" and instant == "Low":
        check("Low level shows the CURRENT reason, not a stale one",
              log_reason == "No risk detected.")
    if level != "Low":
        check(f"logged level={level} reason={log_reason!r} (never 'No risk detected')",
              log_reason != "No risk detected.")

# ---- PIN (v6: minimum length is now 6, not 4) ----
import tempfile
overlay.PIN_PATH = os.path.join(tempfile.mkdtemp(), "pin.json")
check("no PIN initially", not overlay.has_pin() and not overlay.verify_pin("123456"))
ok, _ = overlay.set_pin("12345")
check("5-char PIN rejected (min is 6)", not ok and not overlay.has_pin())
ok, _ = overlay.set_pin("482917")
check("6-char PIN saved", ok and overlay.has_pin())
check("right PIN accepted", overlay.verify_pin("482917"))
check("wrong PIN rejected", not overlay.verify_pin("000000"))
check("empty / None rejected", not overlay.verify_pin("") and not overlay.verify_pin(None))
raw = open(overlay.PIN_PATH).read()
check("PIN not stored in clear", "482917" not in raw)
if os.name == "posix":
    import stat
    mode = stat.S_IMODE(os.stat(overlay.PIN_PATH).st_mode)
    check("PIN file is owner-only (0o600)", mode == 0o600, f"mode={oct(mode)}")
open(overlay.PIN_PATH, "w").write("{broken")
check("corrupt PIN file -> rejected, no crash",
      not overlay.verify_pin("482917") and not overlay.has_pin())
check("show() refuses to open without a PIN (no lock-out)", overlay.show("High") == 3)

print(f"\n{fails} failed")
sys.exit(1 if fails else 0)
