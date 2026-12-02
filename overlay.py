"""overlay.py — Fullscreen screen cover for Shoulder Surfing Guard.

WHY THIS FILE EXISTS: blurring the *camera feed inside the Streamlit
window* does NOT blur the user's real screen. Streamlit runs in a
browser; it cannot touch other windows. This module covers the screen
itself, as a separate process launched by main.py when the (smoothed)
level is Medium/High and killed when it drops back to Low.

MANUAL DISMISS — a real bug the 3rd review found: the cover used to
close on click/Esc, but main.py relaunched it on
the very next frame while risk was still Medium/High, so the user
could never reach the Stop button. Now a manual dismiss writes a
flag file (see write_flag() below) and main.py will NOT relaunch the
cover for DISMISS_COOLDOWN_S (30 s). The "Stop Guard" button writes
a stop flag instead, and main.py stops the whole run when it sees it.

Usage (main.py does this for you; you can also run it by hand):
    python overlay.py --level High
Click and Esc do nothing. Closing the cover needs the owner's PIN
(set it in the app's sidebar): "Hide 30 s" / Enter hides it for 30 s,
"Stop Guard" stops the guard. The cover refuses to launch if no PIN
is set, so nobody can be locked out of their own screen.

Flag file (JSON, next to this file):
    overlay_flag.json = {"until": <epoch>, "stop": <bool>}
main.py reads it every frame via read_flag() / is_cooldown_active().

Limitations, stated plainly:
  * It is an opaque dark cover, not a true blur of the live desktop.
    True live blur needs OS-specific screen capture and is out of
    scope for this prototype.
  * Needs a display and tkinter. On a headless machine, or if tkinter
    is missing, it exits with an error message instead of crashing
    the main app.
  * It only covers the primary display.
  * It stops a bystander at the keyboard, NOT someone who can use
    Task Manager / Alt-Tab / Win+D, or malware running as the same
    OS user (it can read overlay_pin.json / overlay_flag.json and
    kill the overlay process). Alt+F4 and the window-close button
    are ignored by the cover itself (see show()), but the OS can
    always kill a process — no user-space app can prevent that.
  * Forgot your PIN? There is no in-app reset (that would let a
    bystander reset it). Delete overlay_pin.json from the project
    folder yourself, then set a new PIN in the app's sidebar.
"""
import argparse
import hashlib
import hmac
import json
import os
import secrets
import sys
import time

DISMISS_COOLDOWN_S = 30

# ---------------------------------------------------------------- PIN
# A cover that ANY click can close is useless against the very person
# it is meant to stop (they just click). So closing it — hiding it for
# 30 s OR stopping the guard — needs the owner's PIN. Click / Esc do
# nothing. The PIN is stored salted + hashed (PBKDF2), never in clear.
# Limit: this stops a bystander, not malware running as the same OS
# user (it can read these files). It is a prototype privacy screen.
PIN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "overlay_pin.json")
# v6: was 4. A 4-digit PIN is only 10,000 combinations — trivial to
# brute-force offline if someone gets overlay_pin.json. 6 digits is
# 1,000,000 and, with 200k PBKDF2 iterations, is a reasonable floor
# for a bystander threat model. Longer (8+ chars, letters included)
# is much stronger; the sidebar says so.
MIN_PIN_LEN = 6
PIN_ITERATIONS = 200_000
MAX_WRONG = 3          # wrong tries before the keypad locks
LOCKOUT_S = 15         # how long the keypad stays locked


def _hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt,
                               PIN_ITERATIONS).hex()


def set_pin(pin):
    """Store a new PIN (salted hash). Returns (ok, message)."""
    pin = (pin or "").strip()
    if len(pin) < MIN_PIN_LEN:
        return False, f"PIN must be at least {MIN_PIN_LEN} characters."
    salt = secrets.token_bytes(16)
    try:
        with open(PIN_PATH, "w") as f:
            json.dump({"salt": salt.hex(), "hash": _hash_pin(pin, salt)}, f)
        try:  # owner-only on POSIX; a no-op on Windows, ignore failures
            os.chmod(PIN_PATH, 0o600)
        except OSError:
            pass
    except OSError as e:
        return False, f"Could not save the PIN: {e}"
    return True, "PIN saved."


def has_pin():
    try:
        with open(PIN_PATH) as f:
            d = json.load(f)
        return bool(d.get("salt") and d.get("hash"))
    except (OSError, ValueError, AttributeError):
        return False


def verify_pin(pin):
    """Constant-time check. False on a missing / unreadable PIN file."""
    try:
        with open(PIN_PATH) as f:
            d = json.load(f)
        salt = bytes.fromhex(d["salt"])
        want = d["hash"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    got = _hash_pin((pin or "").strip(), salt)
    return hmac.compare_digest(got, want)

FLAG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "overlay_flag.json")


def write_flag(stop=False, cooldown_s=DISMISS_COOLDOWN_S):
    """Record a manual dismiss (stop=False) or a stop request."""
    try:
        with open(FLAG_PATH, "w") as f:
            json.dump({"until": time.time() + cooldown_s, "stop": bool(stop)}, f)
    except OSError:
        pass


def read_flag():
    """Return the flag dict, or None if there is none / it is unreadable."""
    try:
        with open(FLAG_PATH) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def clear_flag():
    try:
        os.remove(FLAG_PATH)
    except OSError:
        pass


def is_cooldown_active():
    """True while a manual dismiss is still in its cooldown window."""
    flag = read_flag()
    if not flag or flag.get("stop"):
        return False
    return time.time() < float(flag.get("until", 0))


def is_stop_requested():
    """True if the user pressed 'Stop Guard' in the overlay."""
    flag = read_flag()
    return bool(flag and flag.get("stop"))


def show(level="High"):
    if not has_pin():
        print("[overlay] no PIN set; refusing to cover the screen "
              "(you could not close it).", file=sys.stderr)
        return 3
    try:
        import tkinter as tk
    except Exception as e:
        print(f"[overlay] tkinter unavailable: {e}", file=sys.stderr)
        return 2
    try:
        root = tk.Tk()
    except Exception as e:
        print(f"[overlay] no display: {e}", file=sys.stderr)
        return 2
    root.title("Shoulder Surfing Guard")
    root.attributes("-fullscreen", True)
    root.attributes("-topmost", True)
    root.configure(bg="black")
    root.overrideredirect(True)
    color = "#e74c3c" if level == "High" else "#f1c40f"

    state = {"wrong": 0, "locked_until": 0.0}

    def try_close(stop):
        now = time.time()
        if now < state["locked_until"]:
            msg.config(text=f"Locked. Try again in "
                            f"{int(state['locked_until'] - now) + 1} s.")
            return
        if verify_pin(entry.get()):
            write_flag(stop=stop)
            root.destroy()
            return
        state["wrong"] += 1
        entry.delete(0, "end")
        if state["wrong"] >= MAX_WRONG:
            state["wrong"] = 0
            state["locked_until"] = now + LOCKOUT_S
            msg.config(text=f"Wrong PIN. Locked for {LOCKOUT_S} s.")
        else:
            msg.config(text="Wrong PIN.")

    label = tk.Label(
        root,
        text="⚠  Someone may be watching your screen  ⚠" if level == "High"
        else "Someone else is nearby — screen covered",
        fg="white", bg="black", font=("Segoe UI", 32, "bold"),
    )
    label.pack(expand=True)
    hint = tk.Label(
        root,
        text="Enter your PIN to hide this for 30 seconds,\n"
             "or to stop the guard completely.",
        fg="#bbbbbb", bg="black", font=("Segoe UI", 16), justify="center",
    )
    hint.pack()
    entry = tk.Entry(root, show="*", font=("Segoe UI", 24), justify="center",
                     width=12)
    entry.pack(pady=12)
    msg = tk.Label(root, text="", fg="#e74c3c", bg="black",
                   font=("Segoe UI", 14))
    msg.pack()
    row = tk.Frame(root, bg="black")
    row.pack(pady=16)
    tk.Button(row, text="Hide 30 s", command=lambda: try_close(False),
              fg="white", bg="#7f8c8d", font=("Segoe UI", 16, "bold"),
              padx=24, pady=10).pack(side="left", padx=12)
    tk.Button(row, text="Stop Guard", command=lambda: try_close(True),
              fg="white", bg="#c0392b", font=("Segoe UI", 16, "bold"),
              padx=24, pady=10).pack(side="left", padx=12)
    tk.Frame(root, bg=color, height=12).pack(fill="x", side="bottom")
    # Enter = hide for 30 s. Click and Esc deliberately do NOTHING.
    entry.bind("<Return>", lambda _e: try_close(False))
    # v6 hardening: Alt+F4 and the window-close request are ignored too.
    # (The OS / Task Manager can still kill the process — see the
    # Limitations note at the top. Nothing in user space prevents that.)
    root.protocol("WM_DELETE_WINDOW", lambda: None)
    root.bind("<Alt-F4>", lambda _e: "break")
    # overrideredirect windows do not get keyboard focus by themselves,
    # and focus can be stolen back. Re-assert it twice a second while
    # the cover is up, so typing the PIN always lands in the entry.
    def _keep_focus():
        try:
            if root.winfo_exists() and root.focus_get() != entry:
                root.focus_force()
                entry.focus_force()
        except Exception:
            pass
        root.after(500, _keep_focus)
    root.after(200, _keep_focus)
    root.mainloop()
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--level", default="High", choices=["Medium", "High"])
    args = p.parse_args()
    sys.exit(show(args.level))
